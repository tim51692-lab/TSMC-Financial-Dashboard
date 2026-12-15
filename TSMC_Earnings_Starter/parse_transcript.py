"""Parse LSEG/StreetEvents-styled TSMC transcript PDFs locally.

This is a course-project parser for structural extraction, not a universal
PDF parser. Do not publish licensed source text or extracted CSVs without
checking applicable permissions.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

import fitz  # pymupdf

SECTION_NAMES = {
    "CORPORATEPARTICIPANTS": "corporate_roster",
    "CONFERENCECALLPARTICIPANTS": "analyst_roster",
    "PRESENTATION": "presentation",
    "QUESTIONSANDANSWERS": "qa",
    "DISCLAIMER": "disclaimer",
}


def detect_heading(line: str) -> str | None:
    compact = re.sub(r"[^A-Za-z]", "", line).upper()
    return SECTION_NAMES.get(compact)


def detect_speaker(line: str) -> tuple[str, str, str] | None:
    if line == "Operator":
        return "Operator", "Operator", ""
    if " - " not in line:
        return None
    parts = line.split(" - ")
    if len(parts) < 3:
        return None
    name = parts[0].strip()
    affiliation = parts[1].strip()
    title = " - ".join(parts[2:]).strip()
    if not (1 < len(name) < 40 and 1 <= len(name.split()) <= 4):
        return None
    if "Analyst" in title:
        role = "Analyst"
    elif "Investor Relations" in title:
        role = "Investor Relations"
    elif "Taiwan Semiconductor" in affiliation:
        role = "Management"
    else:
        return None
    return name, role, affiliation


def tidy_text(lines: list[str]) -> str:
    # Preserve paragraph breaks while joining PDF's display line wraps.
    blocks: list[str] = []
    current: list[str] = []
    for s in lines:
        if not s.strip():
            if current:
                blocks.append(" ".join(current).strip())
                current = []
        else:
            current.append(s.strip())
    if current:
        blocks.append(" ".join(current).strip())
    return "\n\n".join(blocks).strip()


def parse_pdf(pdf_path: Path):
    roster = {"corporate_roster": [], "analyst_roster": []}
    statements: list[dict] = []
    current_statement: dict | None = None
    section = None

    def finish_statement():
        nonlocal current_statement
        if current_statement is not None:
            current_statement["text"] = tidy_text(current_statement.pop("_lines"))
            if current_statement["text"]:
                statements.append(current_statement)
            current_statement = None

    with fitz.open(pdf_path) as pdf:
        page_count = len(pdf)
        for p, page in enumerate(pdf, start=1):
            page_text = page.get_text("text", sort=True)
            if not page_text.strip():
                raise ValueError(f"第 {p} 頁無可擷取文字，可能是掃描版 PDF。")
            for raw_line in page_text.splitlines():
                line = raw_line.strip()
                if line.startswith("LSEG STREETEVENTS |"):
                    # The remaining text on the page belongs to the footer.
                    break
                if line.startswith("©"):
                    break
                if re.match(r"^APRIL \d{1,2}, 20\d{2} /", line):
                    continue
                if line == "(Chinese, English)" or line.isdecimal():
                    continue

                heading = detect_heading(line) if line else None
                if heading is not None:
                    if section in ("presentation", "qa"):
                        finish_statement()
                    section = heading
                    continue
                if section == "disclaimer":
                    continue
                if section in roster:
                    if line:
                        roster[section].append(line)
                    continue
                if section not in ("presentation", "qa"):
                    continue

                speaker = detect_speaker(line) if line else None
                if speaker is not None:
                    finish_statement()
                    name, role, affiliation = speaker
                    current_statement = {
                        "section": section,
                        "speaker": name,
                        "role": role,
                        "affiliation": affiliation,
                        "page_start": p,
                        "page_end": p,
                        "_lines": [],
                    }
                elif current_statement is not None:
                    current_statement["_lines"].append(raw_line)
                    if line:
                        current_statement["page_end"] = p
        finish_statement()

    participants = []
    for category in ("corporate_roster", "analyst_roster"):
        for roster_line in roster[category]:
            # This roster format lists two-token names, followed by company and title.
            # Do not silently infer titles for lines that don't match the pattern.
            parts = roster_line.split(maxsplit=2)
            if len(parts) < 3:
                continue
            name = f"{parts[0]} {parts[1]}"
            rest = parts[2]
            employer, sep, title = rest.partition(" - ")
            participants.append({
                "category": "Corporate" if category == "corporate_roster" else "Analyst",
                "name": name,
                "affiliation": employer.strip(),
                "title": title.strip() if sep else "",
                "page": 2,
            })
    for seq, stmt in enumerate(statements, start=1):
        stmt["sequence"] = seq

    return participants, statements, page_count


def write_csv(path: Path, records: list[dict], fields: list[str]):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows({k: row.get(k, "") for k in fields} for row in records)


def main():
    cli = argparse.ArgumentParser(description="Parse TSMC transcript PDF into participants, presentation, and Q&A")
    cli.add_argument("pdf", nargs="?", default="data/TSMC 1Q26 Transcript.pdf", help="PDF file path")
    cli.add_argument("--output", default="output", help="Output directory")
    args = cli.parse_args()
    pdf_path = Path(args.pdf)
    if not pdf_path.is_file():
        raise SystemExit(f"找不到 PDF：{pdf_path.resolve()}。請把檔案放到 data/，或傳入正確路徑。")

    participants, statements, page_count = parse_pdf(pdf_path)
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    cols = ["sequence", "section", "speaker", "role", "affiliation", "page_start", "page_end", "text"]
    write_csv(out_dir / "participants.csv", participants, ["category", "name", "affiliation", "title", "page"])
    write_csv(out_dir / "presentation.csv", [x for x in statements if x["section"] == "presentation"], cols)
    write_csv(out_dir / "qa_dialogue.csv", [x for x in statements if x["section"] == "qa"], cols)

    summary = {
        "filename": pdf_path.name,
        "pages": page_count,
        "participants_corporate": sum(x["category"] == "Corporate" for x in participants),
        "participants_analyst": sum(x["category"] == "Analyst" for x in participants),
        "presentation_utterances": sum(x["section"] == "presentation" for x in statements),
        "qa_utterances": sum(x["section"] == "qa" for x in statements),
        "qa_analyst_utterances": sum(x["section"] == "qa" and x["role"] == "Analyst" for x in statements),
        "qa_management_utterances": sum(x["section"] == "qa" and x["role"] == "Management" for x in statements),
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("PDF 解析完成：")
    for key, val in summary.items():
        print(f"  {key}: {val}")
    print(f"輸出資料夾：{out_dir.resolve()}")
    if summary["participants_corporate"] != 3 or summary["participants_analyst"] != 8:
        print("⚠️ 參與者數量不符合這份 2026 Q1 範例的預期，請人工檢查 PDF 格式。")
    print("注意：這是逐段發言（utterances），尚未合併成 Q&A pairs。")


if __name__ == "__main__":
    main()
