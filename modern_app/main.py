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
    update_item_details, delete_inventory_item, record_khatta_payment, add_khatta_entry,
    get_khatta_transactions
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
    upi_id: str = ""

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

@app.get("/api/khatta/history")
async def fetch_khatta_history(customer_name: Optional[str] = None):
    return get_khatta_transactions(customer_name)

@app.post("/api/khatta/payment")
async def pay_khatta(req: KhattaPaymentRequest):
    record_khatta_payment(req.customer_name, req.amount_paid)
    return {"status": "success", "message": f"Recorded ₹{req.amount_paid:,.0f} payment for {req.customer_name}"}

@app.post("/api/khatta/add")
async def add_khatta(req: KhattaAddRequest):
    add_khatta_entry(req.customer_name, req.phone, req.amount)
    return {"status": "success", "message": f"Added ₹{req.amount:,.0f} udhar for {req.customer_name}"}

import re as _re
import difflib as _difflib

APP_GUIDE = (
    "ABOUT THE APP: RetailOS by Group 22. Everything runs on this laptop, with no internet and no cloud AI. "
    "Store Overview page: stock summary, low stock alerts, quick sell buttons. "
    "Supplier Bill Ingestion page: paste bill text and press Extract and Check Items; wrong totals or unreadable lines are marked Please check, then the items can be added to stock. "
    "Store Stock Catalog page: all items, sell, restock, edit price and reorder limit, delete. "
    "Customer Debt Ledger page (khatta): record payments, add udhar, make reminder messages in Hindi, Punjabi or English. "
    "Market Survey page: survey results of 18 shops. "
    "The assistant can open pages and, after the user presses Confirm, sell items, restock items, record khatta payments and add udhar. "
    "Example commands: sell 2 Maggi, add 10 Parle-G stock, Ramesh paid 200, add udhar 150 for Sunita, open khatta."
)

_PAGES = {
    "dashboard": ("dashboard", ["dashboard", "overview", "home", "store page", "main page"]),
    "scanner": ("scanner", ["scan", "bill", "invoice", "ingestion"]),
    "inventory": ("inventory", ["inventory", "catalog", "stock page", "saman", "samaan"]),
    "khatta": ("khatta", ["khatta", "udhar", "ledger", "debt"]),
    "survey": ("survey", ["survey", "feedback", "results"]),
}
_PAGE_NAMES = {"dashboard": "Store Overview", "scanner": "Bill Scanner", "inventory": "Stock Catalog",
               "khatta": "Khatta Ledger", "survey": "Market Survey"}


def _num(q):
    m = _re.search(r"(\d+(?:[.,]\d+)?)", q.replace(",", ""))
    return float(m.group(1)) if m else None


def _words(s):
    return _re.findall(r"[a-z0-9]+", s.lower())


def _match(q, names):
    """Return (best_name, ambiguous_list). Fuzzy-matches words of each name against words in the query."""
    qw = _words(q)
    scores = {}
    for n in names:
        toks = [t for t in _words(n) if len(t) >= 3 and not t.isdigit()]
        s = 0
        for t in toks:
            if t in qw or _difflib.get_close_matches(t, qw, n=1, cutoff=0.82):
                s += 1
        if s:
            scores[n] = s
    if not scores:
        return None, []
    top = max(scores.values())
    best = [n for n, v in scores.items() if v == top]
    if len(best) == 1:
        return best[0], []
    return None, best


