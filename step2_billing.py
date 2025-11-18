import tkinter as tk
from tkinter import messagebox
import sqlite3
import datetime
import os

DB_NAME = "billing.db"

# ----------------- DATABASE SETUP / HELPERS -----------------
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
    """Fetch all products from DB for dropdown."""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT name, price FROM products ORDER BY name")
    rows = c.fetchall()
    conn.close()
    return rows


def get_price_by_name(name):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT price FROM products WHERE name = ?", (name,))
    row = c.fetchone()
    conn.close()
    if row:
        return row[0]
    return None


# ----------------- TKINTER APP (STEP 2) -----------------
class BillingAppStep2:
    def __init__(self, root):
        self.root = root
        self.root.title("Billing Software - Step 2 (Customer + Items + Subtotal)")
        self.root.geometry("850x520")
        self.root.minsize(800, 500)

        self.items = []  # list of (name, qty, price, line_total)

        # ---------- TOP: TITLE ----------
        title = tk.Label(
            root,
            text="Billing Software - STEP 2\n(Customer + Items + Subtotal)",
            font=("Arial", 14, "bold"),
            pady=6
        )
        title.pack(fill=tk.X, padx=10, pady=(8, 0))

        # ---------- BILL INFO + CUSTOMER FRAME ----------
        top_frame = tk.Frame(root, padx=10, pady=6)
        top_frame.pack(fill=tk.X)

        # row 0: Date
        tk.Label(top_frame, text="Date:", font=("Arial", 10)).grid(row=0, column=0, sticky="w")
        self.date_var = tk.StringVar()
        self.date_var.set(datetime.datetime.now().strftime("%d-%m-%Y %H:%M"))
        tk.Label(top_frame, textvariable=self.date_var, font=("Arial", 10, "bold")).grid(
            row=0, column=1, sticky="w", padx=(4, 20)
        )

        # row 1: Customer name + phone
        tk.Label(top_frame, text="Customer Name:", font=("Arial", 10)).grid(
            row=1, column=0, sticky="w", pady=(4, 0)
        )
        self.customer_name_var = tk.StringVar()
        tk.Entry(top_frame, textvariable=self.customer_name_var, width=28).grid(
            row=1, column=1, sticky="w", pady=(4, 0)
        )

        tk.Label(top_frame, text="Customer Phone:", font=("Arial", 10)).grid(
            row=1, column=2, sticky="w", padx=(30, 0), pady=(4, 0)
        )
        self.customer_phone_var = tk.StringVar()
        tk.Entry(top_frame, textvariable=self.customer_phone_var, width=20).grid(
            row=1, column=3, sticky="w", pady=(4, 0)
        )

        # make columns 1 and 3 stretch a bit
        top_frame.columnconfigure(1, weight=1)

        # ---------- PRODUCT ENTRY FRAME ----------
        mid_top_frame = tk.Frame(root, padx=10, pady=6)
        mid_top_frame.pack(fill=tk.X)

        tk.Label(mid_top_frame, text="Product:", font=("Arial", 10)).grid(row=0, column=0, sticky="w")
        self.product_var = tk.StringVar()
        self.product_dropdown = tk.OptionMenu(mid_top_frame, self.product_var, "")
        self.product_dropdown.config(width=25)
        self.product_dropdown.grid(row=0, column=1, sticky="w", padx=(4, 0))

        tk.Label(mid_top_frame, text="Qty:", font=("Arial", 10)).grid(
            row=0, column=2, sticky="w", padx=(30, 0)
        )
        self.qty_var = tk.StringVar(value="1")
        tk.Entry(mid_top_frame, textvariable=self.qty_var, width=8).grid(row=0, column=3, sticky="w")

        btn_add_item = tk.Button(mid_top_frame, text="Add Item", command=self.add_item, width=10)
        btn_add_item.grid(row=0, column=4, padx=10)

        btn_new_bill = tk.Button(mid_top_frame, text="New Bill", command=self.new_bill, width=10)
        btn_new_bill.grid(row=0, column=5, padx=5)

        mid_top_frame.columnconfigure(1, weight=1)

        # ---------- ITEMS LIST ----------
        items_frame = tk.Frame(root, padx=10, pady=5)
        items_frame.pack(fill=tk.BOTH, expand=True)

        tk.Label(items_frame, text="Bill Items:", font=("Arial", 11, "bold")).pack(anchor="w", pady=(0, 4))

        text_holder = tk.Frame(items_frame)
        text_holder.pack(fill=tk.BOTH, expand=True)

        self.items_text = tk.Text(text_holder, height=12, wrap="none")
        self.items_text.configure(font=("Consolas", 10))  # monospace for nice columns
        self.items_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scroll_y = tk.Scrollbar(text_holder, orient=tk.VERTICAL, command=self.items_text.yview)
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        self.items_text.configure(yscrollcommand=scroll_y.set)

        # ---------- TOTALS FRAME ----------
        bottom_frame = tk.Frame(root, padx=10, pady=6)
        bottom_frame.pack(fill=tk.X)

        tk.Label(bottom_frame, text="Subtotal:", font=("Arial", 11, "bold")).grid(row=0, column=0, sticky="e")
        self.subtotal_var = tk.StringVar(value="0.00")
        tk.Label(bottom_frame, textvariable=self.subtotal_var, font=("Arial", 11, "bold")).grid(
            row=0, column=1, sticky="w", padx=(6, 0)
        )

        bottom_frame.columnconfigure(0, weight=1)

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

        # Initialize product dropdown and new bill
        self.load_products_into_dropdown()
        self.new_bill()

    # ---------- UI HELPERS ----------
    def load_products_into_dropdown(self):
        products = get_all_products()
        menu = self.product_dropdown["menu"]
        menu.delete(0, "end")
        if not products:
            self.product_var.set("")
            menu.add_command(label="(No products)", command=lambda: None)
            self.status_var.set("No products found. Add some in DB.")
            return

        # Fill dropdown with product names
        names = [row[0] for row in products]
        for name in names:
            menu.add_command(label=name, command=lambda n=name: self.product_var.set(n))

        self.product_var.set(names[0])  # select first by default
        self.status_var.set(f"Loaded {len(names)} products into dropdown.")

    def new_bill(self):
        self.items = []
        self.items_text.delete(1.0, tk.END)
        self.subtotal_var.set("0.00")
        self.customer_name_var.set("")
        self.customer_phone_var.set("")
        self.date_var.set(datetime.datetime.now().strftime("%d-%m-%Y %H:%M"))

        # Header in items_text
        self.items_text.insert(tk.END, f"{'Item':18}{'Qty':>5}{'Price':>10}{'Total':>10}\n")
        self.items_text.insert(tk.END, "-" * 50 + "\n")
        self.status_var.set("Started new bill.")

    def refresh_items_display(self):
        # Clear and re-draw header + items
        self.items_text.delete(1.0, tk.END)
        self.items_text.insert(tk.END, f"{'Item':18}{'Qty':>5}{'Price':>10}{'Total':>10}\n")
        self.items_text.insert(tk.END, "-" * 50 + "\n")

        for name, qty, price, line_total in self.items:
            self.items_text.insert(
                tk.END,
                f"{name:18}{qty:>5}{price:>10.2f}{line_total:>10.2f}\n"
            )

    def recalculate_subtotal(self):
        subtotal = sum(item[3] for item in self.items)
        self.subtotal_var.set(f"{subtotal:.2f}")

    # ---------- CORE ACTION ----------
    def add_item(self):
        name = self.product_var.get().strip()
        if not name:
            messagebox.showerror("Error", "Please select a product.")
            return

        try:
            qty = int(self.qty_var.get())
            if qty <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Error", "Quantity must be a positive integer.")
            return

        price = get_price_by_name(name)
        if price is None:
            messagebox.showerror("Error", f"Price not found for product '{name}'.")
            return

        line_total = price * qty
        self.items.append((name, qty, price, line_total))

        self.refresh_items_display()
        self.recalculate_subtotal()
        self.status_var.set(f"Added {qty} x {name} to bill.")


# ----------------- MAIN -----------------
if __name__ == "__main__":
    init_db()
    root = tk.Tk()
    app = BillingAppStep2(root)
    root.mainloop()
