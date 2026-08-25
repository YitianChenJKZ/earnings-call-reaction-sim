# Transcript manifest

Cutoff: **2026-02-16** (GPT-5.6 Sol/Luna knowledge cutoff, OpenAI model cards fetched 2026-08-25).
Corpus = `call_date < 2026-02-16`. Holdout = `call_date > 2026-02-16`.

Primary source: Motley Fool (robots.txt allows `/earnings/call-transcripts/`). Seeking Alpha is never used.
When a Fool URL 404'd, the fallback is a free full-text transcript (FactSet/CallStreet via statwonk, Alphastreet, GoodMoat, Investing.com).

Files live in `data/raw/{TICKER}/{YYYY-MM-DD}.txt` after `python scripts/import_corpus.py`.

| Split | Ticker | Call date | Quarter | Source |
|---|---|---|---|---|
| corpus | NVDA | 2023-02-22 | Q4 FY2023 | https://www.fool.com/earnings/call-transcripts/2023/02/22/nvidia-nvda-q4-2023-earnings-call-transcript/ |
| corpus | NVDA | 2024-05-22 | Q1 FY2025 | https://www.fool.com/earnings/call-transcripts/2024/05/29/nvidia-nvda-q1-2025-earnings-call-transcript/ |
| corpus | NVDA | 2024-08-28 | Q2 FY2025 | https://www.fool.com/earnings/call-transcripts/2024/08/28/nvidia-nvda-q2-2025-earnings-call-transcript/ |
| corpus | NVDA | 2024-11-20 | Q3 FY2025 | https://www.fool.com/earnings/call-transcripts/2024/11/20/nvidia-nvda-q3-2025-earnings-call-transcript/ |
| corpus | NVDA | 2025-02-26 | Q4 FY2025 | https://www.fool.com/earnings/call-transcripts/2025/02/26/nvidia-nvda-q4-2025-earnings-call-transcript/ |
| corpus | NVDA | 2025-05-28 | Q1 FY2026 | https://www.statwonk.com/earnings/NVDA/nvda-ir-q1-2026/ |
| corpus | NVDA | 2025-08-27 | Q2 FY2026 | https://news.alphastreet.com/nvidia-corporation-nvda-q2-2026-earnings-call-transcript/ |
| corpus | NVDA | 2025-11-19 | Q3 FY2026 | https://www.fool.com/earnings/call-transcripts/2025/11/19/nvidia-nvda-q3-2026-earnings-call-transcript/ |
| holdout | NVDA | 2026-02-25 | Q4 FY2026 | https://www.fool.com/earnings/call-transcripts/2026/02/25/nvidia-nvda-q4-2026-earnings-call-transcript/ |
| holdout | NVDA | 2026-05-20 | Q1 FY2027 | https://www.fool.com/earnings/call-transcripts/2026/05/20/nvidia-nvda-q1-2027-earnings-transcript/ |
| corpus | TSLA | 2024-04-23 | Q1 2024 | https://www.fool.com/earnings/call-transcripts/2024/04/23/tesla-tsla-q1-2024-earnings-call-transcript/ |
| corpus | TSLA | 2024-07-23 | Q2 2024 | https://goodmoat.com/stocks/tsla/transcripts/2024-year/2-quarter |
| corpus | TSLA | 2024-10-23 | Q3 2024 | https://www.fool.com/earnings/call-transcripts/2024/10/23/tesla-tsla-q3-2024-earnings-call-transcript/ |
| corpus | TSLA | 2025-01-29 | Q4 2024 | https://www.fool.com/earnings/call-transcripts/2025/01/29/tesla-tsla-q4-2024-earnings-call-transcript/ |
| corpus | TSLA | 2025-04-22 | Q1 2025 | https://goodmoat.com/stocks/tsla/transcripts/2025-year/1-quarter |
| corpus | TSLA | 2025-07-23 | Q2 2025 | https://www.fool.com/earnings/call-transcripts/2025/07/23/tesla-tsla-q2-2025-earnings-call-transcript/ |
| corpus | TSLA | 2025-10-22 | Q3 2025 | https://www.fool.com/earnings/call-transcripts/2025/10/22/tesla-tsla-q3-2025-earnings-call-transcript/ |
| corpus | TSLA | 2026-01-28 | Q4 2025 | https://www.fool.com/earnings/call-transcripts/2026/01/28/tesla-tsla-q4-2025-earnings-call-transcript/ |
| holdout | TSLA | 2026-04-22 | Q1 2026 | https://au.investing.com/news/stock-market-news/earnings-call-transcript-tesla-beats-q1-2026-eps-forecasts-stock-rises-93CH-4378749 |
| holdout | TSLA | 2026-07-22 | Q2 2026 | https://www.fool.com/earnings/call-transcripts/2026/08/05/tesla-tsla-q2-2026-earnings-call-transcript/ |

If a raw file is missing, place the page text at `data/raw/{TICKER}/{YYYY-MM-DD}.txt` and re-run `PYTHONPATH=backend python scripts/import_corpus.py`.
