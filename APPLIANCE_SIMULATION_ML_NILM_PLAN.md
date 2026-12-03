# Appliance Simulation & ML NILM Implementation Plan

## Goal
Upgrade the appliance simulation and Non-Intrusive Load Monitoring (NILM) experience across the backend ML pipeline and mobile UI so that:
1. **Realistic Full-Home Appliance Catalog**: Covers 14 realistic household electrical appliances (fans, LED lights, TV, PC/laptop, fridge/router, microwave, induction cooktop, water purifier, iron, mixer/kettle, AC, geyser, washing machine, EV charger) with multi-unit `quantity` and `active_count` support (e.g., 4 ceiling fans, 8 LED lights, 2 ACs).
2. **ML-Powered NILM Disaggregation**: Trains and uses a `scikit-learn` multi-output Random Forest NILM model (`backend/models/nilm_disaggregator.joblib`) combined with smart-plug priority and physical power-balance refinement to infer which appliances (and how many units) are ON from just an aggregate meter reading (`kW`) and temporal context.
3. **Smart Color-Coded Appliance Grid (Normal & Dev Modes)**:
   - Every appliance is rendered as a grid cell.
   - **ON**: cell turns **green** with active count (e.g. `3/4 ON`) and kW draw.
   - **OFF**: cell is **blank / colorless** (neutral/muted).
   - **Normal Mode**: automatically updates cell colors from the live meter reading via ML NILM (and smart-plugs where installed).
   - **Developer Mode**: lets the user tap cells, use `+`/`-` unit steppers, block/unblock appliances, and **Randomize Everything** with one tap.
4. **Easy-to-Navigate Developer Mode**: Replaces the long scrolling list with a sticky telemetry summary bar and 3 clean tabs: **Grid Control**, **Reading & ML**, and **Quest Tester**.

---

## Execution Checklist

- [x] **Phase 1: Database & Appliance Catalog Expansion**
  - [x] Add `category`, `quantity`, `active_count`, and `is_blocked` columns to `ApplianceDeviceState` in `backend/database.py` with safe SQLite `ALTER TABLE` migration in `backend/db/migrations.py`.
  - [x] Expand `APPLIANCE_SIGNATURES` in `backend/services/personalisation/appliance_nilm.py` to 14 realistic appliances with `category`, `typical_kw`, `default_quantity`, and time-of-day priors.
  - [x] Update `ensure_household_appliances()` in `backend/services/appliance_state_service.py` to seed any missing appliances for existing households.

- [x] **Phase 2: ML NILM Model Training & Inference Engine**
  - [x] Create `backend/services/personalisation/ml_nilm_model.py` and `train_nilm_model.py` to generate realistic multi-appliance training data and train `backend/models/nilm_disaggregator.joblib` (`MultiOutputRegressor(RandomForestRegressor)` + `StandardScaler`).
  - [x] Integrate `ml_nilm_model.py` with `infer_temporal_appliance_states()` in `backend/services/personalisation/appliance_nilm.py`, combining ML predictions, smart-plug priority, and power-balance refinement.

- [x] **Phase 3: Backend API & Randomizer Endpoints**
  - [x] Update `toggle_appliance_state()` and `configure_appliance()` in `backend/services/appliance_state_service.py` to support `active_count` and `is_blocked`.
  - [x] Add `randomize_appliances()` service function and `POST /api/appliances/dev/randomize` endpoint in `backend/api/appliances.py`.
  - [x] Verify existing quest validation (`quest_validation_service.py`) remains 100% compatible.

- [x] **Phase 4: Mobile API & Smart Grid UI**
  - [x] Add `devRandomizeAppliances` to `mobile/src/services/api.js`.
  - [x] Redesign `mobile/src/components/ApplianceMonitorCard.js` into a responsive color-coded grid (Green = ON, Blank/Colorless = OFF) with category filters, multi-unit badges, and ML NILM status.
  - [x] Redesign `mobile/src/components/DeveloperModeModal.js` with sticky summary header, 3-tab navigation (`Grid Control`, `Reading & ML`, `Quest Tester`), one-tap **Randomize** button, scenario presets, `+`/`-` unit steppers, and block/smart-plug toggles.

- [x] **Phase 5: Verification & Testing**
  - [x] Train and validate `nilm_disaggregator.joblib` accuracy on held-out synthetic meter readings.
  - [x] Write/run backend unit & API tests for multi-unit toggling, randomization, blocking, and ML NILM inference from raw readings.
  - [x] Run `pytest` regression suite and verify mobile files.
