"""
Generate the one-page design document PDF for the Eightfold internship assignment.
"""
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor, white, black
from reportlab.pdfgen import canvas
from reportlab.platypus import Table, TableStyle
from reportlab.lib import colors

W, H = A4
MARGIN = 14 * mm

# Color palette
C_PURPLE     = HexColor("#534AB7")
C_PURPLE_LT  = HexColor("#EEEDFE")
C_TEAL       = HexColor("#0F6E56")
C_TEAL_LT    = HexColor("#E1F5EE")
C_CORAL      = HexColor("#993C1D")
C_CORAL_LT   = HexColor("#FAECE7")
C_GRAY       = HexColor("#444441")
C_GRAY_LT    = HexColor("#F1EFE8")
C_GRAY_MID   = HexColor("#B4B2A9")
C_AMBER      = HexColor("#854F0B")
C_AMBER_LT   = HexColor("#FAEEDA")
C_BG         = HexColor("#FAFAF8")
C_TEXT       = HexColor("#2C2C2A")
C_MUTED      = HexColor("#5F5E5A")


def draw_rounded_rect(c, x, y, w, h, r, fill_color, stroke_color=None, stroke_width=0.5):
    c.saveState()
    c.setFillColor(fill_color)
    if stroke_color:
        c.setStrokeColor(stroke_color)
        c.setLineWidth(stroke_width)
    else:
        c.setStrokeColor(fill_color)
    c.roundRect(x, y, w, h, r, fill=1, stroke=1 if stroke_color else 0)
    c.restoreState()


def draw_pill(c, x, y, w, h, fill, text, text_color, font="Helvetica-Bold", fontsize=7):
    draw_rounded_rect(c, x, y, w, h, h/2, fill)
    c.setFont(font, fontsize)
    c.setFillColor(text_color)
    c.drawCentredString(x + w/2, y + h/2 - fontsize*0.35, text)


def section_header(c, x, y, w, text, bg=C_PURPLE, fg=white):
    draw_rounded_rect(c, x, y, w, 11*mm, 2, bg)
    c.setFont("Helvetica-Bold", 8.5)
    c.setFillColor(fg)
    c.drawString(x + 4*mm, y + 3.8*mm, text.upper())


def body_text(c, x, y, text, fontsize=7.5, color=C_TEXT, font="Helvetica"):
    c.setFont(font, fontsize)
    c.setFillColor(color)
    c.drawString(x, y, text)


