#!/usr/bin/env python3
"""
Generate a weighted practice exam (PDF) from test_bank.json.

Usage:
    python3 generate_exam.py [--questions N] [--name "Title"] [--output DIR] [--seed N]

Defaults: 50 questions, name="Practice Exam", output=./exams/, seed=random

Files produced:
    <output>/<name>_exam.pdf   — question sheet with embedded circuit figures
    <output>/<name>_key.pdf    — answer key with explanations

Adaptive: new PDFs in the NAIT directory trigger auto-rebuild of test_bank.json.
"""

import csv, json, os, sys, random, argparse, datetime, re, tempfile
from collections import defaultdict
from io import BytesIO

import pypdfium2 as pdfium
from PIL import Image

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Image as RLImage,
    HRFlowable, PageBreak, Table, TableStyle, KeepTogether
)
from reportlab.lib import colors

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_BANK_DIR = os.path.join(SCRIPT_DIR, "3rd_period_electrical")

# Cache rendered figure images so the same page isn't rendered twice
_figure_cache: dict[str, bytes] = {}


# ── PDF / figure helpers ──────────────────────────────────────────────────────

def render_figure(bank_dir: str, pdf_filename: str, page_idx: int, dpi: int = 120) -> bytes | None:
    """Render one page of a PDF to PNG bytes. Returns None on failure."""
    cache_key = f"{pdf_filename}:{page_idx}"
    if cache_key in _figure_cache:
        return _figure_cache[cache_key]

    pdf_path = os.path.join(bank_dir, pdf_filename)
    if not os.path.exists(pdf_path):
        return None

    try:
        doc = pdfium.PdfDocument(pdf_path)
        page = doc[page_idx]
        scale = dpi / 72.0
        bitmap = page.render(scale=scale, rotation=0)
        pil_img = bitmap.to_pil()
        buf = BytesIO()
        pil_img.save(buf, format="PNG")
        data = buf.getvalue()
        _figure_cache[cache_key] = data
        return data
    except Exception as e:
        print(f"[warn] Could not render {pdf_filename} page {page_idx}: {e}")
        return None


# ── Randomisation ─────────────────────────────────────────────────────────────

_NUM_PAT = re.compile(r'\b(\d+(?:\.\d+)?)\b')

_SCALE_CHOICES = [0.80, 0.85, 0.90, 1.10, 1.15, 1.20, 1.25]

# Options that refer to other options (meaningless if transplanted to another question)
_META_OPT = re.compile(
    r'^\s*(all of the above|none of the above|both [a-d] and [a-d]|'
    r'[a-d] and [a-d]|[a-d],\s*[a-d]|either [a-d] or [a-d]|a,\s*b.*(and|or).*c)\s*[.]?\s*$',
    re.IGNORECASE,
)


def _scale_numbers(text: str, factor: float) -> str:
    """Multiply every standalone number in text by factor, rounding sensibly."""
    def replace(m):
        val = float(m.group(1))
        new_val = val * factor
        if new_val == int(new_val):
            return str(int(new_val))
        decimals = len(m.group(1).split('.')[-1]) if '.' in m.group(1) else 0
        return f"{new_val:.{max(decimals,1)}f}"
    return _NUM_PAT.sub(replace, text)


def _build_distractor_pools(bank: dict) -> dict:
    """Return {section_name: [wrong-option texts]} drawn from every MC question in the bank.

    Meta-options like "all of the above" are excluded because they become nonsensical
    when transplanted into a different question.
    """
    pools: dict[str, list[str]] = {}
    for sec_name, sec in bank["sections"].items():
        texts = []
        for q in sec["questions"]:
            if q.get("type") != "multiple_choice":
                continue
            opts = q.get("options") or {}
            ans = q.get("answer", "")
            for letter, val in opts.items():
                if letter != ans and not _META_OPT.match(val):
                    texts.append(val)
        pools[sec_name] = texts
    return pools


