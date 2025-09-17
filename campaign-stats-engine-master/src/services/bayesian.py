import numpy as np

from scipy import stats

MIN_TTP_DAYS = 21
PRIMARY_EG_WINNER_MIN_NUM = 100
PRIMARY_EG_WINNER_SIG_THRESHOLD = 0.80
PRIMARY_EG_WINNER_LOSS_THRESHOLD = 0.0002
SECONDARY_EG_WINNER_MIN_NUM = 100
SECONDARY_EG_WINNER_MIN_DAYS = 30
PRIMARY_CG_WINNER_MIN_NUM = 75
PRIMARY_CG_WINNER_SIG_THRESHOLD = 0.60
SECONDARY_CG_WINNER_MIN_DAYS = 60
SECONDARY_CG_WINNER_MIN_NUM = 100


def get_day_agg_bayesian_estimates(data, valid_days, n_valid_days, epsilon=0.0001):
    #:param epsilon: the relative drop of conversion rate we are willing to accept in case of a bad choice of variant
    n_mc = int(epsilon * 10 ** 9)  # Value should always be greater than 1
    day_agg_data = []

    for day in range(1, n_valid_days + 1):
        cum_var_a_numerator = data['variation_a']['c'][:day].sum()
        cum_var_a_denominator = data['variation_a']['n'][:day].sum()
        cum_var_b_numerator = data['variation_b']['c'][:day].sum()
        cum_var_b_denominator = data['variation_b']['n'][:day].sum()

        mean_a, var_a = stats.beta.stats(a=1 + cum_var_a_numerator,
                                         b=1 + (cum_var_a_denominator - cum_var_a_numerator),
                                         moments='mv')

        mean_b, var_b = stats.beta.stats(a=1 + cum_var_b_numerator,
                                         b=1 + (cum_var_b_denominator - cum_var_b_numerator),
                                         moments='mv')

        randx_a = np.random.normal(loc=mean_a,
                                   scale=1.25 * np.sqrt(var_a),
                                   size=n_mc)
        randx_b = np.random.normal(loc=mean_b,
                                   scale=1.25 * np.sqrt(var_b),
                                   size=n_mc)

        f_a = stats.beta.pdf(randx_a,
                             a=1 + cum_var_a_numerator,
                             b=1 + (cum_var_a_denominator - cum_var_a_numerator))
        f_b = stats.beta.pdf(randx_b,
                             a=1 + cum_var_b_numerator,
                             b=1 + (cum_var_b_denominator - cum_var_b_numerator))

        g_a = stats.norm.pdf(randx_a,
                             loc=mean_a,
                             scale=1.25 * np.sqrt(var_a))
        g_b = stats.norm.pdf(randx_b,
                             loc=mean_b,
                             scale=1.25 * np.sqrt(var_b))

        y = (f_a * f_b) / (g_a * g_b)

        y_b = y[randx_b >= randx_a]

        p = min((1 / n_mc * y_b.sum()).item(), 1.0)
        perr = np.sqrt(1 * (y_b * y_b).sum() / n_mc - (1 * y_b.sum() / n_mc) ** 2) / np.sqrt(n_mc)

        # Expected Error Calculation for A
        y_loss_a = ((randx_b - randx_a) * y)[randx_b >= randx_a]
        loss_A = 1 / n_mc * y_loss_a.sum()

        # Expected Error Calculation for B
        y_loss_b = ((randx_a - randx_b) * y)[randx_a >= randx_b]
        loss_B = 1 / n_mc * y_loss_b.sum()


        day_agg_data.append({
            'dayNo': day,
            'name': valid_days[day - 1],
            'pBGteA': p,
            'pAGteB': 1 - p,
            'pBGteAErr': perr.item(),
            'eLossA': loss_A.item(),
            'eLossB': loss_B.item(),
            'cumNumerator': (cum_var_a_numerator + cum_var_b_numerator).item(),
            'cumNumeratorA': (cum_var_a_numerator).item(),
            'cumNumeratorB': (cum_var_b_numerator).item(),
            'cumDenominator': (cum_var_a_denominator + cum_var_b_denominator).item(),
            'cumDenominatorA': (cum_var_a_denominator).item(),
            'cumDenominatorB': (cum_var_b_denominator).item()
        })

    return day_agg_data


def update_variant_stats(metric_name, variations, data, day_agg_data):
    combined_metric_numerator = 0

    # Last Day's Success and Loss Probabilities
    lday_p_better_b = day_agg_data[-1]['pBGteA']
    lday_p_better_a = day_agg_data[-1]['pAGteB']
    lday_e_loss_a = day_agg_data[-1]['eLossA']
    lday_e_loss_b = day_agg_data[-1]['eLossB']

    for index, var in enumerate(variations):
        mean_metric_num = data[var['internalName']]['c'].sum().item()
        mean_metric_deno = data[var['internalName']]['n'].sum().item()

        variations[index]['revenue'] = data[var['internalName']]['r'].sum().item() if 'r' in data[
            var['internalName']] else None

        variations[index]['meanMetricDeci'] = (mean_metric_num / mean_metric_deno) if mean_metric_deno else 0
        variations[index]['meanMetricFracRep'] = f'{int(mean_metric_num)}/{int(mean_metric_deno)}'
        if index == 0:
            variations[index]['percChange'] = 'Baseline'
        else:
            base_mean_metric_deci = variations[0]['meanMetricDeci']
            updated_mean_metric_deci = variations[index]['meanMetricDeci']
            if not base_mean_metric_deci:
                variations[index]['percChange'] = 0
            else:
                variations[index]['percChange'] = (((updated_mean_metric_deci / base_mean_metric_deci) - 1) * 100) if (
                    base_mean_metric_deci) else 0
        if metric_name == 'userLevRate_convertedUsers_campaignShown':
            # The below data points should later be retrieved via separate API calls
            variations[index]['aov'] = variations[index]['revenue'] / mean_metric_num if variations[index]['revenue'] else None
            variations[index]['rpv'] = variations[index]['revenue'] / mean_metric_deno if variations[index]['revenue'] else None

        variations[index]['pBetter'] = lday_p_better_a if index == 0 else lday_p_better_b
        variations[index]['eLoss'] = lday_e_loss_a if index == 0 else lday_e_loss_b
        variations[index]['winnerSelectionCondition'] = None

        combined_metric_numerator += mean_metric_num

    for var in variations:
        var['combinedMetricNumerator'] = combined_metric_numerator


