import tkinter as tk
from tkinter import messagebox
import sqlite3
import os
import datetime

DB_NAME = "billing.db"

# ----------------- DATABASE SETUP -----------------
def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    # Products table (master data)
    c.execute("""
        CREATE TABLE IF NOT EXISTS products (
            product_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE,
            price REAL
        )
    """)

    # Bills (header)
    c.execute("""
        CREATE TABLE IF NOT EXISTS bills (
            bill_id INTEGER PRIMARY KEY AUTOINCREMENT,
            bill_date TEXT,
            customer_name TEXT,
            customer_phone TEXT,
            subtotal REAL,
            tax REAL,
            discount REAL,
            grand_total REAL,
            payment_mode TEXT
        )
    """)

    # Bill items (details)
    c.execute("""
        CREATE TABLE IF NOT EXISTS bill_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bill_id INTEGER,
            product_name TEXT,
            qty INTEGER,
            price REAL,
            line_total REAL
        )
    """)

    # Add some sample products ONLY if table is empty
    c.execute("SELECT COUNT(*) FROM products")
    count = c.fetchone()[0]
    if count == 0:
        sample_products = [
            ("Tea", 10.0),
            ("Coffee", 15.0),
            ("Sandwich", 40.0),
            ("Juice", 30.0),
        ]
        c.executemany("INSERT INTO products (name, price) VALUES (?, ?)", sample_products)

    conn.commit()
    conn.close()


def get_all_products():
    """Fetch all products from DB for display."""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT product_id, name, price FROM products ORDER BY product_id")
    rows = c.fetchall()
    conn.close()
    return rows


# ----------------- TKINTER APP (STEP 1) -----------------
class BillingAppStep1:
    def __init__(self, root):
        self.root = root
        self.root.title("Billing Software - Step 1 (DB + Basic UI)")
        self.root.geometry("650x420")
        self.root.minsize(650, 420)

        # ---------- TOP TITLE ----------
        title = tk.Label(
            root,
            text="Billing Software - STEP 1\n(DB created + sample products)",
            font=("Arial", 14, "bold"),
            pady=8
        )
        title.pack(fill=tk.X, padx=10, pady=(8, 0))

        # Info label
        info = tk.Label(
            root,
            text=(
                "This step only sets up the database and shows sample products.\n"
                "Next steps will add real billing features."
            ),
            font=("Arial", 10),
            justify="left"
        )
        info.pack(fill=tk.X, padx=10, pady=(4, 8))

        # ---------- CENTER FRAME (products list) ----------
        frame = tk.Frame(root)
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        tk.Label(
            frame,
            text="Products in database:",
            font=("Arial", 11, "bold")
        ).pack(anchor="w", pady=(0, 4))

        # Text + scrollbar
        text_frame = tk.Frame(frame)
        text_frame.pack(fill=tk.BOTH, expand=True)

        self.text = tk.Text(text_frame, height=10, wrap="none")
        self.text.configure(font=("Consolas", 10))  # monospace for nice column alignment
        self.text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scroll_y = tk.Scrollbar(text_frame, orient=tk.VERTICAL, command=self.text.yview)
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        self.text.configure(yscrollcommand=scroll_y.set)

        # ---------- BOTTOM BUTTON ----------
        btn_refresh = tk.Button(
            root,
            text="Reload Products from DB",
            command=self.load_products,
            width=25
        )
        btn_refresh.pack(pady=(5, 5))

        # ---------- STATUS BAR ----------
        self.status_var = tk.StringVar(value="Ready.")
        status_label = tk.Label(
            root,
            textvariable=self.status_var,
            anchor="w",
            relief=tk.SUNKEN,
            bd=1,
            font=("Arial", 9)
        )
        status_label.pack(fill=tk.X, side=tk.BOTTOM)

        # Load initial products
        self.load_products()

    def load_products(self):
        self.text.delete(1.0, tk.END)
        products = get_all_products()
        if not products:
            self.text.insert(tk.END, "No products found in database.\n")
        else:
            # header row
            self.text.insert(tk.END, f"{'ID':<5}{'Name':<25}{'Price':>10}\n")
            self.text.insert(tk.END, "-" * 45 + "\n")
            # data rows
            for pid, name, price in products:
                self.text.insert(
                    tk.END,
                    f"{pid:<5}{name:<25}{price:>10.2f}\n"
                )

        self.status_var.set(f"Loaded {len(products)} product(s) from {DB_NAME}")


# ----------------- MAIN -----------------
if __name__ == "__main__":
    # 1) Create DB + tables + sample data
    init_db()

    # 2) Start Tkinter window
    root = tk.Tk()
    app = BillingAppStep1(root)
    root.mainloop()
