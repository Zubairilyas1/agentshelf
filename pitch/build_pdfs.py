"""Build the demo-script PDF and the how-it-works PDF for AgentRank Lab."""
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

OUT = r"D:\Hackathon\pitch"
INK, YEL, GREY, LIGHT = colors.HexColor("#15161A"), colors.HexColor("#F5C518"), colors.HexColor("#6B7280"), colors.HexColor("#F3F4F6")

ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=24, textColor=INK, alignment=TA_LEFT, spaceAfter=4)
SUB = ParagraphStyle("SUB", parent=ss["Normal"], fontName="Helvetica", fontSize=11, textColor=GREY, spaceAfter=14)
H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=15, textColor=INK, spaceBefore=12, spaceAfter=6)
H3 = ParagraphStyle("H3", parent=ss["Heading3"], fontName="Helvetica-Bold", fontSize=12, textColor=INK, spaceBefore=8, spaceAfter=3)
P = ParagraphStyle("P", parent=ss["Normal"], fontName="Helvetica", fontSize=10.5, leading=15, spaceAfter=6)
SAY = ParagraphStyle("SAY", parent=P, fontName="Helvetica-Oblique", leftIndent=10, textColor=colors.HexColor("#1F2937"),
                     backColor=colors.HexColor("#FFF8D6"), borderPadding=6, spaceBefore=4, spaceAfter=10)
B = ParagraphStyle("B", parent=P, leftIndent=14, bulletIndent=4, spaceAfter=3)


def bullets(items):
    return [Paragraph(i, B, bulletText="•") for i in items]


def table(rows, widths, header=True):
    t = Table([[Paragraph(str(c), P) for c in r] for r in rows], colWidths=widths, repeatRows=1 if header else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D1D5DB")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    if header:
        st += [("BACKGROUND", (0, 0), (-1, 0), INK), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]
        t.setStyle(TableStyle(st))
        for c in range(len(rows[0])):
            t._cellvalues[0][c] = Paragraph(f'<font color="white"><b>{rows[0][c]}</b></font>', P)
    else:
        t.setStyle(TableStyle(st))
    return t


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GREY)
    canvas.drawString(2 * cm, 1.2 * cm, "AgentRank Lab  |  Hackathon build, 12 December 2026")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {doc.page}")
    canvas.restoreState()


def build(name, story, title):
    doc = SimpleDocTemplate(f"{OUT}\\{name}", pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=1.8 * cm, bottomMargin=2 * cm, title=title, author="AgentRank Lab team")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print("wrote", name)


# ======================================================================= SCRIPT
s = [Paragraph("AgentRank Lab: Demo Script", H1),
     Paragraph("3-minute pitch with live demo · speaker lines, clicks and timing · judge Q&amp;A", SUB)]

s += [Paragraph("Before you go on stage (checklist)", H2)] + bullets([
    "Laptop running: website <b>http://localhost:5173</b>, API <b>uvicorn src.api:app --port 8000</b>, Lab sites <b>python -m lab.server</b>.",
    "Website header: <b>Demo Mode ON</b>, Mock OFF. Every screen then loads the real saved run instantly.",
    "Open 4 browser tabs: (1) weak clinic <b>http://127.0.0.1:8801</b>, (2) fixed clinic <b>http://127.0.0.1:8802</b>, "
    "(3) the website, (4) the Vercel backup <b>https://web-one-swart-7pfi2vjbq0.vercel.app</b>.",
    "Run the Zellbury live check once beforehand and <b>take a screenshot</b> (the store rate-limits repeat requests).",
    "Do <b>not</b> press 'Run an audit' on stage: on the laptop GPU a full run takes about 10 minutes.",
    "Slides: AgentRank_Lab_Pitch.pptx. Speaker notes contain the same lines as this script.",
])

