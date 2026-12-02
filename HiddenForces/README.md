# HiddenForces

Production-oriented hidden test case generator for KodeKshetra. **FastAPI**, **LangGraph**, **Gemini**, execution verification via **Code-Runner** (Judge0), optional **Langfuse** tracing.

## What it does

1. Parses the problem into a structured `ProblemSpec`.
2. Builds reference + brute-force Python solutions.
3. Generates categorized test inputs (large cases via tiny generator scripts).
4. Critiques coverage and loops with bounds.
5. Verifies inputs deterministically and by running both solutions.
6. Returns `hiddenTestCases: string[]` (same contract as v1).

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (Mermaid) and [docs/PLAN.md](docs/PLAN.md).

## Run locally

```bash
cd HiddenForces
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env   # GOOGLE_API_KEY, CODE_RUNNER_URL, optional LANGFUSE_*
python run.py
```

Health: `GET http://localhost:8000/health`

## Evals

```bash
# From HiddenForces/ with Code-Runner up and API keys set
python -m evals.run
python -m evals.run --compare evals/reports/eval_BASELINE.json
```

Dataset: `evals/dataset/*.json` (add more problems; see README there).

## Tests

```bash
pytest
```

## Traces

Set `LANGFUSE_ENABLED=true` and keys in `.env`. Request id in JSON logs matches the Langfuse trace id. Scores: `valid_test_ratio`, `solution_agreement`, `coverage_score`.

## API

| Method | Path | Response |
|--------|------|----------|
| POST | `/generate-leetcode-tests` | `{ hiddenTestCases: string[] }` |
| POST | `/generate-codeforces-tests` | `{ hiddenTestCases: string[] }` |

Video script: [docs/WALKTHROUGH.md](docs/WALKTHROUGH.md).