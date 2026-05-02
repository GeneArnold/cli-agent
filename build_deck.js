// cli-agent — presentation & teaching deck
// Run: NODE_PATH=$(npm root -g) node build_deck.js
// Output: cli-agent-deck.pptx
//
// Visual language matches the claude-recall deck (navy/teal/coral,
// Georgia + Calibri, white cards with coral accent stripe). Content
// is restructured around the README's two big teaching ideas:
//   1. Three layers of STATE  (terminal · rolling history · MCP datastore)
//   2. The harness is dumb on purpose — the LLM is the brain
// Worked failure cases (Atlan four-strikes, "what does Gene like to eat?")
// land the architecture argument with receipts, not slogans.

const pptxgen = require("pptxgenjs");

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333" x 7.5"
pres.title = "cli-agent";
pres.author = "Gene Arnold";
pres.company = "Atlan";

// ─── Palette (matches claude-recall deck) ──────────────────
const NAVY      = "0A1F44";
const NAVY_DEEP = "061533";
const TEAL      = "1C7293";
const CORAL     = "FF7A59";
const CREAM     = "F4F7FB";
const TEXT      = "1E293B";
const MUTED     = "64748B";
const BORDER    = "E2E8F0";
const WHITE     = "FFFFFF";
const ICE       = "CADCFC";
const SOFT_BLUE = "9FB4D6";

const HEADER_FONT = "Georgia";
const BODY_FONT   = "Calibri";
const MONO_FONT   = "Consolas";

const TOTAL_SLIDES = 13;

// ─── Helpers ────────────────────────────────────────────────
const newShadow = () => ({ type: "outer", color: "000000", blur: 8, offset: 2, angle: 90, opacity: 0.08 });

function addSectionHeader(slide, eyebrow, title) {
  slide.addShape(pres.shapes.RECTANGLE, {
    x: 0.6, y: 0.55, w: 0.5, h: 0.06,
    fill: { color: CORAL }, line: { type: "none" },
  });
  slide.addText(eyebrow, {
    x: 0.6, y: 0.68, w: 10, h: 0.35,
    fontSize: 11, fontFace: BODY_FONT, color: CORAL, bold: true, charSpacing: 6, margin: 0,
  });
  slide.addText(title, {
    x: 0.6, y: 1.0, w: 12, h: 0.9,
    fontSize: 38, fontFace: HEADER_FONT, color: NAVY, bold: true, margin: 0,
  });
}

function addPageFooter(slide, num) {
  slide.addShape(pres.shapes.RECTANGLE, {
    x: 0.6, y: 7.0, w: 12.13, h: 0.01,
    fill: { color: BORDER }, line: { type: "none" },
  });
  slide.addText("CLI-AGENT", {
    x: 0.6, y: 7.1, w: 6, h: 0.3,
    fontSize: 9, fontFace: BODY_FONT, color: MUTED, charSpacing: 4, bold: true, margin: 0,
  });
  slide.addText(`${num} / ${TOTAL_SLIDES}`, {
    x: 11.5, y: 7.1, w: 1.23, h: 0.3,
    fontSize: 9, fontFace: BODY_FONT, color: MUTED, align: "right", margin: 0,
  });
}

function addCard(slide, x, y, w, h, opts = {}) {
  slide.addShape(pres.shapes.RECTANGLE, {
    x, y, w, h,
    fill: { color: opts.bg || WHITE },
    line: { color: BORDER, width: 0.5 },
    shadow: newShadow(),
  });
  if (opts.accent !== false) {
    slide.addShape(pres.shapes.RECTANGLE, {
      x, y, w: 0.06, h,
      fill: { color: opts.accentColor || CORAL },
      line: { type: "none" },
    });
  }
}

function addIconCircle(slide, x, y, size, color, glyph) {
  slide.addShape(pres.shapes.OVAL, {
    x, y, w: size, h: size,
    fill: { color }, line: { type: "none" },
  });
  slide.addText(glyph, {
    x, y, w: size, h: size,
    fontSize: Math.round(size * 28),
    fontFace: HEADER_FONT, color: WHITE, bold: true,
    align: "center", valign: "middle", margin: 0,
  });
}

// ═════════════════════════════════════════════════════════════
// SLIDE 1 — TITLE
// ═════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: NAVY };

  // Decorative side band
  s.addShape(pres.shapes.RECTANGLE, {
    x: 0, y: 0, w: 0.25, h: 7.5,
    fill: { color: CORAL }, line: { type: "none" },
  });

  s.addShape(pres.shapes.RECTANGLE, {
    x: 0.9, y: 0.85, w: 0.6, h: 0.08,
    fill: { color: CORAL }, line: { type: "none" },
  });

  s.addText("MCP-AWARE TERMINAL HARNESS", {
    x: 0.9, y: 1.05, w: 10, h: 0.4,
    fontSize: 12, fontFace: BODY_FONT, color: CORAL, bold: true, charSpacing: 8, margin: 0,
  });

  s.addText("cli-agent", {
    x: 0.9, y: 2.5, w: 12, h: 1.6,
    fontSize: 84, fontFace: HEADER_FONT, color: WHITE, bold: true, margin: 0,
  });

  s.addText("The harness is dumb. The LLM is the brain.", {
    x: 0.9, y: 4.1, w: 12, h: 0.7,
    fontSize: 26, fontFace: HEADER_FONT, color: SOFT_BLUE, italic: true, margin: 0,
  });

  s.addText(
    "A thin terminal chat that hosts an LLM and connects to any number of MCP servers. " +
    "Every UI affordance is prompt-shaping, not function-calling.",
    {
      x: 0.9, y: 5.0, w: 11, h: 1.0,
      fontSize: 16, fontFace: BODY_FONT, color: ICE, margin: 0,
    },
  );

  s.addShape(pres.shapes.RECTANGLE, {
    x: 0.9, y: 6.6, w: 11.83, h: 0.02,
    fill: { color: TEAL }, line: { type: "none" },
  });

  s.addText("Gene Arnold  ·  ~/WorkSpace/cli-agent", {
    x: 0.9, y: 6.75, w: 8, h: 0.4,
    fontSize: 12, fontFace: BODY_FONT, color: SOFT_BLUE, margin: 0,
  });

  s.addText("April 2026", {
    x: 8.9, y: 6.75, w: 3.83, h: 0.4,
    fontSize: 12, fontFace: BODY_FONT, color: SOFT_BLUE, align: "right", margin: 0,
  });
}

