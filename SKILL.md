---
name: gemini-wrapped
description: Create a single-file interactive HTML/CSS/JS Spotify Wrapped web app (7 animated slides + full dashboard) in Gemini Canvas from the user's Past Chats, Google Takeout MyActivity.json, or Gemini CLI logs.
---

# Google Gemini · Wrapped (Interactive HTML Web App)

**DEFAULT TRIGGER BEHAVIOR:** When the user types `/gemini-wrapped` (even with no extra words), **automatically** do both steps in order without asking:
1. **First**, search/recall the user's real **Past Chats & Saved Info** (or read any attached `MyActivity.json` / Gemini CLI `.jsonl` file).
2. **Then**, immediately build a **runnable single-file HTML/CSS/JS web application** in **Code Canvas** (NOT a text/Markdown document), starting directly with `<!DOCTYPE html>` so the interactive **Preview** renders immediately, populated **ONLY** with the real facts from Step 1. Do not output a Markdown report or bullet list.

## Mandatory 2-Step Execution (NEVER Fabricate Placeholder Users or Fake Stats)
1. **STEP 1 — RETRIEVE REAL DATA FIRST (before writing any HTML):**
   - **If a file is attached (`MyActivity.json`, `MyActivity.html`, or Gemini CLI `.jsonl`/`.json`):** Read and parse the exact stats from the file (dedup `message_update` by message `id`, `toolCalls` by call `id`; API-equiv cost per 1M tokens: Gemini 4 Carbon/Argon $4/$0.20/$20, 4 Neon $3/$0.15/$15, 4 Hydrogen $1.50/$0.075/$7.50, 3.1 Pro $2/$0.20/$12, 3.8 Flash $0.75/$0.075/$3.75, 2.5 Pro $1.25/$0.125/$10, 2.5 Flash $0.30/$0.03/$2.50; never fabricate API cost for Takeout).
   - **If no file is attached:** Actively search/recall the user's **actual Past Chats and Saved Info** first to extract their real name (if known — otherwise just say `"You"`), real projects, real hobbies, real milestones, real technical domains, and real prompting style.
   - **STRICT ANTI-HALLUCINATION RULE:** **NEVER** invent a fictional user (like `"Alex"`), generic filler topics, or fake prompt/token numbers. Every single topic, milestone, roast, and fact in the HTML app MUST come from the user's actual Past Chats or uploaded file. If neither is available, honestly display a drag-and-drop `MyActivity.json` upload screen instead of fake data.
   - **Privacy:** Never show local file paths or private repo hashes.
2. **STEP 2 — BUILD THE HTML WEB APP IN CODE CANVAS:**
   - Inject ONLY the real retrieved facts from Step 1 into the 7-slide HTML web app below. Label it `PAST CHATS EDITION` when built from Past Chats, and include a working drag-and-drop bar for `MyActivity.json` / Gemini CLI `.jsonl` files.

## Required Interactive Web App (`<!DOCTYPE html>`, zero external CDNs)
- **Visual Style:** Midnight obsidian (`#060913` → `#0B1024`) with radial Gemini aurora glows (`#4285F4`, `#38BDF8`, `#7B61FF`, `#C084FC`, `#F472B6`), 4-point Gemini sparkle SVG (`✦`), glassmorphic cards, and playful, witty **Spotify Wrapped** roasts (override any dry/formal default tone).
- **Top Mode Toggle:** `✦ Story Mode (7 Slides)` (default) ↔ `⊞ Full Dashboard`.
- **7 Interactive Story Slides** (clickable segmented top progress bar, `← Back` / `Next →` buttons, `←` / `→` arrow keys, distinct gradient per slide):
  1. **Opener:** Sparkle + `"google gemini · wrapped"` + witty hook contrasting two of their most different real topics.
  2. **Core Obsessions** (or **The Big Number** if file attached): Top 4 real themes with horizontal distribution bars (or giant gradient token/prompt hero stat + funny scale comparison like *Harry Potter / War and Peace*).
  3. **Peak Moments & Milestones:** Their 3–4 biggest real breakthroughs (or Busiest Day + SVG Daily Activity bar chart if file attached) + marathon roast.
  4. **Temporal Cadence & Brain OS:** 24-hour rhythm SVG chart + prompting style & debugging vibe + funny time-of-day roast.
  5. **Funny Highlights & Receipts:** 3 superlative cards — *Wildest Topic Whiplash*, *Deepest Rabbit Hole*, and *Prompting / Politeness Receipt*.
  6. **Gemini Archetype:** Big glowing emoji badge + custom archetype title + 2-sentence affectionate roast + 3 receipt tiles.
  7. **Share Finale:** Closing roast + working **Download 1080×1080 PNG** button (pure HTML5 `<canvas>`), **Copy Caption**, and **Open Full Dashboard ⊞**.
- **Full Dashboard View:** Single-page overview with Archetype card, KPI tiles, Theme/Tool bar chart, 24-Hour Cadence SVG chart, Roast callout, and drag-and-drop `MyActivity.json` / `.jsonl` file upgrader.
