# Log File Error Triage

> Source file: [fill in — log filename and source]
> Triaged by: log-file-error-triage v1.0.0
> Date: [YYYY-MM-DD]

## Summary

- Lines parsed: [N]
- Error lines (ERROR/CRITICAL): [N]
- Distinct errors: [N]
- Warning lines: [N]
- Unparsed lines: [N]

## Top 5 errors — fix first

| Rank | Score | Level | Count | First line | Error (normalised signature) |
| --- | --- | --- | --- | --- | --- |
| 1 | [N] | [CRITICAL/ERROR] | [N]x | [N] | [Signature] |

## Fix-first verdict

**Fix first: [Signature]** — [LEVEL], [N] occurrences, first seen on line [N] (score [N]).

First occurrence: `[Raw first-occurrence line]`

## Per-error detail

### 1. [Signature] ([LEVEL], score [N])

- **Occurrences:** [N] (lines [first]–[last])
- **Stack trace attached:** [yes/no]
- **Example lines:** [N, N, N]
- **First occurrence:** `[Raw line]`

## Noise (not errors)

- Warning lines: [N] — warnings are counted, not triaged; promote a warning to the table only if it turns into an error on a later run.
- Unparsed lines: [N] — lines matching no known log format; check `references/failure_modes.md` if this number is high.

## Notes & limits

- Heuristic scoring only — a high score means "look here first", not "this is definitely the bug". Confirm the fix-first error against the service before changing production config.
- Re-run after every fix: fix the rank-1 error, triage a fresh log, and the new rank-1 is the next fix.
- The input file is never modified. No data leaves the machine.
- Logs can contain secrets — do not paste raw lines beyond the first occurrence shown here, and warn if a line looks like it contains a credential.
- [ASSUMPTION] [Any unverified input, e.g. custom log levels not confirmed against the service.]
