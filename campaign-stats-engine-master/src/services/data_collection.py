import os

import yaml
import sys

with open(os.path.join('src', 'bq_queries', 'verified_queries.yaml')) as fp:
    VERIFIED_BQ_QUERIES = yaml.safe_load(fp)['queries']

try:
    with open(os.path.join('src', 'bq_queries', 'unverified_queries.yaml')) as fp:
        UNVERIFIED_BQ_QUERIES = yaml.safe_load(fp)['queries']
except Exception as e:
    UNVERIFIED_BQ_QUERIES = None
    print('Unverified bq queries file did not load successfully', file=sys.stderr)


def get_day_agg_campaign_query(ctx):
    metric_name = ctx['metricName']
    variations = ctx['variations']
    ctx_dates = ctx['dates']
    only_verified_queries = ctx['onlyVerifiedQueries']
    query_vars = {
        'tz_info': ctx['tzInfo'],
        'client_id': ctx['domainId'],
        'campaign_id': ctx['campaignId'],
        'num_start_date': ctx_dates['numStartDateUtc'],
        'num_end_date': ctx_dates['numEndDateUtc'],
        'den_start_date': ctx_dates['denStartDateUtc'],
        'den_end_date': ctx_dates['denEndDateUtc'],
        'num_pstart_date': ctx_dates['numPartStartDateUtc'],
        'num_pend_date': ctx_dates['numPartEndDateUtc'],
        'den_pstart_date': ctx_dates['denPartStartDateUtc'],
        'den_pend_date': ctx_dates['denPartEndDateUtc'],
        'f_variation_ids': tuple([var['id'] for var in variations]),
    }

    queries = VERIFIED_BQ_QUERIES if only_verified_queries else UNVERIFIED_BQ_QUERIES

    if queries:
        # Check if it's a dynamic query pattern
        if metric_name.startswith('userLevRate_dynamic_campaignShownUsers_'):
            # Extract event name from the metric name
            event_name = metric_name.split('_')[-1]
            query_vars['event_name'] = event_name
            
            # Use the dynamic template
            dynamic_template = 'userLevRate_dynamic_campaignShownUsers'
            if dynamic_template in queries:
                bq_query = queries[dynamic_template].format_map(query_vars)
                return bq_query
            else:
                raise Exception(f'Dynamic template not found in queries; Template: {dynamic_template}')
        
        # Regular query lookup
        elif metric_name in queries:
            bq_query = queries[metric_name].format_map(query_vars)
            return bq_query
        else:
            raise Exception(f'Metric Query Not Found; Metric Name: {metric_name}; '
                            f'Only Verified Queries: {only_verified_queries}')
    else:
        raise Exception(f'Unable to load bq queries from one of the query files; Metric Name: {metric_name};'
                        f'Only Verified Queries: {only_verified_queries}')


def get_events_query(domain_id):
    query_vars = {
        'client_id': domain_id
    }
    
    if 'get_distinct_events' in VERIFIED_BQ_QUERIES:
        bq_query = VERIFIED_BQ_QUERIES['get_distinct_events'].format_map(query_vars)
        return bq_query
    else:
        raise Exception('Events query not found in verified queries')