// ═════════════════════════════════════════════════════════════
// SLIDE 2 — THE THESIS
// ═════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: CREAM };
  addSectionHeader(s, "THE THESIS", "Postman, not brain.");

  s.addText(
    "cli-agent never invokes MCP tools directly. It does not reason about your prompt. It builds a payload, " +
    "hands it to the LLM, and dispatches whatever the LLM emits.",
    {
      x: 0.6, y: 2.0, w: 12.13, h: 0.8,
      fontSize: 15, fontFace: BODY_FONT, color: MUTED, italic: true, margin: 0,
    },
  );

  // Big quote panel
  addCard(s, 0.6, 3.0, 12.13, 1.4, { accentColor: CORAL });
  s.addText([
    { text: "“ ", options: { fontSize: 36, color: CORAL, bold: true } },
    { text: "Slash commands, autocomplete, pinning — every UI affordance is ", options: { fontSize: 18, color: NAVY, italic: true } },
    { text: "prompt-shaping", options: { fontSize: 18, color: CORAL, italic: true, bold: true } },
    { text: ", not ", options: { fontSize: 18, color: NAVY, italic: true } },
    { text: "function-calling", options: { fontSize: 18, color: CORAL, italic: true, bold: true } },
    { text: ".", options: { fontSize: 18, color: NAVY, italic: true } },
    { text: "  ”", options: { fontSize: 36, color: CORAL, bold: true } },
  ], {
    x: 0.95, y: 3.05, w: 11.5, h: 1.3,
    fontFace: HEADER_FONT, valign: "middle", margin: 0,
  });

  // Three consequence cards
  const items = [
    { title: "LLM has zero prior knowledge of your tools",
      body: "It learns them anew, every turn, from schemas the harness includes verbatim in the request." },
    { title: "Harness has zero understanding of any tool",
      body: "Same dispatch path runs for search_memories, tavily_search, search_assets_tool, and tools we have not seen yet." },
    { title: "Tool descriptions are load-bearing",
      body: "The LLM picks tools by reading the description text written by the MCP server author. Vague description, bad picks." },
  ];

  const w = 4.0, h = 2.05, gap = 0.13;
  const totalW = items.length * w + (items.length - 1) * gap;
  const startX = (13.333 - totalW) / 2;
  const startY = 4.7;

  items.forEach((it, i) => {
    const x = startX + i * (w + gap);
    addCard(s, x, startY, w, h, { accentColor: i === 1 ? TEAL : CORAL });
    s.addText(it.title, {
      x: x + 0.25, y: startY + 0.2, w: w - 0.4, h: 0.7,
      fontSize: 14, fontFace: HEADER_FONT, color: NAVY, bold: true, margin: 0,
    });
    s.addText(it.body, {
      x: x + 0.25, y: startY + 0.95, w: w - 0.4, h: h - 1.1,
      fontSize: 11.5, fontFace: BODY_FONT, color: TEXT, margin: 0,
    });
  });

  addPageFooter(s, 2);
}

// ═════════════════════════════════════════════════════════════
// SLIDE 3 — THREE LAYERS OF INTERACTION
// ═════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  addSectionHeader(s, "THE INTERFACE", "Three layers of interaction.");

  s.addText(
    "What you can type. From freest to most constrained — all three coexist in the same prompt.",
    {
      x: 0.6, y: 2.0, w: 12.13, h: 0.6,
      fontSize: 15, fontFace: BODY_FONT, color: MUTED, italic: true, margin: 0,
    },
  );

  const layers = [
    {
      label: "CHAT LAYER",
      title: "Type freely",
      tagline: "LLM picks across all servers",
      example: "> how tall is the empire state building?\n> search my memories for todo projects",
      color: CORAL,
    },
    {
      label: "ROUTE LAYER",
      title: "/<server>:<tool> [intent]",
      tagline: "Pin one tool — LLM fills args from your text",
      example: "> /claude-recall:search_memories find my todo projects",
      color: TEAL,
    },
    {
      label: "HARNESS LAYER",
      title: "/help · /mcp · /tools · /model · /reset · /exit",
      tagline: "Meta commands about the harness itself",
      example: "> /mcp     # list connected servers + tool counts",
      color: NAVY,
    },
  ];

  const cardW = 12.13, cardH = 1.35, gap = 0.18;
  const startX = 0.6, startY = 2.85;

  layers.forEach((l, i) => {
    const y = startY + i * (cardH + gap);
    addCard(s, startX, y, cardW, cardH, { accentColor: l.color });
    s.addText(l.label, {
      x: startX + 0.25, y: y + 0.15, w: 2.4, h: 0.35,
      fontSize: 11, fontFace: BODY_FONT, color: l.color, bold: true, charSpacing: 5, margin: 0,
    });
    s.addText(l.title, {
      x: startX + 0.25, y: y + 0.45, w: 6.5, h: 0.5,
      fontSize: 18, fontFace: HEADER_FONT, color: NAVY, bold: true, margin: 0,
    });
    s.addText(l.tagline, {
      x: startX + 0.25, y: y + 0.92, w: 6.5, h: 0.35,
      fontSize: 12, fontFace: BODY_FONT, color: MUTED, italic: true, margin: 0,
    });
    s.addText(l.example, {
      x: startX + 7.0, y: y + 0.2, w: 4.95, h: cardH - 0.3,
      fontSize: 11, fontFace: MONO_FONT, color: TEAL, margin: 0,
    });
  });

  addPageFooter(s, 3);
}

