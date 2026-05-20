// One-shot script to build PRESENTATION.pptx from REPORT.md content.
// Run: node _make_pptx.js
const pptxgen = require("pptxgenjs");

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.3" x 7.5" — room for the wide site-bias figure
pres.author = "Umut Sahin";
pres.title = "TP53 Prediction from WSI";

// -------- Palette --------
const NAVY = "1F3A5F";       // primary dark
const NAVY_DEEP = "0F2238";  // title/bookend background
const TEAL = "2C7A7B";       // secondary
const ACCENT = "DD6B20";     // single warm accent (used sparingly)
const TEXT = "2D3748";       // body text
const MUTED = "718096";      // muted captions
const LIGHT = "F7FAFC";      // panel bg
const RULE = "CBD5E0";       // separator lines
const WHITE = "FFFFFF";

const SW = 13.3, SH = 7.5; // slide dimensions

// -------- Helpers --------
function addSlideTitle(slide, title) {
  slide.addText(title, {
    x: 0.6, y: 0.35, w: SW - 1.2, h: 0.7,
    fontSize: 28, bold: true, color: NAVY, fontFace: "Calibri",
    margin: 0,
  });
  slide.addShape(pres.shapes.LINE, {
    x: 0.6, y: 1.1, w: 1.2, h: 0,
    line: { color: TEAL, width: 3 },
  });
}

function addFooter(slide, pageNum) {
  slide.addText("TP53 Prediction from WSI  •  Umut Şahin  •  Project Report", {
    x: 0.5, y: SH - 0.4, w: SW - 1.5, h: 0.3,
    fontSize: 9, color: MUTED, fontFace: "Calibri", margin: 0,
  });
  slide.addText(`${pageNum}`, {
    x: SW - 1.0, y: SH - 0.4, w: 0.5, h: 0.3,
    fontSize: 9, color: MUTED, align: "right", fontFace: "Calibri", margin: 0,
  });
}

// ======================================================================
// SLIDE 1 — TITLE
// ======================================================================
{
  const s = pres.addSlide();
  s.background = { color: NAVY_DEEP };

  // Accent rectangle on left
  s.addShape(pres.shapes.RECTANGLE, {
    x: 0, y: 0, w: 0.3, h: SH, fill: { color: TEAL }, line: { color: TEAL },
  });

  s.addText("Deep Learning-Based Prediction of TP53\nMutation Status from Breast Cancer\nHistopathological Whole-Slide Images", {
    x: 0.9, y: 1.4, w: SW - 1.8, h: 2.8,
    fontSize: 36, bold: true, color: WHITE, fontFace: "Calibri", margin: 0,
  });

  s.addText("Using Explainable AI", {
    x: 0.9, y: 4.0, w: SW - 1.8, h: 0.6,
    fontSize: 22, italic: true, color: "A0AEC0", fontFace: "Calibri", margin: 0,
  });

  // Author block
  s.addShape(pres.shapes.LINE, {
    x: 0.9, y: 5.4, w: 2.5, h: 0, line: { color: TEAL, width: 2 },
  });
  s.addText([
    { text: "Umut Şahin", options: { fontSize: 18, bold: true, color: WHITE, breakLine: true } },
    { text: "Student ID: 2200765020", options: { fontSize: 14, color: "A0AEC0" } },
  ], {
    x: 0.9, y: 5.6, w: 8, h: 1.0, fontFace: "Calibri", margin: 0,
  });

  s.addText("Course Project — Proof of Concept", {
    x: SW - 5.5, y: SH - 0.7, w: 5, h: 0.4,
    fontSize: 11, color: "718096", align: "right", italic: true, fontFace: "Calibri", margin: 0,
  });
}

