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

    # Add sample products if empty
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
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT product_id, name, price FROM products ORDER BY name")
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


def add_product_db(name, price):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute("INSERT INTO products (name, price) VALUES (?, ?)", (name, price))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return False, "Product with this name already exists."
    conn.close()
    return True, "Product added."


def update_product_db(product_id, name, price):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute("UPDATE products SET name = ?, price = ? WHERE product_id = ?", (name, price, product_id))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return False, "A product with this name already exists."
    conn.close()
    return True, "Product updated."


def delete_product_db(product_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("DELETE FROM products WHERE product_id = ?", (product_id,))
    conn.commit()
    conn.close()


# ----------------- PRODUCT MANAGER WINDOW -----------------
class ProductManager(tk.Toplevel):
    def __init__(self, master, on_products_changed=None):
        super().__init__(master)
        self.title("Manage Products")
        self.geometry("500x400")
        self.minsize(480, 360)
        self.on_products_changed = on_products_changed

        self.selected_product_id = None

        frame_list = tk.Frame(self, padx=10, pady=10)
        frame_list.pack(fill=tk.BOTH, expand=True)

        tk.Label(frame_list, text="Products:", font=("Arial", 11, "bold")).pack(anchor="w", pady=(0, 4))

        list_holder = tk.Frame(frame_list)
        list_holder.pack(fill=tk.BOTH, expand=True)

        self.listbox = tk.Listbox(list_holder, height=10)
        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.listbox.bind("<<ListboxSelect>>", self.on_select)

        scroll_y = tk.Scrollbar(list_holder, orient=tk.VERTICAL, command=self.listbox.yview)
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        self.listbox.configure(yscrollcommand=scroll_y.set)

        form_frame = tk.Frame(self, padx=10, pady=5)
        form_frame.pack(fill=tk.X)

        tk.Label(form_frame, text="Name:", font=("Arial", 10)).grid(row=0, column=0, sticky="w")
        self.name_var = tk.StringVar()
        tk.Entry(form_frame, textvariable=self.name_var, width=25).grid(row=0, column=1, sticky="w", pady=(0, 2))

        tk.Label(form_frame, text="Price:", font=("Arial", 10)).grid(row=1, column=0, sticky="w")
        self.price_var = tk.StringVar()
        tk.Entry(form_frame, textvariable=self.price_var, width=10).grid(row=1, column=1, sticky="w", pady=(0, 2))

        btn_frame = tk.Frame(self, padx=10, pady=5)
        btn_frame.pack(fill=tk.X)

        tk.Button(btn_frame, text="Add New", command=self.add_product, width=10).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Update", command=self.update_product, width=10).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Delete", command=self.delete_product, width=10).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Close", command=self.destroy, width=10).pack(side=tk.RIGHT, padx=5)

        self.load_products()

    def load_products(self):
        self.listbox.delete(0, tk.END)
        self.products = get_all_products()
        for pid, name, price in self.products:
            self.listbox.insert(tk.END, f"{name} - ₹{price:.2f}")
        self.selected_product_id = None
        self.name_var.set("")
        self.price_var.set("")

    def on_select(self, event):
        if not self.listbox.curselection():
            return
        index = self.listbox.curselection()[0]
        pid, name, price = self.products[index]
        self.selected_product_id = pid
        self.name_var.set(name)
        self.price_var.set(f"{price:.2f}")

    def add_product(self):
        name = self.name_var.get().strip()
        price_str = self.price_var.get().strip()
        if not name or not price_str:
            messagebox.showerror("Error", "Name and Price are required.")
            return
        try:
            price = float(price_str)
            if price < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Error", "Price must be a positive number.")
            return

        ok, msg = add_product_db(name, price)
        if not ok:
            messagebox.showerror("Error", msg)
            return
        messagebox.showinfo("Success", "Product added.")
        self.load_products()
        if self.on_products_changed:
            self.on_products_changed()

    def update_product(self):
        if self.selected_product_id is None:
            messagebox.showerror("Error", "Select a product to update.")
            return
        name = self.name_var.get().strip()
        price_str = self.price_var.get().strip()
        if not name or not price_str:
            messagebox.showerror("Error", "Name and Price are required.")
            return
        try:
            price = float(price_str)
            if price < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Error", "Price must be a positive number.")
            return

        ok, msg = update_product_db(self.selected_product_id, name, price)
        if not ok:
            messagebox.showerror("Error", msg)
            return
        messagebox.showinfo("Success", "Product updated.")
        self.load_products()
        if self.on_products_changed:
            self.on_products_changed()

    def delete_product(self):
        if self.selected_product_id is None:
            messagebox.showerror("Error", "Select a product to delete.")
            return
        if not messagebox.askyesno("Confirm Delete", "Are you sure you want to delete this product?"):
            return
        delete_product_db(self.selected_product_id)
        messagebox.showinfo("Deleted", "Product deleted.")
        self.load_products()
        if self.on_products_changed:
            self.on_products_changed()


