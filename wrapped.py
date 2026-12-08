#!/usr/bin/env python3
"""gemini-ai-wrapped — Spotify Wrapped for Google Gemini.

Reads local Gemini CLI session logs (~/.gemini/tmp/*/chats/session-*.jsonl|json)
or Google Takeout Gemini Apps exports (MyActivity.json|html) and turns them into
an honest terminal summary and shareable HTML/PNG card.

Zero external Python dependencies. No API key. No network. Nothing leaves your machine.
"""

from __future__ import annotations

import argparse
import calendar
import datetime as dt
import html
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Iterable

VERSION = "1.0.0"
REPO_URL = "github.com/SKR-Psych/gemini-ai-wrapped"

# ---------------------------------------------------------------------------
# Gemini API Pricing (USD per 1M tokens)
# (input_le200k, cached_le200k, output_le200k, input_gt200k, cached_gt200k, output_gt200k)
# Note: Thinking tokens are billed at the output token rate per Gemini API pricing.
# ---------------------------------------------------------------------------
MODEL_PRICING: list[tuple[str, tuple[float, float, float, float, float, float]]] = [
    ("gemini-4-carbon", (4.00, 0.20, 20.00, 4.00, 0.20, 20.00)),
    ("gemini-4-argon", (4.00, 0.20, 20.00, 4.00, 0.20, 20.00)),
    ("gemini-4-neon", (3.00, 0.15, 15.00, 3.00, 0.15, 15.00)),
    ("gemini-4-hydrogen", (1.50, 0.075, 7.50, 1.50, 0.075, 7.50)),
    ("gemini-3.1-pro", (2.00, 0.20, 12.00, 4.00, 0.40, 18.00)),
    ("gemini-3-pro", (2.00, 0.20, 12.00, 4.00, 0.40, 18.00)),
    ("gemini-3.8-flash", (0.75, 0.075, 3.75, 0.75, 0.075, 3.75)),
    ("gemini-3.6-flash", (0.75, 0.075, 3.75, 0.75, 0.075, 3.75)),
    ("gemini-3-flash", (0.75, 0.075, 3.75, 0.75, 0.075, 3.75)),
    ("gemini-2.5-pro", (1.25, 0.125, 10.00, 2.50, 0.25, 15.00)),
    ("gemini-2.5-flash-lite", (0.10, 0.01, 0.40, 0.10, 0.01, 0.40)),
    ("gemini-2.5-flash", (0.30, 0.03, 2.50, 0.30, 0.03, 2.50)),
    ("gemini-2.0-flash-lite", (0.075, 0.01875, 0.30, 0.075, 0.01875, 0.30)),
    ("gemini-2.0-flash", (0.10, 0.025, 0.40, 0.10, 0.025, 0.40)),
    ("gemini-1.5-pro", (1.25, 0.3125, 5.00, 2.50, 0.625, 10.00)),
    ("gemini-1.5-flash", (0.075, 0.01875, 0.30, 0.15, 0.0375, 0.60)),
]
DEFAULT_PRICING = (1.25, 0.125, 10.00, 2.50, 0.25, 15.00)  # gemini-2.5-pro fallback

POLITE_PATTERNS = [
    re.compile(r"\bgreat question\b", re.IGNORECASE),
    re.compile(r"\bi['’]d be happy to help\b", re.IGNORECASE),
    re.compile(r"\bcertainly!\b", re.IGNORECASE),
    re.compile(r"\byou['’]re (?:absolutely )?right\b", re.IGNORECASE),
    re.compile(r"\bhere['’]s a breakdown\b", re.IGNORECASE),
]

# 5-row crisp block font for terminal hero metric
BLOCK_FONT: dict[str, list[str]] = {
    "0": [" ███ ", "█   █", "█   █", "█   █", " ███ "],
    "1": ["  █  ", " ██  ", "  █  ", "  █  ", "█████"],
    "2": ["████ ", "    █", " ███ ", "█    ", "█████"],
    "3": ["████ ", "    █", " ███ ", "    █", "████ "],
    "4": ["█   █", "█   █", "█████", "    █", "    █"],
    "5": ["█████", "█    ", "████ ", "    █", "████ "],
    "6": [" ███ ", "█    ", "████ ", "█   █", " ███ "],
    "7": ["█████", "    █", "   █ ", "  █  ", "  █  "],
    "8": [" ███ ", "█   █", " ███ ", "█   █", " ███ "],
    "9": [" ███ ", "█   █", " ████", "    █", " ███ "],
    ".": ["  ", "  ", "  ", "  ", "██"],
    ",": ["  ", "  ", "  ", " █", "█ "],
    "K": ["█   █", "█  █ ", "███  ", "█  █ ", "█   █"],
    "M": ["█   █", "██ ██", "█ █ █", "█   █", "█   █"],
    "B": ["████ ", "█   █", "████ ", "█   █", "████ "],
    "T": ["█████", "  █  ", "  █  ", "  █  ", "  █  "],
    " ": ["   ", "   ", "   ", "   ", "   "],
}


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------
@dataclass
class Turn:
    session_id: str
    project: str
    model: str
    timestamp: dt.datetime
    new_input: int = 0
    cached: int = 0
    output: int = 0
    thought: int = 0
    tool_tokens: int = 0
    tool_calls: list[str] = field(default_factory=list)
    polite_hits: int = 0
    is_user_prompt: bool = False
    estimated: bool = False

    @property
    def total_tokens(self) -> int:
        return self.new_input + self.cached + self.output + self.thought + self.tool_tokens

    @property
    def prompt_tokens(self) -> int:
        return self.new_input + self.cached


@dataclass
class SessionSpan:
    session_id: str
    project: str
    start: dt.datetime
    end: dt.datetime

    @property
    def duration_seconds(self) -> int:
        return max(0, int((self.end - self.start).total_seconds()))


@dataclass
class DailyBucket:
    start_date: dt.date
    end_date: dt.date
    tokens: int
    prompts: int
    span_days: int


@dataclass
class WrappedStats:
    source_kind: str  # "gemini-cli" | "takeout" | "mixed"
    window_label: str
    total_tokens: int
    new_input_tokens: int
    cached_tokens: int
    output_tokens: int
    thought_tokens: int
    tool_tokens: int
    estimated_tokens: bool
    cost_usd: float | None
    sessions: int
    turns: int
    prompts: int
    tool_calls: int
    top_tool: tuple[str, int] | None
    top_model: tuple[str, int] | None
    model_counts: dict[str, int]
    longest_session_sec: int
    longest_session_id: str | None
    busiest_day: dt.date | None
    busiest_day_tokens: int
    busiest_day_prompts: int
    active_days: int
    total_window_days: int
    first_date: dt.date | None
    last_date: dt.date | None
    daily_series: list[tuple[dt.date, int, int]]  # (date, tokens, prompts)
    polite_hits: int
    night_turns: int
    top_project: str | None  # ONLY exposed in local `wrap --json`, NEVER on card/terminal
    punchline: str


# ---------------------------------------------------------------------------
# Helpers: timestamps, pricing, formatting
# ---------------------------------------------------------------------------
def parse_iso_timestamp(raw: Any) -> dt.datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    s = raw.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        parsed = dt.datetime.fromisoformat(s)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc)
    except ValueError:
        return None


def pricing_for_model(model: str) -> tuple[float, float, float, float, float, float]:
    m = (model or "").lower().strip()
    if m.startswith("models/"):
        m = m[7:]
    for prefix, rates in MODEL_PRICING:
        if prefix in m:
            return rates
    return DEFAULT_PRICING


def compute_turn_cost(turn: Turn) -> float:
    if turn.estimated:
        return 0.0
    in_lo, ca_lo, out_lo, in_hi, ca_hi, out_hi = pricing_for_model(turn.model)
    high_ctx = turn.prompt_tokens > 200_000
    in_rate = in_hi if high_ctx else in_lo
    ca_rate = ca_hi if high_ctx else ca_lo
    out_rate = out_hi if high_ctx else out_lo
    # Gemini API bills thinking tokens at output rate; tool tokens at input rate
    cost = (
        (turn.new_input + turn.tool_tokens) * in_rate
        + turn.cached * ca_rate
        + (turn.output + turn.thought) * out_rate
    ) / 1_000_000.0
    return cost


def format_tokens(n: int) -> str:
    abs_n = abs(n)
    if abs_n >= 1_000_000_000_000:
        return f"{n / 1_000_000_000_000:.2f}T"
    if abs_n >= 1_000_000_000:
        val = n / 1_000_000_000
        return f"{val:.2f}B" if val < 10 else f"{val:.1f}B"
    if abs_n >= 1_000_000:
        val = n / 1_000_000
        return f"{val:.1f}M" if val < 100 else f"{val:.0f}M"
    if abs_n >= 1_000:
        val = n / 1_000
        return f"{val:.1f}K" if val < 100 else f"{val:.0f}K"
    return str(n)


def format_cost(usd: float | None) -> str:
    if usd is None:
        return "n/a"
    if usd >= 1000:
        return f"${usd:,.0f}"
    if usd >= 100:
        return f"${usd:,.1f}"
    if usd >= 1:
        return f"${usd:.2f}"
    if usd >= 0.01:
        return f"${usd:.3f}"
    if usd == 0:
        return "$0.00"
    return f"${usd:.5f}"


