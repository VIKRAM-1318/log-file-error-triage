# Changelog

## v1.0.0 — 2026-12-09

Initial release.

- Log file error triage: parse a plain-text application log, group near-duplicate errors by normalised message signature, score by severity level + frequency bonus (capped at +25) + stack-trace bonus (+15), and return a ranked top-5 triage table plus a single fix-first verdict.
- Script-first pipeline: `scripts/main_pipeline.py` (Markdown + JSON output, deterministic) and `scripts/validate_output.py` (schema, ranked order, count consistency, score math, verdict match).
- Stack-trace continuation lines attach to the error above them instead of counting as separate errors; warning lines are counted, not triaged; unparsed lines are counted and reported.
- Fictional sample data (42 lines) with a verified dry run: 42 parsed, 21 error lines, 5 distinct errors, 8 warnings, 0 unparsed; fix-first is the CRITICAL disk-quota error on line 19 (score 105), validator 0 errors.
- References (`decision_matrix.md`, `failure_modes.md`), output template, listing sheet, LinkedIn draft, and GitHub showcase README.
