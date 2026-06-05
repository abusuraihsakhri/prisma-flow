"""
prisma_flow.renderer
~~~~~~~~~~~~~~~~~~~~
Renders a PRISMA 2020 compliant flow diagram as SVG using only Python stdlib.
No matplotlib, no external dependencies — pure SVG string construction.

Layout follows the official PRISMA 2020 template (Page et al., BMJ 2021).
"""

from __future__ import annotations
import html
import math
from prisma_flow.model import PRISMAData


# ---------------------------------------------------------------------------
# Layout constants (all in SVG user units ≈ pixels at 96dpi)
# ---------------------------------------------------------------------------

W = 900          # canvas width
BOX_W = 260      # standard box width
BOX_H = 64       # standard box height
SIDE_BOX_W = 220 # exclusion / side box width
SIDE_BOX_H = 56
FONT = "Arial, Helvetica, sans-serif"

# Column x-centres
COL_LEFT = 150    # left label column centre
COL_MAIN = 450    # main flow column centre
COL_RIGHT = 730   # right exclusion column centre

# Colours
C_HEADER   = "#1a5276"   # dark navy — section headers
C_MAIN     = "#2471a3"   # mid blue — main flow boxes
C_SIDE     = "#e8f4f8"   # very light blue — exclusion boxes
C_SIDE_BD  = "#2471a3"   # exclusion box border
C_ARROW    = "#555555"
C_TEXT     = "#1a1a1a"
C_LABEL    = "#ffffff"
C_BG       = "#ffffff"
C_SECTION  = "#d6eaf8"   # section label band background


def _esc(s: str) -> str:
    """XML-escape a string for safe SVG embedding."""
    return html.escape(str(s), quote=True)


def _rect(x: float, y: float, w: float, h: float,
          fill: str, stroke: str, rx: float = 6,
          stroke_width: float = 1.5, opacity: float = 1.0) -> str:
    return (
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
        f'rx="{rx}" fill="{fill}" stroke="{stroke}" '
        f'stroke-width="{stroke_width}" opacity="{opacity:.2f}"/>'
    )


def _text(x: float, y: float, text: str, size: float = 12,
          fill: str = C_TEXT, weight: str = "normal",
          anchor: str = "middle", family: str = FONT) -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" '
        f'font-size="{size}" fill="{fill}" font-weight="{weight}" '
        f'text-anchor="{anchor}" dominant-baseline="middle">'
        f'{_esc(text)}</text>'
    )


def _arrow_down(cx: float, y1: float, y2: float, color: str = C_ARROW) -> str:
    """Vertical arrow from (cx, y1) to (cx, y2)."""
    ah = 8   # arrowhead height
    aw = 5   # arrowhead half-width
    return (
        f'<line x1="{cx:.1f}" y1="{y1:.1f}" x2="{cx:.1f}" y2="{y2 - ah:.1f}" '
        f'stroke="{color}" stroke-width="1.8" marker-end="url(#arrowhead)"/>'
    )


def _arrow_right(x1: float, y: float, x2: float, color: str = C_ARROW) -> str:
    """Horizontal arrow from (x1,y) to (x2,y)."""
    return (
        f'<line x1="{x1:.1f}" y1="{y:.1f}" x2="{x2 - 8:.1f}" y2="{y:.1f}" '
        f'stroke="{color}" stroke-width="1.8" marker-end="url(#arrowhead)"/>'
    )


def _elbow(cx: float, y_from: float, x_to: float, y_to: float,
           color: str = C_ARROW) -> str:
    """L-shaped connector: down from cx then right to x_to."""
    mid_y = (y_from + y_to) / 2
    return (
        f'<polyline points="{cx:.1f},{y_from:.1f} {cx:.1f},{y_to:.1f} '
        f'{x_to - 8:.1f},{y_to:.1f}" '
        f'stroke="{color}" stroke-width="1.8" fill="none" '
        f'marker-end="url(#arrowhead)"/>'
    )


def _box_with_text(cx: float, cy: float, w: float, h: float,
                   lines: list[str], fill: str, border: str,
                   text_fill: str = C_TEXT, font_size: float = 11.5) -> list[str]:
    """Draw a rounded box and render multi-line text centred inside it."""
    els: list[str] = []
    els.append(_rect(cx - w / 2, cy - h / 2, w, h, fill, border))
    if not lines:
        return els
    line_h = font_size * 1.45
    total_h = line_h * len(lines)
    start_y = cy - total_h / 2 + line_h / 2
    for i, line in enumerate(lines):
        els.append(_text(cx, start_y + i * line_h, line,
                         size=font_size, fill=text_fill))
    return els


