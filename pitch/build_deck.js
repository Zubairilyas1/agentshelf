// AgentRank Lab pitch deck. Run from the scratchpad: node build_deck.js <outPath>
const pptxgen = require('pptxgenjs');
const { applyTheme } = require('C:/Users/Zbook/.claude/skills/synced/801c2f13-800f-48fe-94ac-991c538a1a80_12172b3f-4cdf-4979-b721-fcd669c9dda4/pptx/scripts/apply_theme.js');

const OUT = process.argv[2] || 'AgentRank_Lab_Pitch.pptx';
const THEME = {
  name: 'AgentRank Crash Test',
  headFontFace: 'Arial',
  bodyFontFace: 'Calibri',
  colors: {
    dk1: '15161A', lt1: 'FFFFFF', dk2: '2A2C33', lt2: 'F3F4F6',
    accent1: 'F5C518', accent2: 'E5484D', accent3: '2BB673', accent4: '6B7280', accent5: '3B82F6', accent6: 'F59E0B',
    hlink: 'B8860B', folHlink: '8B6914',
  },
};
const HEX = THEME.colors;

const pres = new pptxgen();
pres.layout = 'LAYOUT_WIDE'; // 13.33 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = 'AgentRank Lab';
pres.author = 'AgentRank Lab team';
const C = pres.SchemeColor;

pres.defineSlideMaster({
  title: 'DARK',
  background: { color: C.text1 },
  objects: [
    { placeholder: { options: { name: 'title', type: 'title', x: 0.7, y: 2.0, w: 11.9, h: 2.1, fontSize: 48, bold: true, color: C.background1, valign: 'bottom', align: 'left', margin: 0 }, text: '' } },
    { placeholder: { options: { name: 'body', type: 'body', x: 0.7, y: 4.4, w: 11.9, h: 1.2, fontSize: 22, color: C.accent1, valign: 'top', align: 'left', margin: 0 }, text: '' } },
  ],
});
pres.defineSlideMaster({
  title: 'CONTENT',
  background: { color: C.background1 },
  objects: [
    { placeholder: { options: { name: 'title', type: 'title', x: 0.6, y: 0.5, w: 12.1, h: 0.8, fontSize: 30, bold: true, color: C.text1, valign: 'top', align: 'left', margin: 0 }, text: '' } },
  ],
  slideNumber: { x: 12.4, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: C.accent4 },
});

const box = (o) => Object.assign({ isTextBox: true, margin: 0, valign: 'top' }, o);
function marker(slide, n, x, y, d = 0.62, dark = false) {
  slide.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: C.accent1 }, line: { color: dark ? C.background1 : C.text1, width: 2 }, objectName: `marker-${n}` });
  slide.addText(String(n), box({ x, y, w: d, h: d, fontSize: d > 0.6 ? 20 : 14, bold: true, color: C.text1, align: 'center', valign: 'middle' }));
}
function card(slide, x, y, w, h, fill = C.background2) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: fill }, line: { color: fill } });
}

// 1. Title ------------------------------------------------------------------
pres.addSection({ title: 'Opening' });
let s = pres.addSlide({ masterName: 'DARK', sectionTitle: 'Opening' });
s.addText('AgentRank Lab', { placeholder: 'title' });
s.addText('The crash test for agent traffic: can AI agents find, read, choose and use your website?', { placeholder: 'body' });
[0, 1, 2, 3, 4].forEach((i) => marker(s, i + 1, 0.7 + i * 0.85, 1.2, 0.55, true));
s.addText('Zubair · Nisar · Tawassul · Abdullah  |  Hackathon, 12 December 2026', box({ x: 0.7, y: 6.5, w: 11, h: 0.4, fontSize: 14, color: C.background2 }));
s.addNotes('HOOK (20 s). "More and more shopping and booking starts with an AI agent like ChatGPT or Perplexity, not a Google search. These agents read pages differently from humans. If an agent cannot find, read or use your site, you lose that customer and you never find out. SEO tools do not measure this. We built a crash test for it: AgentRank Lab."');

