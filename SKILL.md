---
name: log-file-error-triage
description: Paste any application log and get the 5 errors that actually matter, ranked by frequency and blast radius, with the exact line to fix first. Deterministic, offline, stdlib-only — groups near-duplicate errors, scores severity, and returns a ranked triage table plus a single fix-first verdict.
when_to_use:
  triggers:
    - User supplies a log file (or pastes log lines) and asks what is broken, what matters, or what to fix first
    - User reports a noisy log, an incident, a failing deploy, or repeated errors and wants a ranked triage
    - User wants the top errors from a log with counts, first-seen lines, and one fix-first verdict
  do_not_trigger:
    - User asks to fix the application code itself (triage first, then fix from the verdict)
    - User asks to connect to a live log service, APM, or cloud logging API (this skill triages a local log file only)
    - User asks for general debugging tutoring with no log supplied
allowed-tools:
  - read files (the supplied log file)
  - write files (the triage report, in the working directory only)
  - run Python 3 scripts in this skill folder (scripts/main_pipeline.py, scripts/validate_output.py)
version: 1.0.0
---

# Log File Error Triage

## What it does

Paste any application log and get the 5 errors that actually matter, ranked by frequency and blast radius, with the exact line to fix first.

## Who it's for

Developers, on-call engineers, and solo founders triaging noisy logs — anyone who has pasted a log into a chat tool and gotten a wall of text back instead of an answer. Works with any agent that can run Python and read files — Claude Code, Codex CLI, Gemini CLI, Cursor, OpenClaw.

## Example session

A developer pastes a 42-line log from a fictional checkout service after a bad deploy. The skill runs the pipeline and returns:

```text
Lines parsed: 42
Error lines: 21
Distinct errors: 5
1. [CRITICAL] 2x score 105 — line 19: disk quota exceeded on /var/data full
2. [ERROR] 8x score 75 — line 6: connection refused to payment-gateway at
3. [ERROR] 3x score 75 — line 12: nullpointerexception in checkout handler
4. [ERROR] 5x score 70 — line 10: timeout waiting for inventory-service after ms request
5. [ERROR] 3x score 60 — line 20: invalid api key for webhook receiver hook-
Fix first: disk quota exceeded on /var/data full (line 19, score 105)
```

The surprise: the most frequent error (connection refused, 8 times) is **not** the fix-first. A CRITICAL disk-quota error that appeared only twice outranks it — because a full disk kills everything, including the payment retries.

## Verified sample output

Real dry run on the included fictional 42-line sample (`sample_data/sample_input.txt`), 2026-12-09:

```text
Lines parsed: 42
Error lines: 21
Distinct errors: 5
Warning lines: 8
Unparsed lines: 0
1. [CRITICAL] 2x score 105 — line 19: disk quota exceeded on /var/data full
2. [ERROR] 8x score 75 — line 6: connection refused to payment-gateway at
3. [ERROR] 3x score 75 — line 12: nullpointerexception in checkout handler
4. [ERROR] 5x score 70 — line 10: timeout waiting for inventory-service after ms request
5. [ERROR] 3x score 60 — line 20: invalid api key for webhook receiver hook-
Fix first: disk quota exceeded on /var/data full (line 19, score 105)
```

Validator result: `Validation passed: 0 errors`. Full report: `sample_data/expected_output.md`. GitHub showcase: https://github.com/VIKRAM-1318/log-file-error-triage

## Rules

- **Script-first.** Do not triage by reading the log and guessing. Run `scripts/main_pipeline.py`, then `scripts/validate_output.py`. The scripts are the triage; your job is to run them, read the ranked output, and present it.
- **[ASSUMPTION] discipline.** Tag anything you could not verify as `[ASSUMPTION]`. Never invent line counts, error counts, service names, or root causes. If the log has no timestamps or no level tokens, say so and let the parser report the unparsed count — do not guess the format.
- **Local triage only.** This skill reads a log file on the machine. It does not connect to any log service, API, or APM, does not modify the input file, and does not need any credentials.
- **Security.** No hardcoded secrets. No external exfiltration — no log content leaves the machine. No `eval`/`exec` on untrusted input; log lines are treated as data, matched with regexes only. Never run shell commands constructed from log content. Logs can contain secrets (tokens, keys) — never print full raw lines beyond the first occurrence shown in the report, and warn the user if a line looks like it contains a credential.

