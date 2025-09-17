import json
import os
import warnings
from datetime import datetime
from dateutil.relativedelta import relativedelta
from dateutil import tz
from hashlib import md5
from fastapi import HTTPException

import isodate
import numpy as np
import pandas as pd
from google.cloud import bigquery

MAX_REPORT_DURATION_DAYS = 180

with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    CC_ENV = os.getenv('CC_ENV', None)
    if CC_ENV:
        CLIENT = bigquery.Client(project=f'ccart-{CC_ENV}')
    else:
        raise Exception('CC_ENV is not defined')


def sync_func_timer(ctx, func):
    def timer_func(*args):
        func_start_time = datetime.now().astimezone()
        result = func(*args)

        # if CC_ENV != 'prod':
        ctx['functionName'] = ctx['message'] = func.__name__.title().replace('_', ' ')
        ctx['timeTaken'] = str(datetime.now().astimezone() - func_start_time)
        print(json.dumps(ctx))
        del ctx['functionName'], ctx['timeTaken']
        return result

    return timer_func


def create_md5hash(string):
    return md5(string.encode()).hexdigest()[:8]


def update_ctx(ctx, req, job_type, domain_id=None, campaign_id=None):

    if job_type == 'bayesian-ttp':
        ctx['timeToProve'] = None

        base_variant_id = {'id': None}
        expt_variant_id = {'id': None}
        ctx['jobHash'] = create_md5hash(f"{datetime.now().isoformat()}")
        ctx['ordersPerDay'], ctx['trafficPerDay'], ctx['expGain'], ctx['maxPredictDuration'], ctx['minConfidence'] = \
            get_ttp_req_params(req)
    else:
        ctx['domainId'] = domain_id
        ctx['campaignId'] = campaign_id
        ctx['onlyVerifiedQueries'] = json.loads(req.query_params.get('onlyVerifiedQueries', 'true'))
        ctx['tzInfo'] = req.query_params.get('tz')

        ctx['dates'] = dict()
        ctx['dates']['inputStartDate'] = req.query_params.get('from')
        ctx['dates']['inputEndDate'] = req.query_params.get('to')
        generate_tzaware_report_dates(ctx)

        base_variant_id = {'id': int(req.query_params.get('cg'))}
        expt_variant_id = {'id': int(req.query_params.get('eg'))}
        ctx['jobHash'] = create_md5hash(f"{ctx['domainId']}{ctx['campaignId']}{ctx['dates']['inputStartDate']}"
                                        f"{ctx['dates']['inputEndDate']}{datetime.now().isoformat()}")

    ctx['metricName'] = req.query_params.get('metricName', 'userLevRate_convertedUsers_campaignShownUsers')

    base_variant = {
        **base_variant_id,
        'internalName': 'variation_a',
        'name': 'Baseline',
        'suggestedWinner': None
    }
    experiment_variant = {
        **expt_variant_id,
        'internalName': 'variation_b',
        'name': 'Variation',
        'suggestedWinner': None
    }
    ctx['variations'] = [base_variant, experiment_variant]


def get_df_gbq(query, dtypes):
    df = CLIENT.query(query).to_dataframe(dtypes=dtypes)
    if df.empty:
        raise HTTPException(detail='No data available in this duration for the particular metric', status_code=200)
    else:
        return df


def get_day_agg_campaign_data(res, variations):
    min_date = res['date'].min()
    max_date = res['date'].max()
    valid_days = pd.date_range(min_date, max_date).astype('str').tolist()

    ## If any of the days have data points for one of the variants but not the other,
    ## we insert 0 for all metrics for the missing variant on that day.
    for var in variations:
        for day in valid_days:
            if not res[(res['date'] == day) & (res['variant'] == var['id'])].shape[0]:
                tdf = pd.DataFrame([{'date': day, 'variant': var['id'], 'metricDenominator': 0,
                                     'metricNumerator': 0, 'revenue': 0}])
                res = pd.concat([res, tdf])

    res = res.sort_values(['date', 'variant'])

    data = {}
    for var in variations:
        conversions = res[res['variant'] == var['id']]['metricNumerator'].values
        users = res[res['variant'] == var['id']]['metricDenominator'].values
        revenue = res[res['variant'] == var['id']]['revenue'].values

        data[var['internalName']] = {
            'c': conversions,
            'n': users,
            'r': revenue
        }

    n_valid_days = len(data['variation_a']['c'])
    return data, n_valid_days, valid_days