def parse_action(q, inv, khatta):
    """Rule-based intent parser. Returns a dict {answer, action} or None. Data-changing actions always need Confirm."""
    ql = q.lower().strip()
    # 1. Navigation
    if _re.search(r"\b(open|go to|goto|take me|kholo|dikhao|jao|switch to)\b", ql):
        for key, (view, words) in _PAGES.items():
            if any(w in ql for w in words):
                return {"answer": f"Opening {_PAGE_NAMES[view]}.", "action": {"type": "navigate", "view": view}}
    amt = _num(ql)
    inames = [i["item_name"] for i in inv]
    cnames = [c["customer_name"] for c in khatta]
    # 2. Khatta payment
    if _re.search(r"\b(paid|payment|pay|jama|returned|diye|diya wapas|received from)\b", ql) and not _re.search(r"\bsell|sold|bech", ql):
        cust, amb = _match(q, cnames)
        if amb:
            return {"answer": "Which customer: " + ", ".join(amb) + "?", "action": None}
        if cust and amt:
            return {"answer": f"Record payment of Rs {amt:g} from {cust}?",
                    "action": {"type": "payment", "customer_name": cust, "amount": amt, "confirm": True}}
    # 3. Add udhar
    if _re.search(r"\b(udhar|credit|khatta)\b", ql) and _re.search(r"\b(add|gave|took|liya|diya|dena|de)\b", ql):
        cust, amb = _match(q, cnames)
        if amb:
            return {"answer": "Which customer: " + ", ".join(amb) + "?", "action": None}
        if cust and amt:
            return {"answer": f"Add Rs {amt:g} udhar for {cust}?",
                    "action": {"type": "udhar", "customer_name": cust, "amount": amt, "confirm": True}}
        if amt and not cust:
            return {"answer": "I could not find that customer in the khatta list. Check the name and try again.", "action": None}
    # 4. Sell / restock
    sell = _re.search(r"\b(sell|sold|bech|becho|becha|beche)\b", ql)
    stock = _re.search(r"\b(restock|refill|received|arrived|aaya|aaye|mangwa|add)\b", ql) and not sell
    if sell or stock:
        item, amb = _match(q, inames)
        if amb:
            return {"answer": "Which item: " + ", ".join(amb) + "?", "action": None}
        if item:
            qty = amt if amt else 1.0
            row = next(i for i in inv if i["item_name"] == item)
            if sell and qty > row["current_stock"]:
                return {"answer": f"Only {row['current_stock']:g} {row['unit']} of {item} in stock, cannot sell {qty:g}.", "action": None}
            if sell:
                return {"answer": f"Sell {qty:g} {row['unit']} of {item}?",
                        "action": {"type": "sell", "item_name": item, "quantity": qty, "confirm": True}}
            return {"answer": f"Add {qty:g} {row['unit']} to {item} stock?",
                    "action": {"type": "restock", "item_name": item, "quantity": qty, "confirm": True}}
    return None


def rule_answer(q, inv, khatta):
    """Offline fallback so the assistant still answers when the local model is not running."""
    ql = q.lower()
    low = [i for i in inv if i["current_stock"] <= i["reorder_threshold"]]
    if _re.search(r"\b(low|reorder|running out|kam)\b", ql):
        if not low:
            return "No items are low on stock right now."
        return "Low stock: " + ", ".join(f"{i['item_name']} ({i['current_stock']:g} {i['unit']})" for i in low[:8]) + "."
    if _re.search(r"\b(total|sab|kitna)\b.*\b(udhar|due|debt|khatta)\b|\b(udhar|due|debt)\b.*\btotal\b", ql):
        return f"Total udhar pending is Rs {sum(c['balance_due'] for c in khatta):,.0f} across {len(khatta)} customers."
    if _re.search(r"\b(who|kaun|highest|most)\b.*\b(owes|udhar|due|debt)\b", ql) and khatta:
        c = max(khatta, key=lambda x: x["balance_due"])
        return f"{c['customer_name']} owes the most: Rs {c['balance_due']:,.0f}."
    c, _a = _match(ql, [c["customer_name"] for c in khatta])
    if c and _re.search(r"\b(owe|owes|udhar|due|balance|khatta)\b", ql):
        r = next(x for x in khatta if x["customer_name"] == c)
        return f"{c} owes Rs {r['balance_due']:,.0f}."
    it, _a = _match(ql, [i["item_name"] for i in inv])
    if it:
        r = next(x for x in inv if x["item_name"] == it)
        st = "low stock, reorder recommended" if r["current_stock"] <= r["reorder_threshold"] else "healthy"
        return f"{it}: {r['current_stock']:g} {r['unit']} in stock at Rs {r['unit_price']:g}, {st}."
    topics = [
        (r"scan|bill|invoice", "Open Bill Scanner, paste the bill text and press Extract and Check Items. Lines with wrong totals or unreadable text are marked Please check, then you add the items to stock."),
        (r"private|privacy|offline|internet|cloud|safe|data", "Everything runs on this laptop. The AI and the data never leave this device, and there is no cloud or internet AI."),
        (r"remind|message", "On the Khatta page, pick a customer and generate a reminder in Hindi, Punjabi or English."),
        (r"khatta|udhar|ledger", "The Khatta page is the customer credit ledger. You can record payments, add udhar and make reminders. Here you can also type: Ramesh paid 200."),
        (r"inventory|catalog|restock|price", "The Stock Catalog page lists all items. You can sell, restock, edit price and reorder limit, or delete items. Here you can also type: sell 2 Maggi."),
        (r"survey", "The Market Survey page shows the survey results of the 18 shops."),
        (r"help|feature|what can you|kya kar|app|how does|how do", APP_GUIDE.replace("ABOUT THE APP: ", "")),
    ]
    for pat, ans in topics:
        if _re.search(pat, ql):
            return ans
    return None


