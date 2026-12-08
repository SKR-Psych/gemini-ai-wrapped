#!/usr/bin/env python3
"""Generate deterministic synthetic Gemini CLI and Google Takeout fixtures.

Creates:
  - examples/runs/: 3 small deterministic sessions used by `wrapped.py selftest`
    (covering modern JSONL with message_update dedup, legacy monolithic JSON,
    thinking tokens, >200k long-context pricing, and multi-month windowing).
  - examples/sample-month/: 8 rich sessions spanning a month for `wrapped.py demo`
    and preview card generation.
  - examples/takeout-sample/MyActivity.json: synthetic Google Takeout Gemini Apps export.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for rec in records:
            f.write(json.dumps(rec, separators=(",", ":")) + "\n")


def write_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=2)
        f.write("\n")


def build_selftest_runs() -> None:
    """3 deterministic sessions for selftest.

    Session s1 (JSONL, 2026-06-29, gemini-2.5-flash):
      - msg-1 (user): prompt
      - msg-2 (gemini): 2 message_update records for same id -> deduped to final values!
        final tokens: input=1000, cached=4000, output=500, thought=300, tool=200 (total=6000)
        toolCalls: run_shell_command (tc1), read_file (tc2)
        content includes "Great question!"
    Session s2 (Legacy JSON, 2026-06-30, gemini-2.5-pro, 3h 15m duration):
      - msg-1 (user) at 09:00:00Z
      - msg-2 (gemini) at 12:15:00Z
        tokens: input=2000, cached=6000, output=1000, thought=500, tool=0 (total=9500)
        toolCalls: run_shell_command (tc3), run_shell_command (tc4)
        content includes "I'd be happy to help!"
    Session s3 (JSONL, 2026-07-02, gemini-2.5-flash):
      - msg-1 (user)
      - msg-2 (gemini):
        tokens: input=500, cached=1500, output=300, thought=200, tool=0 (total=2500)
        toolCalls: edit_file (tc5)

    Totals across all 3 sessions:
      - sessions: 3
      - total tokens: 6000 + 9500 + 2500 = 18000 (18.0K)
        new_input=3500, cached=11500, output=1800, thought=1000, tool=200
      - tool calls: 5 (run_shell_command x3, read_file x1, edit_file x1)
      - top tool: run_shell_command (3)
      - longest session: s2 (3h 15m = 11700s)
      - busiest day: 2026-06-30 (9500 tokens)
      - polite phrase hits: 2 ("Great question!" + "I'd be happy to help!")
      - --month 2026-07 windows strictly to s3 (2500 tokens, 1 session)
    """
    runs_dir = ROOT / "runs"

    # s1: JSONL with duplicate message_update patches for the same message id
    s1 = [
        {
            "type": "session_metadata",
            "sessionId": "s1-jsonl-dedup",
            "projectHash": "secret-alpha-repo",
            "model": "gemini-2.5-flash",
            "startTime": "2026-06-29T14:00:00Z",
            "lastUpdated": "2026-06-29T14:22:00Z",
            "kind": "chat",
        },
        {
            "type": "user",
            "id": "s1-m1",
            "timestamp": "2026-06-29T14:00:00Z",
            "content": [{"text": "Check the test suite and inspect config.py"}],
        },
        {
            "type": "gemini",
            "id": "s1-m2",
            "timestamp": "2026-06-29T14:05:00Z",
            "model": "gemini-2.5-flash",
            "content": [{"text": "Great question! Let me inspect config.py and run pytest."}],
            "toolCalls": [
                {"id": "tc1", "name": "run_shell_command", "arguments": {"command": "pytest"}},
            ],
            "tokens": {
                "input": 600,
                "cached": 2000,
                "output": 200,
                "thought": 100,
                "tool": 100,
                "total": 3000,
            },
        },
        # Cumulative update for s1-m2 (should replace, NOT add to, the earlier snapshot)
        {
            "type": "message_update",
            "id": "s1-m2",
            "timestamp": "2026-06-29T14:22:00Z",
            "toolCalls": [
                {"id": "tc1", "name": "run_shell_command", "arguments": {"command": "pytest"}},
                {"id": "tc2", "name": "read_file", "arguments": {"path": "config.py"}},
            ],
            "tokens": {
                "input": 1000,
                "cached": 4000,
                "output": 500,
                "thought": 300,
                "tool": 200,
                "total": 6000,
            },
        },
    ]
    write_jsonl(runs_dir / "session-s1.jsonl", s1)

    # s2: Legacy monolithic JSON, 3h 15m duration
    s2 = {
        "sessionId": "s2-legacy-json",
        "projectHash": "secret-beta-repo",
        "model": "gemini-2.5-pro",
        "startTime": "2026-06-30T09:00:00Z",
        "lastUpdated": "2026-06-30T12:15:00Z",
        "kind": "chat",
        "messages": [
            {
                "id": "s2-m1",
                "timestamp": "2026-06-30T09:00:00Z",
                "type": "user",
                "content": "Debug the async worker pool deadlock.",
            },
            {
                "id": "s2-m2",
                "timestamp": "2026-06-30T12:15:00Z",
                "type": "gemini",
                "model": "gemini-2.5-pro",
                "content": "I'd be happy to help! Found the lock inversion in worker.py.",
                "thoughts": [{"subject": "Trace locks", "description": "Checking mutex order"}],
                "toolCalls": [
                    {"id": "tc3", "name": "run_shell_command", "arguments": {"command": "python -m pytest"}},
                    {"id": "tc4", "name": "run_shell_command", "arguments": {"command": "git diff"}},
                ],
                "tokens": {
                    "input": 2000,
                    "cached": 6000,
                    "output": 1000,
                    "thought": 500,
                    "tool": 0,
                    "total": 9500,
                },
            },
        ],
    }
    write_json(runs_dir / "session-s2.json", s2)

    # s3: JSONL in July 2026 (tests --month 2026-07 filtering)
    s3 = [
        {
            "type": "session_metadata",
            "sessionId": "s3-july",
            "projectHash": "secret-alpha-repo",
            "model": "gemini-2.5-flash",
            "startTime": "2026-07-02T18:00:00Z",
            "lastUpdated": "2026-07-02T18:10:00Z",
            "kind": "chat",
        },
        {
            "type": "user",
            "id": "s3-m1",
            "timestamp": "2026-07-02T18:00:00Z",
            "content": "Update the README badges.",
        },
        {
            "type": "gemini",
            "id": "s3-m2",
            "timestamp": "2026-07-02T18:10:00Z",
            "model": "gemini-2.5-flash",
            "content": "Done! Updated the badge URLs.",
            "toolCalls": [
                {"id": "tc5", "name": "edit_file", "arguments": {"path": "README.md"}},
            ],
            "tokens": {
                "input": 500,
                "cached": 1500,
                "output": 300,
                "thought": 200,
                "tool": 0,
                "total": 2500,
            },
        },
    ]
    write_jsonl(runs_dir / "session-s3.jsonl", s3)


def build_sample_month() -> None:
    """8 rich synthetic sessions spanning July 2026 for demo & preview cards."""
    sample_dir = ROOT / "sample-month"

    sessions_spec = [
        # (filename, sid, project, model, start, end, turns)
        (
            "session-01.jsonl",
            "demo-01",
            "orbit-engine",
            "gemini-2.5-pro",
            "2026-07-02T09:15:00Z",
            "2026-07-02T11:40:00Z",
            [
                (
                    "2026-07-02T09:20:00Z",
                    "Great question! Let's map out the shader pipeline first.",
                    ["read_file", "read_file", "grep_search"],
                    {"input": 180_000, "cached": 3_400_000, "output": 42_000, "thought": 95_000, "tool": 18_000},
                ),
                (
                    "2026-07-02T11:40:00Z",
                    "Certainly! I've refactored the vertex buffer layout and verified the build.",
                    ["edit_file", "run_shell_command", "run_shell_command"],
                    {"input": 210_000, "cached": 4_100_000, "output": 58_000, "thought": 120_000, "tool": 22_000},
                ),
            ],
        ),
        (
            "session-02.jsonl",
            "demo-02",
            "orbit-engine",
            "gemini-2.5-flash",
            "2026-07-03T15:10:00Z",
            "2026-07-03T16:35:00Z",
            [
                (
                    "2026-07-03T15:45:00Z",
                    "I'd be happy to help! Let's trim the bundle size.",
                    ["run_shell_command", "read_file", "edit_file"],
                    {"input": 140_000, "cached": 2_800_000, "output": 36_000, "thought": 64_000, "tool": 12_000},
                ),
                (
                    "2026-07-03T16:35:00Z",
                    "You're right — tree-shaking dropped 180KB from the main chunk.",
                    ["run_shell_command"],
                    {"input": 95_000, "cached": 1_900_000, "output": 24_000, "thought": 45_000, "tool": 8_000},
                ),
            ],
        ),
        (
            "session-03.jsonl",
            "demo-03",
            "pulse-api",
            "gemini-2.5-pro",
            "2026-07-06T21:05:00Z",
            "2026-07-07T01:55:00Z",  # 4h 50m marathon!
            [
                (
                    "2026-07-06T22:10:00Z",
                    "Great question! The Postgres connection pool is exhausting under burst traffic.",
                    ["read_file", "grep_search", "run_shell_command", "run_shell_command"],
                    {"input": 420_000, "cached": 9_600_000, "output": 110_000, "thought": 280_000, "tool": 40_000},
                ),
                (
                    "2026-07-06T23:55:00Z",
                    "I'd be happy to help! Switching to bounded async pools with backoff.",
                    ["edit_file", "edit_file", "run_shell_command", "run_shell_command"],
                    {"input": 390_000, "cached": 10_400_000, "output": 135_000, "thought": 310_000, "tool": 45_000},
                ),
                (
                    "2026-07-07T01:55:00Z",
                    "All 142 load tests pass at p99 < 18ms.",
                    ["run_shell_command", "read_file"],
                    {"input": 220_000, "cached": 6_200_000, "output": 68_000, "thought": 140_000, "tool": 20_000},
                ),
            ],
        ),
        (
            "session-04.jsonl",
            "demo-04",
            "pulse-api",
            "gemini-2.5-flash",
            "2026-07-09T10:00:00Z",
            "2026-07-09T11:15:00Z",
            [
                (
                    "2026-07-09T10:30:00Z",
                    "Certainly! Here's a breakdown of the OpenAPI schema diff.",
                    ["read_file", "edit_file", "run_shell_command"],
                    {"input": 160_000, "cached": 3_100_000, "output": 48_000, "thought": 72_000, "tool": 14_000},
                ),
            ],
        ),
        (
            "session-05.jsonl",
            "demo-05",
            "orbit-engine",
            "gemini-3-pro",
            "2026-07-13T13:20:00Z",
            "2026-07-13T15:50:00Z",
            [
                (
                    "2026-07-13T14:15:00Z",
                    "Great question! Let's benchmark SIMD vs scalar across 1M vertices.",
                    ["read_file", "edit_file", "run_shell_command", "run_shell_command"],
                    {"input": 310_000, "cached": 7_400_000, "output": 92_000, "thought": 240_000, "tool": 31_000},
                ),
                (
                    "2026-07-13T15:50:00Z",
                    "I'd be happy to help! The AVX2 path is 3.8x faster.",
                    ["run_shell_command", "edit_file"],
                    {"input": 240_000, "cached": 5_800_000, "output": 74_000, "thought": 185_000, "tool": 24_000},
                ),
            ],
        ),
        (
            "session-06.jsonl",
            "demo-06",
            "notes-cli",
            "gemini-2.5-flash",
            "2026-07-17T19:00:00Z",
            "2026-07-17T20:10:00Z",
            [
                (
                    "2026-07-17T19:40:00Z",
                    "Certainly! Adding fuzzy search and keyboard navigation.",
                    ["read_file", "edit_file", "edit_file", "run_shell_command"],
                    {"input": 125_000, "cached": 2_400_000, "output": 41_000, "thought": 55_000, "tool": 11_000},
                ),
            ],
        ),
        (
            "session-07.jsonl",
            "demo-07",
            "pulse-api",
            "gemini-2.5-pro",
            "2026-07-21T08:45:00Z",
            "2026-07-21T11:30:00Z",
            [
                (
                    "2026-07-21T09:50:00Z",
                    "You're right — the webhook retry queue needs idempotency keys.",
                    ["grep_search", "read_file", "edit_file", "run_shell_command"],
                    {"input": 280_000, "cached": 6_900_000, "output": 88_000, "thought": 210_000, "tool": 28_000},
                ),
                (
                    "2026-07-21T11:30:00Z",
                    "Great question! Added Redis-backed dedup with 24h TTL.",
                    ["edit_file", "run_shell_command", "run_shell_command"],
                    {"input": 195_000, "cached": 4_700_000, "output": 62_000, "thought": 145_000, "tool": 19_000},
                ),
            ],
        ),
        (
            "session-08.jsonl",
            "demo-08",
            "orbit-engine",
            "gemini-3-flash",
            "2026-07-26T16:10:00Z",
            "2026-07-26T17:40:00Z",
            [
                (
                    "2026-07-26T16:55:00Z",
                    "I'd be happy to help! Writing the release changelog and smoke tests.",
                    ["read_file", "edit_file", "run_shell_command", "run_shell_command"],
                    {"input": 150_000, "cached": 3_600_000, "output": 52_000, "thought": 88_000, "tool": 16_000},
                ),
            ],
        ),
    ]

    for fname, sid, proj, model, start, end, turns in sessions_spec:
        recs: list[dict] = [
            {
                "type": "session_metadata",
                "sessionId": sid,
                "projectHash": proj,
                "model": model,
                "startTime": start,
                "lastUpdated": end,
                "kind": "chat",
            },
            {
                "type": "user",
                "id": f"{sid}-u0",
                "timestamp": start,
                "content": [{"text": f"Let's work on {proj}."}],
            },
        ]
        tc_idx = 0
        for i, (ts, text, tools, tok) in enumerate(turns, start=1):
            tcalls = []
            for tname in tools:
                tc_idx += 1
                tcalls.append({"id": f"{sid}-tc{tc_idx}", "name": tname, "arguments": {}})
            tok_full = dict(tok)
            tok_full["total"] = sum(tok.values())
            recs.append(
                {
                    "type": "gemini",
                    "id": f"{sid}-g{i}",
                    "timestamp": ts,
                    "model": model,
                    "content": [{"text": text}],
                    "toolCalls": tcalls,
                    "tokens": tok_full,
                }
            )
        write_jsonl(sample_dir / fname, recs)


def build_takeout_sample() -> None:
    """Synthetic Google Takeout Gemini Apps MyActivity.json fixture."""
    events = [
        {
            "header": "Gemini Apps",
            "title": "Prompted: Explain how B-trees balance on deletion with a concrete example.",
            "titleUrl": "https://gemini.google.com/app/c/conv001",
            "time": "2026-07-04T10:12:00.000Z",
            "products": ["Gemini Apps"],
        },
        {
            "header": "Gemini Apps",
            "title": "Prompted: Now write a clean Python implementation with unit tests.",
            "titleUrl": "https://gemini.google.com/app/c/conv001",
            "time": "2026-07-04T10:28:00.000Z",
            "products": ["Gemini Apps"],
        },
        {
            "header": "Gemini Apps",
            "title": "Prompted: Compare PostgreSQL JSONB indexing strategies for nested arrays.",
            "titleUrl": "https://gemini.google.com/app/c/conv002",
            "time": "2026-07-08T22:05:00.000Z",
            "products": ["Gemini Apps"],
        },
        {
            "header": "Gemini Apps",
            "title": "Prompted: Draft a concise RFC for migrating our job queue to Redis Streams.",
            "titleUrl": "https://gemini.google.com/app/c/conv003",
            "time": "2026-07-12T14:40:00.000Z",
            "products": ["Gemini Apps"],
        },
        {
            "header": "Gemini Apps",
            "title": "Prompted: Stress-test the failure modes if a consumer crashes mid-ack.",
            "titleUrl": "https://gemini.google.com/app/c/conv003",
            "time": "2026-07-12T15:18:00.000Z",
            "products": ["Gemini Apps"],
        },
    ]
    write_json(ROOT / "takeout-sample" / "MyActivity.json", events)


def main() -> None:
    build_selftest_runs()
    build_sample_month()
    build_takeout_sample()
    print("Generated synthetic fixtures in examples/runs, examples/sample-month, and examples/takeout-sample.")


if __name__ == "__main__":
    main()