def get_uniform_ttp_data(traffic_per_day, curr_orders_per_day, max_duration_days, expc_percentage_impr):
    ttp_curr_conversion_rate = curr_orders_per_day / traffic_per_day
    ttp_expc_conversion_rate = ttp_curr_conversion_rate * (1 + expc_percentage_impr)
    expc_orders_per_day = ttp_expc_conversion_rate * traffic_per_day

    data = {
        'variation_a': {
            'c': np.array([curr_orders_per_day] * max_duration_days, dtype=np.float64),
            'n': np.array([traffic_per_day] * max_duration_days, dtype=np.float64)
        },
        'variation_b': {
            'c': np.array([expc_orders_per_day] * max_duration_days, dtype=np.float64),
            'n': np.array([traffic_per_day] * max_duration_days, dtype=np.float64)
        }
    }
    # print(data)
    n_valid_days = len(data['variation_a']['c'])
    return data, n_valid_days, list(range(n_valid_days))


def get_ttp_req_params(req):
    if not req.query_params.get('monthlyOrders') or not req.query_params.get('monthlyTraffic') \
            or not req.query_params.get('expectedImprovement'):
        raise HTTPException(detail='One of the parameters (monthlyOrders, monthlyTraffic, expectedImprovement) is not '
                        'given or is invalid', status_code=400)

    ttp_orders_per_day = round(int(req.query_params.get('monthlyOrders')) / 30)
    ttp_traffic_per_day = round(int(req.query_params.get('monthlyTraffic')) / 30)
    ttp_expc_conversion_improvement = float(req.query_params.get('expectedImprovement'))
    ttp_max_days = round(int(req.query_params.get('projectionDays', 90)))
    ttp_min_confidence = float(req.query_params.get('minConfidence', 0.80))

    return ttp_orders_per_day, ttp_traffic_per_day, ttp_expc_conversion_improvement, ttp_max_days, ttp_min_confidence


def generate_tzaware_report_dates(ctx):
    ctx_dates = ctx['dates']
    start_date = ctx_dates['inputStartDate']
    end_date = ctx_dates['inputEndDate']
    tz_info = ctx['tzInfo']
    ftz_info = tz.gettz(tz_info)

    fstart_date = datetime.combine(isodate.parse_date(start_date), datetime.min.time()).replace(tzinfo=ftz_info)
    fstart_date_utc = fstart_date.astimezone(tz.UTC)
    ctx_dates['numStartDateUtc'] = ctx_dates['denStartDateUtc'] = fstart_date_utc.isoformat()
    ctx_dates['numPartStartDateUtc'] = ctx_dates['denPartStartDateUtc'] = fstart_date_utc.date().isoformat()
    fend_date = datetime.combine(isodate.parse_date(end_date), datetime.max.time()).replace(tzinfo=ftz_info)
    fend_date_utc = fend_date.astimezone(tz.UTC)

    report_date_diff = (fend_date_utc - fstart_date_utc).days

    if report_date_diff >= MAX_REPORT_DURATION_DAYS:
        raise HTTPException(detail=f"Data duration more than {MAX_REPORT_DURATION_DAYS} day(s); "
                                   f"Current: {report_date_diff} days(s)", status_code=400)

    buff_fend_date_utc = fend_date_utc + relativedelta(months=3)
    ctx_dates['numEndDateUtc'] = buff_fend_date_utc.isoformat()
    ctx_dates['numPartEndDateUtc'] = buff_fend_date_utc.date().isoformat()
    ctx_dates['denEndDateUtc'] = fend_date_utc.isoformat()
    ctx_dates['denPartEndDateUtc'] = fend_date_utc.date().isoformat()

    succeeded_date = get_campaign_succeeded_date(ctx['campaignId'], ctx['domainId'])

    if succeeded_date:
        ctx_dates['numEndDateUtc'] = ctx_dates['denEndDateUtc'] = ctx_dates['succeededDate'] = succeeded_date.isoformat()
        ctx_dates['numPartEndDateUtc'] = ctx_dates['denPartEndDateUtc'] = succeeded_date.date().isoformat()


def get_campaign_succeeded_date(campaign_id, domain_id):
    query = f"""SELECT FORMAT_DATETIME('%Y-%m-%dT%H:%M:%E*S%z',firstSucceededAt) AS firstSucceededAt
                FROM ccart.extcampaign  AS ext
                WHERE ext.id='{campaign_id}'
                AND ext.domainId='{domain_id}'"""
    results = CLIENT.query(query).result()

    succeeded_date = []
    for row in results:
        succeeded_date = list(row)

    if succeeded_date:
        if succeeded_date[0]:
            end_date = isodate.parse_datetime(succeeded_date[0])
            return end_date
    return None