@app.post("/api/ai/chat")
async def chat_with_copilot(req: ChatRequest):
    q_clean = req.query.strip().lower()
    if q_clean in ["hello", "hi", "hey", "namaste", "pranam", "hello!", "hi!", "kaise ho", "kese ho", "good morning", "good evening"]:
        return {"query": req.query, "action": None, "model": "Qwen 3.5 (Local On-Device)",
                "answer": "Namaste! I can answer about stock and khatta, explain the app, and do tasks for you. Try: sell 2 Maggi, Ramesh paid 200, or open khatta."}

    inv = get_all_inventory()
    khatta = get_all_khatta()

    handled = parse_action(req.query, inv, khatta)
    if handled:
        return {"query": req.query, "answer": handled["answer"], "action": handled["action"],
                "model": "Qwen 3.5 (Local On-Device) + action rules"}

    inv_summary = ", ".join([
        f"{i['item_name']}: {i['current_stock']:g} {i['unit']} (Rs {i['unit_price']:g}, status: {'LOW STOCK' if i['current_stock'] <= i['reorder_threshold'] else 'HEALTHY'})"
        for i in inv
    ])
    khatta_summary = ", ".join([f"{c['customer_name']}: Rs {c['balance_due']:g} due" for c in khatta])
    low_names = ", ".join(i["item_name"] for i in inv if i["current_stock"] <= i["reorder_threshold"]) or "none"
    total_due = sum(c["balance_due"] for c in khatta)

    system_prompt = (
        "You are the built-in assistant of RetailOS for Sharma General Store. "
        "Rules:\n"
        "1. Answer in plain English or natural Hinglish, maximum 3 short sentences.\n"
        "2. Never use asterisks or bullet stars. Plain text only.\n"
        "3. Use exact numbers from the data below. Never invent items, customers or numbers.\n"
        "4. Say low stock only if the item status is LOW STOCK.\n"
        "5. Questions about how the app works: answer from ABOUT THE APP.\n"
        "6. If the user wants to sell, restock, record a payment or add udhar, tell them to type it like: sell 2 Maggi, add 10 Parle-G stock, Ramesh paid 200, add udhar 150 for Sunita. Never claim you did an action yourself.\n"
        "7. If the answer is not in the data or the app guide, say 'I am not sure - I can only answer about this store and this app.'\n\n"
        + APP_GUIDE + "\n\n"
        f"SUMMARY: low stock items: {low_names}. Total udhar pending: Rs {total_due:g}. Items: {len(inv)}. Customers: {len(khatta)}.\n"
        f"STORE INVENTORY: {inv_summary}\n"
        f"CUSTOMER CREDIT: {khatta_summary}"
    )

    answer = query_local_qwen(system_prompt, req.query, max_tokens=140)
    if (not answer) or answer.startswith("Local LLM connection error") or answer.startswith("Model returned"):
        answer = rule_answer(req.query, inv, khatta) or "The AI model is offline right now. I can still do tasks like: sell 2 Maggi, Ramesh paid 200, open khatta, or ask about low stock."
    return {"query": req.query, "answer": answer, "action": None, "model": "Qwen 3.5 (Local On-Device)"}