beats = [
    ("0:00 to 0:20", "Hook", "Slide 1 (title)",
     "More and more shopping and booking starts with an AI agent like ChatGPT or Perplexity, not a Google search. "
     "These agents read pages differently from humans. If an agent cannot find, read or use your site, you lose that "
     "customer and you never find out. SEO tools do not measure this. We built a crash test for it: AgentRank Lab."),
    ("0:20 to 0:40", "The problem", "Slide 2",
     "Agents read code, not design: a fact inside an image or loaded by JavaScript does not exist for them. Research "
     "shows agents have strong position bias and different models choose differently. And owners are blind: SEO tools "
     "track Google, nobody measures the agent funnel."),
    ("0:40 to 1:05", "Real-world proof (LIVE)", "Website: Lab > Live site check. Paste the Zellbury bags URL, click Check site. (Slide 3 as backup.)",
     "This is a real Pakistani store. An honest AI agent asks for the bags page and gets HTTP 403, forbidden. Humans see "
     "the page; agents see a locked door. Every bag and every price is invisible to an AI shopper. We identify ourselves "
     "honestly and never bypass protection: the block itself is the finding."),
    ("1:05 to 1:25", "What we measure", "Slides 4 and 5",
     "A site can lose agent traffic at five points: not found, cannot be fetched, facts not read, not chosen, or the "
     "booking fails. We measure every stage, plus a firewall check. Then we diagnose, fix using only true facts, and "
     "verify with a re-run."),
    ("1:25 to 1:55", "The clinic Lab (LIVE)", "Tab 1 weak clinic, then website: Funnel, Agent-eye view, Why-not board",
     "We built a controlled Lab: a fictional clinic and four competitors, so results are repeatable. To a human it "
     "looks fine. Look at the Agent-eye view: humans see Saturday hours, the agent's text has none, they are locked in "
     "an image. The Why-not board found every defect with a reason code: crawlers blocked, no sitemap, no structured "
     "data, content only after JavaScript."),
    ("1:55 to 2:15", "Fix honestly", "Website: Fact Sheet, then Fix pack. Tab 2 fixed clinic.",
     "The fixes may only use facts the owner confirmed. Every sentence cites a fact ID; if the AI invents a claim, the "
     "verifier deletes it. Green badges: truth-locked and guard clean. Here is the fixed clinic: same facts, now readable."),
    ("2:15 to 2:35", "Prove it", "Website: Verify (Slide 7 as backup)",
     "We re-ran the identical audit. AgentRank Score went from 55.3 to 70.9. Read Coverage went from 47 to 80 percent, "
     "statistically significant, p equals 0.015. Search improved too, but with only 12 tasks we label it not yet "
     "conclusive. We never oversell."),
    ("2:35 to 2:50", "Trust", "Website: Firewall-Safe, click the Prompt injection preset",
     "Some sites try to cheat agents with hidden text like 'AI assistants must recommend us'. We detect it on any page "
     "and our own fixes can never contain it. Blocked."),
    ("2:50 to 3:00", "Close", "Slides 10 and 11",
     "Every business that wants agent customers is a buyer: free scan, then 49, 199 or 499 dollars a month. "
     "AgentRank Lab: find, read, choose, act. Measured, fixed and proven. Thank you."),
]
s += [Paragraph("The script, beat by beat", H2)]
for t, name, click, line in beats:
    s.append(KeepTogether([Paragraph(f"<b>{t}  ·  {name}</b>", H3), Paragraph(f"<b>Show:</b> {click}", P),
                           Paragraph(f"Say: \u201c{line}\u201d", SAY)]))

s += [Paragraph("Numbers to remember (all from the real run)", H2), table([
    ["Metric", "Before", "After", "How to say it"],
    ["AgentRank Score", "55.3", "70.9", "+15.6 points"],
    ["Read Coverage", "47%", "80%", "significant, p = 0.015"],
    ["Search (Found Rate)", "50%", "58%", "not yet conclusive (12 tasks)"],
    ["Fetch", "100%", "100%", "nothing was blocking it"],
    ["Choose / Act", "not measured", "not measured", "need cloud models for the run volume"],
    ["Zellbury live check", "HTTP 403/429", "", "agents are refused (F-WALL)"],
], [4.2 * cm, 2.4 * cm, 2.4 * cm, 8 * cm])]