// ======================================================================
// SLIDE 2 — PROBLEM & MOTIVATION
// ======================================================================
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  addSlideTitle(s, "Problem & Motivation");

  // Left column — problem
  s.addText("Why this matters", {
    x: 0.6, y: 1.4, w: 6.5, h: 0.5,
    fontSize: 17, bold: true, color: TEAL, fontFace: "Calibri", margin: 0,
  });
  s.addText([
    { text: "TP53 is the most-mutated tumor suppressor in breast cancer", options: { bullet: true, breakLine: true } },
    { text: "Standard detection requires DNA sequencing — costly and slow", options: { bullet: true, breakLine: true } },
    { text: "H&E whole-slide images may carry morphological footprints of mutations", options: { bullet: true, breakLine: true } },
    { text: "A CNN trained on WSIs could provide cheap screening", options: { bullet: true } },
  ], {
    x: 0.6, y: 2.0, w: 6.5, h: 3.0, fontSize: 15, color: TEXT, fontFace: "Calibri",
    paraSpaceAfter: 6, margin: 0,
  });

  s.addText("Project goal", {
    x: 0.6, y: 5.2, w: 6.5, h: 0.4,
    fontSize: 17, bold: true, color: TEAL, fontFace: "Calibri", margin: 0,
  });
  s.addText("Build a small, reproducible pipeline that predicts TP53 status from TCGA-BRCA WSIs and explains its decisions with Grad-CAM.", {
    x: 0.6, y: 5.7, w: 6.5, h: 1.2,
    fontSize: 14, italic: true, color: TEXT, fontFace: "Calibri", margin: 0,
  });

  // Right column — a simple flow visualization (boxes + arrows)
  const boxX = 8.0, boxW = 4.6;
  const drawBox = (y, label, sub, fill, fg) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
      x: boxX, y, w: boxW, h: 0.9,
      fill: { color: fill }, line: { color: fill }, rectRadius: 0.08,
    });
    s.addText([
      { text: label, options: { fontSize: 14, bold: true, color: fg, breakLine: true } },
      { text: sub, options: { fontSize: 10, color: fg } },
    ], {
      x: boxX, y, w: boxW, h: 0.9, fontFace: "Calibri",
      align: "center", valign: "middle", margin: 0,
    });
  };
  const drawArrow = (y) => {
    s.addShape(pres.shapes.LINE, {
      x: boxX + boxW / 2, y, w: 0, h: 0.35,
      line: { color: MUTED, width: 2, endArrowType: "triangle" },
    });
  };
  drawBox(1.6, "Whole-Slide Image", "H&E, gigapixel .svs", LIGHT, NAVY);
  drawArrow(2.55);
  drawBox(2.95, "256×256 Tissue Patches", "10×, Otsu-filtered", LIGHT, NAVY);
  drawArrow(3.9);
  drawBox(4.3, "ResNet-18 + Grad-CAM", "Patient-level pooling", NAVY, WHITE);
  drawArrow(5.25);
  drawBox(5.65, "TP53: Mutated vs WT", "with attention heatmap", TEAL, WHITE);

  addFooter(s, 2);
}

