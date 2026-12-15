"""Page-local evidence from the prepared remarks in English TSMC transcripts."""
import re
from decimal import Decimal

import pymupdf

from parse_transcript import detect_heading


LABELS = {"revenue": "營收（十億美元）", "gross": "毛利率", "operating": "營業利益率"}
ORDINALS = ("first", "second", "third", "fourth")
NUMBER = r"(\d+(?:\.\d+)?)"


def analyze(data, include_reasons=False):
    facts = {}
    reasons = {}
    outlook = {}
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        if doc.needs_pass or not len(doc):
            raise ValueError("請提供可直接閱讀的 PDF。")
        cover = " ".join(doc[0].get_text().split())
        title = re.search(r"\bQ([1-4])\s+(20\d{2})\s+Taiwan Semiconductor", cover, re.I)
        if not title:
            raise ValueError("封面未辨識到台積電公司名稱與季度，請確認是可選取文字的英文逐字稿。")
        q, year = map(int, title.groups())
        current, following = ORDINALS[q-1], ORDINALS[q % 4]
        actual_patterns = {
            "revenue": rf"(?:we conclude[d]? our {current}[- ]quarter with (?:a )?revenue of |in US dollar terms, revenue (?:increased|decreased) [\d.]+% sequentially to )(?:USD|US\$)\s*{NUMBER} billion",
            **{key: rf"\b{label} margin (?:was |(?:increased|decreased|improved|declined) (?:by \d+(?:\.\d+)?% points? sequentially to |(?=[^%,]{{0,80}}sequentially)\b[\w .-]{{1,90}}? to )){NUMBER}%"
               for key, label in (("gross", "gross"), ("operating", "operating"))},
        }
        guidance_patterns = {
            "revenue": rf"{following}[- ]quarter revenue to be between (?:USD|US\$)\s*{NUMBER} billion and (?:USD|US\$)\s*{NUMBER} billion",
            **{key: rf"\b{label} margin (?:is expected to be )?between {NUMBER}% and {NUMBER}%"
               for key, label in (("gross", "gross"), ("operating", "operating"))},
        }
        section = None
        for page_no, page in enumerate(doc, 1):
            lines = []
            for line in page.get_text(sort=True).splitlines():
                line = line.strip()
                if line.startswith(("LSEG STREETEVENTS |", "©")):
                    break
                heading = detect_heading(line)
                if heading:
                    section = heading
                elif section == "presentation":
                    lines.append(line)
            body = " ".join(" ".join(lines).split())
            for sentence in re.split(r"(?<=[.!?])\s+", body):
                trend = re.search(rf"\b{current}[- ]quarter revenue (?:increased|decreased)\b.*(?:supported by|impacted by).*", sentence, re.I)
                if trend:
                    reasons.setdefault("revenue", (page_no, trend.group()))
                for patterns, target in ((actual_patterns, facts), (guidance_patterns, outlook)):
                    for key, pattern in patterns.items():
                        match = re.search(pattern, sentence, re.I)
                        if match and key not in target:
                            target[key] = (tuple(Decimal(x) for x in match.groups()), page_no, sentence[match.start():])
    if not facts:
        raise ValueError("無法從簡報段落核對實績；此版面或用詞需要額外解析規則。")
    report = year * 4 + q - 1, facts, outlook
    return (*report, reasons) if include_reasons else report


def quarter_name(index):
    year, q = divmod(index, 4)
    return f"{year} Q{q + 1}"
