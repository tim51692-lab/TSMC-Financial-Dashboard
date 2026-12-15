from collections import defaultdict
from hashlib import sha256
from pathlib import Path

import streamlit as st
from quarter_report import LABELS, analyze, quarter_name
import financial_overview
import guidance_analysis
import participation_analysis
import transcript_explorer


st.set_page_config(page_title="台積電季度營運", layout="wide")
st.html("""
<style>
.stMainBlockContainer{max-width:1480px;padding-top:3.6rem}
.stApp{--ink:var(--st-text-color,currentColor);--line:color-mix(in srgb,var(--ink) 17%,transparent);
  --panel:var(--st-background-color,Canvas);--navy:color-mix(in srgb,var(--ink) 78%,#497696);
  background:linear-gradient(155deg,color-mix(in srgb,var(--panel) 88%,#74b5cc),color-mix(in srgb,var(--panel) 96%,#8195a1) 36rem)}
.stApp h1,.stApp h2,.stApp h3{color:var(--navy);letter-spacing:-.025em}
.stApp h1{font-size:clamp(1.75rem,3vw,2.6rem)}
.stApp h2{font-size:1.6rem}.stApp h3{font-size:1.22rem}
[class*="st-key-card_"]{background:var(--panel);border-color:var(--line)!important;border-radius:14px;box-shadow:0 2px 7px #132e4510}
[class*="st-key-card_kpi"]{border-top:3px solid var(--metric-accent)!important}
.st-key-card_kpi_revenue{--metric-accent:#355f89}.st-key-card_kpi_gross{--metric-accent:#387764}.st-key-card_kpi_operating{--metric-accent:#606785}
.comparison-pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.65rem;margin:0;padding:.65rem 0;border-block:1px solid var(--line)}
.comparison-pair dt{font-size:.75rem;font-weight:600;color:var(--navy)}
.comparison-pair dd{margin:.15rem 0 0;font-size:1.1rem;font-weight:600;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
[data-testid="stMetricValue"]{font-size:clamp(2.1rem,3.4vw,3.25rem);font-weight:650;color:var(--navy);font-variant-numeric:tabular-nums}
.stApp [data-testid="stMarkdownContainer"] p,.stApp pre{overflow-wrap:anywhere}
.stApp [data-testid="stText"] pre{white-space:pre-wrap;overflow-wrap:anywhere}
@media(max-width:720px){.stMainBlockContainer{padding:3.5rem 1rem 2rem}}
.stApp [data-testid="stCaptionContainer"] p{color:color-mix(in srgb,var(--ink) 78%,var(--panel))}
[class*="st-key-card_"]{padding:1rem}
.bounds{display:flex;justify-content:space-between;gap:.5rem;font-size:.92rem;font-variant-numeric:tabular-nums}
</style>""")

pages = [
    st.Page(lambda: financial_overview.render(reports, index, source_hash.hexdigest()),
            title="財務總覽", default=True),
    st.Page(lambda: guidance_analysis.render(reports, index, reasons_by_period),
            title="指引與營運分析", url_path="guidance"),
    st.Page(lambda: participation_analysis.render(reports, documents, index),
            title="法說會參與者分析", url_path="participation"),
    st.Page(lambda: transcript_explorer.render(reports, index, documents[index]),
            title="逐字稿原文", url_path="transcript"),
]
page = st.navigation(pages, position="hidden")
st.sidebar.header("台積電季度營運")
source_panel = st.sidebar.expander("資料來源與 PDF 上傳")
documents = {}
uploads = source_panel.file_uploader("上傳一份或多份英文法說會 PDF", type="pdf", accept_multiple_files=True)
if uploads:
    inputs = [(f.name, f.getvalue()) for f in uploads]
else:
    source_panel.caption("目前顯示專案內的範例。上傳後會改用你選取的文件。")
    inputs = [(p.name, p.read_bytes()) for p in sorted((Path(__file__).parent / "data").glob("*.pdf"))]

parse = st.cache_data(show_spinner=False)(analyze)
reports = {}
reasons_by_period = {}
files_by_period = defaultdict(list)
statuses = []
source_hash = sha256()
progress = st.progress(0, text="讀取逐字稿") if uploads else None
for number, (name, data) in enumerate(inputs, 1):
    source_hash.update(sha256(data).digest())
    source_hash.update(sha256(name.encode()).digest())
    try:
        index, actual, guidance, reasons = parse(data, include_reasons=True)
    except Exception as exc:
        st.warning(f"{name} 解析失敗：{exc}")
        continue
    finally:
        if progress is not None:
            progress.progress(number / len(inputs), text=f"已處理 {number}/{len(inputs)} · {name}")
    files_by_period[index].append(name)
    missing = [f"{kind} {label}" for kind, items in (("實績", actual), ("指引", guidance))
               for key, label in LABELS.items() if key not in items]
    statuses.append(f"{name} · " + ("未擷取：" + "、".join(missing) if missing else "實績與指引完整"))
    if index not in reports:
        documents[index] = data
        reports[index] = (name, actual, guidance)
        reasons_by_period[index] = reasons
if progress is not None:
    progress.empty()
for index, names in files_by_period.items():
    if len(names) > 1:
        reports.pop(index)
        st.warning(f"{quarter_name(index)} 重複，已排除此季：" + "、".join(names))
st.sidebar.caption(f"{'上傳' if uploads else '內建'} {len(inputs)} 份 · 解析成功 {len(statuses)} 份 · 失敗 {len(inputs)-len(statuses)} 份 · 可分析 {len(reports)} 季")
if statuses:
    with source_panel:
        st.markdown("**逐檔解析狀態**")
        for message in statuses:
            st.text(message)
source_panel.caption("已載入季度：" + "、".join(quarter_name(i) for i in sorted(reports)))

periods = sorted(reports, reverse=True)
pending = st.session_state.pop("pending_period", None)
if pending in reports:
    st.session_state.report_period = pending
elif periods and st.session_state.get("report_period") not in reports:
    st.session_state.report_period = periods[0]
index = st.sidebar.selectbox("報告季度", periods, format_func=quarter_name, key="report_period")
with st.sidebar:
    st.divider()
    st.markdown("**功能導覽**")
    for destination in pages:
        st.page_link(destination, label=destination.title)

st.title(page.title)
if not reports:
    st.info("目前沒有可分析的季度。")
    st.stop()
if page.url_path:
    st.caption(f"台積電 · {quarter_name(index)}")
page.run()