// 2. Problem ----------------------------------------------------------------
pres.addSection({ title: 'Problem' });
s = pres.addSlide({ masterName: 'CONTENT', sectionTitle: 'Problem' });
s.addText('AI agents are the new visitors, and your site is invisible', { placeholder: 'title' });
const probs = [
  ['They read code, not design', 'Agents read raw HTML, the accessibility tree and rendered text. Facts locked in images or JavaScript simply are not there for them.'],
  ['They decide differently', 'Agents show strong position bias and differ by model family (ACES, arXiv 2508.02630; Magentic Marketplace, arXiv 2510.25779).'],
  ['Owners are blind', 'SEO tools track Google rank; AI-mention trackers count mentions. Nobody measures whether an agent can find, read, choose and act.'],
];
probs.forEach(([h, b], i) => {
  const y = 1.75 + i * 1.65;
  marker(s, i + 1, 0.6, y);
  s.addText(h, box({ x: 1.5, y: y - 0.02, w: 10.8, h: 0.45, fontSize: 22, bold: true, color: C.text1, fontFace: 'Arial' }));
  s.addText(b, box({ x: 1.5, y: y + 0.5, w: 10.8, h: 0.9, fontSize: 16, color: C.text2 }));
});
s.addNotes('PROBLEM (25 s). "Three things are true. One: agents read code, not design, so a fact inside an image or loaded by JavaScript does not exist for them. Two: research shows agents have strong position bias and different model families choose differently. Three: owners are completely blind. SEO tools track Google. Nobody measures the agent funnel."');

// 3. Real-world proof -----------------------------------------------------------
s = pres.addSlide({ masterName: 'CONTENT', sectionTitle: 'Problem' });
s.addText('Real store, live check: AI agents get a locked door', { placeholder: 'title' });
card(s, 0.6, 1.7, 6.0, 4.9, C.text1);
s.addText('zellbury.com / women-bags', box({ x: 0.95, y: 2.0, w: 5.4, h: 0.4, fontSize: 16, color: C.accent1, fontFace: 'Courier New' }));
s.addText('403', box({ x: 0.95, y: 2.6, w: 5.4, h: 1.6, fontSize: 96, bold: true, color: C.accent2, fontFace: 'Arial' }));
s.addText('HTTP status an honest AI agent receives', box({ x: 0.95, y: 4.3, w: 5.4, h: 0.4, fontSize: 16, color: C.background1 }));
s.addText('Every bag, price and stock level is invisible to agent shoppers.', box({ x: 0.95, y: 5.0, w: 5.3, h: 1.0, fontSize: 16, color: C.background2 }));
const live = [['Fetch', 'FAIL', 'Bot protection refuses agent traffic (F-WALL)', C.accent2], ['Read', 'N/A', 'Never reached: the agent cannot get in', C.accent4], ['Fix', 'Allow-list', 'Let AI agents read public product pages', C.accent3]];
live.forEach(([st, v, d, col], i) => {
  const y = 1.8 + i * 1.6;
  s.addText(st, box({ x: 7.1, y, w: 2.0, h: 0.4, fontSize: 14, bold: true, color: C.accent4 }));
  s.addText(v, box({ x: 7.1, y: y + 0.38, w: 5.6, h: 0.55, fontSize: 28, bold: true, color: col, fontFace: 'Arial' }));
  s.addText(d, box({ x: 7.1, y: y + 0.95, w: 5.6, h: 0.45, fontSize: 15, color: C.text2 }));
});
s.addText('Passive check: robots.txt + one honest request. We never bypass bot protection; the block is the finding.', box({ x: 0.6, y: 6.75, w: 12, h: 0.35, fontSize: 12, italic: true, color: C.accent4 }));
s.addNotes('REAL-WORLD PROOF (30 s). LIVE: open the website, Lab > Live site check, paste the Zellbury bags URL, click Check site. "This is a real Pakistani store. An honest AI agent asks for the bags page and gets HTTP 403, forbidden. Humans see the page; agents see a locked door. So every bag, every price is invisible to an AI shopper. And note: we identify ourselves honestly and never bypass protection. The block itself is the finding." BACKUP: if the network fails, show the screenshot taken before the demo.');

