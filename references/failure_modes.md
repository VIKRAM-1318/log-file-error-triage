# Failure modes — Log File Error Triage

Common traps when triaging real logs, and how to recover from each.

## 1. Multiline stack traces counted as separate errors

**Symptom:** distinct-errors count is far higher than the real error
count; the top-5 table is full of fragments like `at com.example...`
or `Caused by:`.

**Cause:** stack-trace continuation lines were not attached to the
error above them — usually because they are not indented, or they
start with a frame format the parser does not recognise.

**Recovery:** check the unparsed count and the raw lines around the
fragments. If the traces use a format the parser misses (e.g. no
indentation, `--->` markers), note it as `[ASSUMPTION]` and triage
the ERROR-level lines only; do not hand-count the fragments.

## 2. Rotated or truncated logs

**Symptom:** the log starts mid-error, or the first-seen line of the
rank-1 error is line 1 with no context before it.

**Cause:** log rotation cut the file, or the user pasted a slice of a
larger log.

**Recovery:** ask for the previous rotated file (e.g. `app.log.1`) or
a wider time window. Triage the slice you have, but flag the verdict
as `[ASSUMPTION]` — the real first occurrence may be in the missing
part.

## 3. Timestamp formats the parser does not recognise

**Symptom:** unparsed-lines count is high (more than ~10% of lines).

**Cause:** the log uses a format outside the parser's set — epoch
timestamps, `Dec 9 08:00:01` syslog style, or a custom prefix like
`[orderdesk]`.

**Recovery:** the parser still groups lines that carry a LEVEL token
even without a timestamp. If most lines are unparsed, slice a few
sample lines into the report and state the format gap explicitly;
do not invent a parser for the format on the spot.

## 4. Huge files (100k+ lines)

**Symptom:** the run is slow, or the top-5 table is dominated by
background noise from a whole day while the incident lasted minutes.

**Cause:** the whole file was triaged instead of the incident window.

**Recovery:** slice the log to the incident window first (e.g. with
`grep` on the timestamp range or `sed -n`), then triage the slice.
The script itself is linear-time and stdlib-only, so a large file is
a signal problem, not a performance problem.

## 5. Logs that contain secrets

**Symptom:** a first-occurrence message contains a token, API key,
password, or session cookie.

**Cause:** the application logs credentials (a bug in the app, not in
this skill).

**Recovery:** warn the user immediately, do not paste the raw line
anywhere else (no chat, no ticket, no screenshot), and recommend
redacting the log before sharing it. The report shows only the first
occurrence of each error — but that one line is enough to leak a
secret.

## 6. Single-line JSON logs

**Symptom:** every line is a JSON object; the parser reports most
lines as unparsed, or groups everything under one signature.

**Cause:** structured JSON logs (`{"level":"ERROR","msg":"..."}`)
do not match the plain-text line pattern.

**Recovery:** this skill triages plain-text logs. For JSON logs,
extract the `level` and `msg` fields into plain lines first (e.g.
with `jq -r '"\(.level) \(.msg)"'`), then run the pipeline on the
extracted file. Do not claim the JSON log was triaged directly.

## 7. The same error, different wording

**Symptom:** two rows in the table are clearly the same failure with
slightly different messages (`Connection refused` vs `Connection
reset by peer`).

**Cause:** normalisation strips variable tokens, not synonyms. Two
different wordings are two different signatures by design.

**Recovery:** read both rows together when presenting — note the
likely shared cause as `[ASSUMPTION]` and suggest fixing the
underlying dependency (the gateway, the database) rather than each
wording separately.
