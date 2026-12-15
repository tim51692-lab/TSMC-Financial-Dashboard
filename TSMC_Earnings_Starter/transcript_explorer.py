import pymupdf

import streamlit as st

from quarter_report import LABELS, quarter_name


@st.cache_data(show_spinner=False)
def page_texts(pdf):
    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        return [page.get_text(sort=True) for page in document]



def render(reports, index, data):
    name, actual, guidance = reports[index]
    prior = reports.get(index - 1)
    st.subheader("數據與管理層說明原文")
    groups = [(name, "本季實績", actual), (name, "下季指引", guidance)]
    if prior:
        groups.extend([(prior[0], "上季實績", prior[1]), (prior[0], "上季指引", prior[2])])
    for source, kind, evidence in groups:
        with st.expander(f"{kind} · {source}", expanded=kind == "本季實績"):
            for key, label in LABELS.items():
                if key in evidence:
                    values, page, quote = evidence[key]
                    st.markdown(f"**{label}　{'–'.join(map(str, values))}** · PDF 第 {page} 頁")
                    st.text(quote)
                else:
                    st.caption(f"{label}：未擷取")

    st.subheader("逐頁查閱原文")
    st.caption(name)
    pages = page_texts(data)
    page_number = st.selectbox("PDF 頁碼", range(1, len(pages)+1), key=f"pdf_page_{index}")
    st.text(pages[page_number-1] or "本頁文字未擷取")
