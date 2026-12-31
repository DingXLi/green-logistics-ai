---
title: Green Logistics AI
emoji: ♻️
colorFrom: green
colorTo: blue
sdk: docker
app_port: 8000
pinned: true
license: mit
short_description: Multi-agent AI for Swedish circular waste logistics
---

# ♻️ Multi-Agent AI System for Green Logistics Optimization
# 多智能体 AI 系统 - 绿色物流优化

---

## 🌍 English Version

### Overview

A multi-agent AI system for optimizing waste material logistics in the Swedish circular economy.

**Goals:**
- ✅ Maximize profitability
- ✅ Minimize carbon emissions
- ✅ Reduce empty transport runs

### Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Web Dashboard (React)                     │
│              Map Visualization + KPI Display + Sim Control    │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                   Backend API (FastAPI)                      │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                  Multi-Agent System (ADK)                    │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐       │
│  │ Supply Agent │  │ Market Agent │  │Logistics Agent│       │
│  └──────────────┘  └──────────────┘  └──────────────┘       │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│              Optimization Engine (OR-Tools + GPU)             │
│                    VRP Solver + Multi-Objective               │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│              Data Layer (Synthetic + OSM)                    │
│         Synthetic Data Engine + OSM + IoT Telemetry          │
└─────────────────────────────────────────────────────────────┘
```

### Tech Stack

| Category | Technology |
|----------|------------|
| **Agent Framework** | Google ADK |
| **AI Model** | Google Gemini |
| **Optimization** | Google OR-Tools |
| **Web Backend** | FastAPI |
| **Web Frontend** | React + Vite |
| **Maps** | Leaflet/Mapbox |
| **Geospatial** | OSMnx, NetworkX, Geopandas |
| **Synthetic Data** | NVIDIA DataDesigner |
| **Containerization** | Docker, Docker Compose |

### Quick Start

```bash
# Clone
git clone git@github.com:DingXLi/green-logistics-ai.git
cd green-logistics-ai

# Setup venv
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure API keys
export GOOGLE_API_KEY="your-key-here"

