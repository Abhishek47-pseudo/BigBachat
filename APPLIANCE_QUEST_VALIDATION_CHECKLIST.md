# BigBachat — Intelligent Appliance Detection & Evidence-Based Quest Validation

> **Implementation Checklist & Architecture Blueprint**  
> **Core Principle:** Users are rewarded for energy-saving behaviour supported by verifiable telemetry or NILM evidence — never simply for claiming they performed an action.

---

## System Architecture

```mermaid
flowchart LR
    DEV["Developer Mode Controls\n(Toggle Appliances, Synthetic Telemetry, Confidence Sim)"] --> ENG["Shared Appliance State & Telemetry Engine"]
    PLUG["Direct Smart Plugs / Sub-Meters\n(Observed Telemetry)"] --> ENG
    METER["Aggregate Household Meter\n(Instantaneous & Interval Power)"] --> ENG

    ENG --> NILM["Temporal NILM Engine\n(State Transitions, Confidence, Uncertainty)"]
    ENG --> NORMAL["Normal Mode Dashboard\n(Appliance Cards: Observed vs Inferred)"]

    NILM --> QVAL["Evidence-Based Quest Validation Engine\n(Rules, Baseline Comparison, Duration Check)"]
    PLUG --> QVAL
    USER["User Quest Claim\n(/log-action or /claims)"] --> QVAL

    QVAL -->|VERIFIED| GAMI["Gamification & Rewards\n(Idempotent Points, Streaks, Badges, CO2)"]
    QVAL -->|PENDING / REJECTED / INCONCLUSIVE| AUDIT["Persistent Claims & Audit Log"]
    QVAL -->|VERIFIED| AUDIT
```

---

## Phase Progress Tracker

| Phase | Scope | Status |
|---|---|---|
| **Phase 1** | Persistent Database Schema & Migrations | ✅ Done |
| **Phase 2** | Shared Appliance-State & Synthetic Telemetry Service | ✅ Done |
| **Phase 3** | Temporal NILM Appliance Detection (`appliance_nilm.py`) | ✅ Done |
| **Phase 4** | Evidence-Based Quest Validation Engine & Rules | ✅ Done |
| **Phase 5** | Gamification Integration & API Endpoints | ✅ Done |
| **Phase 6** | Normal Mode & Developer Mode Mobile UI | ✅ Done |
| **Phase 7** | Automated Verification & Acceptance Criteria | ✅ Done |

---

## Phase 1 — Persistent Database Schema & Migrations
- [x] Add `ApplianceDeviceState` table (household_id, meter_id, appliance_id, name, icon, rated_kw, default_state, current_state, power_kw, data_source `observed|inferred|simulated`, confidence, has_smart_plug, last_transition_at, updated_at)
- [x] Add `ApplianceTelemetrySample` table (household_id, meter_id, timestamp, aggregate_kw, baseline_kw, source_mode `normal|developer|smart_plug`, appliance_snapshot_json)
- [x] Add `QuestClaim` table (id, household_id, user_id, meter_id, quest_id, action_id, appliance_id, status `PENDING|VERIFIED|REJECTED|INCONCLUSIVE`, submitted_at, evaluation_window_start, evaluation_window_end, evaluated_at, baseline_kwh, observed_kwh, confidence_score, reward_points, reward_co2_kg, reward_awarded, idempotency_key, evidence_json, failure_reason)
- [x] Add `QuestValidationAuditLog` table (id, claim_id, household_id, event_type, outcome, details_json, created_at)
- [x] Register schema migration in `backend/db/migrations.py`

## Phase 2 — Shared Appliance-State & Synthetic Telemetry Service
- [x] Create `backend/services/appliance_state_service.py` as the single shared appliance engine for both Normal Mode and Developer Mode
- [x] Support Developer Mode controls:
  - [x] Toggle individual appliance ON/OFF states manually
  - [x] Configure rated wattage (`rated_kw`) and default states
  - [x] Toggle smart plug presence (`has_smart_plug`) to test observed vs inferred priority
  - [x] Generate synthetic aggregate + appliance telemetry samples reflecting manual state changes
  - [x] Inject controlled consumption deltas or confidence scenarios
- [x] Maintain clear separation between `simulated`, `inferred`, and `observed` readings

## Phase 3 — Temporal NILM Appliance Detection
- [x] Extend `backend/services/personalisation/appliance_nilm.py` without breaking existing `disaggregate_household_load()` contract
- [x] Implement temporal appliance-state inference (`infer_temporal_appliance_states`):
  - [x] Analyse step-changes ($\Delta P$) in aggregate household power over time
  - [x] Estimate appliance ON/OFF states with confidence scores (`0.0–1.0`)
  - [x] Track state transitions (`OFF -> ON`, `ON -> OFF`) and timestamps
  - [x] Incorporate household profile flags & consumption patterns
  - [x] Prioritise direct smart plug / sub-meter telemetry (`data_source = "observed"`) over NILM (`data_source = "inferred"`)
  - [x] Handle insufficient, noisy, or ambiguous data gracefully (mark state `"UNCERTAIN"` with low confidence; never present coarse hourly estimates as confirmed real-time states)

