"""
The lifecycle ribbon: the directory's signature element.

Every CSA program is built around a child's timeline. An account is seeded at a
trigger event (birth, kindergarten, or 529 account opening), becomes available
to use around college age, and forfeits if unclaimed by a set age. This module
reads those three anchors from a program record and renders them as a clean
horizontal ribbon spanning ages 0 to 30.

The ribbon is descriptive, never evaluative. It shows how a program is shaped
over a child's life, not whether one program is better than another.
"""

from __future__ import annotations

import html
import re

from .theme import ACCENT, GRAY, GREEN, GREEN_DARK, INK

RIBBON_MAX_AGE = 30
SCALE_AGES = (0, 5, 10, 15, 20, 25, 30)  # faint age scale under the track


HS_GRAD_AGE = 18  # standard age at high school graduation, used for relative phrasing

# Spelled-out numbers the firm's free text uses in place of digits
# (e.g. "By age one"). Kept small on purpose: ages in this data are low.
_WORD_NUM = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
}


def _explicit_age(text) -> int | None:
    """
    Pull an explicit age from a field.

    Handles digits ("Age 26"), the "age of N" phrasing the clean 2026 data
    uses ("reaches the age of 18"), and small spelled-out numbers
    ("By age one"). The optional "of" keeps "age of 18" from being missed.
    """
    if text is None:
        return None
    s = str(text).lower()
    m = re.search(r"age\s*(?:of\s*)?(\d{1,2})", s)
    if m:
        return int(m.group(1))
    m = re.search(r"age\s*(?:of\s*)?([a-z]+)", s)
    if m and m.group(1) in _WORD_NUM:
        return _WORD_NUM[m.group(1)]
    return None


def _resolve_age(text) -> int | None:
    """
    Resolve a distribution or forfeiture age from free text.

    Handles explicit ages ("Age 26", "age of 18"), relative phrasing
    ("6 years after high school graduation" -> 18 + 6), and the several
    "high school" shorthands the clean data uses ("completes high school",
    "after high school", "upon high school graduation"). Returns None when no
    age gate applies (for example, "at account owner's discretion").
    """
    if text is None:
        return None
    s = str(text).lower()

    explicit = _explicit_age(s)
    if explicit is not None:
        return explicit

    m = re.search(r"(\d{1,2})\s*years?\s*after\s*high\s*school", s)
    if m:
        return HS_GRAD_AGE + int(m.group(1))

    if (
        "after high school" in s
        or "high school graduation" in s
        or "completes high school" in s
        or "finishes high school" in s
        or "completing high school" in s
    ):
        return HS_GRAD_AGE

    return None


def extract_lifecycle(program: dict) -> dict:
    """
    Return the timeline anchors plus human-readable labels.

    fund_age is the age the seed lands, when the program fixes one (birth = 0,
    kindergarten = 5). Programs seeded when a family opens a 529 have no fixed
    seed age: the seed can arrive any time from birth up to the opt-in
    deadline, so they report claim_age (the deadline) instead. fund_known is
    False when the data gives no usable funding trigger ("Other").
    """
    funded_when = program.get("When is CSA funded for beneficiary?") or ""
    dist_start = program.get("When can beneficiary start taking Distributions?") or ""
    forfeit = program.get("When do CSA assets become forfeited if not claimed?") or ""
    opt_timing = program.get("Opt-In Timing") or ""

    funded_when_l = str(funded_when).lower()
    claim_age = None
    fund_known = True
    if "birth" in funded_when_l:
        fund_age, fund_label = 0, "Seeded at birth"
    elif "kindergarten" in funded_when_l:
        fund_age, fund_label = 5, "Seeded at kindergarten"
    elif "529" in funded_when_l or "opening" in funded_when_l:
        # Event-based: seeded whenever the family opens a 529, up to the
        # opt-in deadline. The deadline is not the seeding age, so it gets its
        # own anchor. _explicit_age resolves both "age 1" and "age one".
        fund_age = None
        claim_age = _explicit_age(opt_timing)
        fund_label = "Seeded when a 529 is opened"
    else:
        fund_age, fund_label = None, str(funded_when) or "Funding varies"
        fund_known = False

    # Distribution: None means usable without an age gate (owner's discretion).
    dl = str(dist_start).lower()
    if "discretion" in dl or "any age" in dl:
        dist_age = None
    else:
        dist_age = _resolve_age(dist_start)
    dist_label = str(dist_start) if dist_start else "Not specified"

    forfeit_l = str(forfeit).lower()
    if "never" in forfeit_l:
        forfeit_age, forfeit_label = None, "No forfeiture"
        never_forfeit = True
    else:
        forfeit_age = _resolve_age(forfeit)
        forfeit_label = str(forfeit) if forfeit else "Not specified"
        never_forfeit = False

    return {
        "fund_age": fund_age,
        "fund_label": fund_label,
        "fund_known": fund_known,
        "claim_age": claim_age,
        "dist_age": dist_age,
        "dist_label": dist_label,
        "forfeit_age": forfeit_age,
        "forfeit_label": forfeit_label,
        "never_forfeit": never_forfeit,
    }


def _pct(age: int) -> float:
    return max(0.0, min(100.0, (age / RIBBON_MAX_AGE) * 100.0))


