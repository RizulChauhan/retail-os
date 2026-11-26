import os
import sys
import json
import requests
import sqlite3
import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
from typing import Optional, List

# Ensure database access
PARENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(PARENT_DIR)
from core.database import (
    init_db, get_all_inventory, get_all_khatta, 
    get_all_evaluations, add_evaluation, update_inventory_stock, add_or_update_item,
    update_item_details, delete_inventory_item, record_khatta_payment, add_khatta_entry
)

init_db()

app = FastAPI(title="RetailOS: Store Management & Inventory System", description="Local Retail Store Operations and AI Assistant")

LLAMA_URL = "http://127.0.0.1:8080/v1/chat/completions"

class ChatRequest(BaseModel):
    query: str

class BillScanRequest(BaseModel):
    raw_text: str

class SellRequest(BaseModel):
    item_name: str
    quantity: float = 1.0

class ItemUpdateRequest(BaseModel):
    item_name: str
    unit_price: float
    reorder_threshold: float

class KhattaPaymentRequest(BaseModel):
    customer_name: str
    amount_paid: float

class KhattaAddRequest(BaseModel):
    customer_name: str
    phone: str = ""
    amount: float

class ReminderRequest(BaseModel):
    customer_name: str
    amount: float
    due_date: str
    language: str

class EvalRequest(BaseModel):
    name: str
    role: str
    ease_of_use: int
    ocr_accuracy: int
    speed_rating: int
    sus_score: float
    feedback: str

def query_local_qwen(system_prompt: str, user_prompt: str, max_tokens: int = 120) -> str:
    """Queries the live local Qwen model running via llama-server with strict syntax sanitization."""
    try:
        payload = {
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "max_tokens": max_tokens,
            "temperature": 0.2
        }
        resp = requests.post(LLAMA_URL, json=payload, timeout=8)
        if resp.status_code == 200:
            data = resp.json()
            choice = data["choices"][0]["message"]
            content = choice.get("content", "").strip()
            if not content and "reasoning_content" in choice:
                content = choice["reasoning_content"]
            import re
            # Clean think tags
            content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL).strip()
            # Strict Zero-Asterisk & Markdown Syntax Sanitizer
            content = re.sub(r'\*\*(.*?)\*\*', r'\1', content)
            content = re.sub(r'\*(.*?)\*', r'\1', content)
            content = re.sub(r'^\s*[\*\-•]\s*', '', content, flags=re.MULTILINE)
            content = content.replace('**', '').replace('*', '')
            content = re.sub(r'\s{2,}', ' ', content).strip()
            return content
        else:
            return f"Model returned status {resp.status_code}."
    except Exception as e:
        return f"Local LLM connection error: {str(e)}"

@app.get("/api/status")
async def get_system_status():
    model_online = False
    try:
        r = requests.get("http://127.0.0.1:8080/health", timeout=1)
        model_online = (r.status_code == 200)
    except:
        model_online = False

    return {
        "status": "online",
        "model_name": "Qwen 3.5 2B (GGUF Q4_K_M)",
        "model_online": model_online,
        "inference_engine": "llama.cpp on Qualcomm Snapdragon Oryon ARM64",
        "speed": "37.7 tok/sec",
        "team": "Group 22 (LPU Section K4P25GM)",
        "lead_developer": "Rizul Chauhan (12525959)"
    }

@app.get("/api/inventory")
async def fetch_inventory():
    return get_all_inventory()

@app.post("/api/inventory/sell")
async def sell_item(req: SellRequest):
    update_inventory_stock(req.item_name, -req.quantity)
    return {"status": "success", "message": f"Sold {req.quantity:g} of {req.item_name}"}

@app.post("/api/inventory/restock")
async def restock_item(req: SellRequest):
    update_inventory_stock(req.item_name, req.quantity)
    return {"status": "success", "message": f"Added +{req.quantity:g} to {req.item_name}"}

@app.post("/api/inventory/update")
async def update_item(req: ItemUpdateRequest):
    update_item_details(req.item_name, req.unit_price, req.reorder_threshold)
    return {"status": "success", "message": f"Updated {req.item_name} (₹{req.unit_price:g}, limit {req.reorder_threshold:g})"}

@app.post("/api/inventory/delete")
async def remove_item(req: SellRequest):
    deleted = delete_inventory_item(req.item_name)
    return {"status": "success", "deleted": deleted, "message": f"Removed {req.item_name} from catalog"}