// ═════════════════════════════════════════════════════════════
// SLIDE 4 — THREE LAYERS OF STATE
// ═════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: CREAM };
  addSectionHeader(s, "MENTAL MODEL", "Three layers of state. They don't see each other.");

  s.addText(
    "The chatbot is a thin pipe. It reads a few KB of recent conversation, hands it to the LLM with a tool catalog, " +
    "and lets the LLM decide whether to fetch more from an MCP server. Nothing accumulates client-side.",
    {
      x: 0.6, y: 2.0, w: 12.13, h: 0.7,
      fontSize: 14, fontFace: BODY_FONT, color: MUTED, italic: true, margin: 0,
    },
  );

  const layers = [
    {
      num: "1", title: "Terminal screen",
      sub: "What you're looking at",
      body: "Tool-call panels, summaries, banners. Visual only. Not state. Scrolls off, gone.",
      color: CORAL,
    },
    {
      num: "2", title: "Rolling history file",
      sub: "~/.config/cli-agent/history.md",
      body: "Last 5 user/assistant turns, persisted as markdown. This is what survives between turns. Tool calls and tool results are deliberately NOT in here.",
      color: TEAL,
    },
    {
      num: "3", title: "MCP server's own datastore",
      sub: "e.g. ~/.claude-recall/memories.db",
      body: "The actual data. Every memory record, every project, every byte. The chatbot never holds it — queries on demand.",
      color: NAVY,
    },
  ];

  const cardW = 4.0, cardH = 4.0, gap = 0.13;
  const totalW = layers.length * cardW + (layers.length - 1) * gap;
  const startX = (13.333 - totalW) / 2;
  const startY = 2.9;

  layers.forEach((l, i) => {
    const x = startX + i * (cardW + gap);
    addCard(s, x, startY, cardW, cardH, { accentColor: l.color });
    addIconCircle(s, x + cardW / 2 - 0.45, startY + 0.4, 0.9, l.color, l.num);
    s.addText(l.title, {
      x: x + 0.25, y: startY + 1.5, w: cardW - 0.4, h: 0.45,
      fontSize: 17, fontFace: HEADER_FONT, color: NAVY, bold: true, align: "center", margin: 0,
    });
    s.addText(l.sub, {
      x: x + 0.25, y: startY + 2.0, w: cardW - 0.4, h: 0.4,
      fontSize: 11, fontFace: MONO_FONT, color: l.color, align: "center", margin: 0,
    });
    s.addText(l.body, {
      x: x + 0.3, y: startY + 2.5, w: cardW - 0.6, h: cardH - 2.6,
      fontSize: 12, fontFace: BODY_FONT, color: TEXT, align: "center", margin: 0,
    });
  });

  addPageFooter(s, 4);
}

// ═════════════════════════════════════════════════════════════
// SLIDE 5 — ANATOMY OF ONE TURN
// ═════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  addSectionHeader(s, "ANATOMY OF ONE TURN", "What happens between Enter and answer.");

  // Vertical flow on the left, callouts on the right.
  const colX = 0.6, colY = 2.05, colW = 5.3;

  // Step boxes
  const steps = [
    { title: "Build message list", body: "system + last-N history + new input" },
    { title: "Send to LLM", body: "messages + tool catalog (filtered if pinned)" },
    { title: "tool_calls?", body: "yes → dispatch · no → final text", isDecision: true },
    { title: "Render & persist", body: "(your-input, final-text) → history.md" },
  ];

  let yCursor = colY;
  const stepH = 0.95, stepGap = 0.55;

  steps.forEach((st, i) => {
    addCard(s, colX, yCursor, colW, stepH, { accentColor: st.isDecision ? CORAL : TEAL });
    s.addText(`${i + 1}`, {
      x: colX + 0.25, y: yCursor + 0.15, w: 0.6, h: 0.65,
      fontSize: 28, fontFace: HEADER_FONT, color: st.isDecision ? CORAL : TEAL, bold: true, italic: true, margin: 0,
    });
    s.addText(st.title, {
      x: colX + 0.95, y: yCursor + 0.13, w: colW - 1.1, h: 0.4,
      fontSize: 15, fontFace: HEADER_FONT, color: NAVY, bold: true, margin: 0,
    });
    s.addText(st.body, {
      x: colX + 0.95, y: yCursor + 0.5, w: colW - 1.1, h: 0.4,
      fontSize: 11, fontFace: MONO_FONT, color: TEXT, margin: 0,
    });

    // Down-arrow between steps (except after last)
    if (i < steps.length - 1) {
      s.addShape(pres.shapes.LINE, {
        x: colX + colW / 2, y: yCursor + stepH, w: 0, h: stepGap - 0.05,
        line: { color: TEAL, width: 2.5, endArrowType: "triangle" },
      });
    }
    yCursor += stepH + stepGap;
  });

  // Right column — "what's pointedly missing"
  const rcx = 6.4, rcy = 2.05, rcw = 6.33;

  addCard(s, rcx, rcy, rcw, 1.85, { accentColor: CORAL });
  s.addText("PERSISTED to history.md", {
    x: rcx + 0.3, y: rcy + 0.18, w: rcw - 0.5, h: 0.35,
    fontSize: 12, fontFace: BODY_FONT, color: CORAL, bold: true, charSpacing: 4, margin: 0,
  });
  s.addText([
    { text: "✓ Your raw input  (slash prefix kept)\n", options: { color: TEXT, breakLine: true } },
    { text: "✓ Final assistant text (the summary)", options: { color: TEXT } },
  ], {
    x: rcx + 0.3, y: rcy + 0.6, w: rcw - 0.5, h: 1.2,
    fontSize: 13, fontFace: BODY_FONT, margin: 0, paraSpaceAfter: 4,
  });

  addCard(s, rcx, rcy + 2.05, rcw, 2.45, { accentColor: TEAL });
  s.addText("NOT PERSISTED", {
    x: rcx + 0.3, y: rcy + 2.23, w: rcw - 0.5, h: 0.35,
    fontSize: 12, fontFace: BODY_FONT, color: TEAL, bold: true, charSpacing: 4, margin: 0,
  });
  s.addText([
    { text: "✗ Synthesized intent text (when slash-pinned)\n", options: { color: TEXT, breakLine: true } },
    { text: "✗ Any tool_call objects\n", options: { color: TEXT, breakLine: true } },
    { text: "✗ Any tool results (could be tens of KB)", options: { color: TEXT } },
  ], {
    x: rcx + 0.3, y: rcy + 2.65, w: rcw - 0.5, h: 1.7,
    fontSize: 13, fontFace: BODY_FONT, margin: 0, paraSpaceAfter: 4,
  });

  // Why this matters
  addCard(s, rcx, rcy + 4.65, rcw, 1.45, { accentColor: NAVY });
  s.addText("WHY", {
    x: rcx + 0.3, y: rcy + 4.78, w: rcw - 0.5, h: 0.35,
    fontSize: 12, fontFace: BODY_FONT, color: NAVY, bold: true, charSpacing: 4, margin: 0,
  });
  s.addText(
    "Tool noise doesn't roll forward. Otherwise the buffer fills with multi-KB JSON dumps in two turns and the LLM's context starts to thrash.",
    {
      x: rcx + 0.3, y: rcy + 5.15, w: rcw - 0.5, h: 0.95,
      fontSize: 12, fontFace: BODY_FONT, color: TEXT, italic: true, margin: 0,
    },
  );

  addPageFooter(s, 5);
}

