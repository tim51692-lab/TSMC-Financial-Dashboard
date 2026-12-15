import csv
import io
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from quarter_report import LABELS, quarter_name


def change_value(facts, key, reports, comparison):
    if key not in facts:
        return "本季未擷取此指標"
    period = quarter_name(comparison)
    if comparison not in reports:
        return f"缺少 {period} 資料"
    baseline = reports[comparison][1].get(key)
    if baseline is None:
        return f"{period} 未擷取此指標"
    base = baseline[0][0]
    difference = facts[key][0][0] - base
    if key == "revenue":
        if base == 0:
            return f"{period} 營收為零，無法計算成長率"
        return 100 * difference / base
    return difference


def change_text(facts, key, reports, comparison):
    change = change_value(facts, key, reports, comparison)
    if isinstance(change, str):
        return change
    direction = "↑ " if change > 0 else "↓ " if change < 0 else ""
    unit = "%" if key == "revenue" else " 個百分點"
    return f"{direction}{change:+.1f}{unit}"


def render(reports, index, source_id):
    kpis = st.container()
    st.subheader("季度趨勢")
    periods = sorted(reports)
    trend = components.declare_component("quarter_trends", path=str(Path(__file__).parent / "trend_component"))
    points = [
        {"id": i, "label": quarter_name(i), **{
            k: float(reports[i][1][k][0][0]) if k in reports[i][1] else None for k in LABELS
        }} for i in periods
    ]
    event = trend(points=points, selected=st.session_state.report_period, key="trends_" + source_id)
    if event and event != st.session_state.get("last_trend_click"):
        st.session_state.last_trend_click = event
        if event["period"] in periods:
            st.session_state.pending_period = event["period"]
            st.rerun()
    name, actual, guidance = reports[index]
    kpis.header(f"{quarter_name(index)} 營運摘要")
    for col, (key, label) in zip(kpis.columns(3), LABELS.items()):
        with col.container(border=True, key=f"card_kpi_{key}"):
            value = actual[key][0][0] if key in actual else None
            suffix = "" if key == "revenue" else "%"
            st.metric({"revenue": "Revenue", "gross": "Gross Margin", "operating": "Operating Margin"}[key] + " · " + label, f"{value}{suffix}" if value is not None else "未擷取")
            st.html(f'''<dl class="comparison-pair">
                <div><dt>QoQ · 季變動</dt><dd>{change_text(actual, key, reports, index - 1)}</dd></div>
                <div><dt>YoY · 年變動</dt><dd>{change_text(actual, key, reports, index - 4)}</dd></div>
            </dl>''')
            if key in actual:
                st.caption(f"實績：{name} · 第 {actual[key][1]} 頁")

    table_heading, export = st.columns([3, 1])
    table_heading.subheader("歷季比較")
    rows = []
    missing_details = {}
    formats = {}
    for period, (_, facts, _) in sorted(reports.items()):
        row = {"季度": quarter_name(period)}
        missing = []
        for key, label in LABELS.items():
            metric = label.split("（")[0]
            value_column = label if key == "revenue" else f"{label}（%）"
            change_column = f"{metric} YoY（{'%' if key == 'revenue' else '個百分點'}）"
            row[value_column] = float(facts[key][0][0]) if key in facts else None
            if key not in facts:
                missing.append(f"{metric}未擷取")
            change = change_value(facts, key, reports, period - 4)
            row[change_column] = None if isinstance(change, str) else float(f"{change:.1f}")
            if isinstance(change, str):
                missing.append(f"{metric} YoY：{change}")
            formats[value_column] = st.column_config.NumberColumn(format="%.1f")
            formats[change_column] = st.column_config.NumberColumn(format="%+.1f")
        if missing:
            missing_details[row["季度"]] = missing
        rows.append(row)
    formats["季度"] = st.column_config.TextColumn(pinned=True)
    st.dataframe(rows, hide_index=True, column_config=formats, placeholder="—")
    if missing_details:
        with st.expander("缺值說明 · 表格中的 — 與 CSV 空白欄位"):
            for period_label, details in missing_details.items():
                st.markdown(f"**{period_label}**")
                for detail in details:
                    st.caption(detail)
    csv_text = io.StringIO(newline="")
    writer = csv.DictWriter(csv_text, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    export.download_button("下載歷季比較 CSV", data=csv_text.getvalue().encode("utf-8-sig"),
                       file_name="tsmc_quarterly_comparison.csv", mime="text/csv")