# ----------------- BILL HISTORY WINDOW -----------------
class BillHistoryWindow(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("View Bills & Reprint")
        self.geometry("750x470")
        self.minsize(720, 430)

        self.selected_bill_id = None

        top_frame = tk.Frame(self, padx=10, pady=10)
        top_frame.pack(fill=tk.BOTH, expand=True)

        tk.Label(top_frame, text="Bills:", font=("Arial", 11, "bold")).grid(row=0, column=0, sticky="w")

        # Left side: bill list with scrollbar
        list_holder = tk.Frame(top_frame)
        list_holder.grid(row=1, column=0, sticky="nsw")

        self.listbox = tk.Listbox(list_holder, width=40, height=18)
        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.listbox.bind("<<ListboxSelect>>", self.on_select_bill)

        scroll_y_list = tk.Scrollbar(list_holder, orient=tk.VERTICAL, command=self.listbox.yview)
        scroll_y_list.pack(side=tk.RIGHT, fill=tk.Y)
        self.listbox.configure(yscrollcommand=scroll_y_list.set)

        # Right side: bill details with scrollbar
        details_holder = tk.Frame(top_frame)
        details_holder.grid(row=1, column=1, padx=10, sticky="nsew")

        self.details_text = tk.Text(details_holder, width=60, height=18, wrap="none")
        self.details_text.configure(font=("Consolas", 10))
        self.details_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scroll_y_details = tk.Scrollbar(details_holder, orient=tk.VERTICAL, command=self.details_text.yview)
        scroll_y_details.pack(side=tk.RIGHT, fill=tk.Y)
        self.details_text.configure(yscrollcommand=scroll_y_details.set)

        top_frame.columnconfigure(1, weight=1)
        top_frame.rowconfigure(1, weight=1)

        btn_frame = tk.Frame(self, padx=10, pady=5)
        btn_frame.pack(fill=tk.X)

        tk.Button(btn_frame, text="Reprint Selected Bill", command=self.reprint_selected_bill, width=20).pack(
            side=tk.LEFT, padx=5
        )
        tk.Button(btn_frame, text="Close", command=self.destroy, width=10).pack(side=tk.RIGHT, padx=5)

        self.load_bills()

    def load_bills(self):
        self.listbox.delete(0, tk.END)
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("""
            SELECT bill_id, bill_date, customer_name, grand_total
            FROM bills
            ORDER BY bill_id DESC
            LIMIT 100
        """)
        self.bills = c.fetchall()
        conn.close()

        for bill_id, bill_date, cust_name, grand_total in self.bills:
            label = f"#{bill_id} | {bill_date} | {cust_name or 'Customer'} | ₹{grand_total:.2f}"
            self.listbox.insert(tk.END, label)

    def on_select_bill(self, event):
        if not self.listbox.curselection():
            return
        index = self.listbox.curselection()[0]
        bill_id, bill_date, cust_name, grand_total = self.bills[index]
        self.selected_bill_id = bill_id
        self.show_bill_details(bill_id)

    def show_bill_details(self, bill_id):
        self.details_text.delete(1.0, tk.END)
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("""
            SELECT bill_date, customer_name, customer_phone, subtotal, tax, discount, grand_total, payment_mode
            FROM bills WHERE bill_id = ?
        """, (bill_id,))
        header = c.fetchone()

        c.execute("""
            SELECT product_name, qty, price, line_total
            FROM bill_items WHERE bill_id = ?
        """, (bill_id,))
        items = c.fetchall()
        conn.close()

        if not header:
            self.details_text.insert(tk.END, "Bill not found.\n")
            return

        bill_date, cust_name, cust_phone, subtotal, tax, discount, grand_total, payment_mode = header

        self.details_text.insert(tk.END, f"Bill ID : {bill_id}\n")
        self.details_text.insert(tk.END, f"Date    : {bill_date}\n")
        self.details_text.insert(tk.END, f"Customer: {cust_name or ''}\n")
        self.details_text.insert(tk.END, f"Phone   : {cust_phone or ''}\n")
        self.details_text.insert(tk.END, f"Payment : {payment_mode}\n")
        self.details_text.insert(tk.END, "-" * 55 + "\n")
        self.details_text.insert(tk.END, f"{'Item':18}{'Qty':>5}{'Price':>10}{'Total':>10}\n")
        self.details_text.insert(tk.END, "-" * 55 + "\n")
        for name, qty, price, line_total in items:
            self.details_text.insert(
                tk.END,
                f"{name:18}{qty:>5}{price:>10.2f}{line_total:>10.2f}\n"
            )
        self.details_text.insert(tk.END, "-" * 55 + "\n")
        self.details_text.insert(tk.END, f"{'Subtotal':>33}{subtotal:>10.2f}\n")
        self.details_text.insert(tk.END, f"{'Tax':>33}{tax:>10.2f}\n")
        self.details_text.insert(tk.END, f"{'Discount':>33}{discount:>10.2f}\n")
        self.details_text.insert(tk.END, f"{'Grand Total':>33}{grand_total:>10.2f}\n")

    def reprint_selected_bill(self):
        if self.selected_bill_id is None:
            messagebox.showerror("Error", "Select a bill to reprint.")
            return

        bill_id = self.selected_bill_id

        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("""
            SELECT bill_date, customer_name, customer_phone, subtotal, tax, discount, grand_total, payment_mode
            FROM bills WHERE bill_id = ?
        """, (bill_id,))
        header = c.fetchone()

        c.execute("""
            SELECT product_name, qty, price, line_total
            FROM bill_items WHERE bill_id = ?
        """, (bill_id,))
        items = c.fetchall()
        conn.close()

        if not header:
            messagebox.showerror("Error", "Bill not found in database.")
            return

        bill_date, cust_name, cust_phone, subtotal, tax, discount, grand_total, payment_mode = header

        # Build receipt text from DB data (duplicate)
        lines = []
        lines.append("======== MY SHOP NAME ========")
        lines.append("Address line 1")
        lines.append("Phone: 1234567890")
        lines.append("")
        lines.append(f"Bill No: {bill_id}")
        lines.append(f"Date  : {bill_date}")
        if cust_name:
            lines.append(f"Customer: {cust_name}")
        if cust_phone:
            lines.append(f"Phone   : {cust_phone}")
        lines.append("----------------------------------------")
        lines.append(f"{'Item':15}{'Qty':>5}{'Price':>8}{'Total':>10}")
        lines.append("----------------------------------------")
        for name, qty, price, line_total in items:
            lines.append(f"{name:15}{qty:>5}{price:>8.2f}{line_total:>10.2f}")
        lines.append("----------------------------------------")
        lines.append(f"{'Subtotal':>30}{subtotal:>10.2f}")
        lines.append(f"{'Tax':>30}{tax:>10.2f}")
        lines.append(f"{'Discount':>30}{discount:>10.2f}")
        lines.append(f"{'Grand Total':>30}{grand_total:>10.2f}")
        lines.append("----------------------------------------")
        lines.append(f"Payment Mode: {payment_mode}")
        lines.append("Duplicate Copy")
        lines.append("Thank you! Visit again.")

        text_data = "\n".join(lines)
        filename = f"bill_{bill_id}_reprint.txt"
        with open(filename, "w", encoding="utf-8") as f:
            f.write(text_data)

        try:
            os.startfile(filename, "print")
            messagebox.showinfo("Reprinted", f"Bill {bill_id} sent to printer (duplicate).")
        except Exception as e:
            messagebox.showerror("Print Error", f"Could not print bill.\n{e}")


# ----------------- MAIN BILLING APP (STEP 6) -----------------
class BillingAppStep6:
    def __init__(self, root):
        self.root = root
        self.root.title("Billing Software - Step 6 (View Bills + Reprint)")
        self.root.geometry("980x600")
        self.root.minsize(940, 580)

        self.items = []  # (name, qty, price, line_total)

        # ---------- TITLE + Buttons ----------
        title_frame = tk.Frame(root)
        title_frame.pack(fill=tk.X)

        title = tk.Label(
            title_frame,
            text="Billing Software - STEP 6\n(Save + Print + Manage Products + View Bills)",
            font=("Arial", 14, "bold"),
            pady=6
        )
        title.pack(side=tk.LEFT, padx=10, pady=(8, 0))

        btn_manage_products = tk.Button(
            title_frame,
            text="Manage Products",
            command=self.open_product_manager,
            width=16
        )
        btn_manage_products.pack(side=tk.RIGHT, padx=10, pady=10)

        btn_view_bills = tk.Button(
            title_frame,
            text="View Bills",
            command=self.open_bill_history,
            width=12
        )
        btn_view_bills.pack(side=tk.RIGHT, padx=5, pady=10)

        # ---------- BILL INFO + CUSTOMER ----------
        top_frame = tk.Frame(root, padx=10, pady=6)
        top_frame.pack(fill=tk.X)

        tk.Label(top_frame, text="Date:", font=("Arial", 10)).grid(row=0, column=0, sticky="w")
        self.date_var = tk.StringVar()
        self.date_var.set(datetime.datetime.now().strftime("%d-%m-%Y %H:%M"))
        tk.Label(top_frame, textvariable=self.date_var, font=("Arial", 10, "bold")).grid(
            row=0, column=1, sticky="w", padx=(4, 20)
        )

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

        top_frame.columnconfigure(1, weight=1)

        # ---------- PRODUCT ENTRY ----------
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
        self.items_text.configure(font=("Consolas", 10))
        self.items_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scroll_y = tk.Scrollbar(text_holder, orient=tk.VERTICAL, command=self.items_text.yview)
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        self.items_text.configure(yscrollcommand=scroll_y.set)

        # ---------- TOTALS + PAYMENT ----------
        bottom_frame = tk.Frame(root, padx=10, pady=6)
        bottom_frame.pack(fill=tk.X)

        totals_frame = tk.Frame(bottom_frame)
        totals_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)

        tk.Label(totals_frame, text="Subtotal:", font=("Arial", 11, "bold")).grid(
            row=0, column=0, sticky="w", pady=(0, 2)
        )
        self.subtotal_var = tk.StringVar(value="0.00")
        tk.Label(totals_frame, textvariable=self.subtotal_var, font=("Arial", 11, "bold")).grid(
            row=0, column=1, sticky="w", padx=(5, 20), pady=(0, 2)
        )

        tk.Label(totals_frame, text="Tax %:", font=("Arial", 10)).grid(
            row=1, column=0, sticky="w", pady=(2, 2)
        )
        self.tax_rate_var = tk.StringVar(value="0")
        tk.Entry(totals_frame, textvariable=self.tax_rate_var, width=8).grid(
            row=1, column=1, sticky="w", pady=(2, 2)
        )

        tk.Label(totals_frame, text="Tax Amount:", font=("Arial", 10)).grid(
            row=1, column=2, sticky="w", padx=(20, 0), pady=(2, 2)
        )
        self.tax_amount_var = tk.StringVar(value="0.00")
        tk.Label(totals_frame, textvariable=self.tax_amount_var, font=("Arial", 10, "bold")).grid(
            row=1, column=3, sticky="w", pady=(2, 2)
        )

        tk.Label(totals_frame, text="Discount:", font=("Arial", 10)).grid(
            row=2, column=0, sticky="w", pady=(2, 2)
        )
        self.discount_var = tk.StringVar(value="0")
        tk.Entry(totals_frame, textvariable=self.discount_var, width=10).grid(
            row=2, column=1, sticky="w", pady=(2, 2)
        )

        tk.Label(totals_frame, text="Grand Total:", font=("Arial", 11, "bold")).grid(
            row=3, column=0, sticky="w", pady=(6, 0)
        )
        self.grand_total_var = tk.StringVar(value="0.00")
        tk.Label(totals_frame, textvariable=self.grand_total_var, font=("Arial", 12, "bold")).grid(
            row=3, column=1, sticky="w", pady=(6, 0)
        )

        btn_update_totals = tk.Button(
            totals_frame, text="Update Totals", command=self.recalculate_totals, width=14
        )
        btn_update_totals.grid(row=3, column=3, padx=10, pady=(6, 0))

        btn_save_print = tk.Button(
            totals_frame, text="Save & Print Bill", command=self.save_and_print_bill, width=18
        )
        btn_save_print.grid(row=4, column=0, columnspan=2, pady=(10, 0), sticky="w")

        totals_frame.columnconfigure(1, weight=1)

        payment_frame = tk.Frame(bottom_frame)
        payment_frame.pack(side=tk.RIGHT, padx=20)

        tk.Label(payment_frame, text="Payment Mode:", font=("Arial", 11, "bold")).pack(anchor="w", pady=(0, 4))
        self.payment_mode_var = tk.StringVar(value="Cash")
        tk.Radiobutton(payment_frame, text="Cash", variable=self.payment_mode_var, value="Cash").pack(anchor="w")
        tk.Radiobutton(payment_frame, text="Card", variable=self.payment_mode_var, value="Card").pack(anchor="w")
        tk.Radiobutton(payment_frame, text="UPI", variable=self.payment_mode_var, value="UPI").pack(anchor="w")

        # Status bar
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

        self.load_products_into_dropdown()
        self.new_bill()

    # ---------- OPEN EXTRA WINDOWS ----------
    def open_product_manager(self):
        ProductManager(self.root, on_products_changed=self.load_products_into_dropdown)

    def open_bill_history(self):
        BillHistoryWindow(self.root)

    # ---------- UI HELPERS ----------
    def load_products_into_dropdown(self):
        products = get_all_products()
        menu = self.product_dropdown["menu"]
        menu.delete(0, "end")
        if not products:
            self.product_var.set("")
            menu.add_command(label="(No products)", command=lambda: None)
            self.status_var.set("No products found. Use 'Manage Products' to add.")
            return

        names = [row[1] for row in products]
        for name in names:
            menu.add_command(label=name, command=lambda n=name: self.product_var.set(n))
        self.product_var.set(names[0])
        self.status_var.set(f"Loaded {len(names)} products into dropdown.")

    def new_bill(self):
        self.items = []
        self.items_text.delete(1.0, tk.END)
        self.subtotal_var.set("0.00")
        self.tax_rate_var.set("0")
        self.tax_amount_var.set("0.00")
        self.discount_var.set("0")
        self.grand_total_var.set("0.00")
        self.customer_name_var.set("")
        self.customer_phone_var.set("")
        self.payment_mode_var.set("Cash")
        self.date_var.set(datetime.datetime.now().strftime("%d-%m-%Y %H:%M"))

        self.items_text.insert(tk.END, f"{'Item':18}{'Qty':>5}{'Price':>10}{'Total':>10}\n")
        self.items_text.insert(tk.END, "-" * 50 + "\n")
        self.status_var.set("Started new bill.")

    def refresh_items_display(self):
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

    def recalculate_totals(self):
        self.recalculate_subtotal()
        try:
            subtotal = float(self.subtotal_var.get() or 0)
        except ValueError:
            subtotal = 0.0
        try:
            tax_rate = float(self.tax_rate_var.get() or 0)
            if tax_rate < 0:
                tax_rate = 0
        except ValueError:
            tax_rate = 0
        tax_amount = subtotal * (tax_rate / 100.0)
        try:
            discount = float(self.discount_var.get() or 0)
            if discount < 0:
                discount = 0
        except ValueError:
            discount = 0
        grand_total = subtotal + tax_amount - discount
        if grand_total < 0:
            grand_total = 0.0
        self.tax_amount_var.set(f"{tax_amount:.2f}")
        self.grand_total_var.set(f"{grand_total:.2f}")
        self.status_var.set("Totals updated.")

    # ---------- DB + PRINT ----------
    def save_bill_to_db(self):
        if not self.items:
            messagebox.showwarning("Empty Bill", "No items to save.")
            return None

        self.recalculate_totals()
        try:
            subtotal = float(self.subtotal_var.get() or 0)
        except ValueError:
            subtotal = 0.0
        try:
            tax_amount = float(self.tax_amount_var.get() or 0)
        except ValueError:
            tax_amount = 0.0
        try:
            discount = float(self.discount_var.get() or 0)
        except ValueError:
            discount = 0.0
        try:
            grand_total = float(self.grand_total_var.get() or 0)
        except ValueError:
            grand_total = 0.0

        bill_date = datetime.datetime.now().isoformat(sep=" ", timespec="minutes")
        payment_mode = self.payment_mode_var.get()

        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("""
            INSERT INTO bills (bill_date, customer_name, customer_phone,
                               subtotal, tax, discount, grand_total, payment_mode)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            bill_date,
            self.customer_name_var.get(),
            self.customer_phone_var.get(),
            subtotal,
            tax_amount,
            discount,
            grand_total,
            payment_mode
        ))
        bill_id = c.lastrowid
        for name, qty, price, line_total in self.items:
            c.execute("""
                INSERT INTO bill_items (bill_id, product_name, qty, price, line_total)
                VALUES (?, ?, ?, ?, ?)
            """, (bill_id, name, qty, price, line_total))
        conn.commit()
        conn.close()
        return bill_id

    def generate_receipt_text(self, bill_id):
        lines = []
        lines.append("======== MY SHOP NAME ========")
        lines.append("Address line 1")
        lines.append("Phone: 1234567890")
        lines.append("")
        lines.append(f"Bill No: {bill_id}")
        lines.append(f"Date  : {datetime.datetime.now().strftime('%d-%m-%Y %H:%M')}")
        cust_name = self.customer_name_var.get().strip()
        cust_phone = self.customer_phone_var.get().strip()
        if cust_name:
            lines.append(f"Customer: {cust_name}")
        if cust_phone:
            lines.append(f"Phone   : {cust_phone}")
        lines.append("----------------------------------------")
        lines.append(f"{'Item':15}{'Qty':>5}{'Price':>8}{'Total':>10}")
        lines.append("----------------------------------------")
        for name, qty, price, line_total in self.items:
            lines.append(f"{name:15}{qty:>5}{price:>8.2f}{line_total:>10.2f}")
        lines.append("----------------------------------------")
        lines.append(f"{'Subtotal':>30}{self.subtotal_var.get():>10}")
        lines.append(f"{'Tax':>30}{self.tax_amount_var.get():>10}")
        lines.append(f"{'Discount':>30}{self.discount_var.get():>10}")
        lines.append(f"{'Grand Total':>30}{self.grand_total_var.get():>10}")
        lines.append("----------------------------------------")
        lines.append(f"Payment Mode: {self.payment_mode_var.get()}")
        lines.append("Thank you! Visit again.")
        return "\n".join(lines)

    def save_and_print_bill(self):
        if not self.items:
            messagebox.showwarning("Empty Bill", "Add at least one item before saving.")
            return
        bill_id = self.save_bill_to_db()
        if bill_id is None:
            return
        receipt_text = self.generate_receipt_text(bill_id)
        filename = f"bill_{bill_id}.txt"
        with open(filename, "w", encoding="utf-8") as f:
            f.write(receipt_text)
        try:
            os.startfile(filename, "print")
            messagebox.showinfo("Bill Saved & Printed", f"Bill {bill_id} saved and sent to printer.")
            self.status_var.set(f"Bill {bill_id} saved & printed.")
        except Exception as e:
            messagebox.showerror("Print Error", f"Could not print bill.\n{e}")
            self.status_var.set("Error while printing.")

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
        self.recalculate_totals()
        self.status_var.set(f"Added {qty} x {name} to bill.")


# ----------------- MAIN -----------------
if __name__ == "__main__":
    init_db()
    root = tk.Tk()
    app = BillingAppStep6(root)
    root.mainloop()