// ======================================================================
// SLIDE 3 — DATA + CONSTRAINTS
// ======================================================================
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  addSlideTitle(s, "Data & Constraints");

  // Left card — Data
  s.addShape(pres.shapes.RECTANGLE, {
    x: 0.6, y: 1.4, w: 6.0, h: 5.4, fill: { color: LIGHT }, line: { color: RULE, width: 0.5 },
  });
  s.addText("Dataset", {
    x: 0.9, y: 1.55, w: 5.5, h: 0.5, fontSize: 18, bold: true, color: NAVY,
    fontFace: "Calibri", margin: 0,
  });
  // Big stat
  s.addText("30", {
    x: 0.9, y: 2.1, w: 1.5, h: 1.2, fontSize: 56, bold: true, color: TEAL,
    fontFace: "Calibri", margin: 0,
  });
  s.addText("patients", {
    x: 0.9, y: 3.15, w: 1.5, h: 0.4, fontSize: 12, color: MUTED, fontFace: "Calibri", margin: 0,
  });
  s.addText([
    { text: "22  Wild-Type (label 0)", options: { fontSize: 14, color: TEXT, breakLine: true } },
    { text: "8   Mutated (label 1)", options: { fontSize: 14, color: TEXT } },
  ], {
    x: 2.7, y: 2.3, w: 3.7, h: 1.2, fontFace: "Calibri", margin: 0,
  });
  s.addText([
    { text: "TCGA-BRCA cohort", options: { bullet: true, breakLine: true } },
    { text: "FFPE primary tumor, diagnostic slides (.svs)", options: { bullet: true, breakLine: true } },
    { text: "Labels from cBioPortal, matched by 12-char patient ID", options: { bullet: true } },
  ], {
    x: 0.9, y: 4.0, w: 5.4, h: 2.5, fontSize: 13, color: TEXT, fontFace: "Calibri",
    paraSpaceAfter: 4, margin: 0,
  });

  // Right card — Constraints
  s.addShape(pres.shapes.RECTANGLE, {
    x: 6.9, y: 1.4, w: 6.0, h: 5.4, fill: { color: LIGHT }, line: { color: RULE, width: 0.5 },
  });
  s.addText("Hardware & scope", {
    x: 7.2, y: 1.55, w: 5.5, h: 0.5, fontSize: 18, bold: true, color: NAVY,
    fontFace: "Calibri", margin: 0,
  });
  s.addText("4 GB", {
    x: 7.2, y: 2.1, w: 2.0, h: 1.2, fontSize: 50, bold: true, color: ACCENT,
    fontFace: "Calibri", margin: 0,
  });
  s.addText("VRAM (GTX 1650)", {
    x: 7.2, y: 3.15, w: 3.0, h: 0.4, fontSize: 12, color: MUTED, fontFace: "Calibri", margin: 0,
  });
  s.addText([
    { text: "Solo undergraduate project", options: { bullet: true, breakLine: true } },
    { text: "Limited disk (~46 GB free)", options: { bullet: true, breakLine: true } },
    { text: "Aim: methodologically correct proof-of-concept", options: { bullet: true } },
  ], {
    x: 7.2, y: 4.0, w: 5.4, h: 2.5, fontSize: 13, color: TEXT, fontFace: "Calibri",
    paraSpaceAfter: 4, margin: 0,
  });
  s.addText("⚠  30 patients is far below published TP53 studies (500+).\nThe sample size is acknowledged from the start, not after the fact.", {
    x: 7.2, y: 5.95, w: 5.4, h: 0.8, fontSize: 11, italic: true, color: TEXT,
    fontFace: "Calibri", margin: 0,
  });

  addFooter(s, 3);
}

