# Decision matrix — Log File Error Triage

Senior heuristics for reading a ranked triage table. The score is a
triage signal, not a root-cause proof — use these rules to decide what
the ranking means before acting on it.

## Frequency vs severity

- **A CRITICAL that appears twice beats an ERROR that appears 200 times.**
  CRITICAL weight (100) exists because a critical condition usually
  kills the process or the disk or the database — everything downstream
  of it is suspect, including the frequent error. Fix the CRITICAL
  first, then re-run the triage: the frequent error often disappears
  with it.
- **Frequency is a retry storm until proven otherwise.** An error at
  8x in two minutes with identical signatures is usually one failure
  retried by a loop or a health check, not eight failures. Read the
  first-seen line, not the count.
- **The frequency bonus is capped (+25) on purpose.** Without the cap,
  a chatty retry loop would outrank every real failure. If your log's
  most frequent error still dominates after the cap, it is either a
  genuine flood (rate-limit it) or a loop (fix the retry).

## Stack traces

- **A stack trace attached to an error is worth +15 because it is
  actionable.** A bare `NullPointerException in checkout handler`
  tells you where to look; the attached frame
  (`CartService.applyDiscount`, line 142) tells you the exact line.
  An error with a trace is closer to a fix than an error without one.
- **One traceback is one error.** Six continuation lines are not six
  errors. If your triage counts stack-trace lines as separate errors,
  the grouping is broken — check the continuation-line patterns in
  `references/failure_modes.md`.

## Warnings are not errors — until they are

- **Warnings are counted, not triaged.** A deprecation warning at 6x
  is noise today. But if the same warning text appears as an ERROR on
  a later run, promote it: the deprecation became a removal.
- **Slow-query warnings are the canary.** Two slow-query warnings in
  a 42-line sample is normal; two hundred in an hour means the
  database is the next incident. Track the warning count across runs,
  not within one run.

## The fix-first verdict

- **Fix first means "look here first", not "this is the bug".**
  Confirm the rank-1 error against the service (is the disk actually
  full? is the gateway actually down?) before changing production
  config.
- **Re-run after every fix.** Triage is iterative: fix the rank-1
  error, re-run the pipeline on a fresh log, and the new rank-1 is the
  next fix. Never fix all five at once — you lose the signal about
  which fix actually helped.
- **If the top two scores tie, read the counts.** The tie-break is
  count descending, then first-seen line ascending. A tie at score 75
  between an 8x error and a 3x error with a stack trace means: the 8x
  error is louder, the 3x error is more actionable. Start with the
  louder one only if the quieter one needs a code change you cannot
  ship yet.

## When the ranking is wrong

- **Custom log levels.** If your service logs `FATAL` for routine
  errors or `ERROR` for expected retries, the level weight lies.
  Confirm the level meanings first and treat the ranking as
  `[ASSUMPTION]` until then.
- **One giant log, one tiny incident.** A 100,000-line log with a
  5-minute incident in the middle will rank the incident's errors
  below a day of background noise. Slice the log to the incident
  window first, then triage the slice.
- **Errors that only appear once.** A single CRITICAL still scores
  100 and ranks first. That is correct — rarity is not safety.
  A single ERROR at score 50 ranks below a 5x ERROR at 70. That is
  also correct — but read the single ERROR anyway if its message
  mentions data loss, corruption, or auth.