// ═════════════════════════════════════════════════════════════
// SLIDE 6 — WHAT GETS SENT TO THE LLM
// ═════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: CREAM };
  addSectionHeader(s, "OVER THE WIRE", "What the LLM actually receives.");

  s.addText(
    "Two cases. Same code path. The slash form changes only two fields in the request payload — nothing else.",
    {
      x: 0.6, y: 2.0, w: 12.13, h: 0.6,
      fontSize: 14, fontFace: BODY_FONT, color: MUTED, italic: true, margin: 0,
    },
  );

  const colW = 6.05, colH = 4.3, colY = 2.7;
  const colAX = 0.6, colBX = 6.7;

  // Case A
  addCard(s, colAX, colY, colW, colH, { accentColor: CORAL });
  s.addText("CASE A · FREE CHAT", {
    x: colAX + 0.25, y: colY + 0.18, w: colW - 0.5, h: 0.35,
    fontSize: 12, fontFace: BODY_FONT, color: CORAL, bold: true, charSpacing: 6, margin: 0,
  });
  s.addText("> search my memories for todo projects", {
    x: colAX + 0.25, y: colY + 0.55, w: colW - 0.5, h: 0.4,
    fontSize: 13, fontFace: MONO_FONT, color: NAVY, bold: true, margin: 0,
  });
  s.addText(
    'messages = [\n' +
    '  {"role": "system",    "content": "<system prompt>"},\n' +
    '  ...rolling history...,\n' +
    '  {"role": "user",      "content": "<your text>"},\n' +
    ']\n' +
    'tools = [<all N tool schemas across all servers>]',
    {
      x: colAX + 0.25, y: colY + 1.15, w: colW - 0.5, h: 1.95,
      fontSize: 11, fontFace: MONO_FONT, color: TEXT, margin: 0,
    },
  );
  s.addText(
    "LLM has the full menu. Reads every description, picks one (or none).",
    {
      x: colAX + 0.25, y: colY + 3.3, w: colW - 0.5, h: 0.85,
      fontSize: 12, fontFace: BODY_FONT, color: MUTED, italic: true, margin: 0,
    },
  );

  // Case B
  addCard(s, colBX, colY, colW, colH, { accentColor: TEAL });
  s.addText("CASE B · SLASH-PINNED", {
    x: colBX + 0.25, y: colY + 0.18, w: colW - 0.5, h: 0.35,
    fontSize: 12, fontFace: BODY_FONT, color: TEAL, bold: true, charSpacing: 6, margin: 0,
  });
  s.addText("> /claude-recall:search_memories find todo projects", {
    x: colBX + 0.25, y: colY + 0.55, w: colW - 0.5, h: 0.4,
    fontSize: 12, fontFace: MONO_FONT, color: NAVY, bold: true, margin: 0,
  });
  s.addText(
    'messages = [\n' +
    '  {"role": "system",    "content": "<system prompt>"},\n' +
    '  ...rolling history...,\n' +
    '  {"role": "user",      "content": "find todo projects"},\n' +
    ']                       ↑ slash prefix discarded\n' +
    'tools = [<single schema: search_memories>]',
    {
      x: colBX + 0.25, y: colY + 1.15, w: colW - 0.5, h: 1.95,
      fontSize: 11, fontFace: MONO_FONT, color: TEXT, margin: 0,
    },
  );
  s.addText(
    "Two effects, both pure shape changes. LLM still decides whether to call the (one available) tool, with what args.",
    {
      x: colBX + 0.25, y: colY + 3.3, w: colW - 0.5, h: 0.85,
      fontSize: 12, fontFace: BODY_FONT, color: MUTED, italic: true, margin: 0,
    },
  );

  // Footer takeaway
  s.addText([
    { text: "The slash never calls a tool. The LLM emits tool calls; cli-agent dispatches them.", options: { fontSize: 14, color: NAVY, italic: true, bold: true } },
  ], {
    x: 0.6, y: 7.15, w: 12.13, h: 0.4,
    fontFace: HEADER_FONT, align: "center", margin: 0,
  });

  addPageFooter(s, 6);
}

// ═════════════════════════════════════════════════════════════
// SLIDE 7 — THE THREE-WAY SCOPING DECISION
// ═════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  addSectionHeader(s, "SCOPING THE LLM", "Free chat. Soft hint. Hard pin.");

  s.addText(
    "Three ways to narrow the LLM's effective tool menu. Most users assume two; the soft hint is the most useful one and easy to miss.",
    {
      x: 0.6, y: 2.0, w: 12.13, h: 0.6,
      fontSize: 14, fontFace: BODY_FONT, color: MUTED, italic: true, margin: 0,
    },
  );

  // Three columns
  const modes = [
    {
      label: "FREE CHAT",
      headline: "find me X",
      pool: "All N tools",
      agency: "Full freedom",
      recovery: "Yes — pick from anywhere",
      use: "Discovery questions. You don't know which area applies.",
      color: CORAL,
    },
    {
      label: "SOFT HINT",
      headline: "using <server>, find me X",
      pool: "All N tools — LLM self-scopes from your wording",
      agency: "Constrained by your wording",
      recovery: "Yes — can chain within scoped server",
      use: "Daily driver. Best of both worlds. Allows chaining (search → get).",
      color: TEAL,
    },
    {
      label: "HARD PIN",
      headline: "/<server>:<tool> X",
      pool: "1 tool only",
      agency: "None",
      recovery: "None — locked in",
      use: "Determinism. Debugging. When you've confirmed exactly which tool fits.",
      color: NAVY,
    },
  ];

  const cardW = 4.05, gap = 0.1;
  const totalW = modes.length * cardW + (modes.length - 1) * gap;
  const startX = (13.333 - totalW) / 2;
  const startY = 2.75;
  const cardH = 4.05;

  modes.forEach((m, i) => {
    const x = startX + i * (cardW + gap);
    addCard(s, x, startY, cardW, cardH, { accentColor: m.color });

    s.addShape(pres.shapes.RECTANGLE, {
      x: x + 0.06, y: startY, w: cardW - 0.06, h: 0.7,
      fill: { color: m.color }, line: { type: "none" },
    });
    s.addText(m.label, {
      x: x + 0.3, y: startY + 0.18, w: cardW - 0.5, h: 0.4,
      fontSize: 13, fontFace: BODY_FONT, color: WHITE, bold: true, charSpacing: 6, margin: 0,
    });

    s.addText(m.headline, {
      x: x + 0.25, y: startY + 0.85, w: cardW - 0.4, h: 0.4,
      fontSize: 13, fontFace: MONO_FONT, color: m.color, bold: true, margin: 0,
    });

    const rows = [
      ["Tool pool",  m.pool],
      ["LLM agency", m.agency],
      ["Recovery",   m.recovery],
    ];
    rows.forEach((r, j) => {
      const ry = startY + 1.35 + j * 0.55;
      s.addText(r[0], {
        x: x + 0.25, y: ry, w: cardW - 0.4, h: 0.25,
        fontSize: 9, fontFace: BODY_FONT, color: MUTED, bold: true, charSpacing: 4, margin: 0,
      });
      s.addText(r[1], {
        x: x + 0.25, y: ry + 0.22, w: cardW - 0.4, h: 0.32,
        fontSize: 11, fontFace: BODY_FONT, color: TEXT, margin: 0,
      });
    });

    s.addText("USE WHEN", {
      x: x + 0.25, y: startY + 3.1, w: cardW - 0.4, h: 0.25,
      fontSize: 9, fontFace: BODY_FONT, color: m.color, bold: true, charSpacing: 4, margin: 0,
    });
    s.addText(m.use, {
      x: x + 0.25, y: startY + 3.35, w: cardW - 0.4, h: 0.65,
      fontSize: 11, fontFace: BODY_FONT, color: TEXT, italic: true, margin: 0,
    });
  });

  // Bottom takeaway
  s.addText([
    { text: "Pinning narrows the LLM's options. It does not improve quality. Wrong pin = stuck LLM.",
      options: { fontSize: 13, color: NAVY, italic: true, bold: true } },
  ], {
    x: 0.6, y: 7.0, w: 12.13, h: 0.35,
    fontFace: HEADER_FONT, align: "center", margin: 0,
  });

  addPageFooter(s, 7);
}

