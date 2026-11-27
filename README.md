# RetailOS — Group 22 AI Adoption & Readiness Study

**Course:** K4P25GM — Artificial Intelligence Foundations (Lovely Professional University)  
**Team (Group 22):** Rizul Chauhan (`12525959`), Mohak Gupta (`12526906`), Lekhyasri Arika (`12525369`), Tisha Upadhyay (`12525520`)

---

## Overview

**RetailOS** is a local-first retail store operations web application built for **Sharma General Store (Phagwara Campus Road, Punjab)** based on a pilot study of **18 local retail shops** around LPU Law Gate, Meheru, and UniMall (`data/survey_responses.csv`):

- **Primary Bottleneck (Pilot Sample):** `55.6%` cited Stock & Billing tracking, losing an average of **`2.25 hrs/day`** on manual paperwork.
- **Adoption Readiness:** `83.3%` expressed willingness to adopt a simple tool supporting invoice text/photo capture or Hindi/Punjabi queries.

> **Note on Study Data:** `data/survey_responses.csv` currently holds the 18-shop pilot dataset using local shop names near LPU with simulated/pilot responses and is labeled as a pilot sample across the UI until replaced with finalized field interview sheets.

---

## Features

1. **Store Overview:** Live KPI summary (product count, low-stock alerts, pending customer debt/udhar, estimated daily time saved), low-stock quick-sale counter, and overdue customer ledger.
2. **Scan Invoices (`POST /api/ai/scan-bill`):** Extracts line items from pasted wholesale receipts into editable rows with live subtotal/total calculation and an uncertainty guardrail (`status: "uncertain"`) when input cannot be parsed cleanly.
3. **Stock Catalog:** Live search over SQLite store inventory (`core/database.py`) with quick POS deduction (`Sell 1`).
4. **Customer Debt / Udhar (`POST /api/khatta/reminder`):** Generates polite payment reminders in **Hinglish**, **Hindi**, and **Punjabi** with direct WhatsApp Web links.
5. **18-Shop Market Survey (`GET /api/survey`):** Interactive Chart.js visualizations and full 18-row respondent records loaded dynamically from `data/survey_responses.csv`.
6. **Local AI Assistant (`POST /api/ai/chat`):** Offline assistant grounded in live SQLite inventory and customer khatta records with out-of-scope abstention guardrails.

---

## Project Structure

- `modern_app/main.py` — FastAPI backend API & static server (`port 8501`)
- `modern_app/static/index.html` — Web frontend (collapsible sidebar, 5 views, AI drawer)
- `core/database.py` — SQLite schema, seeding, and inventory/khatta helpers
- `core/ai_engine.py` — Core retail AI helper module
- `data/` — Pilot survey CSV (`survey_responses.csv`) & Excel/ODS chart workbooks
- `ai_foundations_engine/` — Technical report, benchmark scripts, GBNF grammar, and tuning specs
- `run_prototype.sh` — Startup script for local `llama-server` (`port 8080`) + FastAPI (`port 8501`)

---

## Running Locally

```bash
# 1. Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 2. Start both local LLM server (port 8080) and RetailOS web app (port 8501)
./run_prototype.sh

# Or run the FastAPI web app directly:
./venv/bin/python3 -m uvicorn modern_app.main:app --host 0.0.0.0 --port 8501 --reload
```

Open `http://localhost:8501/` in your browser.