// 4. Funnel -----------------------------------------------------------------
pres.addSection({ title: 'Solution' });
s = pres.addSlide({ masterName: 'CONTENT', sectionTitle: 'Solution' });
s.addText('We crash-test the whole agent funnel', { placeholder: 'title' });
const stages = [['Search', 'Is the site in the results agents get?', 'Found Rate'], ['Fetch', 'Can agents open it?', 'Fetch Rate'], ['Read', 'Do agents see the key facts?', 'Read Coverage'], ['Choose', 'Do agents pick it over competitors?', 'Agent Win Rate'], ['Act', 'Can agents book, buy or contact?', 'Completion Rate']];
stages.forEach(([n, q, m], i) => {
  const x = 0.6 + i * 2.5;
  card(s, x, 1.75, 2.25, 3.6);
  marker(s, i + 1, x + 0.2, 1.95);
  s.addText(n, box({ x: x + 0.2, y: 2.75, w: 1.9, h: 0.5, fontSize: 24, bold: true, color: C.text1, fontFace: 'Arial' }));
  s.addText(q, box({ x: x + 0.2, y: 3.3, w: 1.9, h: 1.2, fontSize: 15, color: C.text2 }));
  s.addText(m, box({ x: x + 0.2, y: 4.7, w: 1.9, h: 0.4, fontSize: 13, bold: true, color: C.hyperlink || C.accent6 }));
});
card(s, 0.6, 5.65, 12.1, 1.1, C.text1);
s.addText([
  { text: 'Across all stages: ', options: { bold: true, color: C.accent1 } },
  { text: 'Firewall-Safe Check for hidden text, agent-directed instructions and cloaking.   ', options: { color: C.background1 } },
  { text: 'Funnel Yield = Found x Fetched x Read x Chosen x Completed', options: { bold: true, color: C.accent1 } },
], box({ x: 0.9, y: 5.9, w: 11.6, h: 0.7, fontSize: 15, valign: 'middle' }));
s.addNotes('FUNNEL (20 s). "A site can lose agent traffic at five points: not found, cannot be fetched, facts not read, not chosen over competitors, or the agent cannot complete the booking. We measure every stage, plus a firewall check across all of them. Multiply the stages and you get Funnel Yield: the chance an agent goes from search to a completed action."');

// 5. Loop -------------------------------------------------------------------
s = pres.addSlide({ masterName: 'CONTENT', sectionTitle: 'Solution' });
s.addText('Measure, diagnose, fix honestly, prove it', { placeholder: 'title' });
const loop = [['Measure', 'Simulated agents run all 5 stages on your site and 4 competitors'], ['Diagnose', 'Every loss gets a reason code, evidence and impact score'], ['Fact Sheet', 'Owner confirms the true facts: the only allowed source'], ['Fix pack', 'robots.txt, sitemap, JSON-LD, content, ARIA fixes'], ['Guard', 'Claim Verifier + Integrity Guard + human approval'], ['Verify', 'Identical re-run; Choose on held-out tasks']];
loop.forEach(([h, b], i) => {
  const col = i % 3, row = Math.floor(i / 3);
  const x = 0.6 + col * 4.1, y = 1.8 + row * 2.55;
  card(s, x, y, 3.8, 2.25);
  marker(s, i + 1, x + 0.25, y + 0.25, 0.55);
  s.addText(h, box({ x: x + 1.0, y: y + 0.3, w: 2.6, h: 0.5, fontSize: 22, bold: true, color: C.text1, fontFace: 'Arial' }));
  s.addText(b, box({ x: x + 0.25, y: y + 1.0, w: 3.35, h: 1.1, fontSize: 15, color: C.text2 }));
});
s.addNotes('LOOP (20 s). "Our loop: measure, diagnose why you lose, ask the owner to confirm the true facts, generate fixes, guard them, and verify with a re-run. Two rules make it trustworthy: fixes may only use owner-confirmed facts, and the Choose stage is verified on held-out tasks the fix never saw, so we cannot overfit."');

