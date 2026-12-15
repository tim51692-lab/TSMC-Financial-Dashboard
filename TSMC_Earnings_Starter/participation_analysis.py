import altair as alt
import pandas as pd
import streamlit as st

from participation import ROLES, UNKNOWN, parse_participation
from quarter_report import quarter_name


parse = st.cache_data(show_spinner=False)(parse_participation)
LABELS = {"Management": "管理層", "IR": "投資人關係", "Analyst": "分析師", UNKNOWN: UNKNOWN}
COLORS = {"Management": "#355f89", "IR": "#387764", "Analyst": "#606785"}


def render(reports, documents, index):
    results = {}
    for period in sorted(reports):
        try:
            results[period] = parse(documents[period], reports[period][0])
        except (ValueError, RuntimeError) as exc:
            st.warning(f"{quarter_name(period)} 名單待確認 · {exc}")
            results[period] = (dict.fromkeys(ROLES), [])

    counts, people = results[index]
    st.header(f"{quarter_name(index)} 參與者名單")
    st.caption("統計範圍為 Corporate Participants 與 Conference Call Participants，同一季每人只計一次。")
    styles = "".join(f".st-key-card_kpi_{role}{{--metric-accent:{color}}}" for role, color in COLORS.items())
    st.html(f"<style>{styles}</style>")
    for column, role in zip(st.columns(3), ROLES):
        with column.container(border=True, key=f"card_kpi_{role}"):
            number = counts[role]
            st.metric(f"{role} Count · {LABELS[role]}", f"{number} 人" if number is not None else UNKNOWN)
    pages = sorted({person["page"] for person in people})
    source = " · 第 " + "、".join(map(str, pages)) + " 頁" if pages else ""
    st.caption(reports[index][0] + source)

    st.subheader("歷季列名人數")
    history = []
    gaps = []
    for period, (summary, _) in results.items():
        for role in ROLES:
            if summary[role] is None:
                gaps.append(f"{quarter_name(period)} {LABELS[role]}")
            history.append({"季度": quarter_name(period), "角色": LABELS[role],
                            "人數": summary[role]})
    if len(gaps) < len(history):
        roles = [LABELS[role] for role in ROLES]
        chart = alt.Chart(pd.DataFrame(history)).mark_bar().encode(
            x=alt.X("季度:N", title=None, axis=alt.Axis(labelAngle=-40)),
            xOffset=alt.XOffset("角色:N", sort=roles),
            y=alt.Y("人數:Q", axis=alt.Axis(tickMinStep=1)),
            color=alt.Color("角色:N", scale=alt.Scale(domain=roles, range=list(COLORS.values())),
                            legend=alt.Legend(orient="top", title=None)),
            tooltip=["季度:N", "角色:N", "人數:Q"],
        ).properties(height=280)
        with st.container(border=True, key="card_participation_trend"):
            st.altair_chart(chart, width="stretch")
    if gaps:
        st.caption("待確認或未擷取：" + "、".join(gaps))

    st.subheader("當季名單明細")
    if not people:
        st.info("未擷取到參與者名單。")
        return
    pending = [p for p in people if p["role"] == UNKNOWN]
    if pending:
        with st.expander("待確認的名單原文", expanded=True):
            for person in pending:
                st.text(f"第 {person['page']} 頁 · {person['raw']}")
    options = ["全部", *ROLES] + ([UNKNOWN] if pending else [])
    selected = st.radio("篩選角色", options, horizontal=True,
                        format_func=lambda role: LABELS.get(role, role))
    rows = [
        {"姓名": p["name"], "機構": p["company"] or "未擷取", "職位": p["title"] or "未擷取",
         "角色": LABELS[p["role"]]}
        for p in people if selected == "全部" or selected == p["role"]
    ]
    if rows:
        st.dataframe(rows, hide_index=True, column_config={"姓名": st.column_config.TextColumn(pinned=True)})
    else:
        st.info("此角色名單未擷取或待確認。")