# Run
python -m agents.coordinator
# or: docker-compose up -d
```

### Project Structure

```
green-logistics-ai/
├── agents/                       # Multi-agent system
│   ├── supply_agent.py           # Supply agent (LLM-driven prediction)
│   ├── market_agent.py           # Market agent (LLM-driven demand)
│   ├── logistics_agent.py        # Logistics agent (VRP optimization)
│   ├── coordinator.py            # Cycle coordinator (orchestrates agents)
│   ├── persistence/               # SQLite persistence layer (package, iter #77)
│   │   ├── __init__.py            #   Persistence = composition of domain mixins
│   │   ├── _base.py               #   connection / schema init+migration / TTL cache
│   │   ├── _schema.py             #   SCHEMA_SQL (11 tables) + shared types
│   │   ├── _contract.py           #   cross-module query contract
│   │   ├── _forecast_math.py      #   linear / moving-average / exp-smoothing fits
│   │   ├── _cycles.py             #   cycle write + cycle queries
│   │   ├── _llm.py                #   LLM decision log + cost analytics
│   │   ├── _analytics.py          #   KPI / time series / trends
│   │   ├── _exports.py            #   CSV / row exports
│   │   ├── _stats.py              #   fleet / material / retention / CO₂ stats
│   │   ├── _anomalies.py          #   anomaly detection
│   │   ├── _maintenance.py        #   VACUUM / ANALYZE + maintenance log
│   │   ├── _config.py             #   runtime config + method prefs
│   │   ├── _forecasting.py        #   forecast calibration (pred vs actual)
│   │   ├── _perturbation.py       #   seasonal perturbation rules
│   │   ├── _comparisons.py        #   cycle / material / route comparison
│   │   └── _solver.py             #   solver duration analytics
│   ├── world_builder.py          # Real-facility world builder
│   ├── llm_caller.py             # Gemini wrapper with retry + fallback
│   ├── llm_config.py             # Centralized model config
│   └── clock.py                  # SimClock (sim_day / sim_hour)
├── optimization/                 # Optimization engine
│   ├── vrp_solver.py             # OR-Tools multi-objective VRP + Pareto
│   └── real_distance.py          # OSM via osmnx, Haversine fallback
├── data/                         # Data sources
│   ├── osm_loader.py             # OSM road network loader
│   ├── swedish_waste_stats.py    # SCB / Avfall Sverige baselines
│   ├── real_sweden_facilities.py # 13 real recycling facilities
│   ├── seasonal_adjuster.py      # 12-month seasonal factors
│   ├── external_signals.py       # Eurostat economic indices
│   └── weather_smhi.py           # SMHI weather API
├── synthetic/                    # Synthetic data
│   └── data_generator.py         # IoT telemetry + rush-hour logic
├── web/                          # Web application
│   ├── frontend/                 # React + Vite (code-split tabs)
│   │   └── src/components/Dashboard/
│   │       ├── Dashboard.jsx          # Main dashboard with 4 tabs
│   │       ├── KPISummary.jsx
│   │       ├── KPITimeseries.jsx
│   │       ├── ParetoChart.jsx
│   │       ├── MonthlyEfficiencyChart.jsx
│   │       ├── FleetUtilizationChart.jsx
│   │       ├── MaterialsOverview.jsx
│   │       ├── SeasonalHeatmap.jsx
│   │       ├── SeasonalComparison.jsx
│   │       ├── CarbonScenarios.jsx
│   │       ├── FacilitiesList.jsx
│   │       ├── CycleHistory.jsx       # iter #11: past cycles + detail
│   │       └── SchedulerControl.jsx   # iter #10
│   └── backend/                   # FastAPI + WebSocket (136 endpoints)
│       ├── main.py                    # 4,720 lines: app wiring + cross-domain logic
│       ├── _auth.py                   # admin token check + require_admin dependency
│       ├── _export.py                 # CSV / Parquet / gzip codec helpers
│       └── routers/
│           └── persistence.py         # 3,571 lines: 82 /api/persistence/* endpoints
├── tests/                        # 250+ tests
├── requirements.txt              # Python dependencies
├── Dockerfile.backend            # Docker image
├── docker-compose.yml
└── .github/workflows/ci-cd.yml   # CI/CD pipeline
```

### Core Features

1. **Multi-Agent Coordination** - Supply-Market-Logistics agents (Google ADK) for demand prediction, supply offer matching, route optimization
2. **Multi-Objective VRP** - OR-Tools driven Pareto front (cost vs CO₂ vs empty-runs), Pareto scan across alpha weights
3. **Real Swedish Data** - 13 real recycling facilities (Renova, Ragn-Sells, Stena, etc.), population baselines from SCB / Avfall Sverige / Eurostat
4. **OSM Real-Road Distance** - osmnx network distances with automatic Haversine fallback when offline
5. **Seasonal Modeling** - 12-month seasonal factors (summer-peak concrete, winter-peak mixed_waste) injected into every cycle
6. **Carbon Tax Scenarios** - Recompute Pareto under 4 carbon-price scenarios (0 / 500 / 1500 / 3000 SEK/tCO₂)
7. **SMHI Weather Integration** - Real Swedish weather data via SMHI's open API
8. **External Economic Signals** - Eurostat construction / industrial production indices affect cycle KPIs
9. **Realistic IoT Telemetry** - GPS paths, rush-hour speed, load-emission correlation, moisture sensors
10. **WebSocket Live Updates** - Dashboard streams cycle_update events with fleet / efficiency / distance_source metrics. Optional **Origin allowlist** via `GL_WS_ALLOWED_ORIGINS` env var (iter #27 security). **Max-client guard** via `GL_WS_MAX_CLIENTS` (default 50) + per-IP limit `GL_WS_MAX_PER_IP` (default 10) (iter #32). **Admin auth** for `/api/ws/stats*` and all `/api/admin/*` + `/api/debug/*` via `GL_ADMIN_TOKEN` (iter #33, iter #34) — supports `Authorization: Bearer <token>` or `X-Admin-Token: <token>`, with timing-safe compare.
11. **LLM-Driven Decisions** - Optional Gemini integration for demand/supply prediction; deterministic fallback when API key absent
12. **Background Scheduler** - Cron-style scheduler (start/stop/restart via API); warmup cycle on first start
13. **Persistence + Analytics** - SQLite-backed cycle storage; 10+ aggregation endpoints (KPI / fleet / monthly / seasonal / Pareto history)
14. **Code-Split Frontend** - Lazy-loaded dashboard tabs; main bundle ~34 kB
15. **CI/CD** - GitHub Actions pytest + flake8 + Docker build on every push; HuggingFace Spaces deployment

### API Endpoints (30+)

| Method | Path | Description |
|--------|------|-------------|
| GET    | `/health` | Service health + production metadata |
| POST   | `/api/optimize` | Single optimization cycle |
| POST   | `/api/optimize/pareto` | Multi-objective Pareto scan (cost vs CO₂) |
| POST   | `/api/optimize/carbon-scenarios` | Recompute under 4 carbon prices |
| GET    | `/api/optimize/sweet-spot?weight_cost=X&weight_co2=Y` | Pareto sweet-spot finder: automatically recommends carbon tax price minimizing weighted cost+CO₂ (iter #41) |
| GET    | `/api/optimize/last` | Last cycle result (cached on coordinator) |
| GET    | `/api/facilities` | Real Swedish recycling facilities |
| GET    | `/api/materials` | Material metadata (kt/year, seasonal pattern) |
| GET    | `/api/fleet` | Live fleet status (vehicles, util, distance) |
| GET    | `/api/seasonal-factors` | 12-month seasonal factor table |
| GET    | `/api/persistence/recent-cycles` | Last N cycles (raw) |
| GET    | `/api/persistence/summary` | Global stats |
| GET    | `/api/persistence/efficiency-metrics` | cost_per_ton / co2_per_ton aggregates |
| GET    | `/api/persistence/kpi-timeseries` | Per-sim_day KPI series |
| GET    | `/api/persistence/fleet-timeseries` | Per-sim_day fleet series |
| GET    | `/api/persistence/seasonal-timeseries` | Per-month seasonal series |
| GET    | `/api/persistence/seasonal-timeseries-by-material` | Per-material seasonal multiplier cross-tab: which materials are most affected by seasonal swings (iter #46) |
| GET    | `/api/persistence/llm-cost-timeseries` | Per-sim_day LLM usage series (iter #28) |
| GET    | `/api/persistence/llm-cost-forecast` | LLM usage/cost forecast with 3 methods (iter #29) |
| GET    | `/api/persistence/forecast?method=linear\|moving_average\|exponential_smoothing\|auto` | KPI forecast with method (iter #28). `method=auto` uses the per-metric best method persisted from `forecast-confidence` calls (iter #35). |
| GET    | `/api/persistence/forecast/multi?methods=linear,ma,es` | Multi-method forecast comparison (iter #28) |
| GET    | `/api/persistence/forecast-confidence` | Ensemble forecast confidence + method dispersion (iter #30). Auto-persists best_method per metric (iter #35). |
| GET    | `/api/persistence/forecast-method-prefs` | View all metric→best_method preferences (admin, iter #35) |
| DELETE | `/api/persistence/forecast-method-prefs` | Clear all or specific metric's preference (admin, iter #35) |
| GET    | `/api/persistence/monthly-efficiency-trend` | Per-month efficiency trend |
| GET    | `/api/persistence/cycle-history` | Past cycles with filters (iter #11) |
| GET    | `/api/persistence/cycle-detail/{id}` | Single cycle full breakdown (iter #11) |
| GET    | `/api/persistence/match-distance-stats` | Match distance buckets + avg/median (iter #15) |
| GET    | `/api/persistence/vehicle-stats` | Per-vehicle historical aggregates: routes, km, cost, CO₂, efficiency (iter #41) |
| GET    | `/api/persistence/supply-aggregates` | Per-supply cumulative KPIs (iter #15) |
| GET    | `/api/persistence/demand-aggregates` | Per-demand cumulative KPIs + fulfillment rate (iter #52) |
| GET    | `/api/persistence/cycle-duration-stats` | Solver wall-time distribution (mean/p50/p95/slow_cycles) (iter #53) |
| GET    | `/api/persistence/match-distance-buckets` | Match distance histogram (8 buckets 0-5 / 5-10 / ... / 500+ km) (iter #53) |
| GET    | `/api/persistence/cohort-by-hour` | Cycles grouped by sim_hour with KPIs and time_of_day bucket (iter #53) |
| GET    | `/api/persistence/carbon-savings` | CO2 savings vs traditional baseline (5 emission factors from EEA 2023) (iter #54) |
| GET    | `/api/persistence/top-suppliers` | Top suppliers ranked by efficiency (co2_per_ton / cost_per_ton / match_rate / etc.) (iter #55) |
| GET    | `/api/persistence/top-vehicles` | Top vehicles ranked by efficiency (co2_per_ton_km / co2_per_km / utilization) (iter #55) |
| GET    | `/api/persistence/top-cycles` | Top optimization cycles ranked by efficiency (co2_per_ton / cost_per_ton / fleet_utilization / tons_per_cycle / etc.) with optional sim_day window filter (iter #56) |
| GET    | `/api/persistence/top-demands` | Top demands ranked by fulfillment (fulfillment_rate / unmet_demand_tons / match_rate / avg_match_distance_km) with optional material + min_required_tons filters (iter #57) |
| GET    | `/api/persistence/prediction-accuracy-by-day` | Per-day forecast accuracy with lead-time breakdown (default buckets: 1d / 2-3d / 4-7d / 8-14d / 15-30d). Buckets by created_at_sim_day (non-cumulative, vs cumulative trend endpoint). Custom buckets via `?lead_time_buckets=1-1,2-7,8-30`. (iter #58) |
| GET    | `/api/persistence/top-facilities` | Top real Sweden facilities ranked by supply-distance metrics (avg_distance / min_distance / max_distance / total_matched_tons / match_count / match_rate / utilization_pct / co2_per_ton) with city / facility_type / material / sim_day window filters. Enriches each row with facility metadata (name, operator, processing_capacity_tons_per_day). (iter #59) |
| GET    | `/api/persistence/compare-cycles` | Side-by-side comparison of two optimization cycles. Returns both cycles' full KPIs + derived metrics (cost_per_ton / co2_per_ton / cost_per_km / co2_per_km / avg_tons_per_match), absolute + pct differences, and 5-axis winner (lowest CO₂/ton, lowest cost/ton, highest util, most matches, most tons). (iter #59) |
| GET    | `/api/persistence/compare-materials` | Side-by-side comparison of two materials (volume / activity / efficiency / sustainability / demand context). Returns both materials' full KPIs (n_matches, match_rate, total_matched_tons, total_co2_kg, co2_per_ton, total_cost_sek, cost_per_ton, demand_fulfillment_pct, etc.) + absolute + pct differences + 5-axis winner (lowest CO₂/ton, lowest cost/ton, most matches, highest match_rate, highest demand_fulfillment). Required `material_a` + `material_b` params. Optional `since_sim_day` / `until_sim_day` window. Per-cycle route co2/cost allocated by match.tons proportion. (iter #64) |
| GET    | `/api/persistence/compare-routes` | Side-by-side comparison of two specific route rows (by primary key `route_id`). Returns both routes' full KPIs (distance_km, duration_hours, cost_sek, co2_kg, cycle_tons, n_stops, co2_per_km, co2_per_hour, cost_per_km, cost_per_hour, speed_km_per_hour) + absolute + pct differences + 5-axis winner (lowest CO₂/km, lowest CO₂/hour, lowest cost/km, highest speed, lowest duration). Required `route_id_a` + `route_id_b` params. (iter #64) |
| GET    | `/api/persistence/cycle-duration-histogram` | Cycle solver-duration histogram with 8 fixed buckets (<100ms / 100-500ms / 0.5-1s / 1-5s / 5-10s / 10-30s / 30-60s / 60s+). Each bucket reports count + pct. Includes summary stats (mean/median/min/max/stddev + slow/fast counts). Designed for histogram chart in dashboard. (iter #64) |
| GET    | `/api/persistence/cycle-duration-by-problem-size` | Cycle duration + efficiency breakdown by problem size. Buckets cycles by `total_tons` into small (<10t) / medium (10-50t) / large (50-200t) / xlarge (>=200t). Per-bucket stats: wall_duration_ms (mean/median/min/max/stddev), cost_sek, cost_per_ton_sek, distance_km, n_matches, solver_status breakdown (optimal/feasible/infeasible/unknown), dominant material_type. Returns `scaling_signal` (linear / superlinear / sublinear / unknown) — compares large vs small bucket duration ratio to tonnage ratio. Optional `since_sim_day` / `until_sim_day` filters. (iter #67) |
| GET    | `/api/persistence/solver-duration-trend` | Solver wall_duration_ms p50/p95 trend over chronological time windows. Each window contains N cycles (default 5, clamped [2, 30]). Per-window stats: p50 / p95 / mean / min / max / stddev. Overall trend (improving / declining / stable / unknown) compares first-half vs second-half median p50 with 10% threshold. Includes `trend_delta_pct` and `trend_confidence` (0-1). Optional `window_size` / `since_sim_day` / `until_sim_day` params. Designed for time-series trend chart in dashboard. (iter #68) |
| GET    | `/api/persistence/solver-duration-by-season` | Solver wall_duration_ms breakdown by season (winter/spring/summer/fall) based on `seasonal_month`. Winter=Dec–Feb, spring=Mar–May, summer=Jun–Aug, fall=Sep–Nov. Per-season stats: p50 / p95 / mean / min / max / stddev + solver_status counts (OPTIMAL/FEASIBLE/INFEASIBLE/UNKNOWN). Includes `global_stats` (across all seasons) + `slowest_season` + `fastest_season` + `slowest_vs_fastest_pct` (delta p50). Optional `since_sim_day` / `until_sim_day` filters. Designed for seasonal comparison chart in dashboard. (iter #69) |
| GET    | `/api/persistence/solver-duration-by-status` | Solver wall_duration_ms breakdown by solver_status (OPTIMAL/FEASIBLE/INFEASIBLE/UNKNOWN). Per-status stats: p50 / p95 / mean / min / max / stddev + `pct_of_total` + `mean_cost_sek` + `mean_cost_per_ton_sek` + `mean_n_matches` + `mean_tons`. Includes `global_stats` + `slowest_status` + `fastest_status` + `slowest_vs_fastest_pct` + SLO-style rate pills (`optimal_rate_pct` / `feasible_rate_pct` / `infeasible_rate_pct`). Optional `since_sim_day` / `until_sim_day` filters. Combined with iter #69 gives 3D view (time/season/status) of solver performance. (iter #71) |
| GET    | `/api/persistence/solver-duration-by-season-status` | Solver wall_duration_ms 3D heatmap (season × status). Returns a 4×4 = 16-cell matrix (winter/spring/summer/fall × OPTIMAL/FEASIBLE/INFEASIBLE/UNKNOWN). Each cell has n_cycles + p50/p95/mean/min/max/stddev + `pct_of_total` + `mean_cost_sek` + `mean_cost_per_ton_sek`. Includes `season_rollup` + `status_rollup` (1D marginals), `global_stats`, `slowest_cell` + `fastest_cell` + `slowest_vs_fastest_pct`, and `top_5_slowest_cells` (hotspot triage). Optional `since_sim_day` / `until_sim_day` filters. Designed for the 3D heatmap panel in dashboard. (iter #72) |
| GET    | `/api/persistence/vehicle-timeseries` | Per-vehicle time-series of efficiency metrics. Returns one row per cycle × per vehicle with the chosen metric (co2_per_km / co2_per_hour / cost_per_km / cost_per_hour / speed_km_per_hour / distance_km / n_stops). Includes `per_vehicle_summary` dict with mean/min/max/latest + trend classification (improving / declining / stable, 10% threshold). Optional `vehicle_id` + `since_sim_day`/`until_sim_day` filters. (iter #65) |
| GET    | `/api/persistence/cycle-trend-comparison` | Compare first N cycles vs last N cycles by chosen metric. Returns mean/min/max/median/stddev for each window + absolute + pct delta + trend classification (improving / declining / stable, 5% threshold). 7 metrics supported (co2_per_ton / cost_per_ton / co2_per_km / cost_per_km / fleet_utilization_pct / match_rate_vs_offers / tons_per_cycle). Default windows: 5 early + 5 late. (iter #65) |
| GET    | `/api/persistence/material-timeseries` | Per-material time-series of volume / efficiency metrics. Returns one row per cycle × per material with the chosen metric (matched_tons / n_matches / avg_match_tons / co2_per_ton / cost_per_ton / match_rate). Includes `per_material_summary` dict with mean/min/max/latest + trend classification (improving / declining / stable, 10% threshold). Optional `material_type` + `since_sim_day`/`until_sim_day` filters. Per-cycle route co2/cost allocated by match.tons proportion. (iter #65) |
| GET    | `/api/dashboard-top-summary` | Aggregate top-X previews in one fetch (5 top-X panels + compare_preview + cache stats). Default limit=5/panel, max 20. Optional `?material=` and `?city=` filters. Designed for dashboard overview — reduces N HTTP fetches to 1. (iter #62 + iter #63 top_routes) |
| GET    | `/api/persistence/top-routes` | Top routes (per cycle × per vehicle) ranked by efficiency (co2_per_km / co2_per_hour / cost_per_km / cost_per_hour / speed_km_per_hour / distance / tons_per_km) with optional `vehicle_id` and `since_sim_day`/`until_sim_day` filters. Surfaces which individual route rows are most efficient. (iter #63) |
| GET    | `/api/persistence/top-materials` | Top materials ranked by volume / efficiency (total_matched_tons / total_supply_tons / total_demand_tons / n_matches / n_supply_offers / n_demand_requests / match_rate / avg_tons_per_match / co2_per_ton / cost_per_ton / avg_distance_km) with optional `since_sim_day`/`until_sim_day` filters. Each row carries full context (n_matches, n_supply_offers, n_demand_requests, match_rate, demand_fulfillment_pct, avg_distance_km, total_co2_kg, total_cost_sek). Materials with 0 matches AND 0 offers are excluded. (iter #63) |
| GET    | `/api/persistence/material-aggregates` | Per-material-type cumulative KPIs (iter #16) |
| GET    | `/api/persistence/cycle-kpi-summary` | Overall KPI rollup + best/worst/last cycle (iter #16 + iter #17 time window filters) |
| GET    | `/api/persistence/supply-cohort-retention` | Supply retention analysis: one-time vs repeating (iter #17) |
| GET    | `/api/persistence/cohort-retention-by-material` | Per-material supply retention breakdown (iter #42) |
| GET    | `/api/persistence/cohort-retention-by-period?material_type=X` | Per-period retention with optional material filter (iter #45) |
| GET    | `/api/persistence/cohort-retention-by-season?material_type=X` | Per-season (winter/spring/summer/fall) retention with best/worst tracking (iter #70) |
| GET    | `/api/persistence/cohort-retention-by-region?material_type=X` | Per-region (Göteborg/Borås/Stockholm/unknown) retention with best/worst tracking. City assignment uses haversine to nearest real_sweden_facilities. NULL-coord supplies go to `unknown` bucket (iter #73) |
| GET    | `/api/persistence/cohort-retention-crosstab?n_periods=4&period_unit=quartile&material_type=X` | Cross-tab retention matrix: period × material (iter #44) |
| GET    | `/api/persistence/perturbation-impact?limit=90` | Per-cycle perturbation impact: which cycles had active shocks, with delta + multiplier (iter #38) |
| GET    | `/api/persistence/perturbation-impact-by-material?since_sim_day=0&until_sim_day=999` | Per-material perturbation breakdown: which materials get hit most by active shocks, with avg_ratio (iter #46) |
| GET    | `/api/admin/runtime-config/overrides` | List persisted runtime config overrides (admin, iter #44) |
| POST   | `/api/admin/runtime-config/apply?updates=JSON&persist=true` | Atomic batch update of multiple runtime config keys (admin, iter #44) |
| GET    | `/api/persistence/forecast-calibration?metric=X&method=Y` | Forecast accuracy stats (MAE / RMSE / MAPE / bias) over predicted vs actuals (iter #42) |
| GET    | `/api/persistence/forecast-calibration/trend?metric=X&method=Y` | Cumulative calibration trend over forecast_sim_day (iter #43) |
| GET    | `/api/admin/runtime-config` | Read runtime configuration (admin, iter #43) |
| POST   | `/api/admin/runtime-config?key=X&value=Y` | Update a runtime config value (admin, iter #43) |
| POST   | `/api/admin/runtime-config/reset` | Reset all runtime config to defaults (admin, iter #43) |
| GET    | `/api/persistence/export/cycles.csv` | Download cycles as CSV (iter #11) |
| GET    | `/api/persistence/export/supplies.csv` | Download supplies as CSV (iter #17) |
| GET    | `/api/persistence/export/perturbed-supplies.csv?only_perturbed=true` | Download supplies with iter #38 perturbation columns (15 cols incl. multiplier_ratio) (iter #47) |
| GET    | `/api/persistence/export/cycle-detail/{cycle_id}.csv` | Download one cycle's full detail (5-section combined CSV) (iter #48) |
| GET    | `/api/persistence/llm-cost-by-type` | LLM usage breakdown by decision_type (iter #48) |
| GET    | `/api/persistence/llm-decision-targets` | Per-target LLM call stats (most-called DEM/SUP targets) (iter #48) |
| GET    | `/api/persistence/material-supply-demand-balance` | Supply vs demand balance per material (oversupply / shortage) (iter #49) |
| GET    | `/api/persistence/anomalous-cycles?z_threshold=2.0` | Statistical z-score outlier detection across KPIs (iter #47) |
| GET    | `/api/persistence/anomaly-summary?z_threshold=2.0&min_history=5` | Aggregated anomaly statistics: per-metric counts (cost/co2/util/distance/tons), severity distribution (high/medium/low), multi-anomaly cycle detection, top anomalous metrics sorted desc. Returns consistent shape regardless of anomaly presence. (iter #66) |
| GET    | `/api/regions` | Swedish region profiles (Borås/Göteborg/Stockholm) with SCB population data (iter #47) |
| GET    | `/api/weather?lat=X&lon=Y` | SMHI weather forecast (current + 24h avg) for the depot location (iter #50) |
| GET    | `/api/signals/external?country=SE` | Eurostat aggregated external signals (construction index + industrial index + business confidence + composite demand/supply multipliers) (iter #51) |
| GET    | `/api/persistence/export/matches.csv` | Download matches as CSV (iter #17) |
| GET    | `/api/persistence/export/routes.csv` | Download routes as CSV (iter #17) |
| GET    | `/api/persistence/export/cycles.parquet` | Download cycles as Apache Parquet (iter #27) |
| GET    | `/api/persistence/export/supplies.parquet` | Download supplies as Apache Parquet (iter #27) |
| GET    | `/api/persistence/export/matches.parquet` | Download matches as Apache Parquet (iter #27) |
| GET    | `/api/persistence/export/routes.parquet` | Download routes as Apache Parquet (iter #27) |
| GET    | `/api/admin/db-stats` | SQLite DB size, table counts, indexes (iter #15). Admin auth via `GL_ADMIN_TOKEN` (iter #34). |
| POST   | `/api/admin/db-maintenance` | VACUUM + ANALYZE (iter #16, with audit log iter #42). Admin auth via `GL_ADMIN_TOKEN` (iter #34). |
| GET    | `/api/admin/db-maintenance/recommendation` | Auto-vacuum recommendation: size growth / time / cycles (admin, iter #42) |
| GET    | `/api/admin/db-maintenance/log?limit=N` | Recent VACUUM audit log (admin, iter #42) |
| GET    | `/api/facilities/distance-matrix` | N×N facility distance matrix (iter #15) |
| POST   | `/api/optimize/batch` | Parallel multi-scenario optimization (iter #13) |
| GET    | `/api/health/deep` | Multi-subsystem health check (9 subsystems: database / websocket / osm / scheduler / llm / agents / signals / simulation / weather). Optional `?include=db,simulation,weather` to filter. (iter #14 + iter #60) |
| GET    | `/api/admin/persistence/cache` | Top-X TTL cache stats (n_entries / n_active / n_expired / ttl_seconds). Admin auth via `GL_ADMIN_TOKEN` (iter #34). (iter #61) |
| POST   | `/api/admin/persistence/cache/clear` | Manually clear the persistence cache (e.g. after batch sim). Returns `{cleared: int}`. Admin auth. (iter #61) |
| GET    | `/api/scheduler/status` | Background scheduler status |
| POST   | `/api/scheduler/control` | start / stop / restart scheduler |
| WS     | `/ws` | WebSocket: cycle_update + fleet metrics (iter #27 origin allowlist) |
| GET    | `/api/ws/stats` | WebSocket connection stats (peak / accepted / rejected / IP distribution / avg duration) + allowlist metadata (iter #27, iter #32). Admin auth via `GL_ADMIN_TOKEN` (iter #33). |
| GET    | `/docs` | Swagger UI |

### Deployment

```bash
# HuggingFace Spaces (Docker)
git push hf main
# App: https://huggingface.co/spaces/lidingx/Green-logistics

# Local Docker
docker build -f Dockerfile.backend -t green-logistics-backend .
docker run -p 8000:8000 green-logistics-backend
```

### Architecture Decision Records (ADR)

Every non-obvious design choice is written down with its context, alternatives and cost —
see [`docs/adr/`](docs/adr/README.md) (21 ADRs: multi-agent orchestration, OR-Tools VRP core,
LLM config source of truth, LLM resilience + observability, SQLite persistence, CI strategy,
frontend & deployment, Google GenAI SDK migration, persistence-layer package split,
public-API contract test, HTTP-API contract test, HTTP response-shape snapshot,
endpoint auto-discovery + explicit exemption registry, export column contract,
API-layer router split, cyclomatic-complexity ratchet gate,
test-order independence gate, loose-assertion gate, assertion-dialect coverage gate,
gate-vision census).

### References

- [Google ADK](https://github.com/google/adk-python)
- [NVIDIA DataDesigner](https://github.com/NVIDIA-NeMo/DataDesigner)
- [Google OR-Tools VRP](https://developers.google.com/optimization/routing/vrp)
- [OpenStreetMap](https://www.openstreetmap.org)

---

## 🇨🇳 中文版

### 项目概述

用于优化瑞典循环经济中废料物流的多智能体 AI 系统。

**核心目标：**
- ✅ 最大化利润
- ✅ 最小化碳排放
- ✅ 减少空驶运输

### 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│                    Web Dashboard (React)                     │
│                  地图可视化 + KPI 展示 + 模拟控制              │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                   Backend API (FastAPI)                      │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                  Multi-Agent System (ADK)                   │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐       │
│  │ 供应智能体    │  │  市场智能体   │  │  物流智能体   │       │
│  └──────────────┘  └──────────────┘  └──────────────┘       │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│              Optimization Engine (OR-Tools + GPU)           │
│                    VRP 求解器 + 多目标优化                    │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│              Data Layer (Synthetic + OSM)                   │
│         合成数据引擎 + OpenStreetMap + IoT 遥测              │
└─────────────────────────────────────────────────────────────┘
```

### 技术栈

| 类别 | 技术 |
|------|------|
| **智能体框架** | Google ADK |
| **AI 模型** | Google Gemini |
| **优化求解** | Google OR-Tools |
| **Web 后端** | FastAPI |
| **Web 前端** | React + Vite |
| **地图可视化** | Leaflet/Mapbox |
| **地理空间** | OSMnx, NetworkX, Geopandas |
| **合成数据** | NVIDIA DataDesigner |
| **容器化** | Docker, Docker Compose |

### 快速开始

```bash
# 克隆项目
git clone git@github.com:DingXLi/green-logistics-ai.git
cd green-logistics-ai

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或: venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt

# 配置 API Keys
export GOOGLE_API_KEY="your-key-here"

# 运行
python -m agents.coordinator
# 或: docker-compose up -d
```

### 目录结构

```
green-logistics-ai/
├── agents/                       # 多智能体系统
│   ├── supply_agent.py           # 供应智能体 (LLM 预测)
│   ├── market_agent.py           # 市场智能体 (LLM 需求)
│   ├── logistics_agent.py        # 物流智能体 (VRP 优化)
│   ├── coordinator.py            # 协调器
│   ├── persistence/               # SQLite 持久化层（包，iter #77）
│   │   ├── __init__.py            #   Persistence = 各领域 mixin 组合
│   │   ├── _base.py               #   连接 / schema 初始化+迁移 / TTL 缓存
│   │   ├── _schema.py             #   SCHEMA_SQL（11 张表）+ 共享类型
│   │   ├── _contract.py           #   跨模块查询契约
│   │   ├── _forecast_math.py      #   预测拟合数学（linear / MA / ES）
│   │   ├── _cycles.py             #   周期写入 + 周期查询
│   │   ├── _llm.py                #   LLM 决策落库 + 成本分析
│   │   ├── _analytics.py          #   KPI / 时间序列 / 趋势
│   │   ├── _exports.py            #   CSV / 行式导出
│   │   ├── _stats.py              #   车辆 / 材料 / 留存 / 碳排统计
│   │   ├── _anomalies.py          #   异常周期检测
│   │   ├── _maintenance.py        #   VACUUM / ANALYZE + 维护日志
│   │   ├── _config.py             #   运行时配置 + method 偏好
│   │   ├── _forecasting.py        #   预测校准（预测 vs 实际）
│   │   ├── _perturbation.py       #   季节扰动规则
│   │   ├── _comparisons.py        #   周期 / 材料 / 路线对比
│   │   └── _solver.py             #   求解器耗时分析
│   ├── world_builder.py          # 真实设施世界构建
│   ├── llm_caller.py             # Gemini wrapper + fallback
│   ├── llm_config.py             # 模型配置中心
│   └── clock.py                  # SimClock
├── optimization/                 # 优化求解
│   ├── vrp_solver.py             # OR-Tools 多目标 VRP + Pareto
│   └── real_distance.py          # OSM + Haversine fallback
├── data/                         # 数据源
│   ├── osm_loader.py             # OSM 路网加载
│   ├── swedish_waste_stats.py    # SCB / Avfall Sverige 基线
│   ├── real_sweden_facilities.py # 13 个真实废料设施
│   ├── seasonal_adjuster.py      # 12 月 seasonal factor
│   ├── external_signals.py       # Eurostat 经济指数
│   └── weather_smhi.py           # SMHI 天气 API
├── synthetic/                    # 合成数据
│   └── data_generator.py         # IoT 遥测 + 高峰时段逻辑
├── web/                          # Web 应用
│   ├── frontend/                 # React + Vite (代码分割)
│   │   └── src/components/Dashboard/
│   │       ├── Dashboard.jsx          # 主 Dashboard (4 tabs)
│   │       ├── KPISummary.jsx
│   │       ├── KPITimeseries.jsx
│   │       ├── ParetoChart.jsx
│   │       ├── MonthlyEfficiencyChart.jsx
│   │       ├── FleetUtilizationChart.jsx
│   │       ├── MaterialsOverview.jsx
│   │       ├── SeasonalHeatmap.jsx
│   │       ├── SeasonalComparison.jsx
│   │       ├── CarbonScenarios.jsx
│   │       ├── FacilitiesList.jsx
│   │       ├── CycleHistory.jsx       # iter #11: 周期历史
│   │       └── SchedulerControl.jsx   # iter #10
│   └── backend/                   # FastAPI + WebSocket（136 endpoints）
│       ├── main.py                    # 4,720 行：app 装配 + 跳领域逻辑
│       ├── _auth.py                   # admin token 校验 + require_admin 依赖
│       ├── _export.py                 # CSV / Parquet / gzip 编解码 helper
│       └── routers/
│           └── persistence.py         # 3,571 行：82 个 /api/persistence/* 端点
├── tests/                        # 250+ 测试
├── requirements.txt              # Python 依赖
├── Dockerfile.backend            # Docker 镜像
├── docker-compose.yml
└── .github/workflows/ci-cd.yml   # CI/CD 流水线
```

### 核心功能

1. **多智能体协调** - Supply / Market / Logistics 智能体 (Google ADK) 处理需求预测、供应匹配、路径优化
2. **多目标 VRP 求解** - OR-Tools Pareto 前沿 (cost / CO₂ / 空驶), alpha 权重扫描
3. **真实瑞典数据** - 13 个真实废料设施 (Renova / Ragn-Sells / Stena 等), SCB / Avfall Sverige / Eurostat 人均基线
4. **OSM 真实道路距离** - osmnx 路网距离 + 离线时自动回退 Haversine
5. **季节性建模** - 12 个月 seasonal factor (夏季高峰混凝土 / 冬季高峰混合废料) 注入每个 cycle
6. **碳税情景** - 在 4 个碳价下 (0 / 500 / 1500 / 3000 SEK/tCO₂) 重算 Pareto
7. **SMHI 天气集成** - 通过 SMHI 开放 API 读取真实瑞典天气
8. **外部经济信号** - Eurostat 建筑 / 工业生产指数影响 cycle KPI
9. **真实 IoT 遥测** - GPS 路径、高峰时段速度、载荷-排放相关性、湿度传感器
10. **WebSocket 实时推送** - Dashboard 流式接收 cycle_update (fleet / efficiency / distance_source)
11. **LLM 驱动决策** - 可选 Gemini 集成 (需求/供应预测); 无 API key 时降级到确定性算法
12. **后台调度器** - Cron 风格调度器 (API start/stop/restart); 首次启动预热 1 cycle
13. **持久化 + 分析** - SQLite cycle 存储; 10+ 聚合 endpoint (KPI / fleet / 月度 / 季节 / Pareto 历史)
14. **代码分割前端** - Dashboard tab 懒加载; 主 bundle ~34 kB
15. **CI/CD** - GitHub Actions pytest + flake8 + Docker build; HuggingFace Spaces 部署

### 部署

```bash
# HuggingFace Spaces (Docker)
git push hf main
# 应用: https://huggingface.co/spaces/lidingx/Green-logistics

# 本地 Docker
docker build -f Dockerfile.backend -t green-logistics-backend .
docker run -p 8000:8000 green-logistics-backend
```

### 架构决策记录（ADR）

所有「为什么不那么做」的决策都留了档（背景 / 备选 / 决策 / 代价）：
[`docs/adr/`](docs/adr/README.md) —— 共 22 篇：多智能体编排、OR-Tools VRP 内核、
LLM 配置单一来源、LLM 韧性与可观测、SQLite 持久化、CI 策略、前端与部署、
Google GenAI SDK 迁移、持久化层拆包、公开 API 契约测试、HTTP API 契约测试、
响应体运行时形状快照、端点自动发现与显式豁免登记册、导出端点列契约冻结、
API 层拆包（main.py 8,303 → 4,720 行，公开 HTTP API 零变化）、
圈复杂度棘轮门禁（lint 规则第一次有了牙齿，persistence router 模块全部降到阈值内）、
测试顺序无关性门禁（让「CI 绿灯」从运气变成证据）、
松断言门禁（让「一条断言只证明一件事」成为 CI 常驻不变量：存量 11 + 25 条全部改精确）、
断言方言覆盖门禁（门禁自己的自我修正：只认 assert 语句 → 对 28% 的 unittest 断言失明，
78 条松断言从眼皮底下溜过去；升级为双方言 + 视野自证，存量 78 条全部改精确）、
门禁视野普查（把「覆盖面 = 价值上限」推广到全仓库：复杂度棘轮一直只看得见 42/62 = 67.7%
的生产代码，「新函数必须 ≤ 10」对另外 27.9% 根本不成立，而没有任何东西会发现；
扫描范围从门禁自己的源码里读 + 视野百分比实算 + 镜像声明可验证 + 有意收窄的视野登记在案）、
门禁登记完备性门禁（**普查自己漏了 9 道门禁**：登记册只有 4 条，但仓库里实际有 13 道门禁 ——
ADR-0020 那句「每道门禁的视野都覆盖了它该管的全集」当时是假的。改成「自动发现 + 和登记册对账」：
没登记 / 没声明 / 登记过期 / **孤儿门禁**（写了门禁脚本却忘了接进 CI）全红；
窄门禁改用「当初要守住的那几个文件」当固定分母，视野只许变宽不许变窄）、
窄门禁基线完整性门禁（**窄门禁的「视野 1/1 = 100%」是个恒等式**：ADR-0021 换掉了「登记册」的分母，
却漏了「窄门禁自己的分母」—— 6 道 TARGETED 门禁的分母是手写的单文件清单，
而扫描范围是自动从源码读出来的，于是这个 100% 不可能是别的数；
普查代码里 `if frozen and concern != "TARGETED"` 把窄门禁**显式排除**在范围棘轮之外。
实测删掉 main.py 的一个 import：读集 39 → 17，旧普查**绿灯放过**，新门禁**红灯**。
改成：分母 = 门禁脚本 import 的传递闭包（真实读集）+ 自动发现的测试基线，数出来的、手改不动；
手写的 scope_freeze 降级为**地板**；棘轮改比「今天 vs 某一天的快照」）。

### 参考资料

- [Google ADK](https://github.com/google/adk-python)
- [NVIDIA DataDesigner](https://github.com/NVIDIA-NeMo/DataDesigner)
- [Google OR-Tools VRP](https://developers.google.com/optimization/routing/vrp)
- [OpenStreetMap](https://www.openstreetmap.org)

---

_优化物流，减少碳排放，构建可持续的未来_ 🌱