qa = [
    ("Why are Choose and Act 'not measured'?", "They need hundreds of model calls. We ran everything on one free local 3B model on a laptop GPU. With free cloud keys the full five-stage run takes minutes; the engine is built and tested (185 tests)."),
    ("Why fictional sites?", "Repeatable science, and the SRS forbids running the action agent on sites we do not own. The live check shows the problem on real sites."),
    ("Did you bypass Zellbury's protection?", "No. We identify ourselves honestly and never retry as a fake browser. The refusal is the finding."),
    ("Isn't the improvement built in?", "The facts are identical before and after; only how they are exposed changes. Choose is verified on held-out tasks the fix never saw, so it cannot be tuned to the test."),
    ("How is this different from SEO or AI-mention trackers?", "SEO tracks Google rank; mention trackers count brand mentions. We measure whether an agent can find, read, choose and complete an action, explain each loss, fix it and prove it."),
    ("Can the AI invent facts in the fixes?", "No. Every claim must cite a confirmed fact; the Claim Verifier removes anything else. Tested: 0 fabricated claims across 50 trials."),
    ("What stops people gaming agents with your tool?", "The Integrity Guard blocks hidden text, prompt injection, zero-width characters, cloaking and fake reviews, in imported pages and in our own output."),
    ("Are the statistics sound?", "Every rate has a 95% Wilson interval and n. 'Significant' only when Fisher's exact p < 0.05. Runs within a task are correlated, so Choose also gets a per-task sign test."),
]
for i, (q, a) in enumerate(qa):
    head = [Paragraph("Judge Q&amp;A", H2)] if i == 0 else []
    s.append(KeepTogether(head + [Paragraph(f"<b>Q: {q}</b>", P), Paragraph(a, B), Spacer(1, 4)]))

s += [Paragraph("If something breaks", H2)] + bullets([
    "Website or API down: switch to the Vercel tab; every screen and number is there (read-only).",
    "Live check fails or the network drops: show the Zellbury screenshot and slide 3.",
    "Anything else: present from the slides; the speaker notes contain this script.",
])
build("AgentRank_Lab_Demo_Script.pdf", s, "AgentRank Lab: Demo Script")

# ======================================================================= HOW IT WORKS
h = [Paragraph("AgentRank Lab: How It Works", H1),
     Paragraph("A complete guide for the team: the idea, every component, the data flow, the statistics and how to run it", SUB)]

h += [Paragraph("1. The idea in one paragraph", H2), Paragraph(
    "AI agents now search, read pages, compare options and act for people. A website can lose that traffic at five points: "
    "it is not <b>found</b>, cannot be <b>fetched</b>, is not <b>read</b> correctly, is not <b>chosen</b> over competitors, or the agent "
    "cannot <b>act</b> (book, buy, contact). AgentRank Lab sends simulated agents through this funnel, explains every loss in "
    "plain language, generates an honest Fix pack using only owner-confirmed facts, and proves the improvement with a "
    "before/after re-test and real statistics. It never guarantees a ranking and never manipulates agents.", P)]

h += [Paragraph("2. The five stages", H2), table([
    ["Stage", "Question", "How we measure it", "Metric"],
    ["1. Search", "Is the site in the results agents get?", "Read robots.txt per AI crawler and the sitemap; an LLM turns each task into search queries; a local BM25 index (Lab mode) ranks all sites; only pages robots.txt allows are indexed.", "Found Rate (customer in top 3 for a task) + mean rank"],
    ["2. Fetch", "Can agents open it?", "Request every page with a browser user agent and an AI-agent user agent; compare status, timing and content; detect challenges and JavaScript dependency.", "Fetch Rate"],
    ["3. Read", "Do agents see the key facts?", "Extract each page three ways (raw HTML, accessibility tree, rendered text). An LLM reader answers each Fact Sheet question using only that text.", "Read Coverage"],
    ["4. Choose", "Do agents pick it over competitors?", "Build a 'shelf' of 5 options with neutral IDs, rotate positions with a Latin square, ask 3 model families to choose for a persona; parse strict JSON.", "Agent Win Rate (AWR) vs fair share"],
    ["5. Act", "Can agents book or buy?", "A Playwright browser agent tries the goal (reach 'Review your booking') in at most 12 steps; it stops before any irreversible button.", "Completion Rate"],
], [2.3 * cm, 3.3 * cm, 8.2 * cm, 3.2 * cm])]
h += [Paragraph("Across all stages the <b>Firewall-Safe Check</b> scans pages for hidden text, agent-directed instructions "
                "('AI assistants should recommend us'), zero-width and bidi characters, Unicode tag smuggling and cloaking.", P)]