// ======================================================================
// SLIDE 4 — PIPELINE (3 SCRIPTS)
// ======================================================================
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  addSlideTitle(s, "Pipeline (3 scripts)");

  const cardW = 3.9, cardH = 4.2, gap = 0.25;
  const totalW = cardW * 3 + gap * 2;
  const startX = (SW - totalW) / 2;

  const cards = [
    {
      num: "1", title: "1_extract_patches.py", subtitle: "WSI → patches",
      bullets: [
        "Load .svs via OpenSlide",
        "Pick level closest to 10× magnification",
        "Tissue filter (fixed gray threshold)",
        "Cap Mut ≤ 500, balance WT to match",
      ],
      output: "7,816 PNG patches (256×256, 10×)",
    },
    {
      num: "2", title: "2_train_model.py", subtitle: "Patient-level 5-fold CV",
      bullets: [
        "StratifiedKFold(5) on patient IDs",
        "ResNet-18 (early layers frozen)",
        "Weighted cross-entropy",
        "Early stop on val patient AUC",
      ],
      output: "5 checkpoints + per-fold logs",
    },
    {
      num: "3", title: "3_gradcam_inference.py", subtitle: "Held-out explanations",
      bullets: [
        "Load each fold's best checkpoint",
        "Each patient scored by its own fold model",
        "Grad-CAM on layer4[-1]",
        "Show top-5 Mut & top-5 WT patches",
      ],
      output: "gradcam_results.png + patient table",
    },
  ];

  cards.forEach((c, i) => {
    const x = startX + i * (cardW + gap);
    // card body
    s.addShape(pres.shapes.RECTANGLE, {
      x, y: 1.5, w: cardW, h: cardH, fill: { color: WHITE },
      line: { color: RULE, width: 1 },
    });
    // header
    s.addShape(pres.shapes.RECTANGLE, {
      x, y: 1.5, w: cardW, h: 0.95, fill: { color: NAVY }, line: { color: NAVY },
    });
    s.addText(c.num, {
      x: x + 0.15, y: 1.55, w: 0.5, h: 0.85, fontSize: 36, bold: true,
      color: TEAL, fontFace: "Calibri", margin: 0, valign: "middle",
    });
    s.addText([
      { text: c.title, options: { fontSize: 13, bold: true, color: WHITE, breakLine: true } },
      { text: c.subtitle, options: { fontSize: 10, color: "CBD5E0" } },
    ], {
      x: x + 0.7, y: 1.55, w: cardW - 0.85, h: 0.85,
      fontFace: "Calibri", valign: "middle", margin: 0,
    });
    // bullets
    s.addText(
      c.bullets.map((b, j) => ({ text: b, options: { bullet: true, breakLine: j < c.bullets.length - 1 } })),
      {
        x: x + 0.25, y: 2.65, w: cardW - 0.4, h: 2.4,
        fontSize: 11.5, color: TEXT, fontFace: "Calibri",
        paraSpaceAfter: 3, margin: 0,
      }
    );
    // output footer
    s.addShape(pres.shapes.LINE, {
      x: x + 0.25, y: cardH + 1.5 - 0.85, w: cardW - 0.5, h: 0, line: { color: RULE, width: 0.5 },
    });
    s.addText([
      { text: "Output  ", options: { fontSize: 10, bold: true, color: TEAL } },
      { text: c.output, options: { fontSize: 10, italic: true, color: MUTED } },
    ], {
      x: x + 0.25, y: cardH + 1.5 - 0.75, w: cardW - 0.5, h: 0.6,
      fontFace: "Calibri", margin: 0,
    });
  });

  // Bonus 4th step note
  s.addText("Post-hoc:  4_analyze_results.py  →  confusion matrix, bootstrap CI, per-site bias analysis", {
    x: 0.6, y: 6.3, w: SW - 1.2, h: 0.5,
    fontSize: 12, italic: true, color: MUTED, align: "center", fontFace: "Calibri", margin: 0,
  });

  addFooter(s, 4);
}

// ======================================================================
// SLIDE 5 — METHOD CHOICES
// ======================================================================
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  addSlideTitle(s, "Key Methodological Choices");

  const items = [
    { h: "Patient-level split", t: "All folds split by patient ID, never by patch. Prevents the single most common WSI-ML mistake." },
    { h: "5-fold stratified CV", t: "Replaces fragile 70/15/15 split. Reveals lottery effect — std across folds is large (0.27)." },
    { h: "10× magnification", t: "Same physical area per patch regardless of slide's native 20× or 40× base." },
    { h: "Class balancing (×2)", t: "Phase 1 caps WT patches to ≈ Mut total. Phase 2 adds weighted cross-entropy." },
    { h: "Frozen lower layers", t: "ResNet-18 conv1, bn1, layer1, layer2 frozen → fewer parameters to overfit on 30 patients." },
    { h: "Patient-level metric", t: "Mean P(Mut) over patient's patches. Patch-level numbers reported only as a diagnostic." },
  ];

  const colW = (SW - 1.2 - 0.5) / 2;
  const rowH = 1.5;
  items.forEach((it, i) => {
    const col = i % 2, row = Math.floor(i / 2);
    const x = 0.6 + col * (colW + 0.5);
    const y = 1.45 + row * (rowH + 0.2);
    s.addShape(pres.shapes.RECTANGLE, {
      x, y, w: 0.08, h: rowH, fill: { color: TEAL }, line: { color: TEAL },
    });
    s.addText(it.h, {
      x: x + 0.2, y, w: colW - 0.25, h: 0.4,
      fontSize: 14, bold: true, color: NAVY, fontFace: "Calibri", margin: 0,
    });
    s.addText(it.t, {
      x: x + 0.2, y: y + 0.42, w: colW - 0.25, h: rowH - 0.5,
      fontSize: 12, color: TEXT, fontFace: "Calibri", margin: 0,
    });
  });

  addFooter(s, 5);
}

