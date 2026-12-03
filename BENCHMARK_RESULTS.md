# Benchmark Results

**Status: not measured.** No text-to-SQL accuracy, unsafe-query, API latency, or ingestion performance results are reported yet. The current workspace could not install its backend requirements because package-index access failed, and it contains no GGUF model. Reporting numeric model or backend performance now would be misleading.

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
