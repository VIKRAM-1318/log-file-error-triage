#!/usr/bin/env python3
"""Validate the output of scripts/main_pipeline.py (stdlib only).

Checks:
  1. JSON file exists and parses, with the required top-level schema.
  2. The verdict names a real top-5 entry (fix_first matches rank 1).
  3. Top-5 is present, non-empty, ranked by score descending (ties by
     count descending, then first line ascending), and every entry has
     signature, level, count, score, first_line, last_line,
     has_stack_trace, example_lines, first_message (all non-empty /
     well-typed); level is ERROR or CRITICAL.
  4. Counts add up: error_lines == sum of counts in all_errors;
     distinct_errors == len(all_errors); top_5 == first 5 of all_errors.
  5. Scores are recomputed from level + frequency bonus (capped at 25)
     + stack-trace bonus (15) and match.
  6. The Markdown report exists, contains the top-5 table and the
     fix-first verdict, and mentions every top-5 signature and its
     first line.

Usage:
    python3 scripts/validate_output.py --markdown /tmp/log-triage.md --json /tmp/log-triage.json
Exit 0 on success (prints PASS lines); exit 1 on any failure.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

LEVEL_WEIGHT = {"CRITICAL": 100, "FATAL": 100, "ERROR": 50}
STACK_TRACE_BONUS = 15
FREQUENCY_BONUS_PER_EXTRA = 5
FREQUENCY_BONUS_CAP = 25
REQUIRED_FIELDS = ("signature", "level", "count", "score", "first_line",
                   "last_line", "has_stack_trace", "example_lines",
                   "first_message")


def fail(errors: list[str], msg: str) -> None:
    errors.append(msg)
    print(f"FAIL: {msg}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate log triage output.")
    parser.add_argument("--markdown", required=True, help="Markdown report from main_pipeline.py")
    parser.add_argument("--json", required=True, help="JSON report from main_pipeline.py")
    args = parser.parse_args(argv)

    errors: list[str] = []
    md_path, json_path = Path(args.markdown), Path(args.json)

    if not json_path.exists():
        fail(errors, f"JSON output not found: {json_path}")
        print(f"Validation failed: {len(errors)} error(s)")
        return 1
    if not md_path.exists():
        fail(errors, f"Markdown output not found: {md_path}")

    try:
        payload = json.loads(json_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        fail(errors, f"JSON output is not valid JSON: {exc}")
        print(f"Validation failed: {len(errors)} error(s)")
        return 1

    for key in ("lines_parsed", "error_lines", "distinct_errors",
                "warning_lines", "unparsed_lines", "top_5", "all_errors",
                "verdict"):
        if key not in payload:
            fail(errors, f"JSON missing top-level key: {key}")

    all_errors = payload.get("all_errors", [])
    top_5 = payload.get("top_5", [])
    if not isinstance(all_errors, list):
        fail(errors, "all_errors is not a list")
        all_errors = []
    if not isinstance(top_5, list):
        fail(errors, "top_5 is not a list")
        top_5 = []

    if not all_errors:
        fail(errors, "all_errors is empty — expected at least one error")
    if not top_5:
        fail(errors, "top_5 is empty — expected at least one ranked error")
    if top_5 != all_errors[:5]:
        fail(errors, "top_5 is not the first 5 entries of all_errors")
    if payload.get("distinct_errors") != len(all_errors):
        fail(errors, f"distinct_errors ({payload.get('distinct_errors')}) != len(all_errors) ({len(all_errors)})")
    if payload.get("error_lines") != sum(e.get("count", 0) for e in all_errors
                                          if isinstance(e, dict)):
        fail(errors, "error_lines does not equal the sum of counts in all_errors")

    for i, e in enumerate(all_errors, 1):
        if not isinstance(e, dict):
            fail(errors, f"error {i} is not an object")
            continue
        for field in REQUIRED_FIELDS:
            if field == "count":
                if not isinstance(e.get("count"), int) or e.get("count", 0) < 1:
                    fail(errors, f"error {i}: count must be a positive integer")
            elif field == "score":
                if not isinstance(e.get("score"), int) or e.get("score", 0) < 0:
                    fail(errors, f"error {i}: score must be a non-negative integer")
            elif field in ("first_line", "last_line"):
                if not isinstance(e.get(field), int) or e.get(field, 0) < 1:
                    fail(errors, f"error {i}: {field} must be a positive integer")
            elif field == "has_stack_trace":
                if not isinstance(e.get(field), bool):
                    fail(errors, f"error {i}: has_stack_trace must be a boolean")
            elif field == "example_lines":
                if not isinstance(e.get(field), list) or not e.get(field):
                    fail(errors, f"error {i}: example_lines must be a non-empty list")
            elif not str(e.get(field) or "").strip():
                fail(errors, f"error {i}: empty field {field}")
        if e.get("level") not in LEVEL_WEIGHT:
            fail(errors, f"error {i}: invalid level {e.get('level')!r}")
        if e.get("first_line", 0) > e.get("last_line", 0):
            fail(errors, f"error {i}: first_line after last_line")
        # Recompute the score.
        if isinstance(e.get("count"), int) and e.get("level") in LEVEL_WEIGHT:
            expected = LEVEL_WEIGHT[e["level"]] + min(
                (e["count"] - 1) * FREQUENCY_BONUS_PER_EXTRA,
                FREQUENCY_BONUS_CAP)
            if e.get("has_stack_trace"):
                expected += STACK_TRACE_BONUS
            if e.get("score") != expected:
                fail(errors, f"error {i}: score {e.get('score')} != recomputed {expected}")

    keys = [(-e.get("score", 0), -e.get("count", 0), e.get("first_line", 0))
            for e in all_errors if isinstance(e, dict)]
    if keys != sorted(keys):
        fail(errors, "all_errors is not in ranked order (score desc, count desc, first line asc)")

    verdict = payload.get("verdict", {})
    if isinstance(verdict, dict) and all_errors:
        if verdict.get("fix_first") != all_errors[0].get("signature"):
            fail(errors, "verdict fix_first does not match the rank-1 error")
        if verdict.get("score") != all_errors[0].get("score"):
            fail(errors, "verdict score does not match the rank-1 error")
        if verdict.get("first_line") != all_errors[0].get("first_line"):
            fail(errors, "verdict first_line does not match the rank-1 error")

    if md_path.exists():
        md = md_path.read_text(encoding="utf-8")
        if "| Rank | Score | Level | Count | First line |" not in md:
            fail(errors, "Markdown report is missing the top-5 triage table header")
        if "## Fix-first verdict" not in md:
            fail(errors, "Markdown report is missing the fix-first verdict section")
        for e in top_5:
            if isinstance(e, dict):
                if e.get("signature") not in md:
                    fail(errors, f"Markdown report does not mention signature {e.get('signature')!r}")
                if f"line {e.get('first_line')}" not in md and str(e.get("first_line")) not in md:
                    fail(errors, f"Markdown report does not mention first line {e.get('first_line')!r}")

    if errors:
        print(f"Validation failed: {len(errors)} error(s)")
        return 1

    print(f"PASS: schema OK ({len(all_errors)} distinct errors, top-5 present, all required fields)")
    print("PASS: top-5 matches the first 5 of all_errors and is in ranked order")
    print("PASS: counts add up (error_lines, distinct_errors, per-error counts)")
    print("PASS: score math verified for every error (level + frequency cap + stack bonus)")
    print("PASS: verdict names the rank-1 error with matching score and line")
    print("PASS: Markdown report contains the triage table, verdict, and every top-5 signature")
    print("Validation passed: 0 errors")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