@app.get("/api/khatta")
async def fetch_khatta():
    return get_all_khatta()

@app.post("/api/khatta/payment")
async def pay_khatta(req: KhattaPaymentRequest):
    record_khatta_payment(req.customer_name, req.amount_paid)
    return {"status": "success", "message": f"Recorded ₹{req.amount_paid:,.0f} payment for {req.customer_name}"}

@app.post("/api/khatta/add")
async def add_khatta(req: KhattaAddRequest):
    add_khatta_entry(req.customer_name, req.phone, req.amount)
    return {"status": "success", "message": f"Added ₹{req.amount:,.0f} udhar for {req.customer_name}"}

@app.post("/api/ai/chat")
async def chat_with_copilot(req: ChatRequest):
    q_clean = req.query.strip().lower()
    
    # Deterministic greeting guardrail: Never dump inventory on conversational greetings
    if q_clean in ["hello", "hi", "hey", "namaste", "pranam", "hello!", "hi!", "kaise ho", "kese ho", "good morning", "good evening"]:
        return {
            "query": req.query,
            "answer": "Namaste! Welcome to Sharma General Store. Ask me about product stock, low inventory alerts, or customer debt balances.",
            "model": "Qwen 3.5 (Local On-Device)"
        }

    # Fetch real store inventory & customer credit context
    inv = get_all_inventory()
    khatta = get_all_khatta()

    inv_summary = ", ".join([
        f"{item['item_name']}: {item['current_stock']} {item['unit']} (Rs {item['unit_price']}, status: {'LOW STOCK' if item['current_stock'] <= item['reorder_threshold'] else 'HEALTHY'})"
        for item in inv
    ])
    khatta_summary = ", ".join([f"{c['customer_name']}: Rs {c['balance_due']} due" for c in khatta])

    # Strict, tuned system prompt for crisp, helpful, zero-asterisk responses
    system_prompt = (
        "You are the retail store assistant for Sharma General Store. "
        "Rules:\n"
        "1. Give direct, crystal-clear answers in plain English or natural conversational Hindi/Hinglish.\n"
        "2. Keep answers short: maximum 2 sentences.\n"
        "3. Never use asterisks (**) or bullet stars (*). Write clean plain text only.\n"
        "4. State exact numbers from the data below.\n"
        "5. Only say 'Low stock - reorder recommended' if the item explicitly says status: LOW STOCK below. If it says status: HEALTHY, state that stock is healthy.\n"
        "6. If a question asks about something not in the inventory or credit data below, say 'I am not sure - I can only answer based on store inventory and customer khatta records.'\n\n"
        f"STORE INVENTORY: {inv_summary}\n"
        f"CUSTOMER CREDIT: {khatta_summary}"
    )

    answer = query_local_qwen(system_prompt, req.query, max_tokens=100)
    return {
        "query": req.query,
        "answer": answer,
        "model": "Qwen 3.5 (Local On-Device)"
    }

@app.post("/api/ai/scan-bill")
async def scan_bill_with_ai(req: BillScanRequest):
    import re
    lines = [l.strip() for l in req.raw_text.splitlines() if l.strip()]
    items = []
    total = 0.0

    for line in lines:
        # Skip receipt header/date/invoice metadata lines
        if re.match(r"^(date|bill\s*no|invoice|total|sub\s*total|gst|sharma\b)", line, re.IGNORECASE):
            continue
        clean = re.sub(r"^\d+[\.\)]\s*", "", line)
        clean = re.sub(r"[₹,]", "", clean).replace("Rs.", "").replace("Rs", "").strip()
        # Strip optional trailing line total such as '= 1100' or '= 1100.00'
        clean = re.sub(r"\s*=\s*\d+(?:\.\d+)?\s*$", "", clean).strip()
        match = re.search(
            r"^(.+?)\s+(\d+(?:\.\d+)?)\s*(?:packs?|bags?|kg|pcs|pouches?|packets?|tubes?|bars?|units?)?\s*(?:x|X|\*|@|\s)\s*(\d+(?:\.\d+)?)$",
            clean,
        )
        if match:
            name = match.group(1).strip()
            qty = float(match.group(2))
            price = float(match.group(3))
            amount = qty * price
            items.append({"item_name": name, "quantity": qty, "unit_price": price, "line_total": amount})
            total += amount

    if not items:
        return {
            "status": "uncertain",
            "items": [],
            "total_amount": 0.0,
            "confidence": 0.0,
            "message": "AI could not reliably parse line items. Please format each line as: Item Name Qty x Price (e.g., Tata Salt 1kg 10 x 28)."
        }

    return {
        "status": "success",
        "items": items,
        "total_amount": total,
        "confidence": 0.95
    }