def update_winner_variation_info(data, n_valid_days, variations, day_agg_data):
    fin_e_loss_a = day_agg_data[-1]['eLossA']
    fin_e_loss_b = day_agg_data[-1]['eLossB']

    # EG Winner Condition
    eval_winner_after_days = MIN_TTP_DAYS - 3
    if n_valid_days >= MIN_TTP_DAYS:
        winner_b = ''

        # Primary Condition
        eval_winner_days_eg_p = list(enumerate(day_agg_data))[eval_winner_after_days:]
        for y, day in eval_winner_days_eg_p:
            if (day['cumNumerator'] >= PRIMARY_EG_WINNER_MIN_NUM and day['pBGteA'] >= PRIMARY_EG_WINNER_SIG_THRESHOLD
                    and day['eLossB'] <= PRIMARY_EG_WINNER_LOSS_THRESHOLD):
                winner_b += 'Y'
            else:
                winner_b += 'N'
            if 'YYY' in winner_b:
                winner_day_nos = [day['dayNo'], day['dayNo'] - 1, day['dayNo'] - 2]
                variations[1]['suggestedWinner'] = True
                variations[1]['winnerSelectionCondition'] = 'primaryEG'
                variations[1]['winnerDayNos'] = winner_day_nos
                break

    # EG Secondary Winner Condition
    if not variations[0]['suggestedWinner'] and not variations[1]['suggestedWinner']:
        if (n_valid_days >= SECONDARY_EG_WINNER_MIN_DAYS and
                day_agg_data[-1]['cumNumerator'] >= SECONDARY_EG_WINNER_MIN_NUM and fin_e_loss_a >= 2 * fin_e_loss_b):
            winner_day_nos = [day_agg_data[-1]['dayNo']]
            variations[1]['suggestedWinner'] = True
            variations[1]['winnerSelectionCondition'] = 'secondaryEG'
            variations[1]['winnerDayNos'] = winner_day_nos

    # CG Winner Primary Condition
    if not variations[0]['suggestedWinner'] and not variations[1]['suggestedWinner']:
        eval_winner_after_days = MIN_TTP_DAYS - 3
        winner_a = ''

        eval_winner_days_cg_p = list(enumerate(day_agg_data))[eval_winner_after_days:]
        for y, day in eval_winner_days_cg_p:
            day_mean_metric_num_a = data[variations[0]['internalName']]['c'][:y + 1].sum()  # Numpy indexing is diff.
            day_mean_metric_den_a = data[variations[0]['internalName']]['n'][:y + 1].sum()
            day_mean_metric_num_b = data[variations[1]['internalName']]['c'][:y + 1].sum()
            day_mean_metric_den_b = data[variations[1]['internalName']]['n'][:y + 1].sum()

            day_mean_metric_a = day_mean_metric_num_a / day_mean_metric_den_a if day_mean_metric_den_a else 0
            day_mean_metric_b = day_mean_metric_num_b / day_mean_metric_den_b if day_mean_metric_den_b else 0
            day_perc_change = ((day_mean_metric_b / day_mean_metric_a) - 1) * 100 if day_mean_metric_a else 0

            if (day['cumNumerator'] >= PRIMARY_CG_WINNER_MIN_NUM and day['pAGteB'] >= PRIMARY_CG_WINNER_SIG_THRESHOLD
                    and day['eLossB'] >= 2 * day['eLossA'] and day_perc_change <= 0):
                winner_a += 'Y'
            else:
                winner_a += 'N'
            if 'YYY' in winner_a:
                winner_day_nos = [day['dayNo'], day['dayNo'] - 1, day['dayNo'] - 2]
                variations[0]['suggestedWinner'] = True
                variations[0]['winnerSelectionCondition'] = 'primaryCG'
                variations[0]['winnerDayNos'] = winner_day_nos
                break



def get_ttp(n_valid_days, day_agg_data, sig_threshold):
    ## Winner Suggestion Logic - We consider only the Primary EG Winner Condition here
    time_to_prove = None
    wnnr_min_days = MIN_TTP_DAYS - 2

    if n_valid_days >= MIN_TTP_DAYS:
        wnnr_b = ''
        wnnr_a = ''

        for index, day in enumerate(day_agg_data[wnnr_min_days:]):
            if day['pBGteA'] >= sig_threshold and day['eLossB'] <= PRIMARY_EG_WINNER_LOSS_THRESHOLD:
                wnnr_b += 'Y'
            else:
                wnnr_b += 'N'
            if (1 - day['pBGteA']) >= sig_threshold and day['eLossA'] <= PRIMARY_EG_WINNER_LOSS_THRESHOLD:
                wnnr_a += 'Y'
            else:
                wnnr_a += 'N'

            # the 0th index starts after the `winner_min_days` day
            # so adding it to the `index` var gives us the actual time (days) to prove
            if 'YYY' in wnnr_a:
                time_to_prove = wnnr_min_days + index
                break
            elif 'YYY' in wnnr_b:
                time_to_prove = wnnr_min_days + index
                break

    return time_to_prove