def format_duration(seconds: int) -> str:
    if seconds <= 0:
        return "<1m"
    mins = seconds // 60
    hours, rem_mins = divmod(mins, 60)
    if hours >= 24:
        days, rem_hours = divmod(hours, 24)
        return f"{days}d {rem_hours}h"
    if hours > 0:
        return f"{hours}h {rem_mins}m"
    if mins > 0:
        return f"{mins}m"
    return f"{seconds}s"


def format_short_date(d: dt.date | None) -> str:
    if d is None:
        return "—"
    month_abbr = calendar.month_abbr[d.month].lower()
    return f"{month_abbr} {d.day}"


def format_model_short(model: str) -> str:
    m = (model or "gemini").lower().strip()
    if m.startswith("models/"):
        m = m[7:]
    m = re.sub(r"-preview-\d+-\d+$", "", m)
    m = re.sub(r"-exp-\d+-\d+$", "", m)
    return m.replace("gemini-", "Gemini ").replace("-", " ").title()


def extract_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                txt = item.get("text")
                if isinstance(txt, str):
                    parts.append(txt)
        return "\n".join(parts)
    if isinstance(content, dict):
        txt = content.get("text")
        if isinstance(txt, str):
            return txt
    return ""


def count_polite_hits(text: str) -> int:
    if not text:
        return 0
    return sum(len(pat.findall(text)) for pat in POLITE_PATTERNS)


def reconcile_tokens(tok: dict[str, Any]) -> tuple[int, int, int, int, int]:
    """Return (new_input, cached, output, thought, tool_tokens) honestly."""
    raw_in = max(0, int(tok.get("input") or tok.get("promptTokenCount") or 0))
    cached = max(0, int(tok.get("cached") or tok.get("cachedContentTokenCount") or 0))
    output = max(0, int(tok.get("output") or tok.get("candidatesTokenCount") or 0))
    thought = max(
        0,
        int(tok.get("thought") or tok.get("thoughts") or tok.get("thoughtsTokenCount") or 0),
    )
    tool_tok = max(0, int(tok.get("tool") or tok.get("toolUsePromptTokenCount") or 0))
    total = int(tok.get("total") or tok.get("totalTokenCount") or 0)

    # Disambiguate whether `input` already includes `cached` (Gemini API convention)
    # vs `input` being uncached input tokens.
    if total > 0 and cached > 0:
        if raw_in + output + thought + tool_tok == total and cached <= raw_in:
            new_in = raw_in - cached
        elif raw_in + cached + output + thought + tool_tok == total:
            new_in = raw_in
        elif cached <= raw_in and abs((raw_in + output + thought + tool_tok) - total) < abs(
            (raw_in + cached + output + thought + tool_tok) - total
        ):
            new_in = raw_in - cached
        else:
            new_in = raw_in
    else:
        new_in = raw_in

    return new_in, cached, output, thought, tool_tok


# ---------------------------------------------------------------------------
# Parsers: Gemini CLI (JSONL & legacy JSON) + Google Takeout (JSON & HTML)
# ---------------------------------------------------------------------------
def _extract_tool_names(raw_calls: Any) -> list[tuple[str | None, str]]:
    out: list[tuple[str | None, str]] = []
    if not isinstance(raw_calls, list):
        return out
    for call in raw_calls:
        if isinstance(call, dict):
            name = call.get("name") or call.get("functionName")
            if isinstance(name, str) and name.strip():
                cid = call.get("id")
                out.append((str(cid) if cid is not None else None, name.strip()))
    return out


def parse_gemini_cli_jsonl(path: Path) -> tuple[list[Turn], list[SessionSpan]]:
    session_id = path.stem
    project = path.parent.parent.name if path.parent.name == "chats" else path.parent.name
    default_model = "gemini-2.5-pro"
    timestamps: list[dt.datetime] = []

    # Ordered message map keyed by message id so message_update patches dedup cleanly
    msg_order: list[str] = []
    messages: dict[str, dict[str, Any]] = {}
    auto_idx = 0

    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return [], []

    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(rec, dict):
            continue

        rtype = str(rec.get("type") or "").lower()
        if rtype == "session_metadata":
            session_id = str(rec.get("sessionId") or session_id)
            project = str(rec.get("projectHash") or rec.get("project") or project)
            if rec.get("model"):
                default_model = str(rec["model"])
            for k in ("startTime", "lastUpdated"):
                ts = parse_iso_timestamp(rec.get(k))
                if ts:
                    timestamps.append(ts)
            continue

        ts = parse_iso_timestamp(rec.get("timestamp"))
        if ts:
            timestamps.append(ts)

        mid = rec.get("id")
        if not mid:
            auto_idx += 1
            mid = f"_auto_{auto_idx}"
        else:
            mid = str(mid)

        if rtype == "message_update" and mid in messages:
            target = messages[mid]
            if rec.get("tokens"):
                target["tokens"] = rec["tokens"]
            if rec.get("toolCalls"):
                target["toolCalls"] = rec["toolCalls"]
            if rec.get("model"):
                target["model"] = rec["model"]
            if rec.get("content"):
                target["content"] = rec["content"]
            if ts:
                target["_ts"] = ts
            continue

        if mid not in messages:
            msg_order.append(mid)
            messages[mid] = dict(rec)
            messages[mid]["_ts"] = ts
        else:
            # Duplicate message id snapshot -> merge latest cumulative telemetry
            target = messages[mid]
            for k in ("tokens", "toolCalls", "model", "content", "type"):
                if rec.get(k) is not None:
                    target[k] = rec[k]
            if ts:
                target["_ts"] = ts

    return _materialize_cli_messages(session_id, project, default_model, msg_order, messages, timestamps)


def parse_gemini_cli_json(path: Path) -> tuple[list[Turn], list[SessionSpan]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, json.JSONDecodeError):
        return [], []

    if isinstance(data, list):
        # Might be a Google Takeout MyActivity.json!
        if any(
            isinstance(item, dict)
            and (
                "Gemini" in str(item.get("header", ""))
                or "Gemini Apps" in (item.get("products") or [])
                or str(item.get("title", "")).startswith("Prompted:")
            )
            for item in data[:20]
        ):
            return parse_takeout_json_items(data)
        return [], []

    if not isinstance(data, dict) or not isinstance(data.get("messages"), list):
        return [], []

    session_id = str(data.get("sessionId") or path.stem)
    project = str(
        data.get("projectHash")
        or data.get("project")
        or (path.parent.parent.name if path.parent.name == "chats" else path.parent.name)
    )
    default_model = str(data.get("model") or "gemini-2.5-pro")
    timestamps: list[dt.datetime] = []
    for k in ("startTime", "lastUpdated"):
        ts = parse_iso_timestamp(data.get(k))
        if ts:
            timestamps.append(ts)

    msg_order: list[str] = []
    messages: dict[str, dict[str, Any]] = {}
    for idx, rec in enumerate(data["messages"], start=1):
        if not isinstance(rec, dict):
            continue
        mid = str(rec.get("id") or f"_m_{idx}")
        ts = parse_iso_timestamp(rec.get("timestamp"))
        if ts:
            timestamps.append(ts)
        if mid not in messages:
            msg_order.append(mid)
            messages[mid] = dict(rec)
            messages[mid]["_ts"] = ts
        else:
            for k in ("tokens", "toolCalls", "model", "content", "type"):
                if rec.get(k) is not None:
                    messages[mid][k] = rec[k]
            if ts:
                messages[mid]["_ts"] = ts

    return _materialize_cli_messages(session_id, project, default_model, msg_order, messages, timestamps)


def _materialize_cli_messages(
    session_id: str,
    project: str,
    default_model: str,
    msg_order: list[str],
    messages: dict[str, dict[str, Any]],
    timestamps: list[dt.datetime],
) -> tuple[list[Turn], list[SessionSpan]]:
    turns: list[Turn] = []
    fallback_ts = min(timestamps) if timestamps else dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
    seen_tool_ids: set[str] = set()

    for mid in msg_order:
        rec = messages[mid]
        mtype = str(rec.get("type") or rec.get("role") or "").lower()
        ts = rec.get("_ts") or fallback_ts

        if mtype == "user":
            turns.append(
                Turn(
                    session_id=session_id,
                    project=project,
                    model=default_model,
                    timestamp=ts,
                    is_user_prompt=True,
                )
            )
            continue

        if mtype not in ("gemini", "model", "assistant"):
            continue

        model = str(rec.get("model") or default_model)
        tok = rec.get("tokens") or rec.get("usageMetadata") or {}
        new_in, cached, output, thought, tool_tok = (
            reconcile_tokens(tok) if isinstance(tok, dict) else (0, 0, 0, 0, 0)
        )

        tool_names: list[str] = []
        for cid, tname in _extract_tool_names(rec.get("toolCalls")):
            if cid is not None:
                if cid in seen_tool_ids:
                    continue
                seen_tool_ids.add(cid)
            tool_names.append(tname)

        text = extract_text(rec.get("content"))
        polite = count_polite_hits(text)

        turns.append(
            Turn(
                session_id=session_id,
                project=project,
                model=model,
                timestamp=ts,
                new_input=new_in,
                cached=cached,
                output=output,
                thought=thought,
                tool_tokens=tool_tok,
                tool_calls=tool_names,
                polite_hits=polite,
                is_user_prompt=False,
                estimated=False,
            )
        )

    spans: list[SessionSpan] = []
    if timestamps:
        spans.append(SessionSpan(session_id=session_id, project=project, start=min(timestamps), end=max(timestamps)))
    return turns, spans