def ribbon_html(program: dict) -> str:
    """Render the lifecycle ribbon as a self-contained HTML block."""
    lc = extract_lifecycle(program)
    height = 104
    track_y = 40

    markers = []

    def add_marker(age, label, color, hollow=False):
        left = _pct(age)
        # Keep end labels from clipping the edges.
        align = "center"
        shift = "-50%"
        if left < 8:
            align, shift = "left", "0"
        elif left > 92:
            align, shift = "right", "-100%"
        dot_style = (
            f"background:#fff;border-color:{color};" if hollow else f"background:{color};"
        )
        markers.append(
            f'<div class="lc-marker" style="left:{left:.2f}%;">'
            f'<div class="lc-dot" style="{dot_style}"></div>'
            f'<div class="lc-label" style="transform:translateX({shift});text-align:{align};">'
            f'<span class="lc-age">Age {age}</span>'
            f'<span class="lc-cap">{html.escape(label)}</span></div></div>'
        )

    # Funding point (fixed seed age) or claim deadline (seed on 529 opening).
    if lc["fund_age"] is not None:
        add_marker(lc["fund_age"], lc["fund_label"], GREEN_DARK)
    elif lc["claim_age"] is not None:
        add_marker(lc["claim_age"], "Deadline to claim seed", GREEN_DARK, hollow=True)
    # Distribution-eligible point
    if lc["dist_age"] is not None:
        add_marker(lc["dist_age"], "Can be used", GREEN)
    # Forfeiture point
    if not lc["never_forfeit"] and lc["forfeit_age"] is not None:
        add_marker(lc["forfeit_age"], "Forfeits if unclaimed", GRAY)

    # The filled span runs from funding to the last meaningful anchor. A
    # 529-opening seed can land from birth on, so its span starts at 0.
    fill_start = _pct(lc["fund_age"]) if lc["fund_age"] is not None else 0
    if lc["never_forfeit"]:
        fill_end = 100
        tail = '<div class="lc-arrow" style="left:100%;">→</div>'
    else:
        end_age = lc["forfeit_age"] or lc["dist_age"] or RIBBON_MAX_AGE
        fill_end = _pct(end_age)
        tail = ""
    fill_w = max(0, fill_end - fill_start)
    # With no usable funding trigger, draw the span faded rather than implying
    # the account is seeded at birth.
    fill_cls = "lc-fill" if lc["fund_known"] else "lc-fill lc-unknown"

    notes = []
    if not lc["fund_known"]:
        notes.append("Seed timing varies; see full profile")
    if lc["never_forfeit"]:
        notes.append("Funds remain available with no forfeiture age")
    note_html = f'<div class="lc-never">{" · ".join(notes)}</div>' if notes else ""

    scale = "".join(
        f'<div class="lc-tick" style="left:{_pct(a):.2f}%;"><span>{a}</span></div>'
        for a in SCALE_AGES
    )

    html_out = f"""
    <div class="lc-wrap" style="height:{height}px;">
      <div class="lc-track" style="top:{track_y}px;">
        <div class="{fill_cls}" style="left:{fill_start:.2f}%;width:{fill_w:.2f}%;"></div>
        {tail}
      </div>
      <div class="lc-scale" style="top:{track_y}px;">{scale}</div>
      {''.join(markers)}
      {note_html}
    </div>
    """
    # Strip per-line indentation so Streamlit's markdown parser does not treat
    # the block as code and render the closing tags as literal text.
    return "\n".join(line.lstrip() for line in html_out.splitlines() if line.strip())


RIBBON_CSS = f"""
<style>
.lc-wrap {{ position: relative; width: 100%; margin: 4px 0 2px 0; }}
.lc-track {{
  position: absolute; left: 0; right: 0; height: 6px;
  background: {ACCENT}; border-radius: 6px; opacity: 0.55;
}}
.lc-fill {{
  position: absolute; top: 0; height: 6px; border-radius: 6px;
  background: linear-gradient(90deg, {GREEN_DARK}, {GREEN});
}}
.lc-arrow {{
  position: absolute; top: -8px; color: {GREEN}; font-weight: 700; font-size: 16px;
  transform: translateX(2px);
}}
.lc-marker {{ position: absolute; top: 0; z-index: 2; }}
/* Dot is centered on the track: track top 40px + half its 6px height. */
.lc-dot {{
  position: absolute; top: 43px; width: 16px; height: 16px; border-radius: 50%;
  box-sizing: border-box; transform: translate(-50%, -50%); border: 2px solid #fff;
  box-shadow: 0 1px 3px rgba(0,0,0,0.22);
}}
.lc-label {{
  position: absolute; top: 66px; left: 0; width: 150px; line-height: 1.15;
}}
/* Age scale: hairline ticks through the track with small numbers below. */
.lc-scale {{ position: absolute; left: 0; right: 0; height: 0; }}
.lc-tick {{
  position: absolute; top: -2px; width: 1px; height: 10px;
  background: rgba(112,134,134,0.35); transform: translateX(-50%);
}}
.lc-tick span {{
  position: absolute; top: 12px; left: 50%; transform: translateX(-50%);
  font-size: 9.5px; color: #9aa8a0; font-variant-numeric: tabular-nums;
}}
.lc-age {{ display:block; font-weight: 700; font-size: 11px; color: {INK}; }}
.lc-cap {{ display:block; font-size: 10.5px; color: {GRAY}; }}
.lc-unknown {{
  background: repeating-linear-gradient(90deg, {GREEN} 0 8px, transparent 8px 13px);
  opacity: 0.45;
}}
.lc-never {{
  position: absolute; right: 0; top: 2px; font-size: 10.5px; color: {GRAY};
  font-style: italic;
}}
</style>
"""