def randomize_question(q: dict, rng: random.Random, distractor_pool: list | None = None) -> dict:
    """Return a shallow-copied question variant.

    MC: wrong options are replaced with alternatives drawn from distractor_pool
    (other questions' wrong answers within the same section), then all options
    are shuffled.  The correct answer text is never altered.
    Fallback to order-shuffle only when the pool lacks enough unique candidates.

    true_false: options are shuffled (letters reassigned).

    calculation: all numbers in the question and options are scaled by the same
    random factor so the answer letter is unchanged.
    """
    q = dict(q)
    opts = dict(q.get("options") or {})
    answer = q.get("answer", "")

    if not opts:
        return q  # fill-in / open-ended — nothing to randomize

    q_type = q.get("type", "")

    if q_type == "calculation":
        factor = rng.choice(_SCALE_CHOICES)
        q["question"] = _scale_numbers(q["question"], factor)
        q["options"] = {k: _scale_numbers(v, factor) for k, v in opts.items()}
        return q

    correct_value = opts.get(answer, "")
    wrong_letters = [l for l in sorted(opts.keys()) if l != answer]

    # MC: substitute wrong options from the section pool
    if q_type == "multiple_choice" and distractor_pool:
        candidates = [v for v in distractor_pool if v != correct_value]
        rng.shuffle(candidates)
        new_wrong: list[str] = []
        seen: set[str] = set()
        for c in candidates:
            if c not in seen and len(new_wrong) < len(wrong_letters):
                new_wrong.append(c)
                seen.add(c)
        if len(new_wrong) == len(wrong_letters):
            all_vals = new_wrong + [correct_value]
            rng.shuffle(all_vals)
            letters = sorted(opts.keys())
            new_opts = dict(zip(letters, all_vals))
            for letter, val in new_opts.items():
                if val == correct_value:
                    q["answer"] = letter
                    break
            q["options"] = new_opts
            return q

    # Fallback (true_false or pool too small): shuffle existing option order
    letters = sorted(opts.keys())
    values = [opts[l] for l in letters]
    rng.shuffle(values)
    new_opts = dict(zip(letters, values))
    for new_letter, val in new_opts.items():
        if val == correct_value:
            q["answer"] = new_letter
            break
    q["options"] = new_opts
    return q


def _apply_randomization(questions: list, bank: dict, rng: random.Random) -> list:
    """Randomize all questions once; returns a new list.

    Building pools here (rather than inside randomize_question) keeps the
    per-call cost to a dict lookup instead of a full bank scan.
    """
    pools = _build_distractor_pools(bank)
    return [
        randomize_question(q, rng, distractor_pool=pools.get(q.get("_section"), []))
        for q in questions
    ]


# ── Test bank loading ─────────────────────────────────────────────────────────

def load_bank(bank_dir):
    bank_path = os.path.join(bank_dir, "test_bank.json")
    if not os.path.exists(bank_path):
        _rebuild(bank_dir)

    bank = json.loads(open(bank_path).read())
    current_pdfs = {f for f in os.listdir(bank_dir) if f.endswith(".pdf")}
    banked_pdfs = set(bank.get("pdf_to_section", {}).keys())
    new_pdfs = current_pdfs - banked_pdfs

    if new_pdfs:
        print(f"[adaptive] New PDFs detected: {new_pdfs}. Rebuilding test bank...")
        _rebuild(bank_dir)
        bank = json.loads(open(bank_path).read())

    return bank


def _rebuild(bank_dir):
    # Only the Period 3 bank has a PDF-extraction build script; other banks
    # are authored directly in test_bank.json.
    build_script = os.path.join(SCRIPT_DIR, "build_test_bank.py")
    bank_path = os.path.join(bank_dir, "test_bank.json")
    if os.path.normpath(bank_dir) == os.path.normpath(DEFAULT_BANK_DIR) and os.path.exists(build_script):
        import subprocess
        subprocess.run([sys.executable, build_script], check=True)
    elif not os.path.exists(bank_path):
        raise FileNotFoundError(f"No test_bank.json in {bank_dir} and no builder available.")


# ── Distribution & picking ────────────────────────────────────────────────────

