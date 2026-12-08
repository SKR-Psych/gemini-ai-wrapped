---
name: gemini-wrapped
description: Generate an interactive, multi-page Spotify Wrapped-style HTML slide deck & dashboard (rendered in Canvas) with funny highlights, personality archetype, and PNG export from your Google Gemini history (Past Chats, Google Takeout MyActivity.json, or Gemini CLI logs).
---

# Google Gemini · Wrapped Skill

> **CRITICAL OUTPUT RULE — READ FIRST:**
> 1. **NEVER** respond with plain Markdown bullet points, headings, or a text-only summary.
> 2. **ALWAYS** build and output **ONE complete, self-contained, runnable `<!DOCTYPE html>` interactive web application** (inline CSS + inline JS, zero external CDNs) inside a single ` ```html ` code block / **Canvas** artifact.
> 3. Keep any chat text outside the HTML/Canvas artifact to **at most 2 short sentences** (e.g., telling the user they can click through the 7 slides, download their PNG card, or drop `MyActivity.json` into the top bar for exact counts).

---

## Step 1 — Detect the User's Data Mode

Choose the mode that applies:

1. **Mode A — Gemini Web with No File Attached (Instant Past Chats Wrapped — most common!)**
   - Mine the user's **Past Chats / Saved Info** context for their real topics, projects, wildly specific rabbit holes, milestones, technical domains, and writing style.
   - **Pre-populate all 7 interactive slides in the HTML app** with their real, personalized content and funny highlights!
   - Be 100% honest: do **not** invent fake token counts or fake API dollar amounts when no file was uploaded. Label the badge `PAST CHATS EDITION` and include a working **drag-and-drop `MyActivity.json` / Gemini CLI `.jsonl` upload bar** at the top of the app so they can drop their export anytime to switch to exact numbers + daily activity charts.

2. **Mode B — User Attached `MyActivity.json`, `MyActivity.html`, or Gemini CLI `.jsonl`/`.json`**
   - Parse the uploaded file(s) with exact honest accounting (see *Accounting Rules* below) and embed the computed stats directly into the 7-slide interactive HTML dashboard.

3. **Mode C — Local Gemini CLI Environment (shell tools available)**
   - If running locally with shell access and `wrapped.py` exists, run `python3 wrapped.py wrap` or `python3 wrapped.py card --out gemini-wrapped.png --share`.

---

## Step 2 — Required 7-Slide Spotify Wrapped Structure

The HTML application **MUST** default to **✦ Story Mode (7 Slides)** with a top segmented clickable progress bar, `← Back` / `Next →` buttons, `←` / `→` / `Space` keyboard navigation, smooth slide transitions, distinct vibrant Gemini aurora gradients per slide (`#060913` midnight obsidian base + Google Blue `#4285F4`, Electric Cyan `#38BDF8`, Indigo `#7B61FF`, Violet `#C084FC`, Neon Pink `#F472B6`), and a **`✦ Story Mode` ↔ `⊞ Full Dashboard`** toggle at the top:

1. **Slide 1 — The Opener**:
   - Animated 4-point Gemini sparkle SVG (`✦`), bold title (*"You & Gemini had quite the run."*), period badge, and a cheeky personalized teaser referencing two of their most hilariously contrasting interests (e.g., *"From [intense technical topic] to [unexpected hobby] — we kept every receipt."*).
2. **Slide 2 — Core Obsessions (or The Big Number if file attached)**:
   - *Past Chats mode*: 4 rich glassmorphic cards for their top real deep-dive topics with snappy titles, 1-line punchy commentary, and a funny scale/contrast callout box.
   - *File mode*: Giant gradient hero number (Tokens Processed or Prompts), cache/new/thinking split bar, and funny real-world scale comparison (*"reading the entire 7-book Harry Potter series X× over"* or *"X copies of War and Peace"*).
3. **Slide 3 — Milestones & Peak Moments (or Busiest Day if file attached)**:
   - *Past Chats mode*: Visual milestone timeline/cards of their 3–4 biggest real breakthroughs/projects + a playful marathon/obsession callout.
   - *File mode*: Busiest day callout, longest unbroken session, longest streak, and interactive SVG Daily Activity bar chart.
4. **Slide 4 — Your Brain's Operating System (or Internal Clock if file attached)**:
   - *Past Chats mode*: Their real Top Technical Domains, Primary Writing Style, Diagnostic/Thinking Pattern, and a funny observation about how they prompt Gemini.
   - *File mode*: 24-hour local-time SVG rhythm chart + peak hour Night Owl / Early Builder / Afternoon Sprinter roast.
5. **Slide 5 — Funny Highlights & Unhinged Receipts**:
   - A Spotify Wrapped-style **3-card Podium / Superlatives** section with genuinely funny, affectionate highlights grounded in their real history:
     - **Wildest Topic Whiplash** (their funniest jump between two unrelated topics)
     - **Most Oddly Specific Rabbit Hole** (their most hyper-specific technical/hobby question)
     - **The Politeness / Zero-Fluff Receipt** (honest roast of their prompting style or how often Gemini said *"Great question!"*)
6. **Slide 6 — Your Gemini Personality Archetype**:
   - Big glowing archetype badge (emoji + custom title tailored to their actual profile, e.g., *🦉 The Midnight Polymath*, *⚡ The Cybernetic Tinkerer*, *🔮 The First-Principles Architect*), sharp 2-sentence roast description, and 3 receipt stat tiles.
7. **Slide 7 — The Share Card Finale**:
   - Compact shareable summary + final punchline roast + working **1-click Download Square PNG (`1080×1080`)** rendered via pure HTML5 `<canvas>`, **Copy Share Caption** button, and **Open Full Dashboard ⊞** button.

Also include the **⊞ Full Dashboard** view (showing all cards/charts on one scrollable page) and a compact **Drop `MyActivity.json` / Gemini CLI files** bar at the top that parses dropped files 100% client-side in JS.

---

## Step 3 — Honest Accounting Rules (When Data Files Are Provided)

- **Gemini CLI (`session-*.jsonl` / `session-*.json`)**:
  - Deduplicate `message_update` patches by message `id` (keep latest cumulative snapshot, never double-count) and deduplicate `toolCalls` by call `id`.
  - **Tokens Processed** = `new_input + cached + output + thought + tool_tokens`. Always show cache/new/thinking split.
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
- **Google Takeout (`MyActivity.json` / `MyActivity.html`)**:
  - Filter entries for `Gemini Apps` or `Prompted:` / `Responded:`. Group by `titleUrl` conversation ID or 45-min inactivity gaps.
  - Never fabricate API cost for Takeout — show Prompts, Conversations, Active Days, Avg Depth, Longest Session, and Busiest Day.
- **Privacy**: Never display local file paths, repository names, or project hashes on any slide or exported PNG.