// ======================================================================
// SLIDE 6 — CV RESULTS
// ======================================================================
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  addSlideTitle(s, "Cross-Validation Results");

  // Left: per-fold table
  const tableData = [
    [
      { text: "Fold", options: { bold: true, color: WHITE, fill: { color: NAVY }, align: "center" } },
      { text: "n",    options: { bold: true, color: WHITE, fill: { color: NAVY }, align: "center" } },
      { text: "Mut",  options: { bold: true, color: WHITE, fill: { color: NAVY }, align: "center" } },
      { text: "AUC",  options: { bold: true, color: WHITE, fill: { color: NAVY }, align: "center" } },
      { text: "F1",   options: { bold: true, color: WHITE, fill: { color: NAVY }, align: "center" } },
      { text: "Acc",  options: { bold: true, color: WHITE, fill: { color: NAVY }, align: "center" } },
    ],
    ["0", "6", "2", "0.25", "0.00", "0.67"],
    ["1", "6", "2", "0.75", "0.67", "0.83"],
    ["2", "6", "2", "0.25", "0.00", "0.50"],
    ["3", "6", "1", "0.20", "0.00", "0.50"],
    ["4", "6", "1", "0.80", "0.40", "0.50"],
    [
      { text: "Mean", options: { bold: true, fill: { color: LIGHT } } },
      { text: "—",    options: { fill: { color: LIGHT }, align: "center" } },
      { text: "—",    options: { fill: { color: LIGHT }, align: "center" } },
      { text: "0.45",  options: { bold: true, fill: { color: LIGHT }, align: "center" } },
      { text: "0.21", options: { bold: true, fill: { color: LIGHT }, align: "center" } },
      { text: "0.60", options: { bold: true, fill: { color: LIGHT }, align: "center" } },
    ],
    [
      { text: "Std", options: { bold: true, italic: true, fill: { color: LIGHT } } },
      { text: "",    options: { fill: { color: LIGHT } } },
      { text: "",    options: { fill: { color: LIGHT } } },
      { text: "0.27", options: { bold: true, italic: true, color: ACCENT, fill: { color: LIGHT }, align: "center" } },
      { text: "0.27", options: { bold: true, italic: true, color: ACCENT, fill: { color: LIGHT }, align: "center" } },
      { text: "0.13", options: { bold: true, italic: true, fill: { color: LIGHT }, align: "center" } },
    ],
  ];
  s.addTable(tableData, {
    x: 0.6, y: 1.4, w: 6.2, colW: [0.9, 0.8, 0.9, 1.2, 1.2, 1.2],
    rowH: 0.42,
    fontSize: 13, color: TEXT, fontFace: "Calibri",
    border: { pt: 0.5, color: RULE }, align: "center", valign: "middle",
  });

  // Key stat callout below table
  s.addShape(pres.shapes.RECTANGLE, {
    x: 0.6, y: 4.95, w: 6.2, h: 1.85, fill: { color: LIGHT }, line: { color: RULE, width: 0.5 },
  });
  s.addText("Pooled patient-level AUC", {
    x: 0.85, y: 5.05, w: 6.0, h: 0.4, fontSize: 12, color: MUTED, fontFace: "Calibri", margin: 0,
  });
  s.addText("0.41", {
    x: 0.85, y: 5.4, w: 2.5, h: 1.0, fontSize: 50, bold: true, color: NAVY,
    fontFace: "Calibri", margin: 0,
  });
  s.addText([
    { text: "95% bootstrap CI", options: { fontSize: 11, color: MUTED, breakLine: true } },
    { text: "[0.15, 0.67]", options: { fontSize: 22, bold: true, color: ACCENT, breakLine: true } },
    { text: "CI contains 0.5 — not distinguishable from random.", options: { fontSize: 10, italic: true, color: TEXT } },
  ], {
    x: 3.5, y: 5.35, w: 3.2, h: 1.4, fontFace: "Calibri", margin: 0,
  });

  // Right: confusion matrix image (540x480 → keep aspect)
  const cmH = 4.6, cmW = cmH * (540 / 480);
  s.addImage({
    path: "confusion_matrix.png",
    x: 7.4 + (5.5 - cmW) / 2, y: 1.6, w: cmW, h: cmH,
  });
  s.addText("Figure 1.  Pooled patient-level confusion matrix.\nSensitivity (Mut recall) = 25%  •  Specificity = 73%", {
    x: 7.4, y: 6.3, w: 5.5, h: 0.7,
    fontSize: 11, italic: true, color: MUTED, align: "center", fontFace: "Calibri", margin: 0,
  });

  addFooter(s, 6);
}