// ═════════════════════════════════════════════════════════════
// SLIDE 8 — WORKED FAILURE: ATLAN FOUR-STRIKES
// ═════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: CREAM };
  addSectionHeader(s, "WORKED EXAMPLE", "Why pinning the wrong tool fails.");

  s.addText(
    "/atlan:search_assets_tool looking for accounts that come from the databricks connector",
    {
      x: 0.6, y: 1.95, w: 12.13, h: 0.4,
      fontSize: 13, fontFace: MONO_FONT, color: TEAL, italic: true, margin: 0,
    },
  );

  // Left: the four attempts
  addCard(s, 0.6, 2.55, 6.0, 4.3, { accentColor: CORAL });
  s.addText("Four attempts inside the agent loop", {
    x: 0.85, y: 2.7, w: 5.5, h: 0.4,
    fontSize: 14, fontFace: HEADER_FONT, color: NAVY, bold: true, margin: 0,
  });

  const attempts = [
    ["#1", '{"connectorName": "databricks", ...}',   "Schema rejected — invalid arg name"],
    ["#2", '{"connection_qualified_name": ".../123"}', "Empty — '123' was hallucinated"],
    ["#3", "repeat of #1",                              "Same rejection"],
    ["#4", "repeat of #2",                              "Same empty result"],
  ];

  attempts.forEach((a, i) => {
    const y = 3.2 + i * 0.85;
    addIconCircle(s, 0.85, y, 0.45, NAVY, a[0].slice(1));
    s.addText(a[1], {
      x: 1.45, y, w: 4.95, h: 0.32,
      fontSize: 11, fontFace: MONO_FONT, color: CORAL, bold: true, margin: 0,
    });
    s.addText(a[2], {
      x: 1.45, y: y + 0.32, w: 4.95, h: 0.4,
      fontSize: 11, fontFace: BODY_FONT, color: TEXT, italic: true, margin: 0,
    });
  });

  // Right: what went wrong
  addCard(s, 6.85, 2.55, 5.88, 4.3, { accentColor: TEAL });
  s.addText("Two distinct things went wrong", {
    x: 7.1, y: 2.7, w: 5.4, h: 0.4,
    fontSize: 14, fontFace: HEADER_FONT, color: NAVY, bold: true, margin: 0,
  });

  s.addText([
    { text: "1. Pinned the BACKUP tool.\n", options: { fontSize: 13, color: NAVY, bold: true, breakLine: true } },
    { text: "search_assets_tool's own description says \"BACKUP — only use when primary search tools…\". The PREFERRED tool is semantic_search_tool. The pin forced the worse-suited tool.\n\n", options: { fontSize: 11, color: TEXT, breakLine: true } },
    { text: "2. LLM hallucinated the connection ID.\n", options: { fontSize: 13, color: NAVY, bold: true, breakLine: true } },
    { text: "Real qualified name was default/databricks/1774299282/…  Without access to a discovery tool (because of the pin), the LLM had to invent plausible-looking values.", options: { fontSize: 11, color: TEXT } },
  ], {
    x: 7.1, y: 3.2, w: 5.4, h: 3.55,
    fontFace: BODY_FONT, margin: 0, paraSpaceAfter: 2,
  });

  // Bottom takeaway band
  addCard(s, 0.6, 7.0, 12.13, 0.65, { accent: false });
  s.addText([
    { text: "The fix: ", options: { fontSize: 12, color: NAVY, bold: true } },
    { text: "drop the pin. ", options: { fontSize: 12, color: TEXT } },
    { text: "looking for an asset about accounts from databricks", options: { fontSize: 12, color: CORAL, bold: true } },
    { text: " — LLM reads semantic_search_tool's \"PREFERRED, use this FIRST\", picks it, fuzzy-matches, finds the real ID.", options: { fontSize: 12, color: TEXT } },
  ], {
    x: 0.85, y: 7.08, w: 11.6, h: 0.5,
    fontFace: BODY_FONT, italic: true, valign: "middle", margin: 0,
  });
}