def _section_label(y: float, label: str, height: float = 28) -> list[str]:
    """Render a full-width section label band."""
    els: list[str] = []
    els.append(_rect(10, y, W - 20, height, C_SECTION, C_HEADER, rx=4))
    els.append(_text(W / 2, y + height / 2, label,
                     size=12, fill=C_HEADER, weight="bold"))
    return els


def _wrap(text: str, max_chars: int = 32) -> list[str]:
    """Naive word-wrap for box labels."""
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        if len(current) + len(word) + 1 <= max_chars:
            current = (current + " " + word).strip()
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [text]


# ---------------------------------------------------------------------------
# Main render function
# ---------------------------------------------------------------------------

def render_svg(data: PRISMAData) -> str:
    """Return a complete SVG string for the PRISMA 2020 flow diagram."""

    els: list[str] = []

    # -----------------------------------------------------------------------
    # Compute layout heights dynamically based on number of exclusion reasons
    # -----------------------------------------------------------------------
    N_REASONS = max(len(data.exclusion_reasons), 1)
    REASON_H = 20            # height per exclusion reason line
    FT_EXCL_BOX_H = 44 + N_REASONS * REASON_H

    # Row y-centres (top-down layout)
    Y_TITLE       = 36
    Y_SEC1        = 60    # section: Identification
    Y_DB_BOX      = 112
    Y_OTHER_BOX   = 112
    Y_DEDUP_BOX   = 196
    Y_SEC2        = 252   # section: Screening
    Y_SCREEN_BOX  = 304
    Y_EXCL1_BOX   = 304   # excluded at screening (right)
    Y_RETRIEVAL   = 388
    Y_NOTRET_BOX  = 388   # not retrieved (right)
    Y_ELIGIBLE    = 472
    Y_FTEXCL_BOX  = 472   # full-text excluded (right)
    Y_SEC3        = 472 + FT_EXCL_BOX_H / 2 + 30
    Y_INCLUDED    = Y_SEC3 + 56

    CANVAS_H = Y_INCLUDED + 80

    # -----------------------------------------------------------------------
    # SVG header + defs
    # -----------------------------------------------------------------------
    els.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{W}" height="{CANVAS_H:.0f}" '
        f'viewBox="0 0 {W} {CANVAS_H:.0f}">'
    )
    els.append('<defs>')
    els.append(
        '<marker id="arrowhead" markerWidth="10" markerHeight="7" '
        'refX="9" refY="3.5" orient="auto">'
        '<polygon points="0 0, 10 3.5, 0 7" fill="#555555"/>'
        '</marker>'
    )
    els.append('</defs>')

    # Background
    els.append(f'<rect width="{W}" height="{CANVAS_H:.0f}" fill="{C_BG}"/>')

    # -----------------------------------------------------------------------
    # Title
    # -----------------------------------------------------------------------
    els.append(_text(W / 2, Y_TITLE, _esc(data.title),
                     size=15, fill=C_HEADER, weight="bold"))

    # -----------------------------------------------------------------------
    # SECTION 1: IDENTIFICATION
    # -----------------------------------------------------------------------
    els += _section_label(Y_SEC1, "IDENTIFICATION")

    # Database box (left of centre)
    db_lines = [
        f"Records identified from",
        f"databases (n = {data.databases_n:,})",
    ]
    els += _box_with_text(COL_MAIN - 130, Y_DB_BOX, 220, BOX_H,
                          db_lines, C_SECTION, C_HEADER)

    # Other sources box (right of centre)
    other_lines = [
        f"Records from other",
        f"sources (n = {data.other_sources_n:,})",
    ]
    els += _box_with_text(COL_MAIN + 130, Y_OTHER_BOX, 220, BOX_H,
                          other_lines, C_SECTION, C_HEADER)

    # Duplicates removed box — below, centred
    dedup_lines = [
        f"Records after duplicates removed",
        f"(n = {data.after_dedup + data.other_sources_n - data.other_duplicates:,})",
    ]
    els += _box_with_text(COL_MAIN, Y_DEDUP_BOX, BOX_W + 20, BOX_H,
                          dedup_lines, "#d6eaf8", C_HEADER)

    # Arrows: DB + Other → dedup
    els.append(_elbow(COL_MAIN - 130, Y_DB_BOX + BOX_H / 2,
                      COL_MAIN - (BOX_W + 20) / 2, Y_DEDUP_BOX))
    els.append(_elbow(COL_MAIN + 130, Y_OTHER_BOX + BOX_H / 2,
                      COL_MAIN + (BOX_W + 20) / 2, Y_DEDUP_BOX))

    # -----------------------------------------------------------------------
    # SECTION 2: SCREENING
    # -----------------------------------------------------------------------
    els += _section_label(Y_SEC2, "SCREENING")

    # Screened box
    screen_lines = [
        f"Records screened",
        f"(n = {data.screened:,})",
    ]
    els += _box_with_text(COL_MAIN, Y_SCREEN_BOX, BOX_W, BOX_H,
                          screen_lines, C_MAIN, C_HEADER, text_fill=C_LABEL)

    # Arrow: dedup → screened
    els.append(_arrow_down(COL_MAIN, Y_DEDUP_BOX + BOX_H / 2,
                           Y_SCREEN_BOX - BOX_H / 2))

    # Excluded at screening (right)
    excl1_lines = [
        f"Records excluded",
        f"(n = {data.excluded_screening:,})",
    ]
    els += _box_with_text(COL_RIGHT, Y_EXCL1_BOX, SIDE_BOX_W, SIDE_BOX_H,
                          excl1_lines, C_SIDE, C_SIDE_BD)
    els.append(_arrow_right(COL_MAIN + BOX_W / 2, Y_SCREEN_BOX,
                            COL_RIGHT - SIDE_BOX_W / 2))

    # Sought for retrieval box
    retrieval_lines = [
        f"Reports sought for retrieval",
        f"(n = {data.sought_retrieval:,})",
    ]
    els += _box_with_text(COL_MAIN, Y_RETRIEVAL, BOX_W, BOX_H,
                          retrieval_lines, C_MAIN, C_HEADER, text_fill=C_LABEL)
    els.append(_arrow_down(COL_MAIN, Y_SCREEN_BOX + BOX_H / 2,
                           Y_RETRIEVAL - BOX_H / 2))

    # Not retrieved (right)
    notret_lines = [
        f"Reports not retrieved",
        f"(n = {data.not_retrieved:,})",
    ]
    els += _box_with_text(COL_RIGHT, Y_NOTRET_BOX, SIDE_BOX_W, SIDE_BOX_H,
                          notret_lines, C_SIDE, C_SIDE_BD)
    els.append(_arrow_right(COL_MAIN + BOX_W / 2, Y_RETRIEVAL,
                            COL_RIGHT - SIDE_BOX_W / 2))

    # Assessed for eligibility
    eligible_lines = [
        f"Reports assessed for eligibility",
        f"(n = {data.assessed_eligibility:,})",
    ]
    els += _box_with_text(COL_MAIN, Y_ELIGIBLE, BOX_W + 20, BOX_H,
                          eligible_lines, C_MAIN, C_HEADER, text_fill=C_LABEL)
    els.append(_arrow_down(COL_MAIN, Y_RETRIEVAL + BOX_H / 2,
                           Y_ELIGIBLE - BOX_H / 2))

    # Full-text excluded (right) — tall box with reasons
    ft_cx = COL_RIGHT
    ft_cy = Y_FTEXCL_BOX
    ft_w = SIDE_BOX_W + 20
    els.append(_rect(ft_cx - ft_w / 2, ft_cy - FT_EXCL_BOX_H / 2,
                     ft_w, FT_EXCL_BOX_H, C_SIDE, C_SIDE_BD))

    # Header line inside box
    els.append(_text(ft_cx, ft_cy - FT_EXCL_BOX_H / 2 + 14,
                     f"Reports excluded (n = {data.excluded_fulltext:,})",
                     size=11, fill=C_HEADER, weight="bold"))
    # Reason lines
    for i, reason in enumerate(data.exclusion_reasons):
        reason_y = ft_cy - FT_EXCL_BOX_H / 2 + 30 + i * REASON_H
        label = f"• {reason.reason}: {reason.count:,}"
        els.append(_text(ft_cx, reason_y, label,
                         size=10.5, fill=C_TEXT))

    els.append(_arrow_right(COL_MAIN + (BOX_W + 20) / 2, Y_ELIGIBLE,
                            ft_cx - ft_w / 2))

    # -----------------------------------------------------------------------
    # SECTION 3: INCLUDED
    # -----------------------------------------------------------------------
    els += _section_label(Y_SEC3, "INCLUDED")

    included_lines = [
        f"Studies included in {data.review_type.lower()}",
        f"(n = {data.included:,})",
    ]
    els += _box_with_text(COL_MAIN, Y_INCLUDED, BOX_W + 20, BOX_H,
                          included_lines, C_HEADER, C_HEADER, text_fill=C_LABEL,
                          font_size=12)
    els.append(_arrow_down(COL_MAIN, Y_ELIGIBLE + BOX_H / 2,
                           Y_INCLUDED - BOX_H / 2))

    # -----------------------------------------------------------------------
    # Footer
    # -----------------------------------------------------------------------
    els.append(_text(W / 2, CANVAS_H - 12,
                     "Generated by prisma-flow · Based on: Page et al. BMJ 2021;372:n71",
                     size=9, fill="#aaaaaa"))

    els.append('</svg>')
    return "\n".join(els)
