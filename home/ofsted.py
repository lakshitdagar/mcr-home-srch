"""Collapse Ofsted evidence into three fixed actions: RETAIN / REVIEW / HOLD.

Logic (worst signal wins, newer framework supersedes the old one when present):
  HOLD   : any category of concern (SM/SWK/RSI/NTI), safeguarding not effective/met,
           old-framework grade 4, or new-framework 'Urgent improvement' on any area.
  REVIEW : old-framework grade 3, new-framework 'Needs attention' on any area,
           ungraded inspection with concerns, or no usable inspection evidence.
  RETAIN : no material concern in the available evidence.
"""
import pandas as pd

NEW_AREAS = ["Inclusion", "Curriculum and teaching", "Achievement", "Attendance and behaviour",
             "Personal development and wellbeing", "Leadership and governance"]


def _s(x):
    """Cell -> clean string; missing -> ''."""
    return "" if pd.isna(x) else str(x).strip()


def _action(r):
    cats = [r.get("Most recent category of concern"), r.get("Category of concern"),
            r.get("Latest OEIF category of concern")]
    cats = [c for c in cats if isinstance(c, str) and c.strip()]
    if cats:
        return "HOLD", f"Category of concern: {cats[0]}"

    new_vals = [r.get(a) for a in NEW_AREAS if isinstance(r.get(a), str)]
    if new_vals:  # new report-card framework is the most recent full inspection
        if r.get("Safeguarding standards") not in (None, "Met") and isinstance(r.get("Safeguarding standards"), str):
            return "HOLD", "Safeguarding standards not met"
        if "Urgent improvement" in new_vals:
            return "HOLD", "Urgent improvement on at least one area (new framework)"
        if "Needs attention" in new_vals:
            n = new_vals.count("Needs attention")
            return "REVIEW", f"'Needs attention' on {n} area(s) (new framework)"
        return "RETAIN", "No concerns (new framework)"

    g = _s(r.get("Latest OEIF overall effectiveness"))
    if r.get("Latest OEIF  safeguarding is effective?") == "No":
        return "HOLD", "Safeguarding not effective"
    ung = r.get("Ungraded inspection overall outcome")
    ung = ung if isinstance(ung, str) else ""
    if g == "4":
        return "HOLD", "Inadequate (grade 4)"
    if g == "3":
        return "REVIEW", "Requires improvement (grade 3)"
    if "Concerns" in ung or "not as strong" in ung:
        return "REVIEW", "Latest ungraded inspection raised concerns"
    if g in ("1", "2"):
        return "RETAIN", f"Grade {g} ({'Outstanding' if g == '1' else 'Good'})"
    if ung:
        return "RETAIN", "Ungraded inspection: " + ung
    return "REVIEW", "Latest inspection not graded, no outcome recorded"


def add_ofsted_action(df: pd.DataFrame) -> pd.DataFrame:
    res = df.apply(_action, axis=1, result_type="expand")
    df = df.copy()
    df["ofsted_action"], df["ofsted_reason"] = res[0], res[1]
    return df
