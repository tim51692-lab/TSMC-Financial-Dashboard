"""Read only the two participant rosters in a StreetEvents PDF."""
import re

import pymupdf

from parse_transcript import detect_heading

ROLES = ("Management", "IR", "Analyst")
UNKNOWN = "待確認"
GROUPS = {"corporate_roster": ROLES[:2], "analyst_roster": ROLES[2:]}


def identity(name):
    return re.sub(r"[\s.]", "", name).casefold()


def classify(group, title):
    if group == "corporate_roster":
        if re.search(r"\b(?:IR|Investor Relations?)\b", title, re.I):
            return "IR"
        if re.search(r"\b(?:CEO|CFO|President|Chairman|Chief .+ Officer)\b", title, re.I):
            return "Management"
    elif re.search(r"\bAnalyst\b", title, re.I):
        return "Analyst"
    return UNKNOWN


def roster_lines(doc):
    section = None
    for page, pdf_page in enumerate(doc, 1):
        for block in pdf_page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]:
            for line in block.get("lines", []):
                spans = line["spans"]
                text = "".join(s["text"] for s in spans).strip()
                heading = detect_heading(text)
                if heading in ("presentation", "qa", "disclaimer"):
                    return
                if heading in GROUPS:
                    section = heading
                elif section and text and not text.isdecimal():
                    if "STREETEVENTS |" in text or text.startswith("©"):
                        break
                    yield section, page, text, spans


def parse_participation(data, filename):
    people = {}
    uncertain = set()
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for group, page, text, spans in roster_lines(doc):
            if re.match(r"^Operator(?:\s|$)", text, re.I):
                continue
            # The PDF's bold name span preserves initials and multi-word names.
            name = "".join(s["text"] for s in spans if s["flags"] & 16).strip()
            if not name or not text.startswith(name) or name == text:
                name = text.split(" Taiwan Semiconductor")[0] if " Taiwan Semiconductor" in text else ""
            rest = text[len(name):].strip()
            company, _, title = rest.partition(" - ")
            if not name:
                company, title = "", ""
            role = classify(group, title) if name and company else UNKNOWN
            if role == UNKNOWN:
                uncertain.update(GROUPS[group])
            key = identity(name or text)
            if key in people:
                old = people[key]
                if old["role"] != role or identity(old["company"]) != identity(company):
                    uncertain.update(GROUPS[group])
                    uncertain.update(GROUPS[old["group"]])
                    old["role"] = UNKNOWN
                continue
            people[key] = dict(name=name or UNKNOWN, company=company, title=title,
                               role=role, group=group, page=page, source=filename, raw=text)
    rows = list(people.values())
    counts = {}
    for role in ROLES:
        total = sum(row["role"] == role for row in rows)
        counts[role] = None if role in uncertain or not total else total
    return counts, rows