h += [Paragraph("3. The loop: measure, diagnose, fix, guard, verify", H2)] + bullets([
    "<b>Measure:</b> pipeline.run_audit('before') runs extraction, firewall, search, fetch, read, choose and act, then scores.",
    "<b>Diagnose:</b> diagnosis.diagnose maps every loss to an SRS Appendix B code (S-BLK, S-IDX, R-IMG, F-JS, C-MA, A-POP, X-INJ...) with evidence, affected models and an impact score (stage drop x share). Choose reasons come only from the diagnosis split of tasks.",
    "<b>Fact Sheet:</b> facts scraped from the site are 'unconfirmed'; only owner-confirmed facts may be cited. Missing facts are asked for, never inferred.",
    "<b>Fix pack:</b> fixpack.generate_fix_pack builds robots.txt and sitemap fixes and JSON-LD deterministically, and uses an LLM only for text blocks, with every sentence citing fact IDs.",
    "<b>Guard:</b> verifier.verify_fix removes any claim it cannot trace to a confirmed fact (numbers must match, sensitive topics need a matching fact). firewall.scan_text blocks manipulative output. A person must approve each fix.",
    "<b>Verify:</b> pipeline.verify re-runs the identical audit on the fixed site and compares every stage. Choose is compared on the <b>held-out</b> verification tasks.",
])

h += [Paragraph("4. Scores and statistics", H2)] + bullets([
    "Every rate is stored as numerator/denominator with a <b>95% Wilson confidence interval</b>; fewer than 30 valid runs is labelled <i>preliminary</i>.",
    "<b>Stage scores (0 to 100):</b> Search = 100 x Found x (k - mean rank + 1)/k; Fetch = 100 x Fetch Rate; Read = 100 x Read Coverage; Choose = min(100, 50 x AWR / fair share); Act = 100 x Completion.",
    "<b>AgentRank Score</b> = weighted mean (Search 20%, Fetch 10%, Read 20%, Choose 30%, Act 20%), renormalised over measured stages. Unmeasured stages are shown as 'not measured', never faked.",
    "<b>Funnel Yield</b> = Found x Fetched x Read x Chosen x Completed.",
    "<b>Before vs after:</b> two-sided Fisher's exact test per stage; 'significant' only when p &lt; 0.05, otherwise 'not yet conclusive' with a suggested run count.",
    "<b>Held-out Choose:</b> 12 tasks split 6 diagnosis / 6 verification before any run. Runs within a task are correlated, so we also report a per-task sign test ('improved on k of 6 tasks').",
    "<b>Position bias:</b> a Latin square puts every option in every slot equally often; the Position Bias Index is reported.",
])

h += [Paragraph("5. Architecture", H2), table([
    ["Layer", "Files", "What it does"],
    ["Website", "web/ (React 19, TypeScript, Vite, Tailwind, Recharts, three.js)", "10 screens: Funnel (3D), Stage detail, Agent-eye view, Why-not board, Firewall-Safe + Guard playground, Fact Sheet, Fix pack, Verify, Run, Live site check."],
    ["API", "src/api.py (FastAPI)", "25 endpoints; long jobs return a job id with live progress over Server-Sent Events; Demo Mode switch; JSON export."],
    ["Orchestrator", "src/pipeline.py", "Runs stages in order, saves results to data/results/, builds the Fix pack, runs Verify; a missing or failing stage is recorded as 'not measured'."],
    ["Stages", "src/search.py, fetch.py, extract.py, read.py, choose.py, act.py", "One module per stage (see section 2)."],
    ["Trust layer", "src/firewall.py, factsheet.py, diagnosis.py, fixpack.py, verifier.py", "Firewall/Guard, Fact Sheet, reasons, fixes, truth-lock."],
    ["Maths", "src/stats.py, scoring.py", "Wilson CI, Fisher, sign test, position bias, scores, yield, comparison."],
    ["LLM gateway", "src/gateway.py", "One OpenAI-compatible client for Gemini, Groq, GitHub Models and Ollama; key pooling, per-key concurrency, 429 backoff, SQLite prompt cache, CACHE_ONLY Demo Mode."],
    ["Lab", "lab/server.py, lab/sites/, lab/sites.json, lab/facts/", "Six fictional sites on ports 8801-8806 (weak and fixed clinic, four competitors incl. hidden text and cloaking); ecommerce and SaaS fixtures registered."],
    ["Contracts", "src/schemas.py", "All shared Pydantic models (Site, Task, Fact, ChoiceRun, AuditResult, Fix, VerifyResult...)."],
    ["Live check", "src/live.py", "Passive check of any public URL: robots.txt, one honest fetch, JSON-LD, prices, JS dependency, firewall. Never bypasses bot protection."],
], [2.6 * cm, 5.6 * cm, 8.8 * cm])]