def adaptive_weights(sections, csv_path, bank_name):
    """Reweight sections by drill history: unseen x1.5, seen x(2 - accuracy)."""
    base = {name: float(sec["weight"]) for name, sec in sections.items()}
    if not os.path.exists(csv_path):
        return base
    hits = defaultdict(lambda: [0, 0])
    with open(csv_path, newline="") as fh:
        for row in csv.DictReader(fh):
            if row["bank"] != bank_name or row["section"] not in base:
                continue
            hits[row["section"]][0] += int(row["result"])
            hits[row["section"]][1] += 1
    out = {}
    for name, w in base.items():
        if name in hits:
            ok, n = hits[name]
            out[name] = w * (2.0 - ok / n)
        else:
            out[name] = w * 1.5
    return out


def compute_distribution(sections, total_questions):
    weight_sum = sum(s["weight"] for s in sections.values())
    dist = {}
    allocated = 0
    for name, sec in sections.items():
        share = (sec["weight"] / weight_sum) * total_questions
        dist[name] = int(share)
        allocated += dist[name]
    remainders = sorted(
        sections.keys(),
        key=lambda n: ((sections[n]["weight"] / weight_sum) * total_questions) - dist[n],
        reverse=True,
    )
    for name in remainders[:total_questions - allocated]:
        dist[name] += 1
    return dist


def pick_questions(bank, distribution, rng):
    selected = []
    for section_name, count in distribution.items():
        if count == 0:
            continue
        sec = bank["sections"][section_name]
        pool = sec["questions"]
        if not pool:
            continue
        picks = rng.sample(pool, min(count, len(pool)))
        while len(picks) < count:
            picks.append(rng.choice(pool))
        for q in picks:
            q = dict(q)
            q["_section"] = section_name
            selected.append(q)
    rng.shuffle(selected)
    return selected


# ── ReportLab PDF helpers ─────────────────────────────────────────────────────

def _styles():
    ss = getSampleStyleSheet()
    header = ParagraphStyle("ExamHeader", parent=ss["Normal"],
                            fontSize=12, leading=16, alignment=TA_CENTER)
    title  = ParagraphStyle("ExamTitle",  parent=ss["Normal"],
                            fontSize=16, leading=20, alignment=TA_CENTER,
                            spaceAfter=6)
    qnum   = ParagraphStyle("QNum",       parent=ss["Normal"],
                            fontSize=11, leading=14, spaceBefore=10,
                            fontName="Helvetica-Bold")
    qtext  = ParagraphStyle("QText",      parent=ss["Normal"],
                            fontSize=11, leading=14, leftIndent=14)
    opt    = ParagraphStyle("Option",     parent=ss["Normal"],
                            fontSize=10, leading=13, leftIndent=28)
    answer = ParagraphStyle("Answer",     parent=ss["Normal"],
                            fontSize=10, leading=13, leftIndent=14,
                            textColor=colors.darkred)
    expl   = ParagraphStyle("Expl",       parent=ss["Normal"],
                            fontSize=9,  leading=12, leftIndent=14,
                            textColor=colors.darkblue)
    small  = ParagraphStyle("Small",      parent=ss["Normal"],
                            fontSize=9,  leading=12)
    return dict(header=header, title=title, qnum=qnum, qtext=qtext,
                opt=opt, answer=answer, expl=expl, small=small)