def parse_takeout_json_items(items: list[Any]) -> tuple[list[Turn], list[SessionSpan]]:
    """Parse Google Takeout Gemini Apps MyActivity.json events."""
    events: list[tuple[dt.datetime, str, str, str]] = []  # (ts, conv_id, role, text)
    conv_re = re.compile(r"gemini\.google\.com/app/(?:c/)?([A-Za-z0-9_-]+)")

    for item in items:
        if not isinstance(item, dict):
            continue
        header = str(item.get("header") or "")
        products = item.get("products") or []
        title = str(item.get("title") or "")
        if "gemini" not in header.lower() and not any("gemini" in str(p).lower() for p in products):
            if not title.startswith("Prompted:"):
                continue

        ts = parse_iso_timestamp(item.get("time"))
        if not ts:
            continue

        url = str(item.get("titleUrl") or "")
        m = conv_re.search(url)
        conv_id = f"takeout-{m.group(1)}" if m else ""

        if title.startswith("Responded:"):
            role = "gemini"
            text = title[len("Responded:") :].strip()
        else:
            role = "user"
            text = title[len("Prompted:") :].strip() if title.startswith("Prompted:") else title.strip()
        events.append((ts, conv_id, role, text))

    return _materialize_takeout_events(events)


class _TakeoutHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.cells: list[str] = []
        self._in_cell = False
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "div":
            cls = dict(attrs).get("class") or ""
            if "content-cell" in cls:
                self._in_cell = True
                self._buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "div" and self._in_cell:
            self._in_cell = False
            self.cells.append(" ".join("".join(self._buf).split()))

    def handle_data(self, data: str) -> None:
        if self._in_cell:
            self._buf.append(data)


def parse_takeout_html(path: Path) -> tuple[list[Turn], list[SessionSpan]]:
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return [], []
    parser = _TakeoutHTMLParser()
    parser.feed(raw)
    events: list[tuple[dt.datetime, str, str, str]] = []
    date_re = re.compile(
        r"([A-Z][a-z]{2}\s+\d{1,2},\s+\d{4},\s+\d{1,2}:\d{2}:\d{2}\s*(?:AM|PM)?)"
    )
    for cell in parser.cells:
        if "Prompted" not in cell:
            continue
        m = date_re.search(cell)
        if not m:
            continue
        ts_str = m.group(1)
        ts = None
        for fmt in ("%b %d, %Y, %I:%M:%S %p", "%b %d, %Y, %H:%M:%S"):
            try:
                ts = dt.datetime.strptime(ts_str, fmt).replace(tzinfo=dt.timezone.utc)
                break
            except ValueError:
                continue
        if not ts:
            continue
        text = cell.split("Prompted", 1)[-1].lstrip(": ").strip()
        events.append((ts, "", "user", text))
    return _materialize_takeout_events(events)


