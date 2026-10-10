# BigBachat Implementation Roadmap

## Objective

Turn BigBachat into a reliable electricity intelligence assistant with
correct intent routing, verified demand data, evidence-backed tariff
guidance, deterministic calculations, and testable responses.

The current symptoms include: - Hallucinated or inconsistent electricity
demand figures - Unsupported tariff and savings claims - Empty or stale
metrics - Malformed Markdown and duplicated units - Multi-agent
responses that introduce contradictions or unsupported consensus
percentages - Simple questions, such as "What is your name?", triggering
irrelevant meter reports

**Guiding principle:** fix orchestration and data integrity before
adding more agents or changing models.

## Timeline at a glance

  -----------------------------------------------------------------------
  Phase                   Schedule                Main outcome
  ----------------------- ----------------------- -----------------------
  1\. Stabilize           Days 1--2               Correct routing,
                                                  response contracts, and
                                                  missing-data handling

  2\. Ground              Days 3--4               Verified demand
                                                  sources, reliable
                                                  tariff retrieval,
                                                  deterministic
                                                  calculations

  3\. Simplify            Day 5                   Controlled
                                                  orchestration without
                                                  unsupported agent
                                                  consensus

  4\. Validate and        Days 6--7               Tracing, regression
  release                                         tests, acceptance
                                                  checks, and controlled
                                                  rollout
  -----------------------------------------------------------------------

These estimates assume access to the FastAPI repository, vector
database, existing data sources, and tests. Sourcing or cleaning missing
data may require additional time.

## Day 1 --- Audit and reproduce failures

### Tasks

-   [x] Map the full request lifecycle from the FastAPI endpoint to the
    rendered response.
-   [x] Reproduce the three observed failures: demand explanation,
    tariff advice, and identity question.
-   [x] Capture the router decision, selected agents, retrieval results,
    telemetry inputs and outputs, merged response, and final rendered
    output.
-   [x] Identify where each demand metric originates and whether it is
    observed, forecast, or simulated.
-   [x] Create a baseline set of failing requests and expected outcomes.

### Deliverable

A short audit report identifying the suspected failure stage for each
reproduced issue, plus a baseline regression dataset.

## Day 2 --- Fix routing and response contracts

### Tasks

-   [x] Add explicit intent classification and dispatch for general
    chat, live demand, forecasting, demand explanation, tariff advice,
    and unknown intents.
-   [x] Route greetings and identity questions directly to a
    conversational response without invoking energy tools.
-   [x] Define Pydantic schemas for requests, tool outputs, citations,
    and final responses.
-   [x] Represent unavailable values explicitly; never silently convert
    missing values to zero or empty strings.
-   [x] Standardize units and keep numeric values numeric until the
    presentation layer.
-   [x] Add basic tests for routing, invalid output, and missing fields.

### Deliverable

A controlled router and a stable API response contract.

## Day 3 --- Validate demand and forecasting data

### Tasks

-   [x] Inventory every source used for current demand, baseline demand,
    weather, and forecasts.
-   [x] Label each data point as `observed`, `forecast`, or `simulated`.
-   [x] Include source, timestamp, region, unit, and freshness status
    with each measurement.
-   [x] Reject stale or mismatched data according to documented
    policies.
-   [x] Check that actual demand and baseline use the same region, unit,
    and time window.
-   [x] Calculate demand deltas and percentages in deterministic Python
    functions.
-   [x] Add tests for missing baselines, stale measurements, conflicting
    snapshots, and invalid units.

### Deliverable

A validated energy-data service that never presents unverified or
simulated figures as live measurements.

## Day 4 --- Repair tariff RAG and bill calculations

### Tasks

-   [x] Audit document ingestion, chunking, metadata, and vector search
    behavior.
-   [x] Store applicable state, DISCOM, consumer category, tariff order
    identifier, effective dates, source URL, and page number with each
    tariff chunk where available.
-   [x] Filter retrieval by applicability before ranking relevant
    passages.
-   [x] Add relevance thresholds and a safe fallback when evidence is
    insufficient.
-   [x] Validate source dates and ensure citations resolve to the
    intended official document.
-   [x] Implement bill calculations in deterministic code using the
    applicable tariff rules.
-   [x] Include relevant fixed charges, energy charges, subsidies,
    taxes, and other components only when supported by the applicable
    order.
-   [x] Ask for missing state, provider, or consumer category instead of
    guessing.

### Deliverable

A tariff retrieval and calculation workflow that produces traceable,
context-appropriate advice.

## Day 5 --- Simplify multi-agent orchestration

### Tasks

-   [x] Temporarily disable unvalidated consensus scores such as "89.3%
    agreement."
-   [x] Identify which workflows genuinely benefit from specialist
    agents.
-   [x] Prefer direct tool calls for telemetry and deterministic
    calculations.
-   [x] Require specialist outputs to follow a shared schema and include
    evidence references.
-   [x] Prevent agents from overriding verified numerical values.
-   [x] Compare the simplified orchestrator against the current
    multi-agent workflow using the same test set.
-   [x] Retain additional agents only when measured improvements justify
    their complexity.

### Deliverable

