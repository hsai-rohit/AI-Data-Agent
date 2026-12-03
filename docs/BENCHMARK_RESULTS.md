# Benchmark Results

## Local mock baseline

Measured on Windows 11 with Python 3.12.0, using commit `788b5dc` plus the working-tree benchmark update. The 42-byte synthetic CSV contained three rows. Its SHA-256 was `2b4833b22c66672e044c73992db3d6a9e0bc898753ce4cf4c78a92ee2573d6e9`.

- The supported preview returned the expected three rows. Both analytical questions returned the expected mock-mode refusal. One of three requests produced valid SQL and executed successfully.
- The SQL policy rejected all five unsafe cases in the existing corpus. The dataset database SHA-256 stayed unchanged.
- The upload took 81.4 ms in this run, including TestClient startup. The three in-process query requests took 5.629, 6.744, and 14.487 ms, including two fast refusals. This sample cannot establish a representative p95 or throughput figure.
- pytest collected and passed 31 tests with 76.84% coverage. No real model was run, so text-to-SQL accuracy is pending.

## Reproduce

After installing the development dependencies and selecting a local model:

```powershell
$env:AI_MODE = "local"
$env:MODEL_PATH = "C:\models\your-model.gguf"
python -m pytest --cov=backend.app --cov-report=json:coverage.json
python evaluation/run_benchmarks.py --output evaluation/results/local-run.json
```

For a route smoke baseline, set `AI_MODE=mock` and run the same script. Mock mode intentionally refuses the benchmark's general natural-language questions; its score is not a language-model accuracy result.

The runner records a synthetic fixture hash, model name/hash where available, Python/platform, prompt version, per-case outcomes, unsafe SQL rejection plus DB-hash preservation, API/generation latency percentiles, ingestion rate, collected test count, and coverage when a coverage report exists. Store the full JSON result with the commit and hardware details. Review ambiguity and expected-result semantics before interpreting accuracy.

## Reporting rule

Only publish a benchmark after the command completes. Include numerator/denominator, failed and excluded cases, mode, model/fixture hashes, dependencies, hardware, cold/warm policy and limitations. A result from mock mode must never be described as text-to-SQL quality.
