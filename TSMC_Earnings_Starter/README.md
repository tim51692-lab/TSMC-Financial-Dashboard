# TSMC Earnings AI Analyst — 第一步：PDF 結構化

## 1. 準備檔案

將 `TSMC 1Q26 Transcript.pdf` 放到 `data/` 資料夾。

## 2. 在 VS Code 的 Terminal 安裝套件

```powershell
conda create -n TSMC_AI python=3.11 -y
conda activate TSMC_AI
python -m pip install -r requirements.txt
```

## 3. 執行

```powershell
python parse_transcript.py
```

完成後查看 `output/`：
- `participants.csv`：公司管理層及分析師名單
- `presentation.csv`：簡報階段的逐段發言
- `qa_dialogue.csv`：問答階段的逐段發言（尚未組成 QA Pair）
- `summary.json`：結果數量摘要

## 檢查重點

- 20 頁；公司端名單 3 人；分析師名單 8 人。
- Presentation 及 Q&A 應分開；Q&A 從第 6 頁開始。
- `page_start`、`page_end` 可用來回查 PDF。
- `role=Investor Relations` 是主持人或 IR 發言，勿自動當成管理層對分析師的回答。
- 如果更換其他版本的 PDF，需要重新測試分段規則。

## 授權注意

這份提供的 PDF 標有 LSEG StreetEvents 著作權。請在授權範圍內本機處理，未確認權限前，不要將 PDF、完整解析內容、或向量化內容公開至 GitHub / Streamlit 或傳送到外部 LLM API。程式包不包含原始 PDF，也不包含抽取的原文 CSV。