// ═════════════════════════════════════════════════════════════
// SLIDE 9 — MULTI-BACKEND & /MODEL
// ═════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  addSectionHeader(s, "ARCHITECTURE PUNCHLINE", "Same harness. Same MCP. Different LLM.");

  s.addText(
    "The agent loop in app.py doesn't know or care which backend is active. It calls chat(), gets back a unified " +
    "LLMResponse, and dispatches. /model swaps backends mid-session in one keystroke.",
    {
      x: 0.6, y: 2.0, w: 12.13, h: 0.7,
      fontSize: 14, fontFace: BODY_FONT, color: MUTED, italic: true, margin: 0,
    },
  );

  // Backend table
  const backends = [
    { name: "groq",      tag: "DEFAULT",     desc: "Free tier, fast, decent tool-calling on llama-3.3-70b",      key: "GROQ_API_KEY" },
    { name: "anthropic", tag: "BEST",        desc: "Claude Opus 4.7 / Sonnet 4.6 / Haiku 4.5 — top tool-calling", key: "ANTHROPIC_API_KEY" },
    { name: "openai",    tag: "STRONG",      desc: "GPT-4o / GPT-5 — strong tool-calling, paid",                  key: "OPENAI_API_KEY" },
    { name: "ollama",    tag: "LOCAL",       desc: "Fully local, offline, privacy-sensitive workloads",            key: "(local server)" },
  ];

  const tableX = 0.6, tableY = 2.85, tableW = 7.6, rowH = 0.85;
  backends.forEach((b, i) => {
    const y = tableY + i * (rowH + 0.1);
    addCard(s, tableX, y, tableW, rowH, { accentColor: i === 0 ? CORAL : i === 1 ? TEAL : NAVY });
    s.addText(b.name, {
      x: tableX + 0.25, y: y + 0.18, w: 1.6, h: 0.45,
      fontSize: 16, fontFace: MONO_FONT, color: NAVY, bold: true, margin: 0,
    });
    s.addText(b.tag, {
      x: tableX + 0.25, y: y + 0.55, w: 1.6, h: 0.25,
      fontSize: 9, fontFace: BODY_FONT, color: i === 0 ? CORAL : i === 1 ? TEAL : MUTED, bold: true, charSpacing: 4, margin: 0,
    });
    s.addText(b.desc, {
      x: tableX + 1.95, y: y + 0.18, w: 4.0, h: 0.6,
      fontSize: 12, fontFace: BODY_FONT, color: TEXT, valign: "middle", margin: 0,
    });
    s.addText(b.key, {
      x: tableX + 5.95, y: y + 0.18, w: 1.5, h: 0.6,
      fontSize: 10, fontFace: MONO_FONT, color: MUTED, valign: "middle", align: "right", margin: 0,
    });
  });

  // Right: /model demo
  const dx = 8.45, dy = 2.85, dw = 4.28;
  addCard(s, dx, dy, dw, 4.0, { accentColor: TEAL });
  s.addText("/model — runtime switch", {
    x: dx + 0.25, y: dy + 0.18, w: dw - 0.4, h: 0.4,
    fontSize: 14, fontFace: HEADER_FONT, color: NAVY, bold: true, margin: 0,
  });

  s.addText(
    "/model              cycle next\n" +
    "/model list         show table\n" +
    "/model claude-opus  jump direct\n" +
    "/model:             drill-in menu",
    {
      x: dx + 0.25, y: dy + 0.65, w: dw - 0.4, h: 1.5,
      fontSize: 11, fontFace: MONO_FONT, color: TEAL, margin: 0,
      paraSpaceAfter: 2,
    },
  );

  s.addText(
    "Choice persists in state.json. " +
    "Next launch reopens on the same model. " +
    "History, MCP servers, and tool list carry across the swap unchanged.",
    {
      x: dx + 0.25, y: dy + 2.45, w: dw - 0.4, h: 1.45,
      fontSize: 11, fontFace: BODY_FONT, color: TEXT, italic: true, margin: 0,
    },
  );

  // Bottom takeaway band
  addCard(s, 0.6, 7.0, 12.13, 0.65, { accent: false });
  s.addText([
    { text: "Plumbing can't fix model-quality issues. ", options: { fontSize: 12, color: NAVY, bold: true } },
    { text: "Pinning and prompt-engineering compensate up to a point — past that, the only fix is a smarter model.", options: { fontSize: 12, color: TEXT } },
  ], {
    x: 0.85, y: 7.08, w: 11.6, h: 0.5,
    fontFace: BODY_FONT, italic: true, valign: "middle", margin: 0,
  });
}

// ═════════════════════════════════════════════════════════════
// SLIDE 10 — CASE STUDY: "WHAT DOES GENE LIKE TO EAT?"
// ═════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: CREAM };
  addSectionHeader(s, "CASE STUDY", "\"What does Gene like to eat?\"");

  s.addText(
    "Single memory exists in claude-recall: name = gene_likes_pizza, content = \"Gene likes pizza.\"   " +
    "Same harness, same MCP, same prompt — three different LLMs.",
    {
      x: 0.6, y: 1.95, w: 12.13, h: 0.7,
      fontSize: 13, fontFace: BODY_FONT, color: MUTED, italic: true, margin: 0,
    },
  );

  // Three trace cards
  const traces = [
    {
      label: "GROQ · llama-3.3-70b",
      verdict: "✗  fumbled",
      verdictColor: CORAL,
      lines: [
        "→ get_memory({\"memory_name\": \"Gene likes to eat\"})",
        "  result: {\"status\": \"not_found\"}",
        "",
        "\"Gene's food preferences are not stored.\"",
      ],
      diagnosis: [
        "• Wrong tool — picked exact-match over fuzzy",
        "• Hallucinated arg — invented \"Gene likes to eat\"",
        "• Gave up at first failure — didn't retry with search",
      ],
    },
    {
      label: "ANTHROPIC · claude-opus-4-7",
      verdict: "✓  one round-trip",
      verdictColor: TEAL,
      lines: [
        "→ search_memories({\"query\": \"Gene food preferences likes to eat\"})",
        "  result: {count: 10, ...gene_likes_pizza...}",
        "",
        "\"Gene likes pizza. 🍕\"",
      ],
      diagnosis: [
        "• Right tool — chose fuzzy search",
        "• Right arg — natural-language query",
        "• Found and summarized in one shot",
      ],
    },
    {
      label: "OPENAI · gpt-4o",
      verdict: "✓  same shape",
      verdictColor: TEAL,
      lines: [
        "→ search_memories({\"query\": \"food Gene likes\"})",
        "  result: hit",
        "",
        "\"Gene likes pizza.\"",
      ],
      diagnosis: [
        "• Same tool selection as Opus",
        "• Different SDK, same outcome",
        "• Confirms it's the model class, not the SDK",
      ],
    },
  ];

  const cardW = 4.05, gap = 0.1;
  const totalW = traces.length * cardW + (traces.length - 1) * gap;
  const startX = (13.333 - totalW) / 2;
  const startY = 2.85;
  const cardH = 4.2;

  traces.forEach((t, i) => {
    const x = startX + i * (cardW + gap);
    addCard(s, x, startY, cardW, cardH, { accentColor: t.verdictColor });

    s.addText(t.label, {
      x: x + 0.25, y: startY + 0.15, w: cardW - 0.4, h: 0.35,
      fontSize: 11, fontFace: BODY_FONT, color: NAVY, bold: true, charSpacing: 4, margin: 0,
    });
    s.addText(t.verdict, {
      x: x + 0.25, y: startY + 0.45, w: cardW - 0.4, h: 0.4,
      fontSize: 16, fontFace: HEADER_FONT, color: t.verdictColor, bold: true, italic: true, margin: 0,
    });

    s.addText(t.lines.join("\n"), {
      x: x + 0.25, y: startY + 1.0, w: cardW - 0.4, h: 1.85,
      fontSize: 9, fontFace: MONO_FONT, color: TEXT, margin: 0,
    });

    // Diagnosis
    s.addShape(pres.shapes.LINE, {
      x: x + 0.25, y: startY + 2.95, w: cardW - 0.4, h: 0,
      line: { color: BORDER, width: 0.5 },
    });
    s.addText(t.diagnosis.join("\n"), {
      x: x + 0.25, y: startY + 3.05, w: cardW - 0.4, h: 1.15,
      fontSize: 10.5, fontFace: BODY_FONT, color: MUTED, margin: 0, paraSpaceAfter: 2,
    });
  });

  // Bottom takeaway band
  addCard(s, 0.6, 7.0, 12.13, 0.65, { accent: false });
  s.addText([
    { text: "Every line of cli-agent code was identical across the three runs. ", options: { fontSize: 12, color: NAVY, bold: true } },
    { text: "The only thing that changed was which class implemented chat().", options: { fontSize: 12, color: TEXT } },
  ], {
    x: 0.85, y: 7.08, w: 11.6, h: 0.5,
    fontFace: BODY_FONT, italic: true, valign: "middle", margin: 0,
  });
}

