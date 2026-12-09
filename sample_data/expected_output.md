# Expected output — verified dry run

Command run:

```bash
python3 scripts/main_pipeline.py --input sample_data/sample_input.txt --output /tmp/log-triage.md --json /tmp/log-triage.json
```

Validator: `python3 scripts/validate_output.py --markdown /tmp/log-triage.md --json /tmp/log-triage.json` — `Validation passed: 0 errors`.

Sample data is fictional (invented service "orderdesk", fake IPs, fake request IDs). Real dry-run output follows verbatim:

# Log File Error Triage

Fictional sample data — no real service, customer, or production data. Local triage only; the input file was not modified and no data left the machine.

- Lines parsed: 42
- Error lines (ERROR/CRITICAL): 21
- Distinct errors: 5
- Warning lines: 8
- Unparsed lines: 0

## Top 5 errors — fix first

| Rank | Score | Level | Count | First line | Error (normalised signature) |
| --- | --- | --- | --- | --- | --- |
| 1 | 105 | CRITICAL | 2x | 19 | disk quota exceeded on /var/data full |
| 2 | 75 | ERROR | 8x | 6 | connection refused to payment-gateway at |
| 3 | 75 | ERROR | 3x | 12 | nullpointerexception in checkout handler |
| 4 | 70 | ERROR | 5x | 10 | timeout waiting for inventory-service after ms request |
| 5 | 60 | ERROR | 3x | 20 | invalid api key for webhook receiver hook- |

## Fix-first verdict

**Fix first: disk quota exceeded on /var/data full** — CRITICAL, 2 occurrences, first seen on line 19 (score 105).

First occurrence: `Disk quota exceeded on /var/data (98% full)`

## Per-error detail

### 1. disk quota exceeded on /var/data full (CRITICAL, score 105)

- **Occurrences:** 2 (lines 19–31)
- **Stack trace attached:** no
- **Example lines:** 19, 31
- **First occurrence:** `Disk quota exceeded on /var/data (98% full)`

### 2. connection refused to payment-gateway at (ERROR, score 75)

- **Occurrences:** 8 (lines 6–40)
- **Stack trace attached:** no
- **Example lines:** 6, 7, 9
- **First occurrence:** `Connection refused to payment-gateway at 10.4.2.18:8443`

### 3. nullpointerexception in checkout handler (ERROR, score 75)

- **Occurrences:** 3 (lines 12–35)
- **Stack trace attached:** yes
- **Example lines:** 12, 25, 35
- **First occurrence:** `NullPointerException in checkout handler`

### 4. timeout waiting for inventory-service after ms request (ERROR, score 70)

- **Occurrences:** 5 (lines 10–39)
- **Stack trace attached:** no
- **Example lines:** 10, 18, 24
- **First occurrence:** `Timeout waiting for inventory-service after 5000ms (request a1b2c3d4)`

### 5. invalid api key for webhook receiver hook- (ERROR, score 60)

- **Occurrences:** 3 (lines 20–37)
- **Stack trace attached:** no
- **Example lines:** 20, 29, 37
- **First occurrence:** `Invalid API key for webhook receiver hook-9912`

## Noise (not errors)

- Warning lines: 8 — warnings are counted, not triaged; promote a warning to the table only if it turns into an error on a later run.
- Unparsed lines: 0 — lines matching no known log format; check `references/failure_modes.md` if this number is high.
