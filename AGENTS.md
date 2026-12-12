# AGENTS.md

Graded individual lab (K5 Track2 Day26): release gate for the LogiX-VN triage assistant. The repo is a template with `NotImplementedError` stubs; the task is to fill them and produce committed evidence. Read `RULES.md` and `CHECKPOINTS.md` before editing. All learner-facing docs are Vietnamese; keep that language for report/log text.

## Hard constraints (coach hashes files)

- Editable: `src/part1_adk_tracing.py`, `src/lab/bundle.py`, `src/lab/gate.py`, only `decide_and_record` in `src/lab/release.py`, `src/lab/canary.py`, `src/lab/drift.py`, `student.yaml`, new files in `release/bundles/` and `scratch/`, new tests in `tests/`.
- Never edit: `src/lab/mock_llm.py`, `src/lab/evaluate.py`, `src/lab/registry.py`, `src/lab/data.py`, `src/lab/faults.py`, `src/lab/tracing.py`, `src/lab/config.py`, `data/`, `release/policy.yaml`, `release/bundles/v1.yaml`, `tests/test_public.py`, `tests/conftest.py`, and all docs.
- Never hand-edit generated artifacts: `release/registry.json`, `release/audit_log.jsonl`, `submission/reports/*.json`. The mock LLM is deterministic and the coach re-runs reports from your MSSV; a hand-edited file is detectable. Rerun the CLI instead.
- Set `student_id` in `student.yaml` exactly once. Ticket subset and the CP5 fault are derived from it; changing it invalidates all evidence.
- Experiment bundles belong in `scratch/`, never `release/bundles/`: CI runs the gate for every bundle in that directory.
- Do not change `v1.yaml` after `init`; registry versions are immutable. Create a new bundle. `v2.yaml` must not switch to `logix-pro`.

## Setup

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # Langfuse keys; GOOGLE_API_KEY only needed for CP1
```

Run everything from the repo root. `python src/run.py` relies on `src/` being the script directory; tests rely on `tests/conftest.py` inserting it into `sys.path`.

## Commands

```bash
pytest -q                                     # full public suite (fails until TODOs are done — expected)
pytest -q -k digest                           # CP2 subset; also -k gate, -k release
pytest -q tests/test_public.py::test_gate_pass
python src/run.py status                      # requires student.yaml; works before init
python src/run.py init                        # registers v1, labels it production
python src/run.py eval --label production
python src/run.py gate --baseline R1 --candidate R2   # exit 0 PASS, 1 FAIL, 2 INCONCLUSIVE
python src/run.py ci --candidate release/bundles/v2.yaml
python src/run.py release --candidate PATH [--judge-timeout 0.3]
python src/run.py release --candidate PATH --override emergency-promotion-v1 --reason "..." --ticket INC-...
python src/run.py make-fault
python src/run.py rollback --to-version N --reason "..." --ticket INC-...
```

- `--no-trace` is for fast local loops only. Any run used as evidence must keep tracing enabled.
- CP2–CP5 run fully offline; Langfuse absence only disables tracing (best effort, never fatal).
- CI installs only `pyyaml`, `python-dotenv`, `pytest`. Keep `bundle.py`, `gate.py`, and `release.py` imports stdlib-only, and keep `langfuse` / `google-adk` imports lazy (as existing code does).
- `gate` and `ci` exit codes: the workflow treats INCONCLUSIVE (2) as blocking merge, like FAIL (1).

## Architecture notes

- Single CLI entrypoint: `src/run.py`; `src/lab/` holds bundle, evaluate, gate, release, registry, tracing, mock LLM.
- Bundle digest hashes only `PINNED_FIELDS = ("model", "params", "prompt", "tools")`, canonicalized so key order does not matter; descriptive fields (`name`, `description`, `commit_message`) are excluded.
- Registry keeps immutable versions plus a movable `production` label. Rollback is a relabel, not a redeploy.
- `evaluate` is deterministic per ticket id and records `trace_id` per item; that field is what the report cites.
- Gate logic: evidence completeness (required metrics present, `n >= min_samples`, `judge_coverage >= min_judge_coverage`, baseline latency/cost > 0) decides INCONCLUSIVE first; only then all 5 quality checks are evaluated. A score drop within the absolute threshold still FAILs.
- `decide_and_record` always registers the candidate; it promotes only on PASS or a valid override (`allowed_overrides` + non-empty reason and ticket), blocks on FAIL, pauses on INCONCLUSIVE, and always writes exactly one audit record.

## Gotchas

- `raise NotImplementedError` stubs are intentional; the docstrings are the spec and hidden tests probe the edge cases (insufficient evidence, score drop above threshold, override without ticket).
- `release` aborts when candidate digest equals production digest. `make-fault` skips a fault that would not change the bundle and picks the next one.
- CP4 requires a deliberately PAUSED run: `release --judge-timeout 0.3` simulates unjudged samples.
- Do not read `src/lab/faults.py` to guess the CP5 root cause. Diagnose from `diff`, gate report, and traces; the report must cite your own evidence.
- Report template: `report/individual/MSSV_HoTen.md`; rename to `<MSSV>_<HoTenKhongDau>.md` before submitting. Never commit `.env` or screenshots exposing keys.
- Langfuse Cloud removed the v3 trace-read API (`GET /api/public/traces` → 410 since 2026-11-16). Read spans/traces with `GET /api/public/v2/observations`; trace-level name/tags are not returned there.
- If `eval-gate` does not run on a new PR, re-enable repository Actions (`PUT /repos/:owner/:repo/actions/permissions` with `enabled=true`) and push an empty commit; this was a GitHub-side hiccup, not a YAML bug.
- `cp1` needs `opentelemetry-util-genai` on top of `requirements.txt`; the Gemini free tier is 5 req/min, so prefer `GEMINI_MODEL=gemini-3.5-flash-lite` in `.env`.