@app.post("/api/ai/scan-bill")
async def scan_bill_with_ai(req: BillScanRequest):
    import re
    lines = [l.strip() for l in req.raw_text.splitlines() if l.strip()]
    items = []
    unreadable = []
    total = 0.0

    for line in lines:
        # Skip receipt header/date/invoice metadata lines
        if re.match(r"^(date|bill\s*no|invoice|total|sub\s*total|gst|sharma\b)", line, re.IGNORECASE):
            continue
        # A line without any digit cannot be an item line
        if not re.search(r"\d", line):
            continue
        clean = re.sub(r"^\d+[\.\)]\s*", "", line)
        clean = re.sub(r"[\u20b9,]", "", clean).replace("Rs.", "").replace("Rs", "").strip()
        # Optional trailing line total such as '= 1100' is kept for a cross-check
        stated = None
        m_total = re.search(r"\s*=\s*(\d+(?:\.\d+)?)\s*$", clean)
        if m_total:
            stated = float(m_total.group(1))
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
            item = {"item_name": name, "quantity": qty, "unit_price": price, "line_total": amount,
                    "needs_review": False, "review_reason": ""}
            if stated is not None and abs(stated - amount) > 0.5:
                item["needs_review"] = True
                item["review_reason"] = "bill says " + format(stated, "g") + " but " + format(qty, "g") + " x " + format(price, "g") + " = " + format(amount, "g")
            items.append(item)
            total += amount
        else:
            unreadable.append(line)

    if not items:
        return {
            "status": "uncertain",
            "items": [],
            "total_amount": 0.0,
            "confidence": 0.0,
            "unreadable_lines": unreadable,
            "message": "Could not read any line items. Please format each line as: Item Name Qty x Price (e.g., Tata Salt 1kg 10 x 28)."
        }

    flagged = sum(1 for i in items if i["needs_review"])
    confidence = round((len(items) - flagged) / (len(items) + len(unreadable)), 2)
    return {
        "status": "success",
        "items": items,
        "total_amount": total,
        "confidence": confidence,
        "needs_review_count": flagged,
        "unreadable_lines": unreadable,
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
    upi_clean = (req.upi_id or "").strip()
    if req.language == "Hindi":
        msg = f"नमस्ते {req.customer_name} जी, शर्मा जनरल स्टोर पर आपका ₹{req.amount:,.2f} का बकाया है। कृपया सुविधा अनुसार UPI या नकद भुगतान कर दें। धन्यवाद!"
        if upi_clean:
            msg += f" UPI ID: {upi_clean}"
    elif req.language == "Punjabi":
        msg = f"ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ {req.customer_name} ਜੀ, ਸ਼ਰਮਾ ਜਨਰਲ ਸਟੋਰ 'ਤੇ ਤੁਹਾਡਾ ₹{req.amount:,.2f} ਦਾ ਖਾਤਾ ਬਕਾਇਆ ਹੈ। ਕਿਰਪਾ ਕਰਕੇ ਜਲਦੀ UPI ਜਾਂ ਨਕਦ ਭੁਗਤਾਨ ਕਰ ਦਿਓ ਜੀ। ਧੰਨਵਾਦ!"
        if upi_clean:
            msg += f" UPI ID: {upi_clean}"
    else:
        msg = f"Hello {req.customer_name} ji, polite reminder regarding your pending store balance of ₹{req.amount:,.2f} (since {req.due_date}). Please pay via GPay/PhonePe or at the store. Thank you! - Sharma General Store"
        if upi_clean:
            msg += f" (UPI ID: {upi_clean})"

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
import utils.transport
import utils.session
    uvicorn.run("main:app", host="0.0.0.0", port=8501, reload=True)
