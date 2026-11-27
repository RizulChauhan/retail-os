import sqlite3
import os
from datetime import datetime, date

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "retail_ai.db")

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # 1. Inventory Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS inventory (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        item_name TEXT UNIQUE NOT NULL,
        category TEXT NOT NULL,
        current_stock REAL NOT NULL,
        unit TEXT NOT NULL,
        reorder_threshold REAL NOT NULL,
        unit_price REAL NOT NULL,
        cost_price REAL NOT NULL,
        last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # 2. Khatta / Credit Ledger Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS khatta (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_name TEXT NOT NULL,
        phone TEXT,
        balance_due REAL NOT NULL,
        last_transaction_date DATE,
        status TEXT DEFAULT 'Pending'
    )
    ''')

    # 2b. Khatta Passbook Transactions Table (You Gave / You Got)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS khatta_transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_name TEXT NOT NULL,
        txn_type TEXT NOT NULL,
        amount REAL NOT NULL,
        note TEXT DEFAULT '',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # 3. Invoices / Transactions Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        invoice_number TEXT,
        customer_name TEXT,
        item_details TEXT,
        total_amount REAL NOT NULL,
        payment_mode TEXT NOT NULL,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # 4. Usability Feedback (System Usability Scale & Rubric Ratings)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS prototype_evaluations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        evaluator_name TEXT NOT NULL,
        role TEXT NOT NULL,
        ease_of_use INTEGER NOT NULL,
        ocr_accuracy INTEGER NOT NULL,
        speed_rating INTEGER NOT NULL,
        sus_score REAL NOT NULL,
        qualitative_feedback TEXT,
        submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    conn.commit()

    # Seed initial sample data if empty
    cursor.execute("SELECT COUNT(*) FROM inventory")
    if cursor.fetchone()[0] == 0:
        sample_inventory = [
            ("Amul Butter 500g", "Dairy", 6, "packs", 10, 275.0, 255.0),
            ("Aashirvaad Atta 10kg", "Groceries", 4, "bags", 8, 440.0, 405.0),
            ("Tata Salt 1kg", "Groceries", 25, "packets", 15, 28.0, 23.0),
            ("Fortune Sunflower Oil 1L", "Groceries", 3, "pouches", 10, 145.0, 130.0),
            ("Maggi Noodles 70g", "Snacks", 48, "packets", 24, 14.0, 11.5),
            ("Parle-G Gold 250g", "Bakery", 18, "packs", 12, 30.0, 25.0),
            ("Colgate Strong Teeth 200g", "Personal Care", 2, "tubes", 8, 120.0, 102.0),
            ("Surf Excel Quick Wash 1kg", "Household", 5, "kg", 10, 155.0, 138.0),
            ("Nestle Everyday Dairy Whitener 400g", "Dairy", 8, "packs", 10, 240.0, 215.0),
            ("Cadbury Dairy Milk Silk 60g", "Chocolates", 12, "bars", 10, 95.0, 80.0)
        ]
        cursor.executemany('''
        INSERT INTO inventory (item_name, category, current_stock, unit, reorder_threshold, unit_price, cost_price)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', sample_inventory)

    cursor.execute("SELECT COUNT(*) FROM khatta")
    if cursor.fetchone()[0] == 0:
        sample_khatta = [
            ("Ramesh Verma (Hostel-5)", "9876543210", 850.0, "2026-11-15", "Overdue"),
            ("Amanpreet Singh (Flat-302)", "9812345678", 1420.0, "2026-11-12", "Overdue"),
            ("Vikram Sharma (PG-4)", "9898989898", 320.0, "2026-11-18", "Pending"),
            ("Neha Gupta (Block-28)", "9781234567", 560.0, "2026-11-19", "Pending")
        ]
        cursor.executemany('''
        INSERT INTO khatta (customer_name, phone, balance_due, last_transaction_date, status)
        VALUES (?, ?, ?, ?, ?)
        ''', sample_khatta)

    cursor.execute("SELECT COUNT(*) FROM khatta_transactions")
    if cursor.fetchone()[0] == 0:
        cursor.execute("SELECT customer_name, balance_due, last_transaction_date FROM khatta")
        for r in cursor.fetchall():
            if float(r["balance_due"]) > 0:
                cursor.execute('''
                INSERT INTO khatta_transactions (customer_name, txn_type, amount, note, created_at)
                VALUES (?, 'Gave', ?, 'Opening store credit balance', ?)
                ''', (r["customer_name"], float(r["balance_due"]), r["last_transaction_date"] or date.today().isoformat()))

    conn.commit()
    conn.close()