// ═════════════════════════════════════════════════════════════
// SLIDE 11 — BACKEND JOURNEY
// ═════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  addSectionHeader(s, "WHAT WE TRIED", "Local-first, then realism set in.");

  s.addText(
    "The original goal was a fully local chatbot using Ollama with a small model. We ended up defaulting to Groq.",
    {
      x: 0.6, y: 2.0, w: 12.13, h: 0.55,
      fontSize: 14, fontFace: BODY_FONT, color: MUTED, italic: true, margin: 0,
    },
  );

  const attempts = [
    {
      label: "ATTEMPT 1",
      title: "llama3.2:3b on Ollama",
      verdict: "Functional, not reliable",
      verdictColor: MUTED,
      body: "Loop worked — model picked tools, errors flowed back. But sloppy with arg shapes: passed null fields to memory_stats which takes none. 3B-class models are flaky at argument shapes.",
    },
    {
      label: "ATTEMPT 2",
      title: "gpt-oss:20b on Ollama",
      verdict: "Wrong size class",
      verdictColor: MUTED,
      body: "Template choked on Pydantic Optional[X] → anyOf:[{type:X},{type:null}]. Wrote a schema simplifier to flatten it. Real blocker was 14 GB resident — too heavy for daily use.",
    },
    {
      label: "ATTEMPT 3",
      title: "qwen2.5:7b on Ollama",
      verdict: "Works well",
      verdictColor: TEAL,
      body: "Clean across the board. Sensible arg handling, no template errors. Recommended for offline / privacy-sensitive workloads. Complex multi-step sequences may still flake.",
    },
    {
      label: "ATTEMPT 4",
      title: "Groq llama-3.3-70b — DEFAULT",
      verdict: "Default driver",
      verdictColor: CORAL,
      body: "Schema simplifier (helpful for Ollama) actively broke Groq's strict validator. Made simplifier opt-in per backend. Faster than local, no RAM pressure, more reliable tool selection.",
    },
  ];

  const cardW = 5.95, cardH = 2.05, gap = 0.18;
  const baseX = 0.6, baseY = 2.7;

  attempts.forEach((a, i) => {
    const col = i % 2, row = Math.floor(i / 2);
    const x = baseX + col * (cardW + gap);
    const y = baseY + row * (cardH + gap);

    addCard(s, x, y, cardW, cardH, { accentColor: a.verdictColor });

    s.addText(a.label, {
      x: x + 0.25, y: y + 0.18, w: 2.0, h: 0.3,
      fontSize: 10, fontFace: BODY_FONT, color: a.verdictColor, bold: true, charSpacing: 4, margin: 0,
    });
    s.addText(a.verdict, {
      x: x + cardW - 2.5, y: y + 0.18, w: 2.25, h: 0.3,
      fontSize: 10, fontFace: BODY_FONT, color: a.verdictColor, bold: true, italic: true, charSpacing: 4, align: "right", margin: 0,
    });
    s.addText(a.title, {
      x: x + 0.25, y: y + 0.5, w: cardW - 0.5, h: 0.45,
      fontSize: 17, fontFace: HEADER_FONT, color: NAVY, bold: true, margin: 0,
    });
    s.addText(a.body, {
      x: x + 0.25, y: y + 1.0, w: cardW - 0.5, h: cardH - 1.1,
      fontSize: 11, fontFace: BODY_FONT, color: TEXT, margin: 0,
    });
  });

  addPageFooter(s, 11);
}