def _question_flowables(i, q, styles, show_answers, max_img_width, bank_dir):
    """Return list of flowables for one question."""
    elems = []
    pts = q.get("points", 1)
    pts_label = f"({pts} pt{'s' if pts > 1 else ''})"
    elems.append(Paragraph(f"<b>Question {i}:</b> {pts_label}", styles["qnum"]))

    # Escape angle brackets for reportlab
    qtext = q["question"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    elems.append(Paragraph(qtext, styles["qtext"]))

    # Figure image (if applicable)
    fig = q.get("figure_page")
    if fig:
        img_data = render_figure(bank_dir, fig["pdf"], fig["page"])
        if img_data:
            pil = Image.open(BytesIO(img_data))
            w, h = pil.size
            aspect = h / w
            img_w = min(max_img_width, 5 * inch)
            img_h = img_w * aspect
            # Cap height at ~4 inches
            if img_h > 4 * inch:
                img_h = 4 * inch
                img_w = img_h / aspect
            buf = BytesIO(img_data)
            elems.append(Spacer(1, 4))
            elems.append(RLImage(buf, width=img_w, height=img_h))
            elems.append(Spacer(1, 4))

    opts = q.get("options") or {}
    if opts:
        for letter, text in sorted(opts.items()):
            text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            elems.append(Paragraph(f"({letter})&nbsp;&nbsp;{text}", styles["opt"]))

    if q.get("type") in ("fill_in", "calculation") and not opts:
        elems.append(Paragraph("Answer: ___________________________", styles["opt"]))

    if show_answers:
        ans = str(q.get("answer", "")).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        elems.append(Paragraph(f"&#9658; ANSWER: {ans}", styles["answer"]))
        exp = q.get("explanation", "")
        if exp:
            exp = exp.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            elems.append(Paragraph(f"<i>{exp}</i>", styles["expl"]))

    return [KeepTogether(elems)]


def build_exam_pdf(questions, exam_name, out_path, bank_dir, course="", show_answers=False, rng=None):
    doc = SimpleDocTemplate(
        out_path,
        pagesize=letter,
        leftMargin=0.85 * inch, rightMargin=0.85 * inch,
        topMargin=0.85 * inch,  bottomMargin=0.85 * inch,
    )
    max_img_width = doc.width
    styles = _styles()
    story = []

    # Header
    story.append(Paragraph(exam_name, styles["title"]))
    story.append(Paragraph(course or "Practice Exam", styles["header"]))
    story.append(Paragraph(f"Generated: {datetime.date.today().isoformat()}", styles["header"]))
    total_pts = sum(q.get("points", 1) for q in questions)
    story.append(Paragraph(f"Questions: {len(questions)}&nbsp;&nbsp;&nbsp;Total Points: {total_pts}", styles["header"]))
    story.append(Spacer(1, 12))
    story.append(HRFlowable(width="100%", thickness=1))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "Name: ________________________________&nbsp;&nbsp;"
        "Date: ________________&nbsp;&nbsp;Score: ________",
        styles["header"]
    ))
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.grey))
    story.append(Spacer(1, 4))

    for i, q in enumerate(questions, 1):
        if rng:
            q = randomize_question(q, rng)
        story.extend(_question_flowables(i, q, styles, show_answers, max_img_width, bank_dir))
        story.append(HRFlowable(width="100%", thickness=0.3, color=colors.lightgrey))

    doc.build(story)


def write_manifest(questions, bank_name, exam_name, out_path):
    """Sidecar answer manifest — lets score_exam.py grade without the key PDF."""
    manifest = {
        "bank": bank_name,
        "exam": exam_name,
        "date": datetime.date.today().isoformat(),
        "questions": [
            {"n": i, "id": q.get("id", ""), "section": q.get("_section", ""),
             "answer": str(q.get("answer", ""))}
            for i, q in enumerate(questions, 1)
        ],
    }
    with open(out_path, "w") as fh:
        json.dump(manifest, fh, indent=1)