## Workflow

### Stage 1 — Collect the input
1. Ask for (or locate) the log file to triage. Any plain-text log works; the parser understands ISO timestamps (`2026-12-09T08:00:01Z`), space-separated timestamps, bracketed timestamps, and bare `LEVEL message` lines.
2. If no log exists, use `sample_data/sample_input.txt` as the demo input and say so explicitly.
3. **Gate — Pass:** file exists and has at least one line. **Fail:** report exactly what is missing and stop; do not invent log lines.

### Stage 2 — Run the triage pipeline
1. Run:
   ```bash
   python3 scripts/main_pipeline.py --input <input.log> --output <report.md> --json <report.json>
   ```
2. Record the stdout counts: lines parsed, error lines, distinct errors, warning lines, unparsed lines, and the top-5 table with scores.
3. **Gate — Pass:** exit code 0 and the Markdown + JSON outputs exist. **Fail:** report the error verbatim and stop; do not hand-write a triage table.

### Stage 3 — Validate the output
1. Run:
   ```bash
   python3 scripts/validate_output.py --markdown <report.md> --json <report.json>
   ```
2. **Gate — Pass:** `Validation passed: 0 errors`. **Fail:** report the validator's failures, fix the input or the script invocation, and re-run Stages 2–3. Never present unvalidated output as final.

### Stage 4 — Present the ranked triage
1. Present the fix-first verdict first, then the ranked top-5 table (score order) with, per error: level, count, score, first-seen line, and normalised signature.
2. Name the noise separately — warning lines counted, unparsed lines counted — so the user knows what was excluded and why.
3. For the rank-1 error, add one sentence of context from `references/decision_matrix.md` (why this error outranks the more frequent ones, and what the cheaper fix shape is).
4. **Gate — Pass:** every top-5 entry in the JSON appears in the presented table, and no entry has been added, reworded into a different severity, or dropped. **Fail:** re-check against the JSON and correct before delivering.

### Stage 5 — Hand over the report
1. Deliver the Markdown report (and JSON if requested) using `templates/output_template.md` as the scaffold for any extra commentary.
2. State the limits plainly: heuristic scoring, not a root-cause analysis; a ranked error is a *candidate* — confirm the fix-first error against the service before changing production config.
3. If a trap in `references/failure_modes.md` matches the user's situation, flag it with its recovery step.

## How the scoring works

| Component | Rule |
| --- | --- |
| Level weight | CRITICAL 100, ERROR 50, WARN 20 (warnings are counted, not triaged) |
| Frequency bonus | +5 per extra occurrence, capped at +25 |
| Stack-trace bonus | +15 if a stack trace is attached to the error |
| Ranking | Score descending, then count descending, then first-seen line ascending |

## How duplicates are grouped

Each error message is normalised to a signature: lowercased, with IPs, UUIDs, ports, hex request IDs, bare numbers, and quoted values stripped. `Connection refused to payment-gateway at 10.4.2.18:8443` and `... at 10.4.2.19:8443` are the same error — 8 occurrences, one row in the table. Stack-trace continuation lines (indented `at ...`, `Caused by: ...`) attach to the error above them instead of counting as separate lines.

## Limits

- Heuristic scoring only: it ranks the errors that matter, it does not prove root cause. A high score means "look here first", not "this is definitely the bug".
- The level weights (CRITICAL 100 / ERROR 50) are defaults for app logs — say so if the user's log uses custom levels, and treat the ranking as `[ASSUMPTION]` until the levels are confirmed.
- Multi-line stack traces attach only when the continuation lines are indented or start with a frame marker; exotic formats land in the unparsed count.
- No live log service, APM, or cloud logging connection. The input file is never modified. Sample data is fictional.