@app.post("/api/inventory/commit")
async def commit_scanned_items(items: List[dict]):
    existing = get_all_inventory()
    existing_names = [row["item_name"] for row in existing]
    updated_count = 0

    for item in items:
        raw_name = str(item.get("item_name", "")).strip()
        qty = float(item.get("quantity", 0) or 0)
        price = float(item.get("unit_price", 0) or 0)
        if not raw_name or qty <= 0:
            continue

        # Exact or prefix/case-insensitive match against existing catalog SKUs
        matched_name = next(
            (n for n in existing_names if n.lower() == raw_name.lower()),
            None,
        )
        if not matched_name:
            matched_name = next(
                (n for n in existing_names if raw_name.lower() in n.lower() or n.lower() in raw_name.lower()),
                None,
            )

        if matched_name:
            update_inventory_stock(matched_name, qty)
        else:
            add_or_update_item(raw_name, "General", qty, "units", 10, price, round(price * 0.85, 2))
            existing_names.append(raw_name)
        updated_count += 1

    return {"status": "success", "message": f"Updated {updated_count} items in store inventory"}

@app.post("/api/khatta/reminder")
async def generate_reminder(req: ReminderRequest):
    if req.language == "Hindi":
        msg = f"नमस्ते {req.customer_name} जी, आपकी दुकान (शर्मा स्टोर) में ₹{req.amount:,.2f} का बकाया है। कृपया UPI या नकद द्वारा भुगतान कर दें। धन्यवाद!"
    elif req.language == "Punjabi":
        msg = f"ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ {req.customer_name} ਜੀ, ਤੁਹਾਡੇ ਖਾਤੇ ਵਿੱਚ ₹{req.amount:,.2f} ਦਾ ਬਕਾਇਆ ਹੈ। ਕਿਰਪਾ ਕਰਕੇ ਜਲਦੀ ਭੁਗਤਾਨ ਕਰ ਦਿਓ ਜੀ। ਧੰਨਵਾਦ! - ਸ਼ਰਮਾ ਸਟੋਰ"
    else:
        msg = f"Hello {req.customer_name} ji, polite reminder regarding your pending store balance of ₹{req.amount:,.2f} (since {req.due_date}). Please pay via GPay/PhonePe or at the store. Thank you! - Sharma General Store"

    return {"message": msg}

@app.get("/api/survey")
async def get_survey_data():
    csv_file = os.path.join(PARENT_DIR, "data", "survey_responses.csv")
    if os.path.exists(csv_file):
        df = pd.read_csv(csv_file)
        total = len(df)
        yes_count = int((df["willingness_to_adopt"] == "Yes").sum())
        pain_counts = df["daily_pain_point"].value_counts().to_dict()
        top_pain = next(iter(pain_counts.keys()), "Stock & Billing")
        top_pain_count = pain_counts.get(top_pain, 0)
        return {
            "records": df.to_dict(orient="records"),
            "total": total,
            "avg_hours_lost": round(float(df["hours_lost_daily"].mean()), 2),
            "willingness_yes": yes_count,
            "willingness_pct": round((yes_count / total) * 100, 1) if total else 0.0,
            "top_pain": top_pain,
            "top_pain_pct": round((top_pain_count / total) * 100, 1) if total else 0.0,
            "barriers": df["primary_barrier"].value_counts().to_dict(),
            "pain_points": pain_counts
        }
    return {"records": []}

@app.post("/api/evaluation")
async def post_evaluation(req: EvalRequest):
    add_evaluation(req.name, req.role, req.ease_of_use, req.ocr_accuracy, req.speed_rating, req.sus_score, req.feedback)
    return {"status": "success"}

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/", response_class=HTMLResponse)
async def serve_index():
    index_file = os.path.join(STATIC_DIR, "index.html")
    with open(index_file, "r") as f:
        return f.read()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8501, reload=True)
