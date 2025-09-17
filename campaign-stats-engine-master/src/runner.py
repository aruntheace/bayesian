import traceback
from functools import lru_cache
from datetime import date

from fastapi import FastAPI, Request, Response

from src.services.bayesian import *
from src.services.data_collection import *
from src.utils.helpers import *

app = FastAPI()
print('Server Started')


@app.get("/{domain_id}/api/campaign-stats-engine/html/{campaign_id}")
async def evaluate_bayesian_stats_campaign(domain_id: str, campaign_id: str, req: Request, res: Response):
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

    except HTTPException as herror:
        ctx['message'] = repr(herror)
        ctx['details'] = traceback.format_exc()
        res.status_code = herror.status_code
        print(json.dumps(ctx), file=sys.stderr)
    except Exception as error:
        ctx['message'] = repr(error)
        ctx['details'] = traceback.format_exc()
        res.status_code = 400
        print(json.dumps(ctx), file=sys.stderr)

    ctx['totalElapsedTime'] = (datetime.now() - start_time).total_seconds()
    return ctx


@app.get("/{domain_id}/api/campaign-stats-engine/bayesian-ttp")
async def evaluate_bayesian_ttp(req: Request, res: Response):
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

    except HTTPException as herror:
        ctx['message'] = repr(herror)
        ctx['details'] = traceback.format_exc()
        res.status_code = herror.status_code
        print(json.dumps(ctx), file=sys.stderr)
    except Exception as error:
        ctx['message'] = repr(error)
        ctx['details'] = traceback.format_exc()
        res.status_code = 400
        print(json.dumps(ctx), file=sys.stderr)

    ctx['totalElapsedTime'] = (datetime.now() - start_time).total_seconds()
    return ctx


@lru_cache(maxsize=128)
def get_cached_events(domain_id: str, cache_key: str):
    try:
        bq_query = get_events_query(domain_id)
        df = get_df_gbq(bq_query, {'event': str})
        events = [{"label": event, "value": f"userLevRate_dynamic_campaignShownUsers_{event}"} for event in df['event'].tolist()]
        return events
    except Exception as error:
        raise error


@app.get("/{domain_id}/api/campaign-stats-engine/events")
async def get_events(domain_id: str, res: Response):
    start_time = datetime.now()
    
    try:
        cache_key = f"{domain_id}_{date.today().isoformat()}"
        events = get_cached_events(domain_id, cache_key)
        
        return {
            'events': events,
            'totalElapsedTime': (datetime.now() - start_time).total_seconds()
        }
        
    except HTTPException as herror:
        ctx = {'message': repr(herror), 'details': traceback.format_exc()}
        res.status_code = herror.status_code
        print(json.dumps(ctx), file=sys.stderr)
        return ctx
    except Exception as error:
        ctx = {'message': repr(error), 'details': traceback.format_exc()}
        res.status_code = 400
        print(json.dumps(ctx), file=sys.stderr)
        return ctx
