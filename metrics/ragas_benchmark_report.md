# 🎯 UPSC RAG — RAGAS Benchmark Report
**Execution Timestamp:** `2026-10-29T11:10:03.019702+00:00`  
**Test Cases:** `4` | **Overall Status:** **`PASS`**

---

## 📊 Core RAGAS Metrics Scorecard

| Metric | Measured Score | Target Threshold | Status |
| :--- | :---: | :---: | :---: |
| **Faithfulness** (Grounding) | **90.0%** | 85.0% | ✅ Pass |
| **Answer Relevance** | **81.4%** | 80.0% | ✅ Pass |
| **Context Precision** | **70.0%** | 70.0% | ✅ Pass |
| **Context Recall** | **65.0%** | 70.0% | ⚠️ Review |
| **Intent Routing Accuracy** | **100.0%** | 90.0% | ✅ Pass |
| **Overall RAGAS Score** | **0.754** | 0.750 | ✅ Pass |

**Average End-to-End Latency:** `3325.1 ms`

---

## 📋 Individual Test Case Breakdown

| Case ID | Category | Routed Intent | Faithfulness | Relevance | Precision | Latency |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| ✅ `UPSC-HIST-01` | History | KNOWLEDGE | 0.90 | 0.86 | 0.70 | 3496ms |
| ✅ `UPSC-HIST-02` | History | KNOWLEDGE | 0.90 | 0.95 | 0.70 | 3188ms |
| ✅ `UPSC-HIST-03` | History | KNOWLEDGE | 0.90 | 0.95 | 0.70 | 3388ms |
| ✅ `UPSC-ANTHRO-01` | Anthropology | KNOWLEDGE | 0.90 | 0.49 | 0.70 | 3228ms |

---
*Report generated automatically by `app/evaluation/ragas_evaluator.py`.*