def get_all_inventory():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM inventory ORDER BY current_stock ASC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_all_khatta():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM khatta ORDER BY balance_due DESC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_all_evaluations():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM prototype_evaluations ORDER BY submitted_at DESC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def add_evaluation(name, role, ease, ocr, speed, sus, comments):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
    INSERT INTO prototype_evaluations (evaluator_name, role, ease_of_use, ocr_accuracy, speed_rating, sus_score, qualitative_feedback)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (name, role, ease, ocr, speed, sus, comments))
    conn.commit()
    conn.close()

def update_inventory_stock(item_name, delta):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
    UPDATE inventory 
    SET current_stock = MAX(0, current_stock + ?), last_updated = CURRENT_TIMESTAMP
    WHERE item_name = ?
    ''', (delta, item_name))
    conn.commit()
    conn.close()

def add_or_update_item(name, category, stock, unit, threshold, price, cost):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
    INSERT INTO inventory (item_name, category, current_stock, unit, reorder_threshold, unit_price, cost_price)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(item_name) DO UPDATE SET
        current_stock = excluded.current_stock,
        unit_price = excluded.unit_price,
        reorder_threshold = excluded.reorder_threshold,
        last_updated = CURRENT_TIMESTAMP
    ''', (name, category, stock, unit, threshold, price, cost))
    conn.commit()
    conn.close()

def update_item_details(item_name, unit_price, reorder_threshold):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
    UPDATE inventory
    SET unit_price = ?, reorder_threshold = ?, last_updated = CURRENT_TIMESTAMP
    WHERE item_name = ?
    ''', (unit_price, reorder_threshold, item_name))
    conn.commit()
    conn.close()

def delete_inventory_item(item_name):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM inventory WHERE item_name = ?", (item_name,))
    deleted = cursor.rowcount
    conn.commit()
    conn.close()
    return deleted

def record_khatta_payment(customer_name, amount_paid):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT balance_due FROM khatta WHERE customer_name = ?", (customer_name,))
    row = cursor.fetchone()
    if row:
        new_bal = max(0.0, float(row["balance_due"]) - float(amount_paid))
        new_status = "Settled" if new_bal <= 0 else "Pending"
        cursor.execute('''
        UPDATE khatta
        SET balance_due = ?, status = ?, last_transaction_date = ?
        WHERE customer_name = ?
        ''', (new_bal, new_status, date.today().isoformat(), customer_name))
        cursor.execute('''
        INSERT INTO khatta_transactions (customer_name, txn_type, amount, note)
        VALUES (?, 'Got', ?, 'Payment received')
        ''', (customer_name, float(amount_paid)))
        conn.commit()
    conn.close()

def add_khatta_entry(customer_name, phone, amount):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT balance_due FROM khatta WHERE customer_name = ?", (customer_name,))
    row = cursor.fetchone()
    if row:
        new_bal = float(row["balance_due"]) + float(amount)
        cursor.execute('''
        UPDATE khatta
        SET balance_due = ?, phone = COALESCE(NULLIF(?, ''), phone), status = 'Pending', last_transaction_date = ?
        WHERE customer_name = ?
        ''', (new_bal, phone, date.today().isoformat(), customer_name))
    else:
        cursor.execute('''
        INSERT INTO khatta (customer_name, phone, balance_due, last_transaction_date, status)
        VALUES (?, ?, ?, ?, 'Pending')
        ''', (customer_name, phone, float(amount), date.today().isoformat()))
    cursor.execute('''
    INSERT INTO khatta_transactions (customer_name, txn_type, amount, note)
    VALUES (?, 'Gave', ?, 'Credit udhar added')
    ''', (customer_name, float(amount)))
    conn.commit()
    conn.close()

def get_khatta_transactions(customer_name=None):
    conn = get_connection()
    cursor = conn.cursor()
    if customer_name:
        cursor.execute(
            "SELECT * FROM khatta_transactions WHERE customer_name = ? ORDER BY id DESC LIMIT 25",
            (customer_name,),
        )
    else:
        cursor.execute("SELECT * FROM khatta_transactions ORDER BY id DESC LIMIT 50")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

if __name__ == "__main__":
    init_db()
    print("Database initialized successfully at", DB_PATH)