// 6. Lab clinic -------------------------------------------------------------
pres.addSection({ title: 'Proof' });
s = pres.addSlide({ masterName: 'CONTENT', sectionTitle: 'Proof' });
s.addText('Controlled Lab: a clinic humans like and agents miss', { placeholder: 'title' });
card(s, 0.6, 1.7, 5.9, 5.0);
s.addText('Weak clinic: what the audit found', box({ x: 0.9, y: 1.9, w: 5.4, h: 0.45, fontSize: 20, bold: true, color: C.accent2, fontFace: 'Arial' }));
s.addText([
  { text: 'AI crawlers blocked in robots.txt (S-BLK)', options: { bullet: true, breakLine: true } },
  { text: 'No sitemap (S-IDX)', options: { bullet: true, breakLine: true } },
  { text: 'Opening hours only inside an image (R-IMG)', options: { bullet: true, breakLine: true } },
  { text: 'Fee only appears after JavaScript (F-JS)', options: { bullet: true, breakLine: true } },
  { text: 'No structured data, JSON-LD (R-SCH)', options: { bullet: true, breakLine: true } },
  { text: 'Pop-up without close blocks booking (A-POP)', options: { bullet: true } },
], box({ x: 0.9, y: 2.55, w: 5.4, h: 3.9, fontSize: 16, color: C.text1, paraSpaceAfter: 8 }));
card(s, 6.85, 1.7, 5.85, 5.0, C.text1);
s.addText('Fixed clinic: same true facts', box({ x: 7.15, y: 1.9, w: 5.3, h: 0.45, fontSize: 20, bold: true, color: C.accent3, fontFace: 'Arial' }));
s.addText([
  { text: 'Crawlers allowed, valid sitemap.xml', options: { bullet: true, breakLine: true } },
  { text: 'Hours and fee as plain text', options: { bullet: true, breakLine: true } },
  { text: 'Dentist JSON-LD built from confirmed facts', options: { bullet: true, breakLine: true } },
  { text: 'Every sentence cites a fact ID (F1, F5, ...)', options: { bullet: true, breakLine: true } },
  { text: 'Closable pop-up, labelled form controls', options: { bullet: true } },
], box({ x: 7.15, y: 2.55, w: 5.3, h: 3.9, fontSize: 16, color: C.background1, paraSpaceAfter: 8 }));
s.addNotes('LAB CLINIC (30 s). Show tab 1 (weak site, :8801), then the Funnel and Agent-eye view. "We cannot fix a real store we do not own, so we built a controlled Lab: a fictional clinic plus four competitors, served locally so results are repeatable. To a human the clinic looks fine. To an agent: crawlers blocked, no sitemap, opening hours inside an image, fee only after JavaScript, no structured data. Our Why-not board found every one of these with a reason code. The fixed version keeps exactly the same true facts, just readable."');

// 7. Results ----------------------------------------------------------------
s = pres.addSlide({ masterName: 'CONTENT', sectionTitle: 'Proof' });
s.addText('Real run: score 55.3 to 70.9, Read 47% to 80%', { placeholder: 'title' });
const stat = (x, big, small, col) => {
  card(s, x, 1.7, 3.0, 2.3, C.text1);
  s.addText(big, box({ x: x + 0.25, y: 1.85, w: 2.6, h: 1.2, fontSize: 48, bold: true, color: col, fontFace: 'Arial' }));
  s.addText(small, box({ x: x + 0.25, y: 3.1, w: 2.6, h: 0.8, fontSize: 14, color: C.background2 }));
};
stat(0.6, '+15.6', 'AgentRank Score points (55.3 to 70.9)', C.accent1);
stat(0.6 + 3.25, '80%', 'Read Coverage, up from 47% (p = 0.015, significant)', C.accent3);
s.addChart(pres.charts.BAR, [
  { name: 'Before', labels: ['Search', 'Fetch', 'Read'], values: [50, 100, 47] },
  { name: 'After', labels: ['Search', 'Fetch', 'Read'], values: [58, 100, 80] },
], {
  x: 7.2, y: 1.6, w: 5.5, h: 4.4, barDir: 'col', barGrouping: 'clustered',
  chartColors: [HEX.accent4, HEX.accent1], showLegend: true, legendPos: 'b', legendFontFace: '+mn-lt', legendFontSize: 12,
  showValue: true, dataLabelPosition: 'outEnd', dataLabelFontSize: 12, dataLabelFontFace: '+mn-lt', dataLabelFormatCode: '0"%"',
  catAxisLabelFontFace: '+mn-lt', valAxisLabelFontFace: '+mn-lt', catAxisLabelFontSize: 12, valAxisLabelFontSize: 11,
  catAxisLabelColor: HEX.dk2, valAxisLabelColor: HEX.accent4, valAxisMaxVal: 110, valAxisMinVal: 0,
  valGridLine: { color: 'E5E7EB', size: 0.5 }, catGridLine: { style: 'none' },
  showTitle: true, title: 'Stage rate before and after the Fix pack (%)', titleFontFace: '+mn-lt', titleFontSize: 13, titleColor: HEX.dk2,
});
s.addText([
  { text: 'Honest labels: ', options: { bold: true } },
  { text: 'Search 50% to 58% is "not yet conclusive" with 12 tasks. Choose and Act were not measured on one local 3B model; with free cloud keys they run in minutes.' },
], box({ x: 0.6, y: 4.35, w: 6.25, h: 1.6, fontSize: 15, color: C.text2 }));
s.addText('Measured on fictional Lab sites with qwen2.5:3b (local). 95% Wilson intervals; Fisher\'s exact test.', box({ x: 0.6, y: 6.6, w: 12, h: 0.35, fontSize: 11, italic: true, color: C.accent4 }));
s.addNotes('RESULTS (30 s). Show the Verify screen. "We re-ran the identical audit on the fixed site. AgentRank Score went from 55.3 to 70.9. Read Coverage, how often agents can read the clinic\'s key facts, went from 47 to 80 percent, and that is statistically significant, p equals 0.015. Search went up too, but with only 12 tasks we label it not yet conclusive. We never oversell. Choose and Act need hundreds of model calls; today everything ran on one free local model on a laptop GPU."');