def _materialize_takeout_events(
    events: list[tuple[dt.datetime, str, str, str]],
) -> tuple[list[Turn], list[SessionSpan]]:
    if not events:
        return [], []
    events.sort(key=lambda e: e[0])

    # Assign conversation IDs for events lacking titleUrl using 45-min inactivity gaps
    grouped: dict[str, list[dt.datetime]] = defaultdict(list)
    turns: list[Turn] = []
    auto_session_idx = 0
    last_auto_ts: dt.datetime | None = None
    cur_auto_id = ""

    for ts, conv_id, role, text in events:
        if not conv_id:
            if last_auto_ts is None or (ts - last_auto_ts).total_seconds() > 45 * 60:
                auto_session_idx += 1
                cur_auto_id = f"takeout-session-{auto_session_idx}"
            conv_id = cur_auto_id
            last_auto_ts = ts

        grouped[conv_id].append(ts)
        # Transparent rough estimate (~4 chars/token) since Takeout omits raw API token counts
        est_in = max(8, len(text) // 4) if role == "user" else 0
        est_out = max(16, len(text) // 4) if role == "gemini" else max(120, est_in * 3)
        turns.append(
            Turn(
                session_id=conv_id,
                project="gemini-apps-web",
                model="gemini-apps",
                timestamp=ts,
                new_input=est_in,
                output=est_out,
                polite_hits=count_polite_hits(text) if role == "gemini" else 0,
                is_user_prompt=(role == "user"),
                estimated=True,
            )
        )

    spans = [
        SessionSpan(session_id=sid, project="gemini-apps-web", start=min(tss), end=max(tss))
        for sid, tss in grouped.items()
    ]
    return turns, spans


# ---------------------------------------------------------------------------
# Discovery & Loading
# ---------------------------------------------------------------------------
def discover_profiles() -> list[dict[str, Any]]:
    """Discover local Gemini CLI config directories and session counts."""
    home = Path.home()
    candidates: list[tuple[str, Path]] = []

    env_dir = os.environ.get("GEMINI_CONFIG_DIR")
    if env_dir:
        candidates.append(("env ($GEMINI_CONFIG_DIR)", Path(env_dir).expanduser()))

    default_dir = home / ".gemini"
    if default_dir not in [c[1] for c in candidates]:
        candidates.append(("default (~/.gemini)", default_dir))

    # Additional ~/.gemini-* profiles
    try:
        for entry in sorted(home.iterdir()):
            if entry.is_dir() and entry.name.startswith(".gemini-"):
                candidates.append((entry.name, entry))
    except OSError:
        pass

    found: list[dict[str, Any]] = []
    for label, base in candidates:
        tmp_dir = base / "tmp"
        files = find_session_files(tmp_dir) if tmp_dir.is_dir() else []
        found.append(
            {
                "label": label,
                "path": str(tmp_dir),
                "exists": tmp_dir.is_dir(),
                "session_files": len(files),
            }
        )
    return found


SKIP_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    "antigravity-browser-profile",
    "Cache",
    "Code Cache",
    "GPUCache",
}


def find_session_files(root: Path) -> list[Path]:
    if root.is_file():
        return [root]
    if not root.exists():
        return []
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for fname in sorted(filenames):
            lname = fname.lower()
            if lname in ("settings.json", "projects.json", "oauth_creds.json", "manifest.json"):
                continue
            if lname.endswith(".jsonl") or lname.endswith(".json") or lname == "myactivity.html":
                files.append(Path(dirpath) / fname)
    return files


def load_source(path: Path) -> tuple[list[Turn], list[SessionSpan], str]:
    files = find_session_files(path)
    all_turns: list[Turn] = []
    all_spans: list[SessionSpan] = []
    saw_cli = False
    saw_takeout = False

    for f in files:
        lname = f.name.lower()
        if lname.endswith(".jsonl"):
            t, s = parse_gemini_cli_jsonl(f)
            if t or s:
                saw_cli = True
                all_turns.extend(t)
                all_spans.extend(s)
        elif lname.endswith(".json"):
            t, s = parse_gemini_cli_json(f)
            if t or s:
                if any(x.estimated for x in t):
                    saw_takeout = True
                else:
                    saw_cli = True
                all_turns.extend(t)
                all_spans.extend(s)
        elif lname.endswith(".html"):
            t, s = parse_takeout_html(f)
            if t or s:
                saw_takeout = True
                all_turns.extend(t)
                all_spans.extend(s)

    if saw_cli and saw_takeout:
        kind = "mixed"
    elif saw_takeout:
        kind = "takeout"
    else:
        kind = "gemini-cli"
    return all_turns, all_spans, kind


# ---------------------------------------------------------------------------
# Aggregation, Windowing & Punchline Engine
# ---------------------------------------------------------------------------
def parse_window(
    month: str | None = None,
    year: int | None = None,
    since: str | None = None,
    until: str | None = None,
    days: int | None = None,
) -> tuple[dt.date | None, dt.date | None, str]:
    if month:
        m = re.fullmatch(r"(\d{4})-(\d{2})", month.strip())
        if not m:
            raise ValueError(f"Invalid --month '{month}'. Expected YYYY-MM.")
        y, mo = int(m.group(1)), int(m.group(2))
        last_day = calendar.monthrange(y, mo)[1]
        start_d = dt.date(y, mo, 1)
        end_d = dt.date(y, mo, last_day)
        label = f"{calendar.month_abbr[mo].lower()} {y}"
        return start_d, end_d, label

    if year:
        return dt.date(year, 1, 1), dt.date(year, 12, 31), str(year)

    if days:
        end_d = dt.datetime.now(dt.timezone.utc).date()
        start_d = end_d - dt.timedelta(days=max(1, days) - 1)
        return start_d, end_d, f"last {days}d"

    start_d = dt.date.fromisoformat(since) if since else None
    end_d = dt.date.fromisoformat(until) if until else None
    if start_d and end_d:
        return start_d, end_d, f"{format_short_date(start_d)} – {format_short_date(end_d)}"
    if start_d:
        return start_d, None, f"since {format_short_date(start_d)}"
    if end_d:
        return None, end_d, f"until {format_short_date(end_d)}"
    return None, None, "all time"


def compute_stats(
    turns: list[Turn],
    spans: list[SessionSpan],
    source_kind: str,
    window_start: dt.date | None = None,
    window_end: dt.date | None = None,
    window_label: str = "all time",
) -> WrappedStats:
    # Filter turns into window
    filtered_turns: list[Turn] = []
    for t in turns:
        d = t.timestamp.date()
        if window_start and d < window_start:
            continue
        if window_end and d > window_end:
            continue
        filtered_turns.append(t)

    # Filter/clip session spans strictly to sessions active in the window
    active_sids = {t.session_id for t in filtered_turns}
    session_times: dict[str, list[dt.datetime]] = defaultdict(list)
    session_projects: dict[str, str] = {}
    for t in filtered_turns:
        session_times[t.session_id].append(t.timestamp)
        session_projects[t.session_id] = t.project

    # Incorporate span start/end when inside window
    for sp in spans:
        if sp.session_id not in active_sids:
            continue
        for ts in (sp.start, sp.end):
            d = ts.date()
            if (window_start is None or d >= window_start) and (window_end is None or d <= window_end):
                session_times[sp.session_id].append(ts)

    new_in = sum(t.new_input for t in filtered_turns)
    cached = sum(t.cached for t in filtered_turns)
    output = sum(t.output for t in filtered_turns)
    thought = sum(t.thought for t in filtered_turns)
    tool_tok = sum(t.tool_tokens for t in filtered_turns)
    total_tokens = new_in + cached + output + thought + tool_tok
    estimated_only = bool(filtered_turns) and all(t.estimated for t in filtered_turns)

    if estimated_only:
        cost_usd: float | None = None
    else:
        cost_usd = sum(compute_turn_cost(t) for t in filtered_turns if not t.estimated)

    prompts = sum(1 for t in filtered_turns if t.is_user_prompt)
    model_turns = [t for t in filtered_turns if not t.is_user_prompt or t.estimated]

    tool_counter: Counter[str] = Counter()
    model_counter: Counter[str] = Counter()
    project_tokens: Counter[str] = Counter()
    day_tokens: Counter[dt.date] = Counter()
    day_prompts: Counter[dt.date] = Counter()
    polite_hits = 0
    night_turns = 0

    for t in filtered_turns:
        d = t.timestamp.date()
        day_tokens[d] += t.total_tokens
        if t.is_user_prompt:
            day_prompts[d] += 1
        if t.project:
            project_tokens[t.project] += t.total_tokens
        if not t.is_user_prompt:
            model_counter[t.model] += 1
            for tc in t.tool_calls:
                tool_counter[tc] += 1
            polite_hits += t.polite_hits
        if t.timestamp.hour >= 22 or t.timestamp.hour < 5:
            night_turns += 1

    # Longest session
    longest_sec = 0
    longest_sid: str | None = None
    for sid, tss in session_times.items():
        dur = int((max(tss) - min(tss)).total_seconds()) if len(tss) >= 2 else 0
        if dur > longest_sec or (longest_sid is None and dur == 0):
            longest_sec = dur
            longest_sid = sid

    # Build full zero-filled daily series across the window
    all_dates = sorted(set(day_tokens.keys()) | set(day_prompts.keys()))
    if all_dates:
        first_d = window_start if (window_start and window_end) else all_dates[0]
        last_d = window_end if (window_start and window_end) else all_dates[-1]
        if first_d > all_dates[0]:
            first_d = all_dates[0]
        if last_d < all_dates[-1]:
            last_d = all_dates[-1]
        span_len = (last_d - first_d).days + 1
        daily_series = [
            (
                first_d + dt.timedelta(days=i),
                day_tokens.get(first_d + dt.timedelta(days=i), 0),
                day_prompts.get(first_d + dt.timedelta(days=i), 0),
            )
            for i in range(span_len)
        ]
    else:
        first_d = window_start
        last_d = window_end
        daily_series = []

    busiest_day: dt.date | None = None
    busiest_tok = 0
    busiest_pr = 0
    for d, tok, pr in daily_series:
        if (tok, pr) > (busiest_tok, busiest_pr):
            busiest_day = d
            busiest_tok = tok
            busiest_pr = pr

    top_tool = tool_counter.most_common(1)[0] if tool_counter else None
    top_model = model_counter.most_common(1)[0] if model_counter else None
    top_project = project_tokens.most_common(1)[0][0] if project_tokens else None

    stats = WrappedStats(
        source_kind=source_kind,
        window_label=window_label,
        total_tokens=total_tokens,
        new_input_tokens=new_in,
        cached_tokens=cached,
        output_tokens=output,
        thought_tokens=thought,
        tool_tokens=tool_tok,
        estimated_tokens=estimated_only,
        cost_usd=cost_usd,
        sessions=len(session_times),
        turns=len(model_turns),
        prompts=prompts,
        tool_calls=sum(tool_counter.values()),
        top_tool=top_tool,
        top_model=top_model,
        model_counts=dict(model_counter),
        longest_session_sec=longest_sec,
        longest_session_id=longest_sid,
        busiest_day=busiest_day,
        busiest_day_tokens=busiest_tok,
        busiest_day_prompts=busiest_pr,
        active_days=sum(1 for _, tok, pr in daily_series if tok > 0 or pr > 0),
        total_window_days=len(daily_series),
        first_date=first_d,
        last_date=last_d,
        daily_series=daily_series,
        polite_hits=polite_hits,
        night_turns=night_turns,
        top_project=top_project,
        punchline="",
    )
    stats.punchline = pick_punchline(stats)
    return stats


def pick_punchline(s: WrappedStats) -> str:
    """Ten ranked deterministic rules — no model, no network; your stats pick the roast."""
    if s.sessions == 0:
        return "zero sessions found in this window. gemini waited patiently in the terminal."

    out_total = s.output_tokens + s.thought_tokens
    thought_pct = (s.thought_tokens / out_total * 100.0) if out_total > 0 else 0.0
    cache_pct = (s.cached_tokens / s.total_tokens * 100.0) if s.total_tokens > 0 else 0.0
    night_pct = (s.night_turns / max(1, s.turns + s.prompts) * 100.0)

    # 1. Billion-token club
    if s.total_tokens >= 1_000_000_000:
        return (
            f"{format_tokens(s.total_tokens)} tokens through the context window. "
            f"a million-token window and you still found a way to fill it."
        )

    # 2. Polite-opener counter (signature Gemini hospitality)
    if s.polite_hits >= 10:
        sincere = max(1, s.polite_hits // 2)
        return (
            f'gemini opened with "great question" / "happy to help" {s.polite_hits} times. '
            f"it meant it maybe {sincere}."
        )

    # 3. Heavy thinking-token ratio
    if s.thought_tokens >= 500_000 and thought_pct >= 60.0:
        return (
            f"gemini spent {thought_pct:.0f}% of its output just thinking about your code "
            f"before typing a single word."
        )

    # 4. Marathon session (> 4 hours)
    if s.longest_session_sec >= 4 * 3600:
        return (
            f"your longest session was {format_duration(s.longest_session_sec)}. "
            f"even a 1M context window needs sleep."
        )

    # 5. Shell-tool addiction
    if s.top_tool and "shell" in s.top_tool[0].lower() and s.top_tool[1] >= 15:
        return (
            f"you ran {s.top_tool[0]} {s.top_tool[1]} times. "
            f"at this point gemini is the terminal."
        )

    # 6. High cache hit rate
    if s.cached_tokens > 0 and cache_pct >= 85.0:
        return (
            f"{cache_pct:.0f}% of your tokens were gemini re-reading the same codebase. "
            f"context caching earned its keep."
        )

    # 7. Late-night owl
    if night_pct >= 40.0 and s.night_turns >= 4:
        return (
            f"{night_pct:.0f}% of your activity happened after 10pm. "
            f"gemini never judges a 2am refactor."
        )

    # 8. Takeout web user
    if s.source_kind == "takeout":
        return (
            f"{s.prompts} prompts across {s.sessions} conversations. "
            f"google takeout kept the receipts."
        )

    # 9. Zero polite phrases — all business
    if s.polite_hits == 0 and s.turns >= 3:
        return (
            'gemini said "great question!" exactly 0 times. '
            "strictly business, zero small talk."
        )

    # 10. General stat-based fallback
    return (
        f"{s.sessions} sessions, {s.tool_calls} tool calls, and "
        f"{format_tokens(s.thought_tokens)} thinking tokens spent figuring out what you meant."
    )


def bucket_daily_series(
    daily_series: list[tuple[dt.date, int, int]], max_bars: int
) -> tuple[list[DailyBucket], int]:
    """Bucket daily series into <= max_bars bars while preserving the full window."""
    if not daily_series:
        return [], 1
    n = len(daily_series)
    span = max(1, math.ceil(n / max_bars))
    buckets: list[DailyBucket] = []
    for i in range(0, n, span):
        chunk = daily_series[i : i + span]
        buckets.append(
            DailyBucket(
                start_date=chunk[0][0],
                end_date=chunk[-1][0],
                tokens=sum(x[1] for x in chunk),
                prompts=sum(x[2] for x in chunk),
                span_days=len(chunk),
            )
        )
    return buckets, span


# ---------------------------------------------------------------------------
# Terminal Renderer (Gemini Blue / Indigo / Cyan / Violet ANSI)
# ---------------------------------------------------------------------------
def _ansi(code: str, text: str, use_color: bool) -> str:
    return f"\033[{code}m{text}\033[0m" if use_color else text


def _rgb(r: int, g: int, b: int, text: str, use_color: bool, bold: bool = False) -> str:
    if not use_color:
        return text
    prefix = "1;" if bold else ""
    return f"\033[{prefix}38;2;{r};{g};{b}m{text}\033[0m"


def render_block_hero(text: str, use_color: bool) -> list[str]:
    rows = [""] * 5
    for ch in text.upper():
        glyph = BLOCK_FONT.get(ch, BLOCK_FONT[" "])
        for i in range(5):
            rows[i] += glyph[i] + "  "
    # Gemini horizontal/vertical aurora gradient across the 5 rows
    palette = [
        (66, 133, 244),   # Google Blue
        (96, 165, 250),   # Sky Blue
        (123, 97, 255),   # Gemini Indigo
        (168, 85, 247),   # Violet
        (56, 189, 248),   # Electric Cyan
    ]
    return [_rgb(*palette[i], rows[i].rstrip(), use_color, bold=True) for i in range(5)]


def render_terminal(stats: WrappedStats, use_color: bool = True) -> str:
    lines: list[str] = []
    blue = lambda s: _rgb(66, 133, 244, s, use_color, bold=True)
    cyan = lambda s: _rgb(56, 189, 248, s, use_color, bold=True)
    violet = lambda s: _rgb(192, 132, 252, s, use_color, bold=True)
    indigo = lambda s: _rgb(129, 140, 248, s, use_color, bold=True)
    dim = lambda s: _rgb(148, 163, 184, s, use_color)
    bright = lambda s: _rgb(241, 245, 249, s, use_color, bold=True)

    # Header
    sparkles = f"{blue('✦')} {indigo('✦')} {cyan('✦')}"
    title = bright("google gemini · wrapped")
    badge = cyan(f"[ {stats.window_label} ]")
    lines.append("")
    lines.append(f"  {sparkles}   {title}     {badge}")
    lines.append(f"  {dim('─' * 60)}")
    lines.append("")

    # Hero metric
    hero_label = (
        "ESTIMATED TOKENS (TAKEOUT)" if stats.estimated_tokens else "TOKENS PROCESSED"
    )
    lines.append(f"  {dim(hero_label)}")
    hero_val = format_tokens(stats.total_tokens)
    for row in render_block_hero(hero_val, use_color):
        lines.append(f"  {row}")

    # Cache / Thinking split bar
    bar_w = 30
    if stats.total_tokens > 0 and not stats.estimated_tokens:
        cache_ratio = stats.cached_tokens / stats.total_tokens
        filled = max(0, min(bar_w, round(cache_ratio * bar_w)))
        bar = cyan("█" * filled) + dim("░" * (bar_w - filled))
        new_tok = stats.total_tokens - stats.cached_tokens
        detail = f"{format_tokens(stats.cached_tokens)} cache · {format_tokens(new_tok)} new"
        if stats.thought_tokens > 0:
            detail += f" · {format_tokens(stats.thought_tokens)} thought"
        lines.append(f"  {dim('cache included')}  [{bar}]  {dim(detail)}")
    elif stats.estimated_tokens:
        lines.append(
            f"  {dim('google takeout export · exact api token counts not included')}"
        )

    lines.append("")

    # Stat grid (2 rows x 3 cols)
    c1 = format_cost(stats.cost_usd) if not stats.estimated_tokens else f"{stats.prompts}"
    l1 = "cost (api-equiv)" if not stats.estimated_tokens else "prompts"

    c2 = str(stats.sessions)
    l2 = "sessions"

    if stats.estimated_tokens:
        c3 = str(stats.active_days)
        l3 = "active days"
    elif stats.tool_calls > 0:
        c3 = str(stats.tool_calls)
        l3 = "tool calls"
    else:
        c3 = format_tokens(stats.thought_tokens)
        l3 = "thinking tokens"

    if stats.estimated_tokens:
        avg_p = stats.prompts / max(1, stats.sessions)
        c4 = f"{avg_p:.1f} / chat"
        l4 = "avg depth"
    elif stats.top_tool:
        tname, tcnt = stats.top_tool
        short_tool = tname if len(tname) <= 13 else tname[:12] + "…"
        c4 = f"{short_tool} · {tcnt}"
        l4 = "top tool"
    elif stats.top_model:
        c4 = format_model_short(stats.top_model[0])
        l4 = "top model"
    else:
        c4 = "—"
        l4 = "top tool"

    c5 = format_duration(stats.longest_session_sec)
    l5 = "longest session"

    c6 = format_short_date(stats.busiest_day)
    l6 = "busiest day"

    def _pad(raw: str, styled: str, width: int) -> str:
        return styled + " " * max(1, width - len(raw))

    lines.append(f"  {_pad(c1, cyan(c1), 20)}{_pad(c2, bright(c2), 20)}{violet(c3)}")
    lines.append(f"  {_pad(l1, dim(l1), 20)}{_pad(l2, dim(l2), 20)}{dim(l3)}")
    lines.append("")
    lines.append(f"  {_pad(c4, indigo(c4), 20)}{_pad(c5, bright(c5), 20)}{cyan(c6)}")
    lines.append(f"  {_pad(l4, dim(l4), 20)}{_pad(l5, dim(l5), 20)}{dim(l6)}")
    lines.append("")

    # Daily activity sparkline
    buckets, span = bucket_daily_series(stats.daily_series, max_bars=48)
    spark_chars = "▁▂▃▄▅▆▇█"
    peak_val = max((b.tokens for b in buckets), default=0)
    peak_str = (
        f"peak · {format_short_date(stats.busiest_day)} · {format_tokens(stats.busiest_day_tokens)}"
        if stats.busiest_day
        else "no activity"
    )
    span_note = f" · {span}d bars" if span > 1 else ""
    lines.append(f"  {dim('DAILY ACTIVITY')}    {dim(peak_str + span_note)}")

    if buckets:
        spark_parts: list[str] = []
        for b in buckets:
            if b.tokens <= 0 or peak_val <= 0:
                spark_parts.append(dim("▁"))
            else:
                idx = min(7, max(1, int(round((b.tokens / peak_val) * 7))))
                ch = spark_chars[idx]
                if b.tokens == peak_val:
                    spark_parts.append(cyan(ch))
                elif idx >= 5:
                    spark_parts.append(violet(ch))
                else:
                    spark_parts.append(blue(ch))
        lines.append(f"  {''.join(spark_parts)}")
        lines.append(
            f"  {dim(format_short_date(stats.first_date) + '  to  ' + format_short_date(stats.last_date))}"
        )
    else:
        lines.append(f"  {dim('(no daily activity in window)')}")

    lines.append("")
    lines.append(f"  {cyan('›')} {bright(stats.punchline)}")
    lines.append("")
    lines.append(f"  {dim('run your own  ' + REPO_URL)}")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Share Card Renderer (Self-Contained HTML/CSS/SVG + Pure-Python PNG Cropper)
# ---------------------------------------------------------------------------
def build_card_html(stats: WrappedStats, fmt: str = "square") -> str:
    is_wide = fmt == "wide"
    width, height = (1600, 900) if is_wide else (1080, 1080)
    max_bars = 56 if is_wide else 38
    buckets, span = bucket_daily_series(stats.daily_series, max_bars=max_bars)

    # SVG bar chart
    chart_w = 1440 if is_wide else 920
    chart_h = 150 if is_wide else 165
    peak_val = max((b.tokens for b in buckets), default=1)
    peak_idx = max(range(len(buckets)), key=lambda i: buckets[i].tokens) if buckets else -1

    bar_svgs: list[str] = []
    if buckets:
        n = len(buckets)
        gap = max(3, min(8, int(chart_w / max(1, n) * 0.28)))
        bar_w = max(4.0, (chart_w - gap * (n - 1)) / n)
        for i, b in enumerate(buckets):
            x = i * (bar_w + gap)
            if b.tokens <= 0 or peak_val <= 0:
                bh = 4.0
                fill = "rgba(148,163,184,0.16)"
            else:
                bh = max(10.0, (b.tokens / peak_val) * (chart_h - 14))
                fill = "url(#peakGrad)" if i == peak_idx else "url(#barGrad)"
            y = chart_h - bh
            r = min(5.0, bar_w / 2.0)
            bar_svgs.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="{r:.1f}" fill="{fill}"/>'
            )

    svg_chart = (
        f'<svg viewBox="0 0 {chart_w} {chart_h}" width="100%" height="{chart_h}" xmlns="http://www.w3.org/2000/svg">'
        "<defs>"
        '<linearGradient id="barGrad" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0%" stop-color="#60A5FA"/>'
        '<stop offset="100%" stop-color="#6366F1" stop-opacity="0.45"/>'
        "</linearGradient>"
        '<linearGradient id="peakGrad" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0%" stop-color="#38BDF8"/>'
        '<stop offset="55%" stop-color="#A855F7"/>'
        '<stop offset="100%" stop-color="#4F46E5"/>'
        "</linearGradient>"
        "</defs>"
        + "".join(bar_svgs)
        + "</svg>"
    )

    # Sparse axis labels (start, peak, end)
    start_lbl = format_short_date(stats.first_date)
    end_lbl = format_short_date(stats.last_date)
    peak_lbl = (
        f"peak · {format_short_date(stats.busiest_day)} ({format_tokens(stats.busiest_day_tokens)})"
        if stats.busiest_day
        else ""
    )
    span_badge = f"{span}d bars" if span > 1 else "daily"

    # Cache bar
    cache_pct = (
        (stats.cached_tokens / stats.total_tokens * 100.0)
        if stats.total_tokens > 0 and not stats.estimated_tokens
        else 0.0
    )
    new_tok = max(0, stats.total_tokens - stats.cached_tokens)
    if stats.estimated_tokens:
        split_caption = "google takeout export · estimated tokens (raw api telemetry unavailable)"
    else:
        split_caption = (
            f"{format_tokens(stats.cached_tokens)} cache ({cache_pct:.0f}%) · "
            f"{format_tokens(new_tok)} new"
        )
        if stats.thought_tokens > 0:
            split_caption += f" · {format_tokens(stats.thought_tokens)} thinking"

    # 6 stat tiles (privacy-safe: NEVER includes project names or paths)
    tile1_val = format_cost(stats.cost_usd) if not stats.estimated_tokens else str(stats.prompts)
    tile1_lbl = "cost (api-equiv)" if not stats.estimated_tokens else "prompts"
    tile2_val = str(stats.sessions)
    tile2_lbl = "sessions"
    if stats.estimated_tokens:
        tile3_val = str(stats.active_days)
        tile3_lbl = "active days"
        tile4_val = f"{stats.prompts / max(1, stats.sessions):.1f} / chat"
        tile4_lbl = "avg depth"
    else:
        tile3_val = str(stats.tool_calls) if stats.tool_calls > 0 else format_tokens(stats.thought_tokens)
        tile3_lbl = "tool calls" if stats.tool_calls > 0 else "thinking tokens"
        if stats.top_tool:
            tname, tcnt = stats.top_tool
            tile4_val = f"{tname} × {tcnt}"
            tile4_lbl = "top tool"
        elif stats.top_model:
            tile4_val = format_model_short(stats.top_model[0])
            tile4_lbl = "top model"
        else:
            tile4_val = "—"
            tile4_lbl = "top tool"

    tile5_val = format_duration(stats.longest_session_sec)
    tile5_lbl = "longest session"
    tile6_val = format_short_date(stats.busiest_day)
    tile6_lbl = "busiest day"

    hero_label = "ESTIMATED TOKENS (TAKEOUT)" if stats.estimated_tokens else "TOKENS PROCESSED"
    hero_num = html.escape(format_tokens(stats.total_tokens))
    window_esc = html.escape(stats.window_label)
    punch_esc = html.escape(stats.punchline)

    sparkle_svg = (
        '<svg class="sparkle" viewBox="0 0 28 28" width="28" height="28" xmlns="http://www.w3.org/2000/svg">'
        "<defs>"
        '<linearGradient id="gemG" x1="0%" y1="0%" x2="100%" y2="100%">'
        '<stop offset="0%" stop-color="#38BDF8"/>'
        '<stop offset="50%" stop-color="#4285F4"/>'
        '<stop offset="100%" stop-color="#C084FC"/>'
        "</linearGradient>"
        "</defs>"
        '<path d="M14 1 C14.9 9.2 18.8 13.1 27 14 C18.8 14.9 14.9 18.8 14 27 '
        'C13.1 18.8 9.2 14.9 1 14 C9.2 13.1 13.1 9.2 14 1 Z" fill="url(#gemG)"/>'
        "</svg>"
    )

    grid_cols = "repeat(6, minmax(0, 1fr))" if is_wide else "repeat(3, minmax(0, 1fr))"
    hero_size = "116px" if is_wide else "132px"
    pad = "54px 72px" if is_wide else "62px 68px"
    stat_val_size = "25px" if is_wide else "30px"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Google Gemini · Wrapped ({window_esc})</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {width}px;
    height: {height}px;
    overflow: hidden;
    background: #060913;
    color: #F1F5F9;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, Helvetica, Arial, sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  .card {{
    position: relative;
    width: {width}px;
    height: {height}px;
    padding: {pad};
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    background:
      radial-gradient(62% 52% at 14% 8%, rgba(66, 133, 244, 0.24), transparent 68%),
      radial-gradient(50% 45% at 88% 14%, rgba(168, 85, 247, 0.22), transparent 65%),
      radial-gradient(55% 45% at 75% 92%, rgba(56, 189, 248, 0.16), transparent 68%),
      linear-gradient(155deg, #070B18 0%, #0B1024 55%, #070914 100%);
  }}
  .header {{
    display: flex;
    align-items: center;
    justify-content: space-between;
  }}
  .brand {{
    display: flex;
    align-items: center;
    gap: 14px;
    font-size: 22px;
    font-weight: 700;
    letter-spacing: -0.02em;
    color: #E2E8F0;
  }}
  .brand span.dot {{ color: #64748B; font-weight: 400; }}
  .badge {{
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 16px;
    font-weight: 600;
    color: #7DD3FC;
    background: rgba(56, 189, 248, 0.10);
    border: 1px solid rgba(56, 189, 248, 0.28);
    padding: 8px 16px;
    border-radius: 999px;
    letter-spacing: 0.04em;
  }}
  .hero {{
    margin-top: 6px;
  }}
  .eyebrow {{
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 14px;
    font-weight: 600;
    letter-spacing: 0.16em;
    color: #94A3B8;
    text-transform: uppercase;
    margin-bottom: 6px;
  }}
  .hero-num {{
    display: inline-block;
    font-size: {hero_size};
    font-weight: 800;
    line-height: 0.96;
    letter-spacing: -0.04em;
    background: linear-gradient(95deg, #F8FAFC 0%, #93C5FD 38%, #A5B4FC 70%, #E879F9 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
  }}
  .split-wrap {{
    margin-top: 18px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }}
  .split-track {{
    width: 100%;
    height: 10px;
    border-radius: 999px;
    background: rgba(148, 163, 184, 0.16);
    overflow: hidden;
  }}
  .split-fill {{
    height: 100%;
    width: {cache_pct:.1f}%;
    border-radius: 999px;
    background: linear-gradient(90deg, #4285F4 0%, #38BDF8 55%, #C084FC 100%);
  }}
  .split-caption {{
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 15px;
    color: #94A3B8;
  }}
  .stats {{
    display: grid;
    grid-template-columns: {grid_cols};
    gap: 16px;
  }}
  .stat {{
    background: rgba(15, 23, 42, 0.62);
    border: 1px solid rgba(148, 163, 184, 0.14);
    border-radius: 18px;
    padding: 20px 22px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }}
  .stat-val {{
    font-size: {stat_val_size};
    font-weight: 750;
    letter-spacing: -0.02em;
    color: #F8FAFC;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .stat-val.accent {{ color: #7DD3FC; }}
  .stat-lbl {{
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 13px;
    color: #94A3B8;
    letter-spacing: 0.04em;
  }}
  .chart-box {{
    background: rgba(15, 23, 42, 0.50);
    border: 1px solid rgba(148, 163, 184, 0.14);
    border-radius: 20px;
    padding: 20px 24px 16px;
  }}
  .chart-head {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 12px;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 13px;
    color: #94A3B8;
  }}
  .chart-head strong {{ color: #CBD5E1; letter-spacing: 0.12em; }}
  .chart-axis {{
    display: flex;
    justify-content: space-between;
    margin-top: 8px;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 13px;
    color: #64748B;
  }}
  .chart-axis .peak {{ color: #C084FC; }}
  .punchline {{
    border-left: 3px solid #38BDF8;
    padding: 4px 0 4px 18px;
    font-size: 21px;
    font-weight: 500;
    line-height: 1.38;
    color: #E2E8F0;
  }}
  .footer {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 13px;
    color: #64748B;
  }}
</style>
</head>
<body>
  <div class="card">
    <div class="header">
      <div class="brand">{sparkle_svg}<span>google gemini</span><span class="dot">·</span><span>wrapped</span></div>
      <div class="badge">{window_esc}</div>
    </div>

    <div class="hero">
      <div class="eyebrow">{hero_label}</div>
      <div class="hero-num">{hero_num}</div>
      <div class="split-wrap">
        <div class="split-track"><div class="split-fill"></div></div>
        <div class="split-caption">{html.escape(split_caption)}</div>
      </div>
    </div>

    <div class="stats">
      <div class="stat"><div class="stat-val accent">{html.escape(tile1_val)}</div><div class="stat-lbl">{html.escape(tile1_lbl)}</div></div>
      <div class="stat"><div class="stat-val">{html.escape(tile2_val)}</div><div class="stat-lbl">{html.escape(tile2_lbl)}</div></div>
      <div class="stat"><div class="stat-val">{html.escape(tile3_val)}</div><div class="stat-lbl">{html.escape(tile3_lbl)}</div></div>
      <div class="stat"><div class="stat-val">{html.escape(tile4_val)}</div><div class="stat-lbl">{html.escape(tile4_lbl)}</div></div>
      <div class="stat"><div class="stat-val">{html.escape(tile5_val)}</div><div class="stat-lbl">{html.escape(tile5_lbl)}</div></div>
      <div class="stat"><div class="stat-val accent">{html.escape(tile6_val)}</div><div class="stat-lbl">{html.escape(tile6_lbl)}</div></div>
    </div>

    <div class="chart-box">
      <div class="chart-head">
        <strong>DAILY ACTIVITY</strong>
        <span>{html.escape(span_badge)} · {stats.active_days}/{stats.total_window_days} active days</span>
      </div>
      {svg_chart}
      <div class="chart-axis">
        <span>{html.escape(start_lbl)}</span>
        <span class="peak">{html.escape(peak_lbl)}</span>
        <span>{html.escape(end_lbl)}</span>
      </div>
    </div>

    <div class="punchline">{punch_esc}</div>

    <div class="footer">
      <span>100% local · zero network · honest numbers</span>
      <span>{REPO_URL}</span>
    </div>
  </div>
</body>
</html>
"""


def find_chromium_binary() -> str | None:
    candidates = [
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
        shutil.which("chrome"),
        shutil.which("msedge"),
        shutil.which("brave"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    ]
    for c in candidates:
        if c and Path(c).is_file():
            return c
    return None


def crop_png_exact(png_bytes: bytes, target_w: int, target_h: int) -> bytes:
    """Pure-Python exact top-left PNG cropper (supports 8-bit RGB/RGBA PNGs, zero Pillow)."""
    if not png_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Not a valid PNG byte stream")

    pos = 8
    width = height = bit_depth = color_type = 0
    idat_chunks: list[bytes] = []

    while pos < len(png_bytes):
        length = struct.unpack(">I", png_bytes[pos : pos + 4])[0]
        ctype = png_bytes[pos + 4 : pos + 8]
        data = png_bytes[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(
                ">IIBBBBB", data
            )
            if bit_depth != 8 or color_type not in (2, 6) or interlace != 0:
                return png_bytes
        elif ctype == b"IDAT":
            idat_chunks.append(data)
        elif ctype == b"IEND":
            break

    if width == target_w and height == target_h:
        return png_bytes
    if target_w > width or target_h > height:
        return png_bytes

    bpp = 4 if color_type == 6 else 3
    stride = width * bpp
    raw = zlib.decompress(b"".join(idat_chunks))

    # Reconstruct scanlines (PNG filters 0..4)
    recon_rows: list[bytearray] = []
    idx = 0
    prev = bytearray(stride)
    for _ in range(target_h):
        ftype = raw[idx]
        idx += 1
        row = bytearray(raw[idx : idx + stride])
        idx += stride
        if ftype == 1:  # Sub
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif ftype == 2:  # Up
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif ftype == 3:  # Average
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:  # Paeth
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                row[i] = (row[i] + pr) & 0xFF
        recon_rows.append(row)
        prev = row

    # Re-encode cropped PNG with filter type 0
    cropped_raw = bytearray()
    crop_stride = target_w * bpp
    for row in recon_rows:
        cropped_raw.append(0)
        cropped_raw.extend(row[:crop_stride])

    def _chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", target_w, target_h, 8, color_type, 0, 0, 0)
    compressed = zlib.compress(bytes(cropped_raw), level=6)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", compressed) + _chunk(b"IEND", b"")


def render_card_to_file(stats: WrappedStats, out_path: Path, fmt: str = "square") -> Path:
    html_str = build_card_html(stats, fmt=fmt)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if out_path.suffix.lower() in (".html", ".htm"):
        out_path.write_text(html_str, encoding="utf-8")
        return out_path

    browser = find_chromium_binary()
    if not browser:
        fallback = out_path.with_suffix(".html")
        fallback.write_text(html_str, encoding="utf-8")
        print(
            f"Note: no Chromium/Chrome/Edge binary found for PNG screenshot; wrote self-contained HTML to {fallback}",
            file=sys.stderr,
        )
        return fallback

    target_w, target_h = (1600, 900) if fmt == "wide" else (1080, 1080)
    with tempfile.TemporaryDirectory(prefix="gemini-wrapped-") as td:
        tmp_html = Path(td) / "card.html"
        tmp_png = Path(td) / "card.png"
        tmp_html.write_text(html_str, encoding="utf-8")
        # Request slightly taller window so headless Chrome UI chrome never clips bottom
        cmd = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--force-device-scale-factor=1",
            f"--window-size={target_w},{target_h + 120}",
            f"--screenshot={tmp_png}",
            tmp_html.resolve().as_uri(),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if res.returncode != 0 or not tmp_png.is_file():
            # Fallback to legacy --headless flag
            cmd[1] = "--headless"
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if not tmp_png.is_file():
            fallback = out_path.with_suffix(".html")
            fallback.write_text(html_str, encoding="utf-8")
            print(
                f"Note: headless screenshot failed; wrote self-contained HTML to {fallback}",
                file=sys.stderr,
            )
            return fallback

        cropped = crop_png_exact(tmp_png.read_bytes(), target_w, target_h)
        out_path.write_bytes(cropped)
        return out_path


def build_share_captions(stats: WrappedStats) -> list[str]:
    tok = format_tokens(stats.total_tokens)
    cost_part = f" ({format_cost(stats.cost_usd)} api-equiv)" if stats.cost_usd is not None else ""
    win = stats.window_label
    return [
        (
            f"my google gemini wrapped ({win}): {tok} tokens processed{cost_part}, "
            f"{stats.sessions} sessions, longest run {format_duration(stats.longest_session_sec)}. "
            f"compare yours -> {REPO_URL}"
        ),
        (
            f"{tok} tokens through gemini in {win}. {stats.punchline} "
            f"run yours locally -> {REPO_URL}"
        ),
        (
            f"google gemini · wrapped [{win}] — {tok} tokens · {stats.sessions} sessions · "
            f"busiest day {format_short_date(stats.busiest_day)}. what are your numbers? {REPO_URL}"
        ),
    ]


def stats_to_json(stats: WrappedStats) -> dict[str, Any]:
    return {
        "source_kind": stats.source_kind,
        "window": stats.window_label,
        "tokens": {
            "total": stats.total_tokens,
            "new_input": stats.new_input_tokens,
            "cached": stats.cached_tokens,
            "output": stats.output_tokens,
            "thought": stats.thought_tokens,
            "tool": stats.tool_tokens,
            "estimated": stats.estimated_tokens,
        },
        "cost_usd_api_equiv": round(stats.cost_usd, 6) if stats.cost_usd is not None else None,
        "sessions": stats.sessions,
        "turns": stats.turns,
        "prompts": stats.prompts,
        "tool_calls": stats.tool_calls,
        "top_tool": {"name": stats.top_tool[0], "count": stats.top_tool[1]} if stats.top_tool else None,
        "top_model": {"name": stats.top_model[0], "turns": stats.top_model[1]} if stats.top_model else None,
        "longest_session_seconds": stats.longest_session_sec,
        "busiest_day": stats.busiest_day.isoformat() if stats.busiest_day else None,
        "busiest_day_tokens": stats.busiest_day_tokens,
        "active_days": stats.active_days,
        "total_window_days": stats.total_window_days,
        "polite_hits": stats.polite_hits,
        "top_project": stats.top_project,  # local JSON only
        "punchline": stats.punchline,
    }


# ---------------------------------------------------------------------------
# Self-Test Suite
# ---------------------------------------------------------------------------
def run_selftest() -> int:
    root = Path(__file__).resolve().parent
    runs_dir = root / "examples" / "runs"
    takeout_file = root / "examples" / "takeout-sample" / "MyActivity.json"
    if not runs_dir.is_dir():
        print("FAIL: examples/runs not found. Run `python examples/make_sample.py` first.")
        return 1

    # 1. All-time fixture verification (JSONL message_update dedup + legacy JSON)
    turns, spans, kind = load_source(runs_dir)
    assert kind == "gemini-cli", f"expected gemini-cli, got {kind}"
    st = compute_stats(turns, spans, kind)
    assert st.sessions == 3, f"expected 3 sessions, got {st.sessions}"
    assert st.total_tokens == 18_000, f"expected 18000 tokens, got {st.total_tokens}"
    assert st.cached_tokens == 11_500, f"expected 11500 cached, got {st.cached_tokens}"
    assert st.thought_tokens == 1_000, f"expected 1000 thought, got {st.thought_tokens}"
    assert st.tool_calls == 5, f"expected 5 tool calls, got {st.tool_calls}"
    assert st.top_tool == ("run_shell_command", 3), f"unexpected top_tool: {st.top_tool}"
    assert st.longest_session_sec == 11_700, f"expected 11700s (3h15m), got {st.longest_session_sec}"
    assert st.busiest_day == dt.date(2026, 6, 30), f"expected 2026-06-30, got {st.busiest_day}"
    assert st.polite_hits == 2, f"expected 2 polite hits, got {st.polite_hits}"
    assert st.top_project == "secret-beta-repo", f"unexpected top_project: {st.top_project}"

    # Verify honest API-equivalent cost:
    # s1 (2.5-flash): (1000+200)*0.30 + 4000*0.03 + (500+300)*2.50 = (360 + 120 + 2000)/1e6 = 0.00248
    # s2 (2.5-pro):   2000*1.25 + 6000*0.125 + (1000+500)*10.00   = (2500 + 750 + 15000)/1e6 = 0.01825
    # s3 (2.5-flash): 500*0.30 + 1500*0.03 + (300+200)*2.50       = (150 + 45 + 1250)/1e6 = 0.001445
    # total = 0.022175
    assert st.cost_usd is not None and abs(st.cost_usd - 0.022175) < 1e-9, f"cost mismatch: {st.cost_usd}"

    # 2. Month windowing (--month 2026-07 -> strictly s3)
    ws, we, wl = parse_window(month="2026-07")
    st_jul = compute_stats(turns, spans, kind, ws, we, wl)
    assert st_jul.sessions == 1 and st_jul.total_tokens == 2_500, f"month filter failed: {st_jul}"
    assert st_jul.total_window_days == 31, f"expected 31 zero-filled days in July, got {st_jul.total_window_days}"

    # 3. Chart zero-filling & bucketing
    buckets, span = bucket_daily_series(st_jul.daily_series, max_bars=10)
    assert len(buckets) <= 10 and span == 4, f"bucketing failed: len={len(buckets)}, span={span}"

    # 4. Privacy invariant: project names NEVER leak to terminal or HTML card
    term_out = render_terminal(st, use_color=False)
    card_html = build_card_html(st, fmt="square")
    for secret in ("secret-alpha-repo", "secret-beta-repo"):
        assert secret not in term_out, f"privacy leak in terminal: {secret}"
        assert secret not in card_html, f"privacy leak in card html: {secret}"

    # 5. Takeout parser verification
    if takeout_file.is_file():
        t_turns, t_spans, t_kind = load_source(takeout_file)
        assert t_kind == "takeout", f"expected takeout, got {t_kind}"
        t_st = compute_stats(t_turns, t_spans, t_kind)
        assert t_st.sessions == 3 and t_st.prompts == 5 and t_st.cost_usd is None

    # 6. Captions + HTML output + pure-Python PNG cropper
    caps = build_share_captions(st)
    assert len(caps) == 3 and all(REPO_URL in c for c in caps)

    with tempfile.TemporaryDirectory() as td:
        hpath = Path(td) / "out.html"
        written = render_card_to_file(st, hpath, fmt="square")
        assert written == hpath and "<svg" in hpath.read_text(encoding="utf-8")

    # Test pure-Python PNG cropper on a synthetic 20x16 RGBA PNG -> crop to 12x10
    w, h = 20, 16
    raw_rows = b"".join(b"\x00" + (b"\x42\x85\xf4\xff" * w) for _ in range(h))
    def _mkchunk(ct: bytes, d: bytes) -> bytes:
        return struct.pack(">I", len(d)) + ct + d + struct.pack(">I", zlib.crc32(ct + d) & 0xFFFFFFFF)
    synth_png = (
        b"\x89PNG\r\n\x1a\n"
        + _mkchunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
        + _mkchunk(b"IDAT", zlib.compress(raw_rows))
        + _mkchunk(b"IEND", b"")
    )
    cropped = crop_png_exact(synth_png, 12, 10)
    cw, ch = struct.unpack(">II", cropped[16:24])
    assert (cw, ch) == (12, 10), f"PNG cropper failed: got {(cw, ch)}"

    print(
        f"PASS: 3 fixture sessions, deterministic. total {format_tokens(st.total_tokens)} tokens "
        f"(incl cache + thinking) / {format_cost(st.cost_usd)} (message_update-deduped, cache priced); "
        f"top tool {st.top_tool[0]} x{st.top_tool[1]}; longest session 3h 15m; "
        f"busiest day jun 30; --month 2026-07 windows to s3 (31 zero-filled days); "
        f"takeout parser ok; chart bucketing ok; privacy invariant holds; "
        f"captions ok; html writer ok; png cropper exact."
    )
    return 0


# ---------------------------------------------------------------------------
# Interactive Mode & CLI Entrypoint
# ---------------------------------------------------------------------------
def resolve_default_source(dir_arg: str | None, takeout_arg: str | None) -> Path | None:
    if takeout_arg:
        return Path(takeout_arg).expanduser()
    if dir_arg:
        return Path(dir_arg).expanduser()
    profiles = discover_profiles()
    for p in profiles:
        if p["session_files"] > 0:
            return Path(p["path"])
    return None


def interactive_wizard() -> int:
    root = Path(__file__).resolve().parent
    profiles = discover_profiles()
    options: list[tuple[str, Path]] = []
    for p in profiles:
        if p["session_files"] > 0:
            options.append((f"{p['label']} ({p['session_files']} files)", Path(p["path"])))
    sample_dir = root / "examples" / "sample-month"
    if sample_dir.is_dir():
        options.append(("demo · bundled synthetic Gemini CLI month", sample_dir))
    takeout_sample = root / "examples" / "takeout-sample" / "MyActivity.json"
    if takeout_sample.is_file():
        options.append(("demo · bundled synthetic Google Takeout export", takeout_sample))

    print("\n  ✦ google gemini · wrapped — interactive setup\n")
    for idx, (lbl, _) in enumerate(options, start=1):
        print(f"  [{idx}] {lbl}")
    print(f"  [{len(options) + 1}] custom path (Gemini CLI folder or Takeout MyActivity.json)")

    choice_raw = input(f"\n  Pick a source [1]: ").strip() or "1"
    try:
        choice = int(choice_raw)
    except ValueError:
        choice = 1

    if 1 <= choice <= len(options):
        src_path = options[choice - 1][1]
    else:
        custom = input("  Enter path: ").strip().strip('"').strip("'")
        src_path = Path(custom).expanduser()

    win_raw = input("  Window — 'all', 'YYYY-MM' (e.g. 2026-07), or '30d' [all]: ").strip() or "all"
    month = win_raw if re.fullmatch(r"\d{4}-\d{2}", win_raw) else None
    days = int(win_raw[:-1]) if re.fullmatch(r"\d+d", win_raw) else None
    ws, we, wl = parse_window(month=month, days=days)

    fmt_raw = input("  Output — 'terminal', 'square' (PNG/HTML), or 'wide' [terminal]: ").strip().lower() or "terminal"

    turns, spans, kind = load_source(src_path)
    stats = compute_stats(turns, spans, kind, ws, we, wl)

    if fmt_raw in ("square", "wide"):
        out_name = f"gemini-wrapped-{fmt_raw}.png"
        written = render_card_to_file(stats, Path(out_name), fmt=fmt_raw)
        print(f"\n  Saved card -> {written.resolve()}\n")
    else:
        use_color = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
        print(render_terminal(stats, use_color=use_color))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="wrapped.py",
        description="Spotify Wrapped for Google Gemini (Gemini CLI + Google Takeout). 100% local.",
    )
    p.add_argument("--version", action="version", version=f"gemini-ai-wrapped {VERSION}")
    sub = p.add_subparsers(dest="command")

    def _add_common(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--dir", help="Path to Gemini CLI chats/tmp directory or session file")
        sp.add_argument("--takeout", help="Path to Google Takeout MyActivity.json or MyActivity.html")
        sp.add_argument("--month", help="Filter to a single month (YYYY-MM)")
        sp.add_argument("--year", type=int, help="Filter to a single year (YYYY)")
        sp.add_argument("--since", help="Filter start date (YYYY-MM-DD)")
        sp.add_argument("--until", help="Filter end date (YYYY-MM-DD)")
        sp.add_argument("--days", type=int, help="Filter to the last N days")

    p_wrap = sub.add_parser("wrap", help="Render the terminal wrapped summary")
    _add_common(p_wrap)
    p_wrap.add_argument("--json", action="store_true", help="Output structured JSON (local only)")
    p_wrap.add_argument("--plain", action="store_true", help="Disable ANSI colors")

    p_card = sub.add_parser("card", help="Generate a shareable PNG or HTML wrapped card")
    _add_common(p_card)
    p_card.add_argument("--format", choices=["square", "wide"], default="square", help="Card aspect ratio")
    p_card.add_argument("--out", default="gemini-wrapped.png", help="Output .png or .html path")
    p_card.add_argument("--share", action="store_true", help="Print ready-to-paste social captions")

    sub.add_parser("profiles", help="List discovered local Gemini CLI profiles")

    p_demo = sub.add_parser("demo", help="Run on bundled synthetic fixtures")
    p_demo.add_argument("--takeout", action="store_true", help="Demo the Google Takeout fixture instead")
    p_demo.add_argument("--card", choices=["square", "wide"], help="Also write a demo card")
    p_demo.add_argument("--out", help="Output path when using --card")

    sub.add_parser("selftest", help="Verify all calculations, dedup, privacy, and renderers")
    return p


def main(argv: list[str] | None = None) -> int:
    # Ensure UTF-8 output on Windows consoles
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        return interactive_wizard()

    if args.command == "selftest":
        return run_selftest()

    if args.command == "profiles":
        profiles = discover_profiles()
        print("\n  Discovered Gemini CLI profiles:\n")
        for p in profiles:
            status = f"{p['session_files']} session file(s)" if p["exists"] else "not found"
            print(f"  • {p['label']:<26} {p['path']}  ({status})")
        print("\n  Tip: You can also pass `--takeout path/to/MyActivity.json` for Gemini web/mobile history.\n")
        return 0

    if args.command == "demo":
        root = Path(__file__).resolve().parent
        src = (
            root / "examples" / "takeout-sample" / "MyActivity.json"
            if args.takeout
            else root / "examples" / "sample-month"
        )
        turns, spans, kind = load_source(src)
        stats = compute_stats(turns, spans, kind, window_label="jul 2026 · demo")
        use_color = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
        print(render_terminal(stats, use_color=use_color))
        if args.card:
            out_p = Path(args.out or f"gemini-wrapped-demo-{args.card}.png")
            written = render_card_to_file(stats, out_p, fmt=args.card)
            print(f"  Saved demo card -> {written.resolve()}\n")
        return 0

    # wrap or card
    src_path = resolve_default_source(args.dir, args.takeout)
    if src_path is None or not src_path.exists():
        print(
            "No local Gemini CLI sessions found (~/.gemini/tmp).\n"
            "Try:\n"
            "  python wrapped.py demo\n"
            "  python wrapped.py wrap --dir /path/to/.gemini/tmp\n"
            "  python wrapped.py wrap --takeout /path/to/MyActivity.json",
            file=sys.stderr,
        )
        return 1

    ws, we, wl = parse_window(
        month=args.month,
        year=args.year,
        since=args.since,
        until=args.until,
        days=args.days,
    )
    turns, spans, kind = load_source(src_path)
    stats = compute_stats(turns, spans, kind, ws, we, wl)

    if args.command == "wrap":
        if args.json:
            print(json.dumps(stats_to_json(stats), indent=2))
            return 0
        use_color = (not args.plain) and sys.stdout.isatty() and not os.environ.get("NO_COLOR")
        print(render_terminal(stats, use_color=use_color))
        return 0

    if args.command == "card":
        written = render_card_to_file(stats, Path(args.out), fmt=args.format)
        print(f"Saved {args.format} card -> {written.resolve()}")
        if args.share:
            print("\nReady-to-paste captions:\n")
            for idx, cap in enumerate(build_share_captions(stats), start=1):
                print(f"  {idx}. {cap}\n")
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