def generate(output_path):
    cv = canvas.Canvas(output_path, pagesize=A4)
    cv.setTitle("Multi-Source Candidate Data Transformer — Design Document")

    # Background
    cv.setFillColor(C_BG)
    cv.rect(0, 0, W, H, fill=1, stroke=0)

    # ── HEADER BAND ──────────────────────────────────────────────────────────
    cv.setFillColor(C_PURPLE)
    cv.rect(0, H - 22*mm, W, 22*mm, fill=1, stroke=0)

    cv.setFont("Helvetica-Bold", 13)
    cv.setFillColor(white)
    cv.drawString(MARGIN, H - 10*mm, "Multi-Source Candidate Data Transformer")

    cv.setFont("Helvetica", 8)
    cv.setFillColor(HexColor("#CECBF6"))
    cv.drawString(MARGIN, H - 15.5*mm, "Eightfold Engineering Intern Assignment  ·  Stage 1: Technical Design")

    cv.setFont("Helvetica", 7.5)
    cv.drawRightString(W - MARGIN, H - 10*mm, "github.com/AYUSHTIWARI7126/candidate-transformer")
    cv.drawRightString(W - MARGIN, H - 15.5*mm, "Ayush Tiwari · ayushtiwari61912@gmail.com")

    # ── LAYOUT: two columns ──────────────────────────────────────────────────
    col1_x = MARGIN
    col2_x = W / 2 + 3*mm
    col_w  = W / 2 - MARGIN - 3*mm
    y_top  = H - 26*mm

    # ════════════════════════════════════════════════════
    # LEFT COLUMN
    # ════════════════════════════════════════════════════
    y = y_top

    # ── PROBLEM STATEMENT ────────────────────────────────
    section_header(cv, col1_x, y - 11*mm, col_w, "Problem Statement", C_PURPLE)
    y -= 11*mm
    lines = [
        "Eightfold ingests candidate data from heterogeneous sources —",
        "structured CSVs and unstructured resumes — each with conflicting",
        "values, missing fields, and inconsistent formats. The goal is a",
        "pipeline that produces one clean, canonical profile per candidate:",
        "normalized, deduplicated, and fully explainable.",
        "",
        "Core thesis: wrong-but-confident is worse than honestly-empty.",
    ]
    for i, line in enumerate(lines):
        font = "Helvetica-Bold" if line.startswith("Core") else "Helvetica"
        color = C_PURPLE if line.startswith("Core") else C_TEXT
        body_text(cv, col1_x + 2*mm, y - 5*mm - i*4.4*mm, line, font=font, color=color)
    y -= (len(lines) + 1) * 4.4*mm + 3*mm

    # ── PIPELINE ─────────────────────────────────────────
    section_header(cv, col1_x, y - 11*mm, col_w, "Pipeline", C_TEAL)
    y -= 11*mm + 4*mm

    stages = [
        ("Parse",       "CSV / PDF → raw dict",                C_TEAL_LT,   C_TEAL),
        ("Normalize",   "Phone E.164 · Date YYYY-MM · Skills", C_TEAL_LT,   C_TEAL),
        ("Map",         "Source fields → canonical schema",     C_PURPLE_LT, C_PURPLE),
        ("Merge",       "Priority rules · conflict resolution", C_PURPLE_LT, C_PURPLE),
        ("Score",       "Per-field confidence formula",         C_PURPLE_LT, C_PURPLE),
        ("Provenance",  "Source · method · transformation",     C_PURPLE_LT, C_PURPLE),
        ("Project",     "Runtime config → output shape",        C_AMBER_LT,  C_AMBER),
        ("Validate",    "Schema check · helpful errors",        C_AMBER_LT,  C_AMBER),
    ]

    box_h = 8.5*mm
    box_w = col_w
    for i, (name, desc, bg, fg) in enumerate(stages):
        by = y - i * (box_h + 1.5*mm)
        draw_rounded_rect(cv, col1_x, by - box_h, box_w, box_h, 2, bg, fg, 0.4)
        cv.setFont("Helvetica-Bold", 7.5)
        cv.setFillColor(fg)
        cv.drawString(col1_x + 3*mm, by - box_h/2 - 2.5, name)
        cv.setFont("Helvetica", 7)
        cv.setFillColor(C_MUTED)
        cv.drawString(col1_x + 22*mm, by - box_h/2 - 2.5, desc)
        # Arrow
        if i < len(stages) - 1:
            ax = col1_x + box_w/2
            cv.setStrokeColor(C_GRAY_MID)
            cv.setLineWidth(0.5)
            cv.line(ax, by - box_h - 0.3*mm, ax, by - box_h - 1.1*mm)

    y -= len(stages) * (box_h + 1.5*mm) + 4*mm

    # ── ASSUMPTIONS ──────────────────────────────────────
    section_header(cv, col1_x, y - 11*mm, col_w, "Assumptions", C_GRAY)
    y -= 11*mm
    assumptions = [
        "Email is the stable deduplication key across sources.",
        "Resume PDF takes priority over Recruiter CSV on conflicts.",
        "Skills not in the canonical lookup table are kept as-is.",
        "Year-only dates default to YYYY-01; confidence penalised -0.2.",
        '"Present" end dates stored as is_current=true, not a string.',
    ]
    for i, line in enumerate(assumptions):
        body_text(cv, col1_x + 2*mm, y - 5*mm - i*4.4*mm, f"· {line}", fontsize=7.2)
    y -= (len(assumptions) + 1) * 4.4*mm + 2*mm

    # ── EDGE CASES ───────────────────────────────────────
    section_header(cv, col1_x, y - 11*mm, col_w, "Edge Cases Handled", C_CORAL)
    y -= 11*mm
    edges = [
        ("Corrupted file",    "Parser returns [] with warning; pipeline continues."),
        ("Missing phone",     "null in output; confidence 0.0; provenance flagged."),
        ("Ambiguous country", "Kept raw; pycountry lookup attempted; penalised."),
        ("Duplicate skill",   "Merged; sources unioned; higher confidence kept."),
        ("Conflicting name",  "Resume wins; CSV value logged in provenance."),
    ]
    for i, (label, desc) in enumerate(edges):
        ey = y - 5*mm - i*4.4*mm
        cv.setFont("Helvetica-Bold", 7.2)
        cv.setFillColor(C_CORAL)
        cv.drawString(col1_x + 2*mm, ey, label + ":")
        label_w = cv.stringWidth(label + ":", "Helvetica-Bold", 7.2)
        cv.setFont("Helvetica", 7.2)
        cv.setFillColor(C_TEXT)
        cv.drawString(col1_x + 2*mm + label_w + 1.5*mm, ey, desc)

    # ════════════════════════════════════════════════════
    # RIGHT COLUMN
    # ════════════════════════════════════════════════════
    y = y_top

    # ── CANONICAL SCHEMA ─────────────────────────────────
    section_header(cv, col2_x, y - 11*mm, col_w, "Canonical Output Schema", C_PURPLE)
    y -= 11*mm + 3*mm

    schema_rows = [
        ("Field",            "Type",           "Notes"),
        ("candidate_id",     "string",         "UUID derived from email"),
        ("full_name",        "string",         ""),
        ("emails",           "string[]",       "Lowercased, deduped"),
        ("phones",           "string[]",       "E.164 format"),
        ("location",         "city/region/country", "ISO 3166 alpha-2"),
        ("links",            "linkedin/github/other[]", ""),
        ("headline",         "string | null",  ""),
        ("years_experience", "number | null",  ""),
        ("skills",           "[{name,conf,sources[]}]", "Canonical names"),
        ("experience",       "[{company,title,start,end,summary}]", "YYYY-MM dates"),
        ("education",        "[{institution,degree,field,end_year}]", ""),
        ("provenance",       "[{field,source,method,conf}]", "Per-field"),
        ("overall_confidence","number",        "Weighted average"),
    ]

    row_h = 5.2*mm
    col_widths = [col_w * 0.30, col_w * 0.32, col_w * 0.38]
    for i, (f, t, n) in enumerate(schema_rows):
        row_y = y - i * row_h
        if i == 0:
            draw_rounded_rect(cv, col2_x, row_y - row_h, col_w, row_h, 1,
                              C_PURPLE_LT, C_PURPLE, 0.3)
            font, color = "Helvetica-Bold", C_PURPLE
        else:
            if i % 2 == 0:
                cv.setFillColor(HexColor("#F5F4F0"))
                cv.rect(col2_x, row_y - row_h, col_w, row_h, fill=1, stroke=0)
            font, color = "Helvetica", C_TEXT

        cv.setFont(font, 6.8)
        cv.setFillColor(color)
        cv.drawString(col2_x + 2*mm, row_y - row_h/2 - 2.2, f)
        cv.setFont("Helvetica", 6.8)
        cv.setFillColor(C_MUTED if i > 0 else color)
        cv.drawString(col2_x + col_widths[0] + 2*mm, row_y - row_h/2 - 2.2, t)
        cv.setFillColor(C_MUTED)
        cv.drawString(col2_x + col_widths[0] + col_widths[1] + 2*mm,
                      row_y - row_h/2 - 2.2, n)

    y -= len(schema_rows) * row_h + 4*mm

    # ── MERGE POLICY ─────────────────────────────────────
    section_header(cv, col2_x, y - 11*mm, col_w, "Merge & Conflict Policy", C_TEAL)
    y -= 11*mm
    merge_lines = [
        "Priority:  Resume PDF  >  Recruiter CSV",
        "Rule 1:  One source has value, other is null  →  take the value.",
        "Rule 2:  Both agree  →  take either (identical).",
        "Rule 3:  Both conflict  →  higher-priority source wins.",
        "Rule 4:  Equal priority conflict  →  longer / more complete value.",
        "Rule 5:  Both null  →  output null; never invent a value.",
        "Lists (skills, phones):  union across sources; deduplicate by",
        "  canonical key; sort for determinism.",
    ]
    for i, line in enumerate(merge_lines):
        bold = line.startswith("Priority")
        font = "Helvetica-Bold" if bold else "Helvetica"
        color = C_TEAL if bold else C_TEXT
        body_text(cv, col2_x + 2*mm, y - 5*mm - i*4.4*mm, line,
                  font=font, color=color, fontsize=7.2)
    y -= (len(merge_lines) + 1) * 4.4*mm + 3*mm

    # ── CONFIDENCE POLICY ────────────────────────────────
    section_header(cv, col2_x, y - 11*mm, col_w, "Confidence Scoring", C_AMBER)
    y -= 11*mm
    conf_lines = [
        "field_conf = source_weight x completeness x extraction_quality",
        "",
        "source_weight:   CSV direct = 0.80 · PDF structured = 0.90",
        "                 PDF free-text regex = 0.70",
        "completeness:    full value = 1.0 · partial = 0.6 · missing = 0.0",
        "extraction:      direct mapping = 1.0 · regex = 0.8 · inferred = 0.5",
        "",
        "overall_confidence = weighted avg of all field confidences",
        "  (weights reflect field importance to hiring decisions)",
    ]
    for i, line in enumerate(conf_lines):
        bold = i == 0
        font = "Helvetica-Bold" if bold else "Helvetica"
        color = C_AMBER if bold else (C_MUTED if not line else C_TEXT)
        body_text(cv, col2_x + 2*mm, y - 5*mm - i*4.4*mm, line,
                  font=font, color=color, fontsize=7.2)
    y -= (len(conf_lines) + 1) * 4.4*mm + 3*mm

    # ── RUNTIME CONFIG ───────────────────────────────────
    section_header(cv, col2_x, y - 11*mm, col_w, "Runtime Configuration", C_GRAY)
    y -= 11*mm
    cfg_lines = [
        'fields[]       Select and rename output fields.',
        '  path         Canonical path (e.g. "emails[0]", "skills[].name")',
        '  from         Rename key in output',
        '  normalize    Per-field normalization override (e.g. "E164")',
        '  required     Raise error if missing when true',
        'include_confidence   true | false  — attach per-field scores',
        'include_provenance   true | false  — attach per-field trace',
        'on_missing           "null" | "omit" | "error"',
    ]
    for i, line in enumerate(cfg_lines):
        indent = line.startswith("  ")
        font = "Helvetica-Bold" if not indent and ":" not in line[:20] and i == 0 else "Helvetica"
        color = C_GRAY if not indent else C_MUTED
        body_text(cv, col2_x + (4 if indent else 2)*mm,
                  y - 5*mm - i*4.4*mm, line,
                  font=font, color=color, fontsize=7.2)
    y -= (len(cfg_lines) + 1) * 4.4*mm + 3*mm

    # ── FUTURE IMPROVEMENTS ──────────────────────────────
    section_header(cv, col2_x, y - 11*mm, col_w, "Future Improvements", C_GRAY)
    y -= 11*mm
    futures = [
        "Add LinkedIn / GitHub API source adapters.",
        "NER model for richer resume extraction (with explainability layer).",
        "Batch mode: process CSV of resume paths in parallel.",
        "Conflict audit log: exportable JSONL of every merge decision.",
        "Confidence calibration against gold-labelled candidate profiles.",
    ]
    for i, line in enumerate(futures):
        body_text(cv, col2_x + 2*mm, y - 5*mm - i*4.4*mm,
                  f"· {line}", fontsize=7.2)

    # ── FOOTER ───────────────────────────────────────────
    cv.setFillColor(C_GRAY_MID)
    cv.rect(0, 0, W, 8*mm, fill=1, stroke=0)
    cv.setFont("Helvetica", 6.5)
    cv.setFillColor(white)
    cv.drawString(MARGIN, 2.8*mm,
        "Deterministic · Explainable · Robust · Extensible  |  "
        "Python 3.11 · phonenumbers · pdfminer.six · pycountry · dateutil")
    cv.drawRightString(W - MARGIN, 2.8*mm,
        "Sources: Recruiter CSV (structured) · Resume PDF (unstructured)")

    cv.save()
    print(f"PDF written to {output_path}")


if __name__ == "__main__":
    generate("/mnt/user-data/outputs/Ayush Tiwari_ayushtiwari61912@gmail.com_Eightfold.pdf")