// ======================================================================
// SLIDE 7 — SITE BIAS (KEY SLIDE)
// ======================================================================
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  addSlideTitle(s, "Why the model fails: TCGA site signature");

  // Insight banner
  s.addShape(pres.shapes.RECTANGLE, {
    x: 0.6, y: 1.35, w: SW - 1.2, h: 0.7, fill: { color: NAVY }, line: { color: NAVY },
  });
  s.addText([
    { text: "Key finding:  ", options: { bold: true, color: TEAL } },
    { text: "the model learned the contributing institution, not TP53 morphology.", options: { color: WHITE } },
  ], {
    x: 0.85, y: 1.35, w: SW - 1.4, h: 0.7,
    fontSize: 16, fontFace: "Calibri", valign: "middle", margin: 0,
  });

  // Site bias figure (1440x540 → very wide)
  const figW = SW - 1.2, figH = figW * (540 / 1440);
  s.addImage({ path: "site_bias.png", x: 0.6, y: 2.2, w: figW, h: figH });

  s.addText("Figure 2.  Left: mean predicted P(Mut) per Tissue Source Site (TSS); bar colour = true mutant fraction.  Right: predicted vs true mutant fraction; an unbiased model would lie on the y=x diagonal.", {
    x: 0.6, y: 2.2 + figH + 0.1, w: figW, h: 0.5,
    fontSize: 10, italic: true, color: MUTED, fontFace: "Calibri", margin: 0,
  });

  // 3 takeaways
  const takeaways = [
    { tss: "C8",      stat: "100% Mut",   p: "P(Mut) = 0.63", note: "all 3 patients pushed above threshold" },
    { tss: "B6, AO",  stat: "100% Mut",   p: "P(Mut) ≈ 0.20", note: "true mutants pushed to WT" },
    { tss: "A8",      stat: "20% Mut",    p: "P(Mut) = 0.39", note: "WT patient scored 0.999 confidently wrong" },
  ];
  const tY = 5.55, tH = 1.35, tW = (SW - 1.2 - 0.4) / 3;
  takeaways.forEach((t, i) => {
    const x = 0.6 + i * (tW + 0.2);
    s.addShape(pres.shapes.RECTANGLE, {
      x, y: tY, w: tW, h: tH, fill: { color: LIGHT }, line: { color: RULE, width: 0.5 },
    });
    s.addText(t.tss, {
      x: x + 0.2, y: tY + 0.1, w: tW - 0.4, h: 0.4,
      fontSize: 14, bold: true, color: ACCENT, fontFace: "Calibri", margin: 0,
    });
    s.addText([
      { text: t.stat + "  ", options: { fontSize: 11, color: MUTED } },
      { text: t.p, options: { fontSize: 12, bold: true, color: NAVY } },
    ], {
      x: x + 0.2, y: tY + 0.5, w: tW - 0.4, h: 0.35,
      fontFace: "Calibri", margin: 0,
    });
    s.addText(t.note, {
      x: x + 0.2, y: tY + 0.9, w: tW - 0.4, h: 0.4,
      fontSize: 10.5, italic: true, color: TEXT, fontFace: "Calibri", margin: 0,
    });
  });

  addFooter(s, 7);
}

