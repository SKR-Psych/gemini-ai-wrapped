---
name: gemini-wrapped
description: Build a multi-page interactive Spotify Wrapped web app (7 slides + full dashboard) in Gemini Canvas with funny highlights, personality archetype, charts, and PNG export from your Google Gemini Past Chats, Google Takeout MyActivity.json, or Gemini CLI logs.
---

# Google Gemini · Wrapped

Whenever the user invokes this skill (e.g., `/gemini-wrapped`, "wrap my year", "make my Gemini Wrapped"), **build a live, interactive single-file HTML/CSS/JS web application in Canvas** (a runnable **Web App**, NOT a plain text/Markdown document).

---

## Step 1 — Data Source & Honesty Rules

1. **No file attached (Gemini Web Past Chats Edition — default)**:
   - Draw strictly from the user's real **Past Chats / Saved Info** (their actual projects, technical domains, hobbies, milestones, and prompting habits).
   - Label the app `PAST CHATS EDITION`.
   - **Never invent fake raw counters** (no fabricated "1,248 prompts" or "14,290 lines of code"). Show relative theme distributions, qualitative milestones, prompting cadence, and funny contrasts grounded in their real history.
   - Include a working **drag-and-drop file bar** inside the web app so the user can drop `MyActivity.json` (Google Takeout) or Gemini CLI `.jsonl` files anytime to switch to exact numbers.

2. **File attached (`MyActivity.json`, `MyActivity.html`, or Gemini CLI `session-*.jsonl` / `.json`)**:
   - Parse the uploaded file(s) accurately:
     - **Gemini CLI**: Deduplicate `message_update` records by message `id` and `toolCalls` by call `id`. Show total tokens (`new input + cached + output + thinking + tool`), cache/new/thinking split, and honest API-equivalent cost (USD per 1M tokens; thinking billed at output rate):
       - `gemini-4-carbon` / `gemini-4-argon`: $4.00 in / $0.20 cached / $20.00 out
       - `gemini-4-neon`: $3.00 in / $0.15 cached / $15.00 out
       - `gemini-4-hydrogen`: $1.50 in / $0.075 cached / $7.50 out
       - `gemini-3.1-pro` / `gemini-3-pro`: $2.00 in / $0.20 cached / $12.00 out (>200K: $4.00 / $0.40 / $18.00)
       - `gemini-3.8-flash` / `gemini-3.6-flash` / `gemini-3-flash`: $0.75 in / $0.075 cached / $3.75 out
       - `gemini-2.5-pro`: $1.25 in / $0.125 cached / $10.00 out (>200K: $2.50 / $0.25 / $15.00)
       - `gemini-2.5-flash`: $0.30 in / $0.03 cached / $2.50 out
       - `gemini-2.5-flash-lite`: $0.10 in / $0.01 cached / $0.40 out
       - `gemini-2.0-flash`: $0.10 in / $0.025 cached / $0.40 out
     - **Google Takeout**: Filter for `Gemini Apps` / `Prompted:` / `Responded:`, group by `titleUrl` conversation ID or 45-min inactivity gaps, and show Prompts, Conversations, Active Days, Avg Depth, Longest Session, and Busiest Day (never fabricate API cost).
   - **Privacy**: Never display local file paths, repository names, or project hashes.

3. **Local Gemini CLI (shell access available)**:
   - Run `python3 wrapped.py wrap` or `python3 wrapped.py card --out gemini-wrapped.png --share`.

---

## Step 2 — Multi-Page Spotify Wrapped Web App Design

Build a **single self-contained HTML/CSS/JS interactive web app** (zero external dependencies) with a top **`✦ Story Mode` ↔ `⊞ Full Dashboard`** switcher, defaulting to **Story Mode**:

### Visual Aesthetic
- Deep midnight obsidian canvas (`#060913` → `#0B1024`) with subtle Gemini aurora radial glows in **Google Blue (`#4285F4`)**, **Electric Cyan (`#38BDF8`)**, **Gemini Indigo (`#7B61FF`)**, **Violet (`#C084FC`)**, and **Neon Pink (`#F472B6`)**.
- Four-point Gemini sparkle SVG (`✦`) in the header, glassmorphic dark cards (`rgba(15, 23, 42, 0.65)` with crisp `1px` borders), and clean sans + monospace typography.
- **Tone**: Witty, sharp, affectionate **Spotify Wrapped** energy — playful roasts and funny contrasts grounded in the user's real chats, never a dry corporate report.

### 7 Interactive Story Slides (with top segmented progress bar, `← Back` / `Next →` buttons, and `←` / `→` keyboard support)
1. **Slide 1 — The Opener**: Animated Gemini sparkle, `"google gemini · wrapped"`, edition badge, and a cheeky 1-sentence hook contrasting two of their wildest real topics.
2. **Slide 2 — Core Obsessions (or The Big Number)**: Glassmorphic cards for their top real deep-dive themes with horizontal distribution bars (or giant gradient Token/Prompt hero stat + funny scale comparison like *Harry Potter / War and Peace* when file data is provided).
3. **Slide 3 — Peak Moments & Milestones**: Visual cards for their biggest real projects/breakthroughs (or Busiest Day + zero-filled SVG Daily Activity bar chart if file data is provided) + a playful marathon/obsession callout.
4. **Slide 4 — Temporal Cadence & Brain OS**: Smooth 24-hour rhythm SVG chart + their real prompting style / debugging pattern + funny time-of-day roast.
5. **Slide 5 — Funny Highlights & Unhinged Receipts**: 3 Spotify Wrapped superlative cards grounded in their real history:
   - **Wildest Topic Whiplash** (funniest jump between two unrelated subjects)
   - **Deepest Rabbit Hole** (their most hyper-specific technical or hobby deep dive)
   - **Prompting / Politeness Receipt** (witty roast of how they talk to Gemini)
6. **Slide 6 — Key Archetype Classification**: Bold glowing archetype badge (emoji + tailored title + sharp 2-sentence roast) + 4 KPI / receipt tiles.
7. **Slide 7 — The Share Finale**: Final punchline + working **1-click Download PNG (`1080×1080`)** via HTML5 `<canvas>`, **Copy Caption** button, and **View Full Dashboard ⊞** button.

### Full Dashboard View (`⊞ Full Dashboard`)
- Displays the complete single-page visual dashboard (Archetype Classification card, 4–6 KPI cards, Theme/Tool horizontal bar chart, 24-Hour Temporal Cadence SVG chart, Analytical/Roast Take callout, and drag-and-drop `MyActivity.json` / `.jsonl` upgrader).
