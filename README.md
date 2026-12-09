# Log File Error Triage

**Free skill** · by Vikram R · [Agensi creator profile](https://www.agensi.io/creators/agensi-io-creators-vikram-r) · [LinkedIn](https://www.linkedin.com/in/vikram1318) · [GitHub](https://github.com/VIKRAM-1318)

Paste any application log and get the 5 errors that actually matter, ranked by frequency and blast radius, with the exact line to fix first.

**Every developer has done this:** paste 500 lines of log into a chat tool and get a wall of text back. The log is 90% noise — health checks, deprecation warnings, the same connection error repeated 40 times with a different IP each time — and the one line that actually kills the service is buried in the middle. This skill strips the noise deterministically: it groups near-duplicate errors, scores them by severity, frequency, and stack-trace presence, and hands back a ranked top-5 table plus a single fix-first verdict.

## Before / after — the sample run

**Before — a few actual lines from the included fictional 42-line sample:**

```text
2026-12-09T08:02:05Z ERROR Connection refused to payment-gateway at 10.4.2.18:8443
2026-12-09T08:02:06Z ERROR Connection refused to payment-gateway at 10.4.2.18:8443
2026-12-09T08:02:52Z ERROR Connection refused to payment-gateway at 10.4.2.19:8443
2026-12-09T08:03:40Z ERROR NullPointerException in checkout handler
2026-12-09T08:05:00Z CRITICAL Disk quota exceeded on /var/data (98% full)
```

**After — the actual dry-run output on the 42-line sample:**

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

Validator result: `Validation passed: 0 errors`. Full report: `sample_data/expected_output.md`.

The surprise in the sample: the most frequent error (connection refused, 8 times) is **not** the fix-first. A CRITICAL disk-quota error that appeared only twice outranks it — a full disk kills everything, including the payment retries.

## The problem

Log files are noisy by design:

1. **The same error repeats with different variable parts** — a new IP, port, or request ID each time — so a plain `grep -c` tells you nothing.
2. **Frequency lies** — the error that appears most often is usually a retry storm, not the root cause.
3. **Severity is buried** — one CRITICAL line among 400 INFO lines is invisible to the eye.
4. **Stack traces look like many errors** — a 6-line traceback is one error, not six.
5. **Warnings masquerade as errors** — deprecation warnings and slow-query notes crowd out the real failures.

Each one is cheap to handle once the log is ranked, and expensive to debug by scrolling. This skill ranks the log before anyone reads it.

## How it works

Script-first, stdlib-only, no external service:

1. You supply any plain-text log. The parser understands ISO timestamps, space-separated and bracketed timestamps, and bare `LEVEL message` lines.
2. `scripts/main_pipeline.py` normalises each error message to a signature (IPs, UUIDs, ports, request IDs, numbers, and quoted values stripped), groups duplicates, scores each group (level weight + frequency bonus capped at +25 + stack-trace bonus +15), and emits the ranked top-5 triage table plus a fix-first verdict as Markdown and JSON.
3. `scripts/validate_output.py` checks the output: schema, ranked order, internally consistent counts, recomputed score math, and the verdict matching the rank-1 error.
4. You get the verdict first, then the table, then the noise counted separately (warnings, unparsed lines).

No data leaves your machine. No credentials. The input file is never modified. Logs can contain secrets — the report shows only the first occurrence of each error, and the skill warns you if a line looks like it contains a credential.

## File tree

```text
log-file-error-triage/
├── SKILL.md                        # Skill definition (frontmatter + gated workflow)
├── README.md                       # This file
├── CHANGELOG.md
├── LICENSE                         # MIT
├── requirements.txt                # Stdlib only — no third-party deps
├── listing-sheet.md                # Marketplace listing copy
├── linkedin-post-draft.md          # LinkedIn draft for this skill
├── scripts/
│   ├── main_pipeline.py            # The triage (CLI, argparse)
│   └── validate_output.py          # Output validator (CLI, argparse)
├── references/
│   ├── decision_matrix.md          # Senior heuristics / trade-off rules
│   └── failure_modes.md            # Common traps & recovery
├── templates/
│   └── output_template.md          # Triage report scaffold
├── sample_data/
│   ├── sample_input.txt            # Fictional sample log (42 lines, 5 distinct errors)
│   └── expected_output.md          # Verified dry-run output
├── github-showcase/
│   └── README.md                   # Public showcase README
└── log-file-error-triage.zip       # Clean package
```

## Quick start

```bash
python3 scripts/main_pipeline.py --input sample_data/sample_input.txt --output /tmp/log-triage.md
python3 scripts/validate_output.py --markdown /tmp/log-triage.md --json /tmp/log-triage.json
```

## Verified sample output

Real dry run on the fictional sample (42 lines), 2026-12-09:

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

Validator result: `Validation passed: 0 errors`. Full report: `sample_data/expected_output.md`.

## Limits

- Heuristic scoring only — it ranks the errors that matter, it does not prove root cause. A high score means "look here first", not "this is definitely the bug".
- The level weights (CRITICAL 100 / ERROR 50) are defaults for app logs; if your log uses custom levels, treat the ranking as unverified until the levels are confirmed.
- Multi-line stack traces attach only when continuation lines are indented or start with a frame marker; exotic formats land in the unparsed count.
- No live log service, APM, or cloud logging connection. The input file is never modified. Sample data is fictional.