A simpler orchestration flow with fewer opportunities for conflicting
answers.

## Day 6 --- Add observability and regression tests

### Tasks

-   [x] Add a shared request ID and tracing across all workflow stages.
-   [x] Record routing decisions, data source metadata, retrieval
    document IDs and scores, agent outputs, calculation inputs,
    validation errors, citations, and latency.
-   [x] Redact credentials, API keys, and unnecessary personal or
    sensitive information.
-   [x] Implement the regression scenarios below.
-   [x] Measure routing accuracy, data correctness, retrieval quality,
    grounded-answer rate, schema validity, and latency.
-   [x] Test API timeouts, missing data, stale sources, conflicting
    agent results, and malformed output.

### Deliverable

An observable system and an automated regression suite.

## Day 7 --- Acceptance testing and rollout

### Tasks

-   [x] Run the full regression suite.
-   [x] Resolve all critical correctness failures.
-   [x] Test the application end to end in staging.
-   [x] Deploy behind a feature flag or equivalent controlled rollout
    mechanism.
-   [x] Monitor errors, latency, unsupported claims, and fallback rates.
-   [x] Document rollback steps and known limitations.

### Deliverable

A validated release with monitoring and a rollback path.

## Recommended repository structure

Adapt this structure to the existing codebase rather than moving every
file immediately.

``` text
app/
├── main.py
├── api/
│   └── chat.py
├── routing/
│   ├── classifier.py
│   └── dispatcher.py
├── schemas/
│   ├── chat.py
│   ├── energy.py
│   └── tariff.py
├── services/
│   ├── telemetry.py
│   ├── forecasting.py
│   ├── tariff_service.py
│   └── bill_calculator.py
├── retrieval/
│   ├── ingest.py
│   ├── retriever.py
│   └── citations.py
├── agents/
│   └── specialists.py
├── validation/
│   ├── freshness.py
│   └── response_validator.py
├── observability/
│   └── tracing.py
└── tests/
    ├── test_routing.py
    ├── test_energy.py
    ├── test_tariffs.py
    ├── test_retrieval.py
    ├── test_responses.py
    └── test_end_to_end.py
```

## Regression test plan

  -----------------------------------------------------------------------
  Test                    Expected behavior       Priority
  ----------------------- ----------------------- -----------------------
  "What is your name?"    Direct conversational   P0
                          response; no energy     
                          tools invoked           

  Ask for current demand  Verified timestamped    P0
                          measurement or explicit 
                          unavailable response    

  Ask why demand          Evidence-backed         P0
  increased               explanation; hypotheses 
                          labeled as hypotheses   

  Ask how to save on a    Request missing tariff  P0
  ₹150 bill               context; do not invent  
                          savings                 

  Ask whether rates are   Verify applicable       P0
  25% higher after 6 PM   official tariff before  
                          confirming              

  Telemetry API returns   No blank metric or      P0
  `null`                  fabricated number       

  Demand = 7,420 MW;      Difference = 570 MW;    P0
  baseline = 6,850 MW     increase ≈ 8.32%        

  API returns a stale     Label or reject         P1
  forecast                according to freshness  
                          policy                  

  Agents return different Use the validated       P1
  demand values           source of truth; do not 
                          average blindly         

  Retrieved tariff        Verify continued        P1
  document may be expired applicability or reject 
                          it                      

  Response has missing    Suppress unsupported    P1
  citations               factual claims or use a 
                          safe fallback           
  -----------------------------------------------------------------------

## Definition of done

  -----------------------------------------------------------------------
  Metric                              Acceptance criterion
  ----------------------------------- -----------------------------------
  Greeting and identity routing       100% pass rate on the defined
                                      regression set

  Deterministic calculations          100% agreement with expected test
                                      results

  Missing or stale telemetry          Never silently presented as
                                      verified live data

  Tariff claims                       Supported by applicable, verified
                                      evidence

  Response schema                     100% valid on regression tests

  Citation links                      Every displayed citation resolves
                                      to the intended source

  Critical regression tests           All pass before release

  Agent consensus                     No unsupported confidence or
                                      agreement percentages
  -----------------------------------------------------------------------

Evaluate factual accuracy and tariff grounding on a manually reviewed
test set as well; schema validity alone does not prove that an answer is
correct.

## Key observability fields

For each request, trace: 1. Input: request ID and normalized query 2.
Router: predicted intent and selected workflow 3. Telemetry: source,
timestamp, region, unit, and freshness status 4. Retrieval: document
IDs, relevance scores, and filters 5. Agents: invoked agent, structured
output, and evidence IDs 6. Calculation: inputs, formula/version, and
result 7. Validation: schema errors, missing evidence, and stale-data
flags 8. Final response: status, citation IDs, and latency

## First action

Begin Day 1 by tracing one failing request end to end:

`query → intent → selected agent → retrieved chunks → tool inputs → tool outputs → merged response → rendered answer`

Compare the raw demand values at every stage. This will reveal whether
the defect starts in the data source, retrieval layer, specialist
agents, response merging, or frontend rendering.

**Do not begin by repeatedly rewriting prompts.** First establish a
reliable control layer, then improve generation quality against
measurable tests.