## Phase 4 — Evidence-Based Quest Validation Engine
- [x] Create `backend/services/quest_validation_service.py`
- [x] Implement configurable quest validation rules:
  - [x] `ac_shutdown`: Detect reduction in estimated/observed AC load, confirm inactive state, verify duration persistence
  - [x] `geyser_shutdown`: Detect disappearance of ~2.0 kW heating load, validate transition and persistence
  - [x] `consumption_reduction`: Compare actual/simulated consumption against household baseline over the measurement window
  - [x] `off_peak_usage`: Verify estimated/observed appliance operating interval falls within off-peak hours (and outside peak 18:00–22:00)
- [x] Support outcomes: `PENDING`, `VERIFIED`, `REJECTED`, `INCONCLUSIVE`
- [x] Ensure `INCONCLUSIVE` does not penalise the user (no streak loss, clear explanation)
- [x] Support Developer Mode scenario testing & full evidence inspection

## Phase 5 — Gamification & API Integration
- [x] Update `backend/services/gamification_service.py` and `backend/api/gamification.py`:
  - [x] `/api/gamification/log-action` no longer immediately awards points — creates a `PENDING` quest claim (or evaluates if sufficient window evidence exists, never instant-awarding on claim alone)
  - [x] Add `POST /api/gamification/claims` (submit quest claim)
  - [x] Add `GET /api/gamification/claims/{claim_id}` (claim status & evidence)
  - [x] Add `POST /api/gamification/claims/{claim_id}/evaluate` (run/re-run evidence evaluation)
  - [x] Add `GET /api/gamification/claims` (validation history for household/meter)
  - [x] Add `GET /api/gamification/audit-logs` (auditable validation decision logs)
  - [x] Implement idempotent reward allocation (`reward_awarded` lock + ledger) so duplicate submissions or re-evaluations never double-award points, streaks, badges, or CO2
  - [x] Update streaks, points, badges, and carbon savings only upon `VERIFIED` outcome
- [x] Add Appliance & Developer Mode router (`backend/api/appliances.py`) registered in `backend/main.py`:
  - [x] `GET /api/appliances/state` (Normal Mode view: observed vs inferred states, confidence, uncertainty)
  - [x] `GET /api/appliances/nilm/temporal` (Temporal NILM state transitions & confidence)
  - [x] `POST /api/appliances/dev/toggle` (Developer Mode manual appliance switch)
  - [x] `POST /api/appliances/dev/configure` (Developer Mode wattage, default state, smart plug config)
  - [x] `POST /api/appliances/dev/telemetry` (Generate synthetic telemetry & evaluate transitions)
  - [x] `POST /api/appliances/dev/simulate-quest` (Test successful, unsuccessful, and inconclusive quest scenarios)

## Phase 6 — Normal Mode & Developer Mode UI
- [x] Update `mobile/src/services/api.js` with appliance state, quest claim, validation history, and developer mode API clients
- [x] Create `mobile/src/components/ApplianceMonitorCard.js` for Normal Mode Dashboard (`OverviewScreen.js`):
  - [x] Appliance icon, name, ON/OFF/UNCERTAIN state, estimated kW, confidence indicator, last state update, `Observed` vs `Inferred` badge
  - [x] Informative banner/indicator when state cannot be confidently determined
- [x] Enhance `mobile/src/components/EcoGamificationCard.js` (Quest cards):
  - [x] Action required, why it saves energy, expected completion duration, current validation status (`PENDING`, `VERIFIED`, `REJECTED`, `INCONCLUSIVE`), reward upon verification
  - [x] Verification animation & success state when a quest transitions to `VERIFIED`
  - [x] Validation history & pending claims tracker
- [x] Create `mobile/src/components/DeveloperModeModal.js` (accessible from Overview/Profile):
  - [x] Manual appliance switches & wattage/smart-plug configuration
  - [x] Synthetic telemetry generator & NILM confidence tester
  - [x] Quest scenario simulator (Verified / Rejected / Inconclusive) + raw validation evidence inspector

## Phase 7 — Acceptance Criteria Verification
- [x] 1. Normal Mode automatically estimates appliance states
- [x] 2. Developer Mode can manually manipulate appliance states
- [x] 3. Manual changes influence generated telemetry
- [x] 4. NILM detects supported appliance-state transitions
- [x] 5. Users can submit quest completion claims
- [x] 6. Claims remain `PENDING` until validation
- [x] 7. Valid claims receive rewards exactly once (idempotent)
- [x] 8. Invalid claims do not receive rewards
- [x] 9. Insufficient evidence produces `INCONCLUSIVE` without penalty
- [x] 10. Streaks and badges update only after verification
- [x] 11. All validation decisions are auditable
- [x] 12. Existing functionality and visual design remain intact (all existing pytest suites pass)
