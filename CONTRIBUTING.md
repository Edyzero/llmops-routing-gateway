# Development checks

Install uv, Python 3.12 through uv, and Node 22. Use the repository root for all commands before the frontend section.

```sh
uv sync --project backend --frozen --python 3.12
```

PowerShell

```powershell
$env:Path="$PWD\backend\.venv\Scripts;$env:Path"
$env:PYTHONPATH="backend;."
```

Linux and macOS

```sh
export PATH="$PWD/backend/.venv/bin:$PATH"
export PYTHONPATH="backend:."
```

Run the same checks as CI. The load drill overwrites its timing report.

```sh
ruff check --config ruff.toml backend/app backend/alembic scripts evaluation tests
mypy --config-file backend/pyproject.toml backend/app evaluation scripts
python -m pytest -c backend/pyproject.toml tests -q --cov=app --cov-fail-under=85
python scripts/smoke_test.py
python scripts/train_router.py
python scripts/run_benchmark.py
python scripts/eval_gate.py
python research/replication/compare.py
python scripts/load_test.py
```

Frontend

```sh
cd frontend
npm ci
npm run lint
npm run typecheck
npm test
npm run build
npx playwright install chromium
npm run e2e
```

Set CAPTURE=1 and REQUIRE_REPORT=1 before e2e to refresh screenshots. Tests start isolated servers on ports 8019 and 5189. Review visual changes and avoid committing machine-local files. Include a counterexample and test for any new guardrail. For evaluation changes, distinguish new model observations from replay and include a [protocol note](research/evaluation/protocol.md). Never commit customer traces or credentials.
