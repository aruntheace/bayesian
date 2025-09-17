# README: Running `campaign-stats-engine` Locally with Docker

## Inspiration
https://medium.com/vptech/introduction-to-bayesian-a-b-testing-in-python-df81a9b3f5fd

## Prerequisites

* **Docker** installed on your machine
* **Google Cloud SDK** installed and configured with your account

---
## Docker Build and Run
### For Windows

Run the following command in your terminal (replace `<userName>` with your actual Windows username):

```bash
docker build -f TestDockerfile -t camp-stat . && docker run -v C:/Users/<userName>/AppData/Roaming/gcloud:/gcloud --rm -p 3000:3000 camp-stat
```

Once the container is running, access the app at: [http://localhost:3000](http://localhost:3000)

---

### For Unix (Linux/macOS)

Run the following command in your terminal:

```bash
docker build -f TestDockerfile -t camp-stat . && docker run -v ~/.config/gcloud:/gcloud --rm -p 3000:3000 camp-stat
```

Once the container is running, access the app at: [http://localhost:3000](http://localhost:3000)

---
## Additional Notes

* Make sure your Google Cloud SDK is properly configured and authenticated before running the commands.
* The `-v` flag mounts your local `gcloud` configuration directory into the Docker container, enabling authentication within the app.

---
## Example URLs for Local Testing

You can test the following example URLs after the app is up and running:

1. **Bayesian Reports API**  
   [http://localhost:3000/99406587/api/campaign-stats-engine/html/11119776?cg=0&eg=1&from=2025-03-31&to=2025-05-06&tz=Etc%2FGMT%2B5&metricName=userLevRate_convertedUsers_campaignShownUsers&onlyVerifiedQueries=true](http://localhost:3000/99406587/api/campaign-stats-engine/html/11119776?cg=0&eg=1&from=2025-03-31&to=2025-05-06&tz=Etc%2FGMT%2B5&metricName=userLevRate_convertedUsers_campaignShownUsers&onlyVerifiedQueries=true)

2. **Bayesian TTP API**  
   [http://localhost:3000/80401460/api/campaign-stats-engine/bayesian-ttp?monthlyOrders=100&monthlyTraffic=10000&expectedImprovement=0.025&minConfidence=0.9&projectionDays=80](http://localhost:3000/80401460/api/campaign-stats-engine/bayesian-ttp?monthlyOrders=100&monthlyTraffic=10000&expectedImprovement=0.025&minConfidence=0.9&projectionDays=80)

* You can change the host `http://localhost:3000` to `https://app.convertcart.com` for Production Testing

---
## Micro Metrics

The system supports dynamic micro metrics using a generic query template. For any new event-based metrics, use the following URL pattern:

**Pattern:** `userLevRate_dynamic_campaignShownUsers_{event_name}`

**Example URL:**  
[http://localhost:3000/99406587/api/campaign-stats-engine/html/11119776?cg=0&eg=1&from=2025-03-31&to=2025-05-06&tz=Etc%2FGMT%2B5&metricName=userLevRate_dynamic_campaignShownUsers_homeTheaterViewed&onlyVerifiedQueries=false](http://localhost:3000/99406587/api/campaign-stats-engine/html/11119776?cg=0&eg=1&from=2025-03-31&to=2025-05-06&tz=Etc%2FGMT%2B5&metricName=userLevRate_dynamic_campaignShownUsers_homeTheaterViewed&onlyVerifiedQueries=false)

**Important:** Set `onlyVerifiedQueries=false` to use the dynamic template from unverified queries.

**Other Examples:**
- `userLevRate_dynamic_campaignShownUsers_homepageViewed`
- `userLevRate_dynamic_campaignShownUsers_homeTheaterViewed`

---
## I/O Definition of Bayesian Reports and TTP APIs
### Input Parameters for Bayesian Reports API
| Parameter           | Type | Required | Example Value                                 | Description                                                                        |
| ------------------- | ---- |----------|-----------------------------------------------|------------------------------------------------------------------------------------| 
| cg                  | int  | Yes      | 0                                             | Base Variant Id                                                                    | 
| eg                  | int  | Yes      | 1                                             | Experimentation Variant Id                                                         | 
| from                | str  | Yes      | 2024-07-01                                    | Start Date                                                                         | 
| to                  | str  | Yes      | 2024-07-31                                    | End Date                                                                           | 
| tz                  | str  | Yes      | UTC                                           | Time zone information for date/time handling                                       |
| metricName          | str  | Yes      | userLevRate_convertedUsers_campaignShownUsers | Name of the metric being analyzed or reported.  userLevRate means a rate that is computed at a User Level. Levels can be order, session, user, page, etc.                                                                          | 
| onlyVerifiedQueries | bool | Yes      | true                                          | Whether to include only verified queries (`true`) or unverified queries (`false`) |

### Output Parameters for Bayesian Reports API
| Parameter           | Type   | Example Value                                 | Description                                                                                              |
| ------------------- | ------ |-----------------------------------------------|----------------------------------------------------------------------------------------------------------|
| domainId            | str    | 99406587                                      | Unique identifier for the domain.                                                                        |
| campaignId          | str    | 11119776                                      | Unique identifier for the campaign being analyzed.                                                       |
| onlyVerifiedQueries | bool   | true / false                                  | Whether to include only verified queries (`true`) or all queries (`false`).                              |
| tzInfo              | str    | Etc/GMT+5                                     | Time zone information for date/time handling.                                                            |
| dates               | object | {...}                                         | Object containing date ranges (tz-aware and tz-blind; partition and non-partition) used in the analysis. |
| message             | str    | Update Winner Variation Info [Last Message]   | Log or status message for the last operation.                                                            |
| jobHash             | str    | 0c41ea5f                                      | Unique identifier (hash) for the job                                                                     |
| metricName          | str    | userLevRate_convertedUsers_campaignShownUsers | Name of the metric being analyzed or reported.  userLevRate means a rate that is computed at a User Level. Levels can be order, session, user, page, etc.                                                         |
| variations          | array  | [{...}]                                       | Variaint Information. More details about its parameters are in documentation below                                                |
| bqQuery             | str    | "..."                                         | BigQuery SQL query string used to retrieve the metric data.                                              |
| nValidDays          | int    | 37                                            | Number of valid days (days containing data for both variants) included in the analysis window.           |
| dayAggData          | array  | \[{...}]                                      | Array of aggregated data per day (e.g., metrics, results).    More details about its parameters are in documentation below                                            |
| totalElapsedTime    | float  | 7.963277                                      | Total elapsed processing time in seconds                                                     |


#### Output Format for the `variations` parameter inside Bayesian Reports or Bayesian TTP API
| Field                    | Type       | Example Value | Description                                                      |
|--------------------------| ---------- |---------------|------------------------------------------------------------------|
| id                       | int        | 0             | Variant ID (unique integer)                                      |
| internalName             | str        | variation_a   | Hardcoded: base = variation_a, experiment = variation_b          |
| name                     | str        | Baseline      | base: Baseline, experiment: Variation                            |
| suggestedWinner          | bool/null  | true          | true if the variant is a winner; null if no winners                               |
| revenue                  | float      | 1753000       | Revenue attributed to this variant                               |
| combinedMetricNumerator  | int        | 1236          | Numerator for combined metrics                                   | 
| meanMetricDeci           | float      | 0.0615        | Mean metric (decimal format)                                     |
| meanMetricFracRep        | str        | 1138/18495    | Mean metric as fraction (string)                                 |
| percChange               | str/float  | Baseline or 0.5 | "Baseline" string for base variant or the % Change value from Baseline for the experiment variant                  |
| pBetter                  | int/float  | 1             | Probability this variant is better than the other                 |
| eLoss                    | int/float  | 0             | Expected loss for this variant                                   |
| winnerSelectionCondition | str/null   | primaryCG     | Winner selection criterion: primaryCG/primaryEG/secondaryEG/null |
| winnerDayNos             | array/null | [21,20,19]    | Main days considered for declaring winners, or null if none      |

### Output format for the `dayAggData` paremeter inside Bayesian Reports or Bayesian TTP API
| Field           | Type   | Example      | Description                        |
|-----------------| ------ | ------------ |------------------------------------|
| dayNo           | int    | 1            | Day number in the sequence.        |
| name            | string | "2025-03-31" | Date for the record.               |
| pBGteA          | float  | 0            | Probability B ≥ A.                 |
| pAGteB          | float  | 1            | Probability A ≥ B.                 |
| pBGteAErr       | float  | 0            | Error in `pBGteA`.                 |
| eLossA          | float  | 0            | Expected loss if choosing A.       |
| eLossB          | float  | 0.1288...    | Expected loss if choosing B.       |
| cumNumerator    | int    | 172          | Total numerator for both groups.   |
| cumNumeratorA   | int    | 170          | Numerator for group A.             |
| cumNumeratorB   | int    | 2            | Numerator for group B.             |
| cumDenominator  | int    | 1275         | Total denominator for both groups. |
| cumDenominatorA | int    | 1137         | Denominator for group A.           |
| cumDenominatorB | int    | 138          | Denominator for group B.           |

#### Note that `A` means the base variant and `B` means the experiment variant

### Input Parameters for Bayesian TTP API
| Parameter           | Type  | Required | Example Value | Description                                                              |
| ------------------- | ----- | -------- |---------------|--------------------------------------------------------------------------|
| monthlyOrders       | int   | Yes      | 1000          | Total number of orders expected per month.                   |
| monthlyTraffic      | int   | Yes      | 50000         | Total number of site visitors or sessions expected per month.                     |
| expectedImprovement | float | Yes      | 0.1           | Expected improvement/gain as a decimal (e.g., 0.1 for 10% improvement).  |
| minConfidence       | float | Yes      | 0.95          | Minimum statistical significance or confidence required (e.g., 0.95 for 95% confidence). |
| projectionDays      | int   | Yes      | 30            | Max. number of days over which projections or calculations are made.          |

### Output Parameters for Bayesian TTP API

| Field              | Type   | Example    | Description                                                                                       |
| ------------------ | ------ |------------|---------------------------------------------------------------------------------------------------|
| metricName         | string | null       | null by default [as TTP is metric-blind currently]                                                |
| ordersPerDay       | int    | 3          | Orders per day                                                                                    |
| trafficPerDay      | int    | 333        | Visitors per day                                                                                  |
| expGain            | float  | 0.025      | Expected gain (e.g., 2.5%) [Same as expectedImprovement parameter in the request]                 |
| maxPredictDuration | int    | 30         | Max. days to predict  [Same as projectionDays parameter in the request]                            |
| minConfidence      | float  | 0.95       | Min. required confidence/significance (e.g., 90%) [Same as minConfidence parameter in the request]          |
| timeToProve        | float  | 25         | Estimated days to reach the minConfidence (null if not possible to reach within `projectionDays`) |
| nValidDays         | int    | 30         | Same as for Bayesian Reports API                                                                  |
| dayAggData         | array  | [{...}]    | Same as for Bayesian Reports API                                                                  |
| totalElapsedTime   | float  | 2.332824   | Same as for Bayesian Reports API                                                                  |
| jobHash            | string | "70932222" | Same as for Bayesian Reports API                                                                  |
| variations         | array  | [{...}]    | Same as for Bayesian Reports API                                                                  |

---
## Events API

The Events API allows you to retrieve a list of available events for a specific domain, which can be used to create dynamic metrics.

**Endpoint:** `GET /{domain_id}/api/campaign-stats-engine/events`

### Input Parameters for Events API
| Parameter | Type | Required | Example Value | Description                           |
| --------- | ---- | -------- | ------------- | ------------------------------------- |
| domain_id | str  | Yes      | 99406587      | Domain identifier (path parameter)    |

### Output Parameters for Events API
| Parameter        | Type  | Example Value                           | Description                                                        |
| ---------------- | ----- | --------------------------------------- | ------------------------------------------------------------------ |
| events           | array | ["homeTheaterViewed", "clicked", ...]   | List of distinct event names available for the domain             |
| totalElapsedTime | float | 0.523                                   | Total elapsed processing time in seconds                           |

### Example URL for Local Testing
[http://localhost:3000/99406587/api/campaign-stats-engine/events](http://localhost:3000/99406587/api/campaign-stats-engine/events)

**Note:** The Events API retrieves events from the last 6 months, excludes campaign-related events, and is limited to 150 results. Results are cached daily for performance.