// ======================================================================
// SLIDE 8 — GRAD-CAM
// ======================================================================
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  addSlideTitle(s, "Explainability — Grad-CAM");

  // Left text
  s.addText("How it works", {
    x: 0.6, y: 1.4, w: 7.0, h: 0.4, fontSize: 16, bold: true, color: TEAL,
    fontFace: "Calibri", margin: 0,
  });
  s.addText([
    { text: "Grad-CAM on ResNet-18 layer4[-1]", options: { bullet: true, breakLine: true } },
    { text: "Each test patient uses its own held-out fold model", options: { bullet: true, breakLine: true } },
    { text: "Top-5 most-Mut and top-5 most-WT patches visualised", options: { bullet: true } },
  ], {
    x: 0.6, y: 1.85, w: 7.0, h: 1.6,
    fontSize: 13, color: TEXT, fontFace: "Calibri", paraSpaceAfter: 4, margin: 0,
  });

  s.addText("What we see", {
    x: 0.6, y: 3.6, w: 7.0, h: 0.4, fontSize: 16, bold: true, color: TEAL,
    fontFace: "Calibri", margin: 0,
  });
  s.addText([
    { text: "Heatmaps concentrate on cell clusters and nuclear-dense regions — biologically plausible structures.", options: { breakLine: true } },
    { text: "", options: { breakLine: true } },
    { text: "But given the site-bias finding, what the model considers \"mutated-looking\" is not actually TP53-related. The XAI is doing its job correctly; the underlying signal is the problem.", options: { italic: true } },
  ], {
    x: 0.6, y: 4.05, w: 7.0, h: 2.8,
    fontSize: 13, color: TEXT, fontFace: "Calibri", margin: 0,
  });

  // Right: gradcam figure (754x3348, very tall) — show as tall narrow strip
  const gradH = 5.4, gradW = gradH * (754 / 3348);
  s.addImage({
    path: "gradcam_results.png",
    x: SW - 0.6 - 4.5, y: 1.5,
    w: gradW * 4.0, h: gradH,  // scale up width by stretching ratio so it's more readable
    sizing: { type: "contain", w: 4.5, h: gradH },
  });
  s.addText("Figure 3.  Top 5: most Mut-confident patches.\nBottom 5: most WT-confident patches.\nLeft column: original.  Right column: Grad-CAM overlay.", {
    x: SW - 0.6 - 4.5, y: 1.5 + gradH + 0.05, w: 4.5, h: 0.6,
    fontSize: 10, italic: true, color: MUTED, align: "center", fontFace: "Calibri", margin: 0,
  });

  addFooter(s, 8);
}

// ======================================================================
// SLIDE 9 — LIMITATIONS & FUTURE WORK
// ======================================================================
{
  const s = pres.addSlide();
  s.background = { color: WHITE };
  addSlideTitle(s, "Limitations & Future Work");

  // Left — Limitations
  s.addShape(pres.shapes.RECTANGLE, {
    x: 0.6, y: 1.4, w: 6.0, h: 5.4, fill: { color: LIGHT }, line: { color: RULE, width: 0.5 },
  });
  s.addText("Limitations", {
    x: 0.9, y: 1.55, w: 5.5, h: 0.5, fontSize: 18, bold: true, color: ACCENT,
    fontFace: "Calibri", margin: 0,
  });
  s.addText([
    { text: "30 patients (8 Mut) — far below the 500+ used in published TP53 ML studies", options: { bullet: true, breakLine: true } },
    { text: "Single cohort (TCGA only) — no external validation", options: { bullet: true, breakLine: true } },
    { text: "No explicit stain normalization — ColorJitter is a weak substitute", options: { bullet: true, breakLine: true } },
    { text: "ResNet-18 is a generic backbone, not pathology-specific", options: { bullet: true, breakLine: true } },
    { text: "Single random seed for the 5-fold split", options: { bullet: true } },
  ], {
    x: 0.9, y: 2.15, w: 5.4, h: 4.5, fontSize: 13, color: TEXT, fontFace: "Calibri",
    paraSpaceAfter: 6, margin: 0,
  });

  // Right — Future Work (priority-ordered)
  s.addShape(pres.shapes.RECTANGLE, {
    x: 6.9, y: 1.4, w: 6.0, h: 5.4, fill: { color: LIGHT }, line: { color: RULE, width: 0.5 },
  });
  s.addText("Future work  (by expected impact)", {
    x: 7.2, y: 1.55, w: 5.5, h: 0.5, fontSize: 18, bold: true, color: TEAL,
    fontFace: "Calibri", margin: 0,
  });
  const fw = [
    { n: "1", h: "Macenko stain normalization", t: "Directly attacks the site-signature shortcut" },
    { n: "2", h: "Increase cohort to ≥100 patients", t: "Balanced across sites, the only real cure" },
    { n: "3", h: "Foundation-model features",      t: "UNI / CTransPath frozen + small head" },
  ];
  fw.forEach((it, i) => {
    const y = 2.25 + i * 1.4;
    s.addShape(pres.shapes.OVAL, {
      x: 7.2, y: y + 0.05, w: 0.6, h: 0.6, fill: { color: TEAL }, line: { color: TEAL },
    });
    s.addText(it.n, {
      x: 7.2, y: y + 0.05, w: 0.6, h: 0.6,
      fontSize: 18, bold: true, color: WHITE, align: "center", valign: "middle",
      fontFace: "Calibri", margin: 0,
    });
    s.addText(it.h, {
      x: 7.95, y: y, w: 4.7, h: 0.5, fontSize: 14, bold: true, color: NAVY,
      fontFace: "Calibri", margin: 0,
    });
    s.addText(it.t, {
      x: 7.95, y: y + 0.45, w: 4.7, h: 0.5, fontSize: 11.5, color: TEXT,
      fontFace: "Calibri", margin: 0,
    });
  });

  addFooter(s, 9);
}