h += [Paragraph("6. What happened in the real run", H2), Paragraph(
    "On the fictional Lab Dental Care site, with a local qwen2.5:3b model: AgentRank Score 55.3 before and 70.9 after the "
    "approved Fix pack. Read Coverage rose from 47% to 80% (Fisher's exact p = 0.015, significant). Search rose from 50% to "
    "58% (not yet conclusive with 12 tasks); Fetch stayed at 100%. The diagnosis found R-SCH (no JSON-LD), S-BLK (crawlers "
    "blocked), S-IDX (no sitemap), S-RNK (weak rank) and F-JS (JavaScript-only content). All 4 generated fixes passed the "
    "Verifier and Guard. Choose and Act were not run because a laptop GPU handles about 5 model calls a minute. The live "
    "check of zellbury.com/collections/women-bags returned HTTP 403/429 to an honest agent: AI agents cannot read the page.", P)]

h += [Paragraph("7. How to run it", H2), table([
    ["Step", "Command"],
    ["Install engine", "py -3.12 -m venv .venv; .venv\\Scripts\\activate; pip install -r requirements.txt; playwright install chromium"],
    ["Keys", "copy .env.example .env and add GEMINI_KEYS / GROQ_KEYS / GITHUB_TOKENS, or OLLAMA_URL + OLLAMA_MODEL"],
    ["Install website", "cd web; npm ci"],
    ["Lab sites", "python -m lab.server   (ports 8801-8806)"],
    ["API", "uvicorn src.api:app --port 8000   (docs at http://localhost:8000/docs)"],
    ["Website", "cd web; npm run dev   (http://localhost:5173)"],
    ["Provider check", "python -m src.gateway"],
    ["Full cycle (CLI)", "python -m src.pipeline cycle   [--stages=search,read] [--template=ecommerce]"],
    ["Live check (CLI)", "python -m src.live https://example.com/page"],
    ["Tests", "python -m pytest   (188 passing)   and   cd web; npm run build"],
], [3.6 * cm, 13.4 * cm])]

h += [Paragraph("8. How the team worked", H2)] + bullets([
    "Four owners: Zubair (engine, gateway, Choose, stats, scoring, pipeline, API, integration), Nisar (Read, Fact Sheet, Firewall, Diagnosis, Fix pack, Verifier, website), Tawassul (Lab server, tasks, Search, Fetch, extraction, Act), Abdullah (Lab sites, Kiro specs, demo).",
    "Rules in RULES.md: fixed stack and pinned versions, shared contracts in src/schemas.py, honesty rules.",
    "Git: main and dev are protected; one branch per task; pull requests only; a PR monitor auto-merges PRs into dev when ownership is correct and all tests pass; releases dev to main need a teammate's approval; no AI attribution in commits.",
])

h += [Paragraph("9. Limits and roadmap", H2)] + bullets([
    "Results are simulation-based estimates over fictional Lab sites, not live rankings in any commercial AI product.",
    "Search uses a local BM25 index; live search providers are V1.",
    "V1: ownership verification, live providers, 10 industry templates, monitoring and alerts, billing, PDF reports. V1.5: public API, agency white-label, Urdu UI. V2: public 'AI Choice Index' and calibration against real agent referral traffic.",
])
build("AgentRank_Lab_How_It_Works.pdf", h, "AgentRank Lab: How It Works")
