
import streamlit as st

from quarter_report import LABELS, quarter_name


def render(reports, index, reasons_by_period):
    name, actual, guidance = reports[index]
    prior = reports.get(index - 1)
    st.subheader("上季指引與本季實績")
    if prior:
        st.caption("每張圖依該指標獨立縮放。色帶表示上季指引，直線表示本季實績。")
        guidance_columns = st.columns(3)
        for col, (key, label) in zip(guidance_columns, LABELS.items()):
            if key not in prior[2] or key not in actual:
                col.info(f"{label}：指引或實績未擷取")
                continue
            (low, high), p, _ = prior[2][key]
            (v,), current_page, _ = actual[key]
            unit = "十億美元" if key == "revenue" else "個百分點"
            status = "落在指引區間"
            if v > high:
                status = f"高於上限 {v - high} {unit}"
            elif v < low:
                status = f"低於下限 {low - v} {unit}"
            start, end = min(low, v), max(high, v)
            def position(value):
                return 50 if start == end else 6 + 88 * float((value-start)/(end-start))
            with col.container(border=True, key=f"card_guidance_{key}"):
                st.markdown(f"**{label}**　{status}")
                display_unit = "十億美元" if key == "revenue" else "%"
                st.markdown(f"本季實績　**{v} {display_unit}**")
                st.html(f'<div class="bounds"><span>下限 {low} {display_unit}</span><span>上限 {high} {display_unit}</span></div>')
                left, right, marker = map(position, (low, high, v))
                st.html(f'''<div aria-hidden="true" style="height:42px;position:relative;margin:4px 0">
                    <div style="position:absolute;inset:8px 0;height:2px;background:#8899aa77"></div>
                    <div style="position:absolute;top:5px;left:{left}%;width:{right-left}%;min-width:2px;height:8px;background:#578c80;border-radius:4px"></div>
                    <div style="position:absolute;top:0;left:{marker}%;height:21px;border-left:3px solid currentColor;transform:translateX(-50%)"></div>
                    <strong style="position:absolute;top:22px;left:clamp(24px,{marker}%,calc(100% - 24px));transform:translateX(-50%);font-size:.88rem">{v}</strong></div>''')
                st.caption(f"色帶 · {quarter_name(index-1)} 指引 · {prior[0]} 第 {p} 頁")
                st.caption(f"直線 · 本季實績 · {name} 第 {current_page} 頁")
    else:
        st.info(f"加入 {quarter_name(index - 1)} 的逐字稿即可比較。")

    st.subheader(f"{quarter_name(index)} 變動原因")
    st.caption("原因標示採用英文關鍵字規則辨識。")
    for col, (key, label) in zip(st.columns(3), LABELS.items()):
        with col.container(border=True, key=f"card_reason_{key}"):
            if key not in actual:
                st.caption(f"{label}：未擷取")
                continue
            _, page, quote = actual[key]
            page, quote = reasons_by_period[index].get(key, (page, quote))
            st.markdown(f"**{label}**")
            drivers = []
            for phrase, explanation in (
                ("earthquake", "地震影響"), ("unfavorable foreign exchange", "匯率不利"),
                ("favorable foreign exchange", "匯率有利"), ("cost improvement", "成本改善"),
                ("capacity utilization", "產能利用率提高"), ("overseas", "海外廠稀釋毛利"),
                ("2-nanometer ramp", "2 奈米放量初期稀釋毛利"), ("operating leverage", "營運槓桿"),
                ("strong demand for our leading", "先進製程需求強勁"), ("robust ai and hpc", "AI 與高效能運算需求強勁"),
                ("industry-leading 3-nanometer", "3 奈米與 5 奈米需求強勁"),
                ("smartphone seasonality", "智慧型手機季節性影響"), ("growth in ai-related demand", "AI 需求成長抵銷部分影響"),
            ):
                if phrase in quote.lower() and not (phrase.startswith("favorable") and "unfavorable" in quote.lower()):
                    drivers.append(explanation)
            if drivers:
                st.markdown(" ".join(f":blue-background[{driver}]" for driver in drivers))
            else:
                st.caption("本段未命中原因關鍵字規則。")
            st.caption(f"{name} · 第 {page} 頁")
            if key == "revenue" and " in nt" in quote.lower():
                st.caption("此段管理層說明引用新台幣營收變化；上方 KPI 使用美元。")
            with st.expander(f"{label} · 管理層英文原文"):
                st.text(quote)
