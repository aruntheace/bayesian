# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Development Commands

### Docker Build and Run
**Development Build:**
```bash
docker build -t camp-stat . && docker run --rm -p 3000:3000 camp-stat
```

**Local Testing Build (with Google Cloud auth):**
```bash
# Windows
docker build -f TestDockerfile -t camp-stat . && docker run -v C:/Users/<userName>/AppData/Roaming/gcloud:/gcloud --rm -p 3000:3000 camp-stat

# Unix (Linux/macOS)
docker build -f TestDockerfile -t camp-stat . && docker run -v ~/.config/gcloud:/gcloud --rm -p 3000:3000 camp-stat
```

### Running the Application
- **Local URL:** http://localhost:3000
- **Production URL:** https://app.convertcart.com

### No Standard Package Manager
This project uses requirements.txt for Python dependencies. There are no standard lint, test, or build scripts configured.

## Code Architecture

### Core Structure
- `src/runner.py` - Main FastAPI application with two primary endpoints
- `src/knime_runner.py` - Alternative runner for KNIME integration (same logic, different request wrapper)
- `src/services/` - Core business logic modules
- `src/utils/helpers.py` - Utility functions and configurations
- `src/bq_queries/` - BigQuery SQL templates in YAML format

### Key Components

**Main Application Endpoints:**
1. **Bayesian Reports API**: `/{domain_id}/api/campaign-stats-engine/html/{campaign_id}`
   - Analyzes A/B test campaign performance using Bayesian statistics
   - Requires: cg, eg, from, to, tz, metricName, onlyVerifiedQueries parameters

2. **Bayesian TTP (Time to Prove) API**: `/{domain_id}/api/campaign-stats-engine/bayesian-ttp`
   - Calculates time needed to reach statistical significance
   - Requires: monthlyOrders, monthlyTraffic, expectedImprovement, minConfidence, projectionDays parameters

**Services:**
- `bayesian.py` - Implements Monte Carlo simulation for Bayesian A/B testing analysis
- `data_collection.py` - Handles BigQuery data retrieval and query template management

**Data Flow:**
1. Request validation and context setup (`helpers.py:update_ctx()`)
2. BigQuery query generation from YAML templates (`data_collection.py`)
3. Data aggregation and preprocessing (`helpers.py:get_day_agg_campaign_data()`)
4. Bayesian statistical analysis (`bayesian.py:get_day_agg_bayesian_estimates()`)
5. Winner determination logic (`bayesian.py:update_winner_variation_info()`)

### Environment Setup
- Requires `CC_ENV` environment variable (e.g., 'prod')
- Google Cloud authentication via `GOOGLE_APPLICATION_CREDENTIALS`
- BigQuery project naming: `ccart-{CC_ENV}`

### Query System
- Verified queries: `src/bq_queries/verified_queries.yaml`
- Unverified queries: `src/bq_queries/unverified_queries.yaml`
- Query templates use format strings with specific variable names (client_id, campaign_id, etc.)

### Statistical Analysis
- Uses Monte Carlo simulation with 1B samples for Bayesian inference
- Implements Beta-Binomial conjugate prior model
- Multiple winner selection criteria (primaryEG, secondaryEG, primaryCG)
- Minimum 21-day evaluation period for winner determination