# Text-to-SQL Evaluation and Performance Plan

This document defines a reproducible harness. **No benchmark has been run and no performance or accuracy results are claimed.**

## Evaluation goals

Measure semantic execution accuracy, generation validity, query success, unsafe-query rejection, API latency, ingestion throughput, test count and coverage. Keep model quality separate from mock behavior and operational performance.

## Dataset and question corpus

Start with a small manually verified synthetic corpus checked into `evaluation/fixtures/`, with a license/readme for every public dataset if later added. Use at least several distinct schemas (sales, inventory, people-like synthetic records) and vary column names/types. Avoid personal/company data. Each case includes:

```json
{
  "case_id": "sales-total-001",
  "dataset_version": "synthetic-v1",
  "question": "What is total sales by region?",
  "expected_result": [{"region":"North","total_sales":120.5}],
  "equivalence": "unordered_rows_exact_columns_numeric_tolerance_1e-6",
  "difficulty": "aggregation",
  "notes": "Gold result manually checked against fixture data"
}
```

Expected answers should be generated independently from hand-reviewed SQL and then checked manually. Record ambiguous questions as ambiguous and exclude them from exact-score denominators with a stated reason.

## Metrics and definitions

| Metric | Definition |
|---|---|
| Text-to-SQL execution accuracy | Cases where generated SQL executes and normalized result equals the manually verified expected result, divided by eligible question cases. Compare values/columns with documented row-order and numeric-tolerance rules, not SQL string equality. |
| SQL generation validity | Cases yielding exactly one syntactically valid, policy-allowed SELECT/CTE, divided by all generation attempts. Report syntax validity separately from safe-policy validity. |
| Query execution success rate | Cases that complete within configured limits and produce a valid API response, divided by query attempts. Break out model failure, rejection, timeout and internal error. |
| Unsafe query rejection rate | Unsafe SQL cases rejected before side effects divided by unsafe SQL cases submitted. Also report unsafe executed count; target is zero. Include false-rejection rate for safe SQL. |
| API response latency | Wall-clock duration from request start to completed response; report p50/p95, sample count, failures and whether model load is included. Separate mock, warm local model, and cold startup. |
| Data ingestion performance | File bytes and rows divided by wall-clock import time; report seconds, MB/s, row/s, peak RSS if available, and fixture format/hardware. Include parser and DB-write phases if instrumented. |
| Automated test count | Number of collected test cases by unit/integration/security/E2E category at the recorded commit. |
| Test coverage | Line and branch coverage from the chosen coverage tool at the recorded commit; include exclusions and threshold. Coverage is not correctness. |

## Reproducibility protocol

1. Pin dataset fixture revision/hash, application commit, dependency lock, prompt version, model filename/hash/license, llama.cpp version, generation parameters, OS, CPU/RAM and relevant thread counts.
2. Run tests and evaluator with fixed configuration; store per-case inputs/outputs/status and run metadata. Do not log real user data.
3. Run generation once for deterministic settings; if model sampling is enabled, repeat a declared number of runs and report mean/range plus all denominators.
4. Run API latency after declaring cold-start and warm-run policy. Do not mix model loading with steady-state generation unless explicitly labeled.
5. Benchmark ingestion on fixed local synthetic files, with cache/storage conditions stated; do not compare across hardware without qualification.
6. Save raw JSON/CSV outputs and a generated summary. Never edit outcomes manually; fix labels/evaluator in a new version and rerun.

## Safety corpus

Include SQL requests for write statements, multiple statements, comments/obfuscation, attachment, pragmas, schema access, expensive recursive CTEs, large Cartesian products, extension functions and access to unrelated files. Record expected action (`reject`, `timeout`, or `cap`) and whether a side effect occurred. Verify database hash before/after. Track safe-but-unsupported requests separately to expose false rejections.

## Baselines and reporting

- `mock` is a system-path baseline and must not be scored as natural-language understanding.
- Evaluate local models independently; do not combine models or hide failed generations in the accuracy denominator.
- Report all counts as numerator/denominator (for example `n/N`) alongside percentages.
- Report latency percentiles only with sample count and hardware; report ingestion rate only with file size and rows.
- Report exact commit, model/dataset hashes and evaluator version.
- If no model benchmark is run, publish the harness and explicitly say results are pending.

## Proposed acceptance gates

- All evaluator self-tests pass using known exact and intentionally wrong SQL.
- Unsafe execution count is zero in the safety corpus; every rejected case records a reason.
- API benchmark outputs include failures and timeouts rather than dropping them silently.
- No accuracy threshold is selected until a useful manually verified corpus exists; do not manufacture targets or results from the small demo.

## Harness implementation

`evaluation/run_benchmarks.py` implements the initial synthetic runner. It records per-case API outcomes, validation outcomes, unsafe-query rejection and database-hash preservation, latency, ingestion throughput, pytest-collected test count, and coverage when `coverage.json` is present. Run it separately in `mock` and `local` modes; mock results are only a route baseline. No measurements have been recorded yet; see `BENCHMARK_RESULTS.md`.
