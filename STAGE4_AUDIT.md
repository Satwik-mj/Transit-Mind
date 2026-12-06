# TransitMind Stage 4 Audit

Stage 4 implements the Master Build Prompt phase: **synthetic history + baseline forecast + ETA + evaluation report**.

## Implemented

- Synthetic history generator now produces occupancy, weather/festival/exam context, delay, scheduled travel time and actual travel time.
- Historical baseline uses route × stop × hour × weekday/weekend profiles.
- Forecast endpoint returns up to 5 stops ahead, crowd percentage, crowd level, confidence, source and freshness.
- Forecast blends the current live load with historical stop profiles instead of pretending the historical mean is live truth.
- Typical-crowd endpoint now returns 24 hourly points.
- ETA utility uses route distance, live GPS/speed when available, dwell time and historical route/hour delay.
- Time-based evaluation split (never random).
- Evaluation metrics: occupancy MAE, crowd level correct/within one level, ETA MAE.
- CLI/script examples for generating history and producing a JSON evaluation report.

## Intentionally not implemented yet

- LightGBM/XGBoost: Phase 7 in the master plan.
- LSTM/GRU: later optional model.
- Weather API/live festival providers: adapters are later integration work.
- Android UI: Phase 5/6.
- Operator model monitoring dashboard: Phase 8.

## Synthetic-data warning

All generated history is synthetic and must be labelled as such in demos/reports. It is not evidence of real-world TransitMind accuracy.
