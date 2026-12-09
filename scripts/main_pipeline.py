#!/usr/bin/env python3
"""Log File Error Triage — script-first pipeline (stdlib only).

Reads a plain-text application log (common formats: ISO timestamp +
LEVEL + message, bracketed timestamps, or bare `LEVEL message`), groups
near-duplicate errors by normalised message signature, counts frequency,
scores each group by severity level, frequency, and stack-trace
presence, and emits a ranked top-5 triage table plus a single fix-first
verdict as Markdown (--output) and JSON (--json, default: <output
stem>.json).

Deterministic, runs entirely locally. Never executes anything from the
log: log lines are treated as data (regex matching only). The input file
is never modified.

Usage:
    python3 scripts/main_pipeline.py --input sample_data/sample_input.txt \
        --output /tmp/log-triage.md
    python3 scripts/main_pipeline.py --input sample_data/sample_input.txt \
        --output /tmp/log-triage.md --json /tmp/log-triage.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# A log line: optional timestamp (ISO or bracketed), a LEVEL token, message.
LINE_RE = re.compile(
    r"^\s*(?:\[?(?P<ts>\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?"
    r"(?:Z|[+-]\d{2}:?\d{2})?)\]?\s+)?"
    r"(?P<level>TRACE|DEBUG|INFO|WARN|WARNING|ERROR|CRITICAL|FATAL)\b"
    r"[:\s-]*(?P<msg>.*)$",
    re.IGNORECASE,
)

# Continuation lines of a multi-line stack trace: indented, or starting
# with a traceback frame marker. They attach to the previous error line.
CONTINUATION_RE = re.compile(
    r"^\s+(at\s+\S+|File\s+\".*\", line \d+|\S+Exception|\S+Error\b|"
    r"Caused by:|\.\.\. \d+ more|Traceback \(most recent call last\):)"
)

LEVEL_WEIGHT = {"CRITICAL": 100, "FATAL": 100, "ERROR": 50, "WARN": 20,
                "WARNING": 20, "INFO": 0, "DEBUG": 0, "TRACE": 0}
ERROR_LEVELS = {"CRITICAL", "FATAL", "ERROR"}
STACK_TRACE_BONUS = 15
FREQUENCY_BONUS_PER_EXTRA = 5
FREQUENCY_BONUS_CAP = 25
TOP_N = 5

# Tokens that vary run to run and must not split one error into many.
# Order matters: the hex-token pattern must run before the bare-digit
# pattern, or a request id like a1b2c3d4 would lose its digits first and
# leave a different residue per request.
NOISE_RE = re.compile(
    r"\b(?:\d{1,3}\.){3}\d{1,3}\b"                       # IPv4
    r"|\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"  # UUID
    r"|\b0x[0-9a-fA-F]+\b"                               # hex address
    r"|:\d{2,5}\b"                                       # :port
    r"|\b(?=[0-9a-f]*\d)[0-9a-f]{6,}\b"                  # hex-ish request id (has a digit)
    r"|\d+"                                              # any digit run (5000ms -> ms)
    r"|'(?:[^']*)'|\"(?:[^\"]*)\""                        # quoted values
)


def normalise(message: str) -> str:
    """Collapse a message to its signature: lowercase, strip variable
    tokens (IPs, UUIDs, ports, numbers, quoted values), collapse spaces."""
    sig = NOISE_RE.sub(" ", message.lower())
    sig = re.sub(r"[^a-z0-9 /._-]+", " ", sig)
    sig = re.sub(r"\s+", " ", sig).strip()
    return sig or "(empty message)"


def parse_log(path: Path) -> dict:
    """Parse the log into per-line records and grouped error signatures."""
    raw_lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    # Comment lines (starting with '#') are file labels, not log lines.
    raw_lines = [ln for ln in raw_lines if not ln.lstrip().startswith("#")]
    records: list[dict] = []
    groups: dict[str, dict] = {}
    order: list[str] = []
    unparsed = 0
    current_group: str | None = None

    for idx, line in enumerate(raw_lines, 1):
        if not line.strip():
            records.append({"line": idx, "level": "BLANK", "message": "",
                            "signature": None, "kind": "blank"})
            current_group = None
            continue
        m = LINE_RE.match(line)
        if m:
            level = m.group("level").upper()
            if level == "WARNING":
                level = "WARN"
            msg = m.group("msg").strip()
            sig = normalise(msg)
            rec = {"line": idx, "level": level, "message": msg,
                   "signature": sig, "kind": "entry"}
            records.append(rec)
            if level in ERROR_LEVELS:
                current_group = sig
                if sig not in groups:
                    groups[sig] = {
                        "signature": sig,
                        "level": level,
                        "count": 0,
                        "first_line": idx,
                        "last_line": idx,
                        "first_message": msg,
                        "has_stack_trace": False,
                        "example_lines": [],
                    }
                    order.append(sig)
                g = groups[sig]
                g["count"] += 1
                g["last_line"] = idx
                if level == "CRITICAL" and g["level"] != "CRITICAL":
                    g["level"] = "CRITICAL"
                if len(g["example_lines"]) < 3:
                    g["example_lines"].append(idx)
            else:
                current_group = None
        elif CONTINUATION_RE.match(line) and current_group is not None:
            records.append({"line": idx, "level": "CONTINUATION",
                            "message": line.strip(), "signature": current_group,
                            "kind": "continuation"})
            groups[current_group]["has_stack_trace"] = True
        else:
            unparsed += 1
            records.append({"line": idx, "level": "UNPARSED",
                            "message": line.strip(), "signature": None,
                            "kind": "unparsed"})
            current_group = None

    return {"lines": raw_lines, "records": records, "groups": groups,
            "order": order, "unparsed": unparsed}


def score(group: dict) -> int:
    """Severity score: level weight + frequency bonus (capped) + stack bonus."""
    freq = min((group["count"] - 1) * FREQUENCY_BONUS_PER_EXTRA,
               FREQUENCY_BONUS_CAP)
    stack = STACK_TRACE_BONUS if group["has_stack_trace"] else 0
    return LEVEL_WEIGHT[group["level"]] + freq + stack


def triage(parsed: dict) -> list[dict]:
    ranked = []
    for sig in parsed["order"]:
        g = parsed["groups"][sig]
        ranked.append({
            "signature": g["signature"],
            "level": g["level"],
            "count": g["count"],
            "score": score(g),
            "first_line": g["first_line"],
            "last_line": g["last_line"],
            "has_stack_trace": g["has_stack_trace"],
            "example_lines": g["example_lines"],
            "first_message": g["first_message"],
        })
    ranked.sort(key=lambda r: (-r["score"], -r["count"], r["first_line"]))
    return ranked


def render_markdown(total_lines: int, parsed: dict, ranked: list[dict]) -> str:
    error_lines = sum(g["count"] for g in parsed["groups"].values())
    warn_lines = sum(1 for r in parsed["records"] if r["level"] == "WARN")
    lines = [
        "# Log File Error Triage",
        "",
        "Fictional sample data — no real service, customer, or production "
        "data. Local triage only; the input file was not modified and no "
        "data left the machine.",
        "",
        f"- Lines parsed: {total_lines}",
        f"- Error lines (ERROR/CRITICAL): {error_lines}",
        f"- Distinct errors: {len(ranked)}",
        f"- Warning lines: {warn_lines}",
        f"- Unparsed lines: {parsed['unparsed']}",
        "",
        "## Top 5 errors — fix first",
        "",
        "| Rank | Score | Level | Count | First line | Error (normalised signature) |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for i, r in enumerate(ranked[:TOP_N], 1):
        lines.append(
            f"| {i} | {r['score']} | {r['level']} | {r['count']}x | "
            f"{r['first_line']} | {r['signature']} |"
        )
    lines += ["", "## Fix-first verdict", ""]
    top = ranked[0]
    lines.append(
        f"**Fix first: {top['signature']}** — {top['level']}, "
        f"{top['count']} occurrences, first seen on line {top['first_line']} "
        f"(score {top['score']})."
    )
    lines.append("")
    lines.append(f"First occurrence: `{top['first_message']}`")
    lines.append("")
    lines += ["## Per-error detail", ""]
    for i, r in enumerate(ranked[:TOP_N], 1):
        lines.append(
            f"### {i}. {r['signature']} ({r['level']}, score {r['score']})"
        )
        lines.append("")
        lines.append(f"- **Occurrences:** {r['count']} (lines "
                     f"{r['first_line']}–{r['last_line']})")
        lines.append(f"- **Stack trace attached:** "
                     f"{'yes' if r['has_stack_trace'] else 'no'}")
        lines.append(f"- **Example lines:** "
                     f"{', '.join(str(n) for n in r['example_lines'])}")
        lines.append(f"- **First occurrence:** `{r['first_message']}`")
        lines.append("")
    if len(ranked) > TOP_N:
        lines.append(f"## Beyond the top {TOP_N}")
        lines.append("")
        lines.append(f"{len(ranked) - TOP_N} further distinct error(s) "
                     "below the top-5 cut — see the JSON output for the full list.")
        lines.append("")
    lines.append("## Noise (not errors)")
    lines.append("")
    lines.append(f"- Warning lines: {warn_lines} — warnings are counted, "
                 "not triaged; promote a warning to the table only if it "
                 "turns into an error on a later run.")
    lines.append(f"- Unparsed lines: {parsed['unparsed']} — lines matching "
                 "no known log format; check `references/failure_modes.md` "
                 "if this number is high.")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Triage a log file: rank the errors that matter and name the fix-first line.")
    parser.add_argument("--input", required=True, help="Input log file to triage")
    parser.add_argument("--output", required=True, help="Output Markdown report path")
    parser.add_argument("--json", default=None, help="Output JSON path (default: <output stem>.json)")
    args = parser.parse_args(argv)

    in_path = Path(args.input)
    out_path = Path(args.output)
    json_path = Path(args.json) if args.json else out_path.with_suffix(".json")
    if not in_path.exists():
        print(f"error: input not found: {in_path}", file=sys.stderr)
        return 2

    parsed = parse_log(in_path)
    ranked = triage(parsed)
    total_lines = len(parsed["lines"])
    error_lines = sum(g["count"] for g in parsed["groups"].values())
    warn_lines = sum(1 for r in parsed["records"] if r["level"] == "WARN")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(render_markdown(total_lines, parsed, ranked), encoding="utf-8")
    payload = {
        "lines_parsed": total_lines,
        "error_lines": error_lines,
        "distinct_errors": len(ranked),
        "warning_lines": warn_lines,
        "unparsed_lines": parsed["unparsed"],
        "top_5": ranked[:TOP_N],
        "all_errors": ranked,
        "verdict": {
            "fix_first": ranked[0]["signature"] if ranked else None,
            "level": ranked[0]["level"] if ranked else None,
            "score": ranked[0]["score"] if ranked else None,
            "first_line": ranked[0]["first_line"] if ranked else None,
            "count": ranked[0]["count"] if ranked else None,
        },
    }
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print(f"Lines parsed: {total_lines}")
    print(f"Error lines: {error_lines}")
    print(f"Distinct errors: {len(ranked)}")
    print(f"Warning lines: {warn_lines}")
    print(f"Unparsed lines: {parsed['unparsed']}")
    for i, r in enumerate(ranked[:TOP_N], 1):
        print(f"{i}. [{r['level']}] {r['count']}x score {r['score']} — "
              f"line {r['first_line']}: {r['signature']}")
    if ranked:
        print(f"Fix first: {ranked[0]['signature']} "
              f"(line {ranked[0]['first_line']}, score {ranked[0]['score']})")
    print(f"Markdown: {out_path}")
    print(f"JSON: {json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