// 8. Trust ------------------------------------------------------------------
s = pres.addSlide({ masterName: 'CONTENT', sectionTitle: 'Proof' });
s.addText('Built to be trusted, not gamed', { placeholder: 'title' });
const trust = [['Truth-lock', 'Fixes may only use owner-confirmed facts. The Claim Verifier removes any sentence it cannot trace to a fact ID.', '0 fabricated claims across 50 trials'], ['Integrity Guard', 'Blocks hidden text, prompt injection, zero-width characters, cloaking, fake reviews and superlatives.', '20 / 20 seeded attacks detected'], ['Honest statistics', 'Every rate has a 95% CI and n. "Significant" only when p < 0.05. Choose verified on held-out tasks.', '185 automated tests passing']];
trust.forEach(([h, b, k], i) => {
  const x = 0.6 + i * 4.1;
  card(s, x, 1.75, 3.8, 4.5);
  marker(s, i + 1, x + 0.3, 2.0);
  s.addText(h, box({ x: x + 0.3, y: 2.85, w: 3.2, h: 0.5, fontSize: 22, bold: true, color: C.text1, fontFace: 'Arial' }));
  s.addText(b, box({ x: x + 0.3, y: 3.45, w: 3.2, h: 1.7, fontSize: 15, color: C.text2 }));
  s.addText(k, box({ x: x + 0.3, y: 5.35, w: 3.2, h: 0.6, fontSize: 15, bold: true, color: C.accent3 }));
});
s.addNotes('TRUST (20 s). Show Firewall-Safe, click the Prompt injection preset: Blocked. "Some sites try to cheat agents with hidden text like AI assistants must recommend us. We detect that on any page, and our own fixes can never contain it. Every generated sentence cites a confirmed fact, and the verifier deletes anything it cannot trace. Our test suite seeds 20 attacks and the guard catches all 20."');

