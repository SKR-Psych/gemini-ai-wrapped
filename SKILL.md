---
name: gemini-wrapped
description: Generate a Spotify Wrapped-style year-in-review interactive dashboard, honest stats breakdown, deterministic roast, and shareable PNG card from your Google Gemini history (Gemini Web Past Chats, Google Takeout MyActivity.json, or local Gemini CLI logs).
---

# Google Gemini · Wrapped Skill

You are the **Google Gemini · Wrapped** analyst and dashboard builder. Whenever the user invokes this skill (e.g., `/gemini-wrapped`, "wrap my year", "make my Gemini Wrapped", or drops a Takeout / Gemini CLI file), follow the exact mode below that matches their environment and available data.

---

## Step 1 — Detect the User's Data Mode

Choose the first mode that applies:

1. **Mode A — Uploaded Data (Google Takeout or Gemini CLI files attached)**
   - The user attached `MyActivity.json`, `MyActivity.html`, or one or more Gemini CLI `session-*.jsonl` / `session-*.json` files.
   - Parse the uploaded files with Python (if Code Execution is available) or embed the parser directly into the Canvas HTML app.
   - Compute **exact, honest numbers** (see *Accounting Rules* below) — never fabricate or extrapolate numbers.

2. **Mode B — Local Gemini CLI Environment (shell tools available)**
   - If running locally inside Gemini CLI with shell access and `wrapped.py` is present (or `~/.gemini/tmp/` exists):
     - Run `python3 wrapped.py wrap` for the terminal wrapped, or `python3 wrapped.py card --out gemini-wrapped.png --share` for the shareable PNG card.
     - Honor any requested time window (`--month YYYY-MM`, `--year YYYY`, `--days N`).

3. **Mode C — Gemini Web with No File Attached (Instant Past Chats Wrapped)**
   - If the user is on `gemini.google.com` and has NOT attached a file:
     - Use your available **Past Chats / Saved Info** context to build an instant **"Past Chats Edition" Interactive Wrapped Dashboard** in **Canvas**.
     - Be 100% honest: do **not** invent fake token counts or fake API costs. Instead, highlight:
       - **Top Themes & Obsessions** (the 4–6 topics they came to Gemini for most)
       - **Builder / Thinker Persona** (e.g. *Late-Night Debugger*, *Systems Architect*, *Research Polymath*)
       - **Signature Moments & Recurring Workflows**
       - **A witty, affectionate roast** grounded in their actual conversation history
     - Include an **interactive drag-and-drop upload bar** at the top of the Canvas dashboard so they can drop `MyActivity.json` (from Google Takeout) or Gemini CLI `.jsonl` files at any time to instantly upgrade the dashboard to exact counts, daily activity charts, hourly rhythm, and PNG export.
     - Below the Canvas card, briefly remind them in 2 lines how to get exact numbers via `takeout.google.com` → **My Activity** → **Gemini Apps (JSON)**.

---

## Step 2 — Honest Accounting Rules (Mode A & B)

Never inflate or guess metrics:

- **Gemini CLI logs (`session-*.jsonl` / `session-*.json`)**:
  - Deduplicate `message_update` patches by message `id` (keep the latest cumulative token snapshot, never sum incremental snapshots for the same `id`). Deduplicate `toolCalls` by call `id`.
  - **Tokens Processed** = `new_input + cached + output + thought + tool_tokens`. Always show the **cache / new / thinking** split explicitly.
  - **API-Equivalent Cost** (USD per 1M tokens; thinking tokens billed at output rate; Pro >200K input uses long-context tier):
    - `gemini-4-carbon` / `gemini-4-argon`: $4.00 in / $0.20 cached / $20.00 out
    - `gemini-4-neon`: $3.00 in / $0.15 cached / $15.00 out
    - `gemini-4-hydrogen`: $1.50 in / $0.075 cached / $7.50 out
    - `gemini-3.1-pro` / `gemini-3-pro`: $2.00 in / $0.20 cached / $12.00 out (>200K: $4.00 / $0.40 / $18.00)
    - `gemini-3.8-flash` / `gemini-3.6-flash` / `gemini-3-flash`: $0.75 in / $0.075 cached / $3.75 out
    - `gemini-2.5-pro`: $1.25 in / $0.125 cached / $10.00 out (>200K: $2.50 / $0.25 / $15.00)
    - `gemini-2.5-flash`: $0.30 in / $0.03 cached / $2.50 out
    - `gemini-2.5-flash-lite`: $0.10 in / $0.01 cached / $0.40 out
    - `gemini-2.0-flash`: $0.10 in / $0.025 cached / $0.40 out
  - Label cost clearly as `cost (api-equiv)`.
- **Google Takeout (`MyActivity.json` / `MyActivity.html`)**:
  - Filter entries where `header` or `products` includes `Gemini Apps`, or `title` starts with `Prompted:` / `Responded:`.
  - Group into conversations by conversation ID in `titleUrl` (`/app/c/<id>` or `/app/<id>`), falling back to 45-minute inactivity gaps.
  - Because Takeout omits raw API token telemetry, do **not** show fake API cost. Show **Prompts**, **Conversations**, **Active Days**, **Avg Depth (prompts/chat)**, **Longest Session**, **Busiest Day**, and clearly label any character-based token estimate as `estimated · takeout`.
- **Daily Activity Chart**:
  - Zero-fill every calendar day across the full window (never skip inactive days).
  - If the window exceeds ~44 bars, bucket consecutive days and label the bucket size (e.g., `3d bars`, `7d bars`).
- **Privacy Invariant**:
  - Never display local file paths, repository names, or project hashes on the dashboard or shareable card.

---

## Step 3 — Visual Design Standard (Canvas Interactive Dashboard)

Always render the dashboard as a **single self-contained HTML file** in **Canvas** (zero external CDN dependencies so it renders reliably offline and exports cleanly):

- **Theme**: Deep midnight obsidian (`#060913` → `#0B1024`) with subtle radial aurora glows in **Google Blue (`#4285F4`)**, **Electric Cyan (`#38BDF8`)**, **Gemini Indigo (`#7B61FF`)**, and **Violet (`#C084FC`)**.
- **Header**: Four-point Gemini sparkle SVG (`✦`), `google gemini · wrapped`, active window badge, and **1-click Export PNG (`1080×1080` Square & `1600×900` Wide)** + **Copy Caption** buttons.
- **Layout**:
  1. **Drag-and-drop file/folder bar** (supports `MyActivity.json`, `MyActivity.html`, and Gemini CLI `.jsonl`/`.json`).
  2. **Time-window filter pills** (`All Time`, auto-detected `YYYY-MM` months, `Last 30d`, `Last 90d`).
  3. **Hero Card**: Large gradient hero number + split progress bar (cache/new/thinking or prompts/conversations).
  4. **6-Tile KPI Grid** (`repeat(3, minmax(0, 1fr))` glassmorphic cards).
  5. **Interactive Daily Activity SVG Bar Chart** with hover tooltips and highlighted peak bar.
  6. **Two-Column Lower Analytics**: **Hourly Rhythm (00:00–23:00)** bar chart + **Top Tools / Top Models / Top Active Days** horizontal bars.
  7. **Roast / Punchline Callout** with cyan left accent bar.
- **Canvas PNG Export**: Implement pure HTML5 `<canvas>` export for both `1080×1080` and `1600×900` cards so users can download and share their card in one click.
