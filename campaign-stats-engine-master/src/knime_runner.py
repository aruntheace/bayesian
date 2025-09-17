import traceback

from fastapi import FastAPI

from src.services.bayesian import *
from src.services.data_collection import *
from src.utils.helpers import *

app = FastAPI()
print('Server Started')


class KnimeRequest:
    def __init__(self, req: dict):
        self.query_params = req


def evaluate_bayesian_stats_campaign(domain_id: str, campaign_id: str, req: KnimeRequest):
    ctx = dict()
    start_time = datetime.now()

    try:
        update_ctx(ctx, req, 'standard', domain_id, campaign_id)
        ctx['bqQuery'] = get_day_agg_campaign_query(ctx)
        gbq_rs = get_df_gbq(ctx['bqQuery'], {'date': str})
        variation_day_agg_data, ctx['nValidDays'], valid_days = get_day_agg_campaign_data(gbq_rs, ctx['variations'])
        ctx['dayAggData'] = get_day_agg_bayesian_estimates(variation_day_agg_data, valid_days, ctx['nValidDays'])
        update_variant_stats(ctx['metricName'], ctx['variations'], variation_day_agg_data, ctx['dayAggData'])
        sync_func_timer(ctx, update_winner_variation_info)(variation_day_agg_data, ctx['nValidDays'], ctx['variations'],
                                                           ctx['dayAggData'])

    except Exception as error:
        ctx['message'] = repr(error)
        ctx['details'] = traceback.format_exc()
        print(json.dumps(ctx), file=sys.stderr)

    ctx['totalElapsedTime'] = (datetime.now() - start_time).total_seconds()
    return ctx


def evaluate_bayesian_ttp(req: KnimeRequest):
    ctx = dict()
    start_time = datetime.now()

    try:
        update_ctx(ctx, req, 'bayesian-ttp')
        variation_day_agg_data, ctx['nValidDays'], valid_days = \
            get_uniform_ttp_data(ctx['trafficPerDay'], ctx['ordersPerDay'], ctx['maxPredictDuration'], ctx['expGain'])
        if not len(variation_day_agg_data):
            raise Exception('No valid data found in the given duration!')
        ctx['dayAggData'] = get_day_agg_bayesian_estimates(variation_day_agg_data, valid_days, ctx['nValidDays'])
        update_variant_stats(ctx['metricName'], ctx['variations'], variation_day_agg_data, ctx['dayAggData'])
        ctx['timeToProve'] = get_ttp(ctx['nValidDays'], ctx['dayAggData'], ctx['minConfidence'])

    except Exception as error:
        ctx['message'] = repr(error)
        ctx['details'] = traceback.format_exc()
        print(json.dumps(ctx), file=sys.stderr)

    ctx['totalElapsedTime'] = (datetime.now() - start_time).total_seconds()
    return ctx