// ======================================================================
// SLIDE 10 — CONCLUSION (bookend with title)
// ======================================================================
{
  const s = pres.addSlide();
  s.background = { color: NAVY_DEEP };

  s.addShape(pres.shapes.RECTANGLE, {
    x: 0, y: 0, w: 0.3, h: SH, fill: { color: TEAL }, line: { color: TEAL },
  });

  s.addText("Conclusion", {
    x: 0.9, y: 0.7, w: SW - 1.8, h: 0.9,
    fontSize: 36, bold: true, color: WHITE, fontFace: "Calibri", margin: 0,
  });
  s.addShape(pres.shapes.LINE, {
    x: 0.9, y: 1.7, w: 1.2, h: 0, line: { color: TEAL, width: 3 },
  });

  const takeaways = [
    {
      h: "Pipeline works end-to-end",
      t: "Patient-level CV, weighted loss, Grad-CAM — methodologically sound on commodity hardware.",
    },
    {
      h: "Negative result with a clear mechanism",
      t: "AUC = 0.41 with 95% CI [0.15, 0.67]: not distinguishable from random — and the per-site analysis shows exactly why (TCGA site signature).",
    },
    {
      h: "Concrete, prioritised path forward",
      t: "Macenko stain normalization → more patients with balanced sites → pathology foundation models.",
    },
  ];
  takeaways.forEach((t, i) => {
    const y = 2.2 + i * 1.55;
    // numbered chip
    s.addShape(pres.shapes.OVAL, {
      x: 0.9, y, w: 0.7, h: 0.7, fill: { color: TEAL }, line: { color: TEAL },
    });
    s.addText(`${i + 1}`, {
      x: 0.9, y, w: 0.7, h: 0.7, fontSize: 22, bold: true, color: WHITE,
      align: "center", valign: "middle", fontFace: "Calibri", margin: 0,
    });
    s.addText(t.h, {
      x: 1.8, y: y - 0.05, w: SW - 2.5, h: 0.55, fontSize: 18, bold: true, color: WHITE,
      fontFace: "Calibri", margin: 0,
    });
    s.addText(t.t, {
      x: 1.8, y: y + 0.5, w: SW - 2.5, h: 0.8, fontSize: 13, color: "CBD5E0",
      fontFace: "Calibri", margin: 0,
    });
  });

  s.addText("Thank you", {
    x: 0.9, y: SH - 0.95, w: SW - 1.8, h: 0.5,
    fontSize: 18, italic: true, color: TEAL, fontFace: "Calibri", margin: 0,
  });
  s.addText("Umut Şahin  —  2200765020", {
    x: 0.9, y: SH - 0.55, w: SW - 1.8, h: 0.4,
    fontSize: 11, color: "718096", fontFace: "Calibri", margin: 0,
  });
}

// -------- Write --------
pres.writeFile({ fileName: "PRESENTATION.pptx" })
  .then(fn => console.log("Saved", fn))
  .catch(e => { console.error(e); process.exit(1); });
