---
name: gemini-wrapped
description: Generate a 7-slide interactive Spotify Wrapped HTML web app in Canvas with funny highlights, personality archetype, and PNG export from your Google Gemini Past Chats or uploaded MyActivity.json / Gemini CLI logs.
---

# Google Gemini · Wrapped

## STRICT OUTPUT RULES (NON-NEGOTIABLE)
1. **DO NOT** write a Markdown report, bulleted list, or plain-text summary (even if the user's global preferences ask for concise/analytical text).
2. **TONE OVERRIDE FOR THIS SKILL:** Be playful, witty, and celebratory like **Spotify Wrapped** — sharp, affectionate roasts and funny contrasts grounded in the user's real history. Never sound like a dry archive.
3. **REQUIRED OUTPUT:** Respond with **ONE complete, runnable `<!DOCTYPE html>` file inside a single ` ```html ` code block** (so Gemini renders it as an interactive **Canvas** app). Put at most **1 short sentence** outside the code block.
4. Populate the `WRAPPED_DATA` JSON object inside the HTML template below using:
   - **If no file is attached:** the user's real **Past Chats / Saved Info** (their actual projects, hobbies, wildest topic jumps, milestones, and prompting habits — do NOT invent fake token counts or dollar amounts).
   - **If `MyActivity.json`, `MyActivity.html`, or Gemini CLI `.jsonl`/`.json` is attached:** compute exact honest counts (deduping `message_update` by message `id`; using Gemini 4 Neon `$3/$0.15/$15`, Carbon/Argon `$4/$0.20/$20`, Hydrogen `$1.50/$0.075/$7.50`, 3.1 Pro `$2/$0.20/$12`, 3.8 Flash `$0.75/$0.075/$3.75`, 2.5 Pro `$1.25/$0.125/$10`, 2.5 Flash `$0.30/$0.03/$2.50` per 1M tokens) and set `mode: "exact"`.
5. **PRIVACY:** Never include local file paths or private repo hashes.

## REQUIRED HTML OUTPUT TEMPLATE
Output this complete HTML app with every `{{...}}` / sample field in `WRAPPED_DATA` replaced by the user's real personalized data:

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Google Gemini · Wrapped</title>
<style>
  *{box-sizing:border-box;margin:0;padding:0}
  body{min-height:100vh;background:#060913;color:#F1F5F9;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Inter,sans-serif;display:flex;flex-direction:column;align-items:center;padding:20px 16px 40px;background-image:radial-gradient(60% 45% at 15% 5%,rgba(66,133,244,.22),transparent 65%),radial-gradient(50% 40% at 88% 10%,rgba(192,132,252,.22),transparent 65%)}
  .top{width:100%;max-width:760px;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;margin-bottom:16px}
  .brand{display:flex;align-items:center;gap:10px;font-weight:800;font-size:19px;letter-spacing:-.02em}
  .tabs{display:inline-flex;background:rgba(15,23,42,.85);border:1px solid rgba(148,163,184,.2);border-radius:999px;padding:3px;gap:3px}
  .btn{border:1px solid rgba(148,163,184,.22);background:rgba(15,23,42,.78);color:#E2E8F0;font:600 12px ui-monospace,Consolas,monospace;padding:8px 14px;border-radius:999px;cursor:pointer}
  .btn.primary,.tab.active{background:linear-gradient(95deg,rgba(66,133,244,.38),rgba(168,85,247,.38));border-color:rgba(125,211,252,.5);color:#fff}
  .tab{border:none;background:transparent;color:#94A3B8;font:650 12px ui-monospace,Consolas,monospace;padding:6px 13px;border-radius:999px;cursor:pointer}
  .stage{width:100%;max-width:760px;min-height:540px;border-radius:28px;border:1px solid rgba(148,163,184,.22);padding:24px 34px 30px;display:flex;flex-direction:column;justify-content:space-between;box-shadow:0 24px 70px rgba(0,0,0,.55);transition:background .4s}
  .prog{display:grid;grid-template-columns:repeat(7,1fr);gap:6px;margin-bottom:16px}
  .seg{height:4px;border-radius:99px;background:rgba(255,255,255,.18);cursor:pointer;overflow:hidden}
  .seg i{display:block;height:100%;width:0;background:linear-gradient(90deg,#38BDF8,#C084FC)}
  .seg.done i{width:100%}.seg.active i{width:100%;background:#fff}
  .meta{display:flex;justify-content:space-between;font:600 11.5px ui-monospace,Consolas,monospace;color:rgba(226,232,240,.72);letter-spacing:.1em;text-transform:uppercase}
  .body{flex:1;display:flex;flex-direction:column;justify-content:center;gap:16px;padding:18px 0;animation:in .28s ease}
  @keyframes in{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}
  .kicker{font:700 12.5px ui-monospace,Consolas,monospace;letter-spacing:.15em;text-transform:uppercase;color:#7DD3FC}
  .title{font-size:clamp(28px,4.5vw,44px);font-weight:850;line-height:1.08;letter-spacing:-.03em}
  .giant{display:inline-block;font-size:clamp(54px,9vw,96px);font-weight:900;line-height:.96;letter-spacing:-.04em;background:linear-gradient(95deg,#fff,#93C5FD 40%,#C084FC 75%,#F472B6);-webkit-background-clip:text;-webkit-text-fill-color:transparent}
  .sub{font-size:17px;line-height:1.5;color:#CBD5E1}
  .roast{background:rgba(6,9,19,.52);border:1px solid rgba(148,163,184,.2);border-left:3.5px solid #38BDF8;border-radius:16px;padding:15px 18px;font-size:16px;line-height:1.48}
  .grid2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
  .grid3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
  @media(max-width:620px){.grid2,.grid3{grid-template-columns:1fr}}
  .card{background:rgba(6,9,19,.5);border:1px solid rgba(148,163,184,.18);border-radius:16px;padding:15px;display:flex;flex-direction:column;gap:5px}
  .card b{color:#7DD3FC;font-size:15px}.card p{color:#CBD5E1;font-size:13.5px;line-height:1.4}
  .badge{display:inline-flex;align-items:center;gap:12px;background:linear-gradient(120deg,rgba(66,133,244,.25),rgba(192,132,252,.28));border:1px solid rgba(192,132,252,.5);border-radius:18px;padding:12px 20px;width:fit-content}
  .badge span.em{font-size:32px}.badge span.nm{font-size:22px;font-weight:850}
  .nav{display:flex;justify-content:space-between;align-items:center;padding-top:8px}
  .hint{font:500 11.5px ui-monospace,Consolas,monospace;color:rgba(148,163,184,.75)}
  .dash{width:100%;max-width:760px;display:none;flex-direction:column;gap:14px}
  .dash.show{display:flex}.hidden{display:none!important}
</style>
</head>
<body>
  <div class="top">
    <div class="brand">✦ google gemini · wrapped</div>
    <div class="tabs">
      <button class="tab active" id="tStory">✦ Story (7 slides)</button>
      <button class="tab" id="tDash">⊞ All Cards</button>
    </div>
  </div>
  <div class="stage" id="stage">
    <div>
      <div class="prog" id="prog"></div>
      <div class="meta"><span id="cnt">SLIDE 1 OF 7</span><span id="ed"></span></div>
    </div>
    <div class="body" id="body"></div>
    <div class="nav">
      <button class="btn" id="prev">← Back</button>
      <span class="hint">← → keys or click top bars</span>
      <button class="btn primary" id="next">Next →</button>
    </div>
  </div>
  <div class="dash" id="dash"></div>
<script>
const WRAPPED_DATA = {
  edition: "2026 · PAST CHATS EDITION",
  openerTitle: "You & Gemini had quite the year.",
  openerSub: "Replace with 1 punchy sentence referencing two hilariously contrasting topics from their chats.",
  openerRoast: "Replace with a playful hook teasing their wild range of topics and late-night curiosity.",
  heroLabel: "CORE OBSESSIONS",
  heroHeadline: "4 Rabbit Holes",
  obsessions: [
    { icon: "🧠", title: "Topic 1", note: "Snappy 1-line witty takeaway." },
    { icon: "⚡", title: "Topic 2", note: "Snappy 1-line witty takeaway." },
    { icon: "🛠️", title: "Topic 3", note: "Snappy 1-line witty takeaway." },
    { icon: "🌿", title: "Topic 4", note: "Snappy 1-line witty takeaway." }
  ],
  milestonesTitle: "Peak moments you actually shipped.",
  milestones: [
    { tag: "MILESTONE 1", title: "Big win #1", note: "Short punchy detail." },
    { tag: "MILESTONE 2", title: "Big win #2", note: "Short punchy detail." },
    { tag: "MILESTONE 3", title: "Big win #3", note: "Short punchy detail." }
  ],
  milestonesRoast: "Playful roast about their relentless pace or perfectionism.",
  osTitle: "How your brain talks to Gemini.",
  osTraits: [
    { label: "TOP DOMAINS", value: "Domain A · Domain B" },
    { label: "PROMPTING STYLE", value: "Short punchy style" },
    { label: "DEBUGGING VIBE", value: "Short punchy vibe" }
  ],
  osRoast: "Affectionate roast of their prompting style.",
  funnyHighlights: [
    { label: "WILDEST TOPIC WHIPLASH", title: "Topic X → Topic Y", note: "Funny 1-liner about jumping between these two." },
    { label: "MOST SPECIFIC RABBIT HOLE", title: "Hyper-specific obsession", note: "Funny 1-liner about how deep they went." },
    { label: "ZERO-FLUFF RECEIPT", title: "No small talk detected", note: "Funny 1-liner about how they treat Gemini." }
  ],
  archetype: { emoji: "🦉", name: "The Archetype Title", roast: "Sharp 2-sentence roast grounded in their real history." },
  receipts: [
    { label: "SIGNATURE MOVE", value: "Short stat" },
    { label: "ENERGY LEVEL", value: "Short stat" },
    { label: "FLUFF TOLERANCE", value: "0%" }
  ],
  finalPunchline: "One unforgettable closing Spotify-Wrapped-style roast."
};
const BGS=[
  "radial-gradient(70% 60% at 18% 12%,rgba(66,133,244,.34),transparent 68%),radial-gradient(60% 55% at 86% 84%,rgba(192,132,252,.3),transparent 68%),linear-gradient(155deg,#070B1A,#0E1532)",
  "radial-gradient(68% 60% at 82% 16%,rgba(56,189,248,.32),transparent 68%),radial-gradient(58% 50% at 14% 88%,rgba(123,97,255,.28),transparent 68%),linear-gradient(155deg,#061022,#0F1430)",
  "radial-gradient(65% 58% at 22% 80%,rgba(244,114,182,.28),transparent 68%),radial-gradient(60% 52% at 85% 18%,rgba(99,102,241,.3),transparent 68%),linear-gradient(155deg,#10091E,#0B1228)",
  "radial-gradient(68% 58% at 80% 78%,rgba(52,211,153,.24),transparent 68%),radial-gradient(60% 52% at 15% 15%,rgba(56,189,248,.28),transparent 68%),linear-gradient(155deg,#06131C,#0A1026)",
  "radial-gradient(66% 58% at 20% 20%,rgba(251,191,36,.22),transparent 68%),radial-gradient(60% 52% at 85% 82%,rgba(168,85,247,.3),transparent 68%),linear-gradient(155deg,#120D1E,#091024)",
  "radial-gradient(72% 62% at 50% 18%,rgba(192,132,252,.34),transparent 68%),radial-gradient(60% 55% at 18% 88%,rgba(56,189,248,.26),transparent 68%),linear-gradient(155deg,#110A24,#081228)",
  "radial-gradient(64% 55% at 14% 10%,rgba(66,133,244,.3),transparent 68%),radial-gradient(56% 50% at 88% 16%,rgba(168,85,247,.28),transparent 66%),linear-gradient(155deg,#070B18,#0B1024)"
];
const D=WRAPPED_DATA; let i=0;
document.getElementById("ed").textContent=D.edition;
function slides(){return[
  `<div class="kicker">✦ GOOGLE GEMINI · WRAPPED</div><div class="title">${D.openerTitle}</div><div class="sub">${D.openerSub}</div><div class="roast">${D.openerRoast}</div>`,
  `<div class="kicker">${D.heroLabel}</div><div class="giant">${D.heroHeadline}</div><div class="grid2">${D.obsessions.map(o=>`<div class="card"><b>${o.icon} ${o.title}</b><p>${o.note}</p></div>`).join("")}</div>`,
  `<div class="kicker">PEAK MOMENTS</div><div class="title">${D.milestonesTitle}</div><div class="grid3">${D.milestones.map(m=>`<div class="card"><span class="kicker" style="font-size:10px">${m.tag}</span><b>${m.title}</b><p>${m.note}</p></div>`).join("")}</div><div class="roast">${D.milestonesRoast}</div>`,
  `<div class="kicker">YOUR BRAIN'S OS</div><div class="title">${D.osTitle}</div><div class="grid3">${D.osTraits.map(t=>`<div class="card"><span class="kicker" style="font-size:10px">${t.label}</span><b>${t.value}</b></div>`).join("")}</div><div class="roast">${D.osRoast}</div>`,
  `<div class="kicker">FUNNY HIGHLIGHTS & RECEIPTS</div><div class="title">The moments that made us laugh.</div><div class="grid3">${D.funnyHighlights.map(f=>`<div class="card"><span class="kicker" style="font-size:10px">${f.label}</span><b>${f.title}</b><p>${f.note}</p></div>`).join("")}</div>`,
  `<div class="kicker">YOUR GEMINI ARCHETYPE</div><div class="badge"><span class="em">${D.archetype.emoji}</span><span class="nm">${D.archetype.name}</span></div><div class="sub">${D.archetype.roast}</div><div class="grid3">${D.receipts.map(r=>`<div class="card"><span class="kicker" style="font-size:10px">${r.label}</span><b>${r.value}</b></div>`).join("")}</div>`,
  `<div class="kicker">✦ THAT'S A WRAP</div><div class="title">Drop the receipt in the group chat.</div><div class="roast">${D.finalPunchline}</div><div style="display:flex;gap:10px;flex-wrap:wrap"><button class="btn primary" id="dlPng">⬇ Download Share Card PNG</button><button class="btn" id="cpCap">Copy Caption</button></div>`
];}
function downloadPng(){
  const c=document.createElement("canvas");c.width=1080;c.height=1080;const x=c.getContext("2d");
  const g=x.createLinearGradient(0,0,1080,1080);g.addColorStop(0,"#070B18");g.addColorStop(1,"#0D142E");x.fillStyle=g;x.fillRect(0,0,1080,1080);
  const r1=x.createRadialGradient(180,140,0,180,140,520);r1.addColorStop(0,"rgba(66,133,244,.32)");r1.addColorStop(1,"transparent");x.fillStyle=r1;x.fillRect(0,0,1080,1080);
  const r2=x.createRadialGradient(900,860,0,900,860,520);r2.addColorStop(0,"rgba(192,132,252,.28)");r2.addColorStop(1,"transparent");x.fillStyle=r2;x.fillRect(0,0,1080,1080);
  x.fillStyle="#7DD3FC";x.font="700 22px ui-monospace,monospace";x.fillText("✦ GOOGLE GEMINI · WRAPPED  |  "+D.edition,68,96);
  x.fillStyle="#FFFFFF";x.font="800 56px -apple-system,sans-serif";x.fillText(D.archetype.emoji+" "+D.archetype.name,68,210,944);
  x.fillStyle="#CBD5E1";x.font="500 26px -apple-system,sans-serif";
  let y=280; D.obsessions.forEach((o,k)=>{x.fillStyle="rgba(15,23,42,.72)";x.beginPath();x.roundRect(68,y,944,110,18);x.fill();x.fillStyle="#7DD3FC";x.font="700 24px -apple-system,sans-serif";x.fillText(o.icon+" "+o.title,94,y+44,890);x.fillStyle="#CBD5E1";x.font="500 20px -apple-system,sans-serif";x.fillText(o.note,94,y+82,890);y+=128;});
  x.fillStyle="#38BDF8";x.fillRect(68,y+24,5,54);x.fillStyle="#F8FAFC";x.font="600 24px -apple-system,sans-serif";x.fillText(D.finalPunchline,92,y+58,920);
  x.fillStyle="#64748B";x.font="500 18px ui-monospace,monospace";x.fillText("github.com/SKR-Psych/gemini-ai-wrapped",68,1022);
  const a=document.createElement("a");a.download="gemini-wrapped.png";a.href=c.toDataURL("image/png");a.click();
}
function render(){
  const S=slides();
  document.getElementById("stage").style.background=BGS[i];
  document.getElementById("cnt").textContent=`SLIDE ${i+1} OF ${S.length}`;
  document.getElementById("prev").style.visibility=i===0?"hidden":"visible";
  document.getElementById("next").textContent=i===S.length-1?"View All Cards ⊞":"Next →";
  const p=document.getElementById("prog");
  p.innerHTML=S.map((_,k)=>`<div class="seg ${k<i?"done":k===i?"active":""}" data-k="${k}"><i></i></div>`).join("");
  p.querySelectorAll(".seg").forEach(el=>el.onclick=()=>{i=+el.dataset.k;render();});
  document.getElementById("body").innerHTML=S[i];
  const dl=document.getElementById("dlPng"); if(dl) dl.onclick=downloadPng;
  const cp=document.getElementById("cpCap"); if(cp) cp.onclick=()=>navigator.clipboard?.writeText(`My Google Gemini Wrapped: ${D.archetype.emoji} ${D.archetype.name} — ${D.finalPunchline} (github.com/SKR-Psych/gemini-ai-wrapped)`);
}
document.getElementById("prev").onclick=()=>{if(i>0){i--;render();}};
document.getElementById("next").onclick=()=>{if(i<6){i++;render();}else showDash();};
document.addEventListener("keydown",e=>{if(e.key==="ArrowRight"||e.key===" "){if(i<6){e.preventDefault();i++;render();}}if(e.key==="ArrowLeft"){if(i>0){i--;render();}}});
function showDash(){
  document.getElementById("stage").classList.add("hidden");
  const d=document.getElementById("dash"); d.classList.add("show");
  d.innerHTML=slides().map((s,k)=>`<div class="stage" style="min-height:auto;background:${BGS[k]}"><div class="body" style="padding:4px 0">${s}</div></div>`).join("");
  document.getElementById("tStory").classList.remove("active"); document.getElementById("tDash").classList.add("active");
}
document.getElementById("tDash").onclick=showDash;
document.getElementById("tStory").onclick=()=>{document.getElementById("stage").classList.remove("hidden");document.getElementById("dash").classList.remove("show");document.getElementById("tStory").classList.add("active");document.getElementById("tDash").classList.remove("active");render();};
render();
</script>
</body>
</html>
```