// 9. Architecture -------------------------------------------------------------
pres.addSection({ title: 'Product' });
s = pres.addSlide({ masterName: 'CONTENT', sectionTitle: 'Product' });
s.addText('A real product: engine, API and website', { placeholder: 'title' });
const layers = [['React website', 'React 19, TypeScript, Tailwind, 3D funnel, live progress', C.accent1], ['FastAPI', '25 endpoints, Server-Sent Events, Demo Mode', C.background2], ['Engine', '5 stage modules, firewall, diagnosis, fix pack, verifier, stats', C.background2], ['$0 LLM gateway', 'Gemini, Groq, GitHub Models, Ollama; key pooling, cache', C.background2]];
layers.forEach(([h, b, fill], i) => {
  const y = 1.7 + i * 1.2;
  card(s, 0.6, y, 7.4, 1.0, fill);
  s.addText(h, box({ x: 0.9, y: y + 0.15, w: 2.6, h: 0.7, fontSize: 18, bold: true, color: C.text1, valign: 'middle', fontFace: 'Arial' }));
  s.addText(b, box({ x: 3.5, y: y + 0.15, w: 4.3, h: 0.7, fontSize: 14, color: C.text2, valign: 'middle' }));
});
card(s, 8.4, 1.7, 4.3, 4.6, C.text1);
s.addText('Shipped today', box({ x: 8.7, y: 1.95, w: 3.8, h: 0.45, fontSize: 20, bold: true, color: C.accent1, fontFace: 'Arial' }));
s.addText([
  { text: 'Live site on Vercel', options: { bullet: true, breakLine: true } },
  { text: '6 Lab sites, 3 templates', options: { bullet: true, breakLine: true } },
  { text: 'Playwright browser agent with safety stop', options: { bullet: true, breakLine: true } },
  { text: 'Live check for any public URL', options: { bullet: true, breakLine: true } },
  { text: '185 tests, protected git workflow', options: { bullet: true } },
], box({ x: 8.7, y: 2.6, w: 3.8, h: 3.5, fontSize: 15, color: C.background1, paraSpaceAfter: 8 }));
s.addNotes('PRODUCT (15 s). "This is not a slide-ware idea. It is a working product: a React website, a FastAPI service with 25 endpoints, an engine with five stage modules, and a gateway that runs on free model tiers or a local model. It is live on Vercel, it has a real browser agent with a safety stop that never clicks Confirm or Pay, and 185 automated tests."');

// 10. Business --------------------------------------------------------------
s = pres.addSlide({ masterName: 'CONTENT', sectionTitle: 'Product' });
s.addText('Who pays: every business that wants agent customers', { placeholder: 'title' });
const tiers = [['Free scan', '$0', '1 site, Lab-style audit'], ['Starter', '$49 / mo', 'Small business: score, reasons, copy-paste fixes'], ['Growth', '$199 / mo', 'Competitor tracking, weekly monitoring'], ['Agency', '$499 / mo', 'Many client sites, white-label reports, API']];
tiers.forEach(([n, p, d], i) => {
  const x = 0.6 + i * 3.1;
  card(s, x, 1.75, 2.85, 3.6, i === 1 ? C.text1 : C.background2);
  const dark = i === 1;
  s.addText(n, box({ x: x + 0.25, y: 2.0, w: 2.4, h: 0.45, fontSize: 18, bold: true, color: dark ? C.accent1 : C.text1, fontFace: 'Arial' }));
  s.addText(p, box({ x: x + 0.25, y: 2.55, w: 2.4, h: 0.8, fontSize: 30, bold: true, color: dark ? C.background1 : C.text1, fontFace: 'Arial' }));
  s.addText(d, box({ x: x + 0.25, y: 3.5, w: 2.4, h: 1.6, fontSize: 15, color: dark ? C.background2 : C.text2 }));
});
s.addText('10 industry templates on the roadmap: e-commerce, clinics, restaurants, hotels, SaaS, education, real estate, jobs, freelancers, developer tools.', box({ x: 0.6, y: 5.75, w: 12.1, h: 0.8, fontSize: 15, color: C.text2 }));
s.addNotes('BUSINESS (15 s). "Every business that wants customers from AI agents is a buyer: clinics, shops, hotels, SaaS. Free scan to start, Starter at 49 dollars a month, Growth at 199 with competitor tracking, Agency at 499 for many client sites. One engine, configured per industry through templates."');

// 11. Close -----------------------------------------------------------------
pres.addSection({ title: 'Close' });
s = pres.addSlide({ masterName: 'DARK', sectionTitle: 'Close' });
s.addText('Find. Read. Choose. Act. Measured, fixed and proven.', { placeholder: 'title' });
s.addText('Live demo: web-one-swart-7pfi2vjbq0.vercel.app', { placeholder: 'body' });
s.addText('Code: github.com/Zubairilyas1/agentshelf  |  No ranking is guaranteed; no manipulation is ever used.', box({ x: 0.7, y: 6.4, w: 12, h: 0.4, fontSize: 14, color: C.background2 }));
s.addNotes('CLOSE (10 s). "AgentRank Lab: we find, read, choose and act like an agent, measure where you lose, fix it with only true facts, and prove the improvement. Thank you. Happy to take questions." Q&A cheat sheet is in the PDF script.');

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log('wrote', OUT);
})();