def build_key_pdf(questions, exam_name, out_path, course=""):
    doc = SimpleDocTemplate(
        out_path,
        pagesize=letter,
        leftMargin=0.85 * inch, rightMargin=0.85 * inch,
        topMargin=0.85 * inch,  bottomMargin=0.85 * inch,
    )
    styles = _styles()
    story = []

    story.append(Paragraph(f"ANSWER KEY — {exam_name}", styles["title"]))
    story.append(Paragraph(course or "Practice Exam", styles["header"]))
    story.append(Paragraph(f"Generated: {datetime.date.today().isoformat()}", styles["header"]))
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=1))
    story.append(Spacer(1, 8))

    # Quick-reference table: 5 answers per row
    story.append(Paragraph("<b>Quick Reference</b>", styles["qnum"]))
    story.append(Spacer(1, 4))
    cells, row = [], []
    for i, q in enumerate(questions, 1):
        ans = str(q.get("answer", "?"))
        if len(ans) > 10:
            ans = ans[:8] + "…"
        row.append(f"Q{i}: {ans}")
        if len(row) == 5:
            cells.append(row)
            row = []
    if row:
        while len(row) < 5:
            row.append("")
        cells.append(row)

    tbl = Table(cells, colWidths=[1.3 * inch] * 5)
    tbl.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
        ("BACKGROUND", (0, 0), (-1, -1), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 12))
    story.append(HRFlowable(width="100%", thickness=0.5))
    story.append(Spacer(1, 8))

    # Full answers with explanations
    for i, q in enumerate(questions, 1):
        pts = q.get("points", 1)
        section = q.get("_section", "")
        qtext = q["question"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        ans = str(q.get("answer", "")).replace("<", "&lt;").replace(">", "&gt;")
        exp = (q.get("explanation") or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        block = [
            Paragraph(f"<b>Q{i}.</b> [{section}] ({pts} pt{'s' if pts > 1 else ''})", styles["qnum"]),
            Paragraph(qtext, styles["qtext"]),
            Paragraph(f"<b>Answer:</b> {ans}", styles["answer"]),
        ]
        if exp:
            block.append(Paragraph(f"<i>{exp}</i>", styles["expl"]))
        block.append(HRFlowable(width="100%", thickness=0.3, color=colors.lightgrey))
        story.append(KeepTogether(block))

    doc.build(story)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Generate a weighted NAIT practice exam (PDF).")
    parser.add_argument("--questions", "-n", type=int, default=50)
    parser.add_argument("--name", default="Practice Exam")
    parser.add_argument("--bank", default=DEFAULT_BANK_DIR)
    parser.add_argument("--output", "-o", default=None)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--adaptive", action="store_true",
                        help="boost weights for weak/undrilled sections from results/scores.csv")
    args = parser.parse_args()
    if args.output is None:
        args.output = os.path.join(args.bank, "exams")

    rng = random.Random(args.seed)
    bank = load_bank(args.bank)
    course = bank.get("metadata", {}).get("course", "")

    if args.adaptive:
        scores_csv = os.path.join(SCRIPT_DIR, "results", "scores.csv")
        weights = adaptive_weights(bank["sections"], scores_csv,
                                   os.path.basename(os.path.normpath(args.bank)))
        sections_for_dist = {n: {**s, "weight": weights[n]}
                             for n, s in bank["sections"].items()}
    else:
        sections_for_dist = bank["sections"]
    dist = compute_distribution(sections_for_dist, args.questions)
    questions = pick_questions(bank, dist, rng)

    os.makedirs(args.output, exist_ok=True)
    safe_name = args.name.replace(" ", "_").replace("/", "-")
    exam_path = os.path.join(args.output, f"{safe_name}_exam.pdf")
    key_path  = os.path.join(args.output, f"{safe_name}_key.pdf")

    # Separate RNG for randomization so question-picking seed and distractor seed are independent
    var_rng = random.Random(args.seed if args.seed is None else args.seed + 1)
    questions = _apply_randomization(questions, bank, var_rng)

    build_exam_pdf(questions, args.name, exam_path, args.bank, course=course, show_answers=False)
    build_key_pdf(questions, args.name, key_path, course=course)

    manifest_path = os.path.join(args.output, f"{safe_name}_manifest.json")
    write_manifest(questions, os.path.basename(os.path.normpath(args.bank)), args.name, manifest_path)
    print(f"Manifest: {manifest_path}")

    print(f"Exam: {exam_path}")
    print(f"Key:  {key_path}")
    print(f"Questions: {len(questions)}, Total points: {sum(q.get('points',1) for q in questions)}")

    from collections import Counter
    breakdown = Counter(q["_section"] for q in questions)
    print("\nSection breakdown:")
    for sec, count in sorted(breakdown.items(), key=lambda x: -x[1]):
        w = bank["sections"][sec]["weight"]
        print(f"  {count:>2}q  (w={w})  {sec}")


if __name__ == "__main__":
    main()
