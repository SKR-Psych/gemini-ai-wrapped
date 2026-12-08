# google gemini · wrapped

Spotify Wrapped, for your Google Gemini history.

One command reads the **Gemini CLI** session logs already sitting on your disk (`~/.gemini/tmp/*/chats/`) — or a **Google Takeout** export of your **Gemini Apps** web/mobile history — and turns them into a terminal summary and a shareable card: tokens processed (including cache & thinking tokens), honest API-equivalent cost, daily activity, top tool, longest session, and a deterministic roast generated from your own numbers.

**No API key. No network. No external Python dependencies. Nothing leaves your machine.**

![Google Gemini Wrapped share card](assets/wrapped-square.png)

*(Rendered from the bundled synthetic `examples/sample-month` fixtures, not real user history. Square `1080×1080` is the default; `--format wide` produces a `1600×900` widescreen card.)*

---

## Install as a Gemini Skill (Easiest!)

This repo is a ready-to-use **Gemini Skill** ([`SKILL.md`](SKILL.md)) that works in **both** the **Gemini Web App** (`gemini.google.com`) and **Gemini CLI**.

### 1. Gemini Web App (`gemini.google.com`)
1. Download [`SKILL.md`](SKILL.md) (click the file → **Download raw file**).
2. Open [gemini.google.com](https://gemini.google.com) → **Menu** → **Customize** (or **Settings → Skills**) → **Create a skill / Upload**.
3. Upload `SKILL.md` and click **Save**.
4. Start a new chat, **turn on Canvas** in the toolbar, and type **`/gemini-wrapped`** (or *"Wrap my year"*) — Gemini will immediately render your interactive **7-slide Spotify Wrapped** in Canvas from your Past Chats (or parse your attached **Google Takeout `MyActivity.json`** for exact counts & charts), complete with funny highlights, your Gemini personality archetype, and 1-click PNG export!

### 2. Gemini CLI (1 command)
```bash
gemini skills install https://github.com/SKR-Psych/gemini-ai-wrapped.git
```
Then inside Gemini CLI, just ask *"run my gemini wrapped"* or invoke `/gemini-wrapped`.

### 3. Direct Browser Dashboard (Zero Setup)
- **GitHub Pages**: Enable Pages (`Settings → Pages → Branch: main / root`) to host [`index.html`](index.html) at `https://skr-psych.github.io/gemini-ai-wrapped/`.
- **Local browser**: Double-click [`index.html`](index.html) and drag-and-drop your `MyActivity.json` or `~/.gemini/tmp/` folder — zero server, zero Python, nothing leaves your browser.

---

## CLI Quick Start

```bash
python3 wrapped.py        # interactive wizard: pick source, window, format
```

That's the entire install — Python 3.10+ stdlib only. If a Chromium-family browser (Chrome, Edge, Chromium, Brave) is installed, `card` renders straight to an exact-cropped PNG; otherwise it writes self-contained HTML you can open and screenshot.

### Commands

```bash
# Terminal wrapped (all time, auto-discovers ~/.gemini/tmp)
python3 wrapped.py wrap

# Filter by month, year, date range, or last N days
python3 wrapped.py wrap --month 2026-07
python3 wrapped.py wrap --year 2026
python3 wrapped.py wrap --days 30
python3 wrapped.py wrap --since 2026-06-01 --until 2026-06-30

# Point at a custom Gemini CLI directory or Google Takeout export
python3 wrapped.py wrap --dir ~/.gemini/tmp
python3 wrapped.py wrap --takeout ~/Downloads/Takeout/My\ Activity/Gemini\ Apps/MyActivity.json

# Generate shareable PNG or HTML cards (+ ready-to-paste captions)
python3 wrapped.py card --out gemini-wrapped.png
python3 wrapped.py card --format wide --out gemini-wrapped-wide.png --share
python3 wrapped.py card --out gemini-wrapped.html

# Inspect discovered local profiles, try the demo, or run the self-test
python3 wrapped.py profiles
python3 wrapped.py demo
python3 wrapped.py demo --takeout
python3 wrapped.py selftest
```

### Terminal Experience

The terminal wrapped uses a 5-row block-font hero metric with a Gemini blue-to-violet ANSI gradient, cache/thinking split bar, 6-stat grid, and full-window Unicode sparkline. When piped, given `--plain`, or when `NO_COLOR` is set, it degrades cleanly to plain text:

```
  ✦ ✦ ✦   google gemini · wrapped     [ jul 2026 · demo ]
  ────────────────────────────────────────────────────────────

  TOKENS PROCESSED
  █████   ███          █████  █   █
      █  █   █             █  ██ ██
     █    ███             █   █ █ █
    █    █   █           █    █   █
    █     ███     ██     █    █   █
  cache included  [████████████████████████████░░]  72.3M cache · 6.4M new · 2.0M thought

  $65.18              8                   44
  cost (api-equiv)    sessions            tool calls

  run_shell_co… · 19  4h 50m              jul 6
  top tool            longest session     busiest day

  DAILY ACTIVITY    peak · jul 6 · 21.7M
  ▄▃▁▁█▃▁▂▁▁▁▆▁▁▁▂▁▁▁▅▁▁▁▁▂
  jul 2  to  jul 26

  › gemini opened with "great question" / "happy to help" 11 times. it meant it maybe 5.
```

---

## Supported Data Sources

### 1. Gemini CLI (`~/.gemini/tmp/*/chats/`)
- Supports both modern append-only **JSONL** (`session-*.jsonl` with `session_metadata` and `message_update` records) and legacy monolithic **JSON** (`session-*.json`, `checkpoint-*.json`, `/chat share` exports).
- Respects `$GEMINI_CONFIG_DIR` and discovers additional `~/.gemini-*` profiles via `wrapped.py profiles`.

### 2. Google Takeout — Gemini Apps (`MyActivity.json` / `MyActivity.html`)
Want a wrapped for your `gemini.google.com` web & mobile chats?
1. Go to [takeout.google.com](https://takeout.google.com) → **Deselect all**.
2. Check **My Activity** → click **All activity data included** → select only **Gemini Apps**.
3. Change the format from HTML to **JSON** (both are supported, JSON is cleanest).
4. Unzip and run:
   ```bash
   python3 wrapped.py card --takeout "Takeout/My Activity/Gemini Apps/MyActivity.json" --out my-gemini-wrapped.png
   ```
   *(Because Google Takeout does not include raw API token telemetry, Takeout mode transparently labels token counts as estimated and highlights prompt count, conversations, active days, and average depth instead of API cost.)*

---

## Honest Numbers

Every number is computed defensibly and verified by `python3 wrapped.py selftest`:

- **Tokens processed** is total throughput (`new input + cached + output + thinking + tool tokens`), with the cache/new/thinking split shown explicitly so cache-heavy sessions never look misleading.
- **`message_update` deduplication**: Gemini CLI JSONL logs append incremental `message_update` patches targeting the same message `id`. Updates are collapsed per message `id` (and tool calls deduped by call `id`) so tokens and tool counts never double-count.
- **API-equivalent cost**: Uses tiered Gemini API rates (including >200K long-context tiers for Gemini Pro models, cached-input discounts, and output-rate billing for thinking tokens). Clearly labeled `cost (api-equiv)` — on a flat plan or free tier, it's a "what if", not what you paid.
- **Full-window activity chart**: Days off are explicit zero bars, never skipped. When the window exceeds chart width, consecutive days are bucketed and labeled (`3d bars`, `7d bars`, etc.).
- **Deterministic punchlines**: 10 ranked rules, zero AI calls, zero network — your own stats pick the roast.

## Privacy

Project names, repository hashes, and file paths **never** appear on the terminal wrapped or shareable HTML/PNG card. The only name-bearing field (`top_project`) exists exclusively in local `wrap --json` output, and `selftest` enforces this invariant automatically.

## License

MIT — see [LICENSE](LICENSE).