// ═════════════════════════════════════════════════════════════
// SLIDE 12 — UNDER THE HOOD
// ═════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: NAVY };

  s.addShape(pres.shapes.RECTANGLE, {
    x: 0.6, y: 0.55, w: 0.5, h: 0.06,
    fill: { color: CORAL }, line: { type: "none" },
  });
  s.addText("UNDER THE HOOD", {
    x: 0.6, y: 0.68, w: 10, h: 0.35,
    fontSize: 11, fontFace: BODY_FONT, color: CORAL, bold: true, charSpacing: 6, margin: 0,
  });
  s.addText("Six modules. One generic loop.", {
    x: 0.6, y: 1.0, w: 12, h: 0.9,
    fontSize: 38, fontFace: HEADER_FONT, color: WHITE, bold: true, margin: 0,
  });

  // Two columns: modules + design rules
  // Left: modules
  const lx = 0.6, ly = 2.2, lw = 6.05, lh = 4.6;
  s.addShape(pres.shapes.RECTANGLE, {
    x: lx, y: ly, w: lw, h: lh,
    fill: { color: NAVY_DEEP }, line: { color: TEAL, width: 0.5 },
  });
  s.addShape(pres.shapes.RECTANGLE, {
    x: lx, y: ly, w: 0.06, h: lh,
    fill: { color: CORAL }, line: { type: "none" },
  });
  s.addText("MODULES", {
    x: lx + 0.3, y: ly + 0.2, w: lw - 0.5, h: 0.3,
    fontSize: 11, fontFace: BODY_FONT, color: CORAL, bold: true, charSpacing: 6, margin: 0,
  });

  const modules = [
    ["app.py",       "REPL · agent loop · slash dispatch · rendering"],
    ["commands.py",  "Slash command registry — /help, /mcp, /model, /tools"],
    ["mcp_hub.py",   "Spawn MCP servers · namespace tools · dispatch calls"],
    ["llm.py",       "Ollama / Groq / Anthropic / OpenAI behind one chat()"],
    ["config.py",    "Load JSON config · ${VAR} expansion · state.json"],
    ["history.py",   "Append-only markdown log of last N turns"],
  ];

  modules.forEach((m, i) => {
    const y = ly + 0.65 + i * 0.62;
    s.addText(m[0], {
      x: lx + 0.3, y, w: 1.7, h: 0.35,
      fontSize: 13, fontFace: MONO_FONT, color: CORAL, bold: true, margin: 0,
    });
    s.addText(m[1], {
      x: lx + 1.95, y: y + 0.04, w: lw - 2.15, h: 0.45,
      fontSize: 11.5, fontFace: BODY_FONT, color: ICE, margin: 0,
    });
  });

  // Right: design rules
  const rx = 6.7, ry = 2.2, rw = 6.03, rh = 4.6;
  s.addShape(pres.shapes.RECTANGLE, {
    x: rx, y: ry, w: rw, h: rh,
    fill: { color: NAVY_DEEP }, line: { color: TEAL, width: 0.5 },
  });
  s.addShape(pres.shapes.RECTANGLE, {
    x: rx, y: ry, w: 0.06, h: rh,
    fill: { color: TEAL }, line: { type: "none" },
  });
  s.addText("DESIGN RULES (FROM CLAUDE.md)", {
    x: rx + 0.3, y: ry + 0.2, w: rw - 0.5, h: 0.3,
    fontSize: 11, fontFace: BODY_FONT, color: TEAL, bold: true, charSpacing: 6, margin: 0,
  });

  const rules = [
    ["✗", "Don't introspect tool schemas to drive UX or behavior",
          "Schemas are forwarded verbatim. Never read by the harness for any other purpose."],
    ["✗", "Don't hardcode tool names, server names, or arg shapes",
          "Same code path runs for any future MCP tool we haven't seen yet."],
    ["✗", "Don't editorialize about what the LLM is about to do",
          "Print what did happen, after the fact. The harness can't truthfully predict."],
    ["✗", "Don't add tool-specific validation, retry, or fallback",
          "One generic agent loop. One generic error path. Tool problems are server-side."],
  ];

  rules.forEach((r, i) => {
    const y = ry + 0.65 + i * 0.95;
    s.addText(r[0], {
      x: rx + 0.3, y, w: 0.4, h: 0.45,
      fontSize: 22, fontFace: HEADER_FONT, color: CORAL, bold: true, margin: 0,
    });
    s.addText(r[1], {
      x: rx + 0.75, y: y + 0.02, w: rw - 0.95, h: 0.35,
      fontSize: 12, fontFace: HEADER_FONT, color: WHITE, bold: true, margin: 0,
    });
    s.addText(r[2], {
      x: rx + 0.75, y: y + 0.36, w: rw - 0.95, h: 0.55,
      fontSize: 10.5, fontFace: BODY_FONT, color: SOFT_BLUE, italic: true, margin: 0,
    });
  });

  // Footer
  s.addText("CLI-AGENT", {
    x: 0.6, y: 7.1, w: 6, h: 0.3,
    fontSize: 9, fontFace: BODY_FONT, color: SOFT_BLUE, charSpacing: 4, bold: true, margin: 0,
  });
  s.addText(`12 / ${TOTAL_SLIDES}`, {
    x: 11.5, y: 7.1, w: 1.23, h: 0.3,
    fontSize: 9, fontFace: BODY_FONT, color: SOFT_BLUE, align: "right", margin: 0,
  });
}

// ═════════════════════════════════════════════════════════════
// SLIDE 13 — CLOSING
// ═════════════════════════════════════════════════════════════
{
  const s = pres.addSlide();
  s.background = { color: NAVY };

  s.addShape(pres.shapes.RECTANGLE, {
    x: 0, y: 0, w: 0.25, h: 7.5,
    fill: { color: CORAL }, line: { type: "none" },
  });

  s.addShape(pres.shapes.RECTANGLE, {
    x: 0.9, y: 1.2, w: 0.6, h: 0.08,
    fill: { color: CORAL }, line: { type: "none" },
  });
  s.addText("THANK YOU", {
    x: 0.9, y: 1.4, w: 8, h: 0.4,
    fontSize: 12, fontFace: BODY_FONT, color: CORAL, bold: true, charSpacing: 8, margin: 0,
  });

  s.addText("Demo path.", {
    x: 0.9, y: 2.5, w: 12, h: 1.4,
    fontSize: 76, fontFace: HEADER_FONT, color: WHITE, bold: true, italic: true, margin: 0,
  });

  s.addText(
    "Start on groq-llama. Ask \"what does Gene like to eat?\" — fumbles. " +
    "/model claude-opus. Same question — clean answer in one round-trip. " +
    "/model openai-gpt-4o. Same again. " +
    "Architecture unchanged. Only the LLM changed.",
    {
      x: 0.9, y: 4.1, w: 11.5, h: 1.0,
      fontSize: 16, fontFace: HEADER_FONT, color: ICE, italic: true, margin: 0,
    },
  );

  // Resource cards
  const items = [
    { label: "PROJECT",  value: "~/WorkSpace/cli-agent" },
    { label: "CONFIG",   value: "~/.config/cli-agent/config.json" },
    { label: "HISTORY",  value: "~/.config/cli-agent/history.md" },
  ];
  const w = 3.85, h = 1.0, gap = 0.13;
  const startX = (13.333 - (items.length * w + (items.length - 1) * gap)) / 2;
  const y = 5.55;

  items.forEach((it, i) => {
    const x = startX + i * (w + gap);
    s.addShape(pres.shapes.RECTANGLE, {
      x, y, w, h,
      fill: { color: NAVY_DEEP }, line: { color: TEAL, width: 0.5 },
    });
    s.addShape(pres.shapes.RECTANGLE, {
      x, y, w: 0.06, h,
      fill: { color: CORAL }, line: { type: "none" },
    });
    s.addText(it.label, {
      x: x + 0.25, y: y + 0.15, w: w - 0.4, h: 0.3,
      fontSize: 10, fontFace: BODY_FONT, color: CORAL, bold: true, charSpacing: 4, margin: 0,
    });
    s.addText(it.value, {
      x: x + 0.25, y: y + 0.45, w: w - 0.4, h: 0.45,
      fontSize: 12, fontFace: MONO_FONT, color: WHITE, margin: 0,
    });
  });

  s.addText("Gene Arnold  ·  April 2026", {
    x: 0.9, y: 6.85, w: 11, h: 0.4,
    fontSize: 12, fontFace: BODY_FONT, color: SOFT_BLUE, charSpacing: 3, margin: 0,
  });
}

// ─── Write file ─────────────────────────────────────────────
pres.writeFile({ fileName: "cli-agent-deck.pptx" }).then((name) => {
  console.log(`Wrote ${name}`);
});
