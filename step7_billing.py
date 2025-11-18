import tkinter as tk
from tkinter import messagebox
import sqlite3
import datetime
import os

# PDF imports
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm

DB_NAME = "billing.db"

# ==== SHOP CONFIGURATION ====
SHOP_NAME = "KPK Computers"
SHOP_ADDRESS_LINES = [
    "Ts no :7792, Jothi complex, Near TVS Corner,",
    "Pudukkottai-622003, Tamil Nadu",
]
SHOP_PHONE = "9600995876"
SHOP_GSTIN = "GSTIN: 33CJCPK7854B2ZE"
INVOICE_TITLE = "TAX INVOICE"
PLACE_OF_SUPPLY = "Tamil Nadu"

# No logo now
LOGO_PATH = None

# Bank details
BANK_NAME = "KPK COMPUTERS"
BANK_IFSC = "IDIB000P137"
BANK_ACCOUNT = "7588504509"
BANK_BANK = "Indian Bank, RAJAGOPALAPURAM"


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

    # Add some sample products if table is empty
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


# ----------------- PDF INVOICE GENERATOR -----------------
def create_invoice_pdf(filename, bill_id, header, items, copy_label="ORIGINAL FOR RECIPIENT"):
    """
    header = (bill_date, customer_name, customer_phone,
              subtotal, tax, discount, grand_total, payment_mode)
    items  = list of (product_name, qty, price, line_total)
    """
    (bill_date, cust_name, cust_phone,
     subtotal, tax, discount, grand_total, payment_mode) = header

    c = canvas.Canvas(filename, pagesize=A4)
    width, height = A4

    left_margin = 15 * mm
    right_margin = width - 15 * mm
    y = height - 15 * mm

    # ---------- Top title + copy label ----------
    c.setFont("Helvetica-Bold", 10)
    c.drawString(left_margin, y, INVOICE_TITLE)

    badge_text = copy_label
    c.setFont("Helvetica", 8)
    text_w = c.stringWidth(badge_text, "Helvetica", 8)
    badge_x = left_margin + 45 * mm
    badge_y = y - 3
    c.rect(badge_x, badge_y, text_w + 8, 10, stroke=1, fill=0)
    c.drawString(badge_x + 4, badge_y + 2, badge_text)

    # ---------- Shop name & address (with extra line gaps) ----------
    y -= 18  # bigger gap below TAX INVOICE
    c.setFont("Helvetica-Bold", 16)
    c.drawString(left_margin, y, SHOP_NAME)

    y -= 14  # blank line between title and address
    c.setFont("Helvetica", 9)
    for line in SHOP_ADDRESS_LINES:
        c.drawString(left_margin, y, line)
        y -= 10  # extra gap between each address line

    c.drawString(left_margin, y, f"Mobile: {SHOP_PHONE}    {SHOP_GSTIN}")
    y -= 10

    c.setLineWidth(0.6)
    c.line(left_margin, y, right_margin, y)
    y -= 10

    # ---------- Invoice No / Date ----------
    c.setFont("Helvetica", 9)
    c.drawString(left_margin, y, f"Invoice No: {bill_id}")
    c.drawRightString(right_margin, y, f"Invoice Date: {bill_date}")
    y -= 14

    # ---------- Bill To / Ship To ----------
    box_height = 28 * mm
    gap = 10
    total_w = right_margin - left_margin
    box_w = (total_w - gap) / 2

    top_box_y = y
    bottom_box_y = top_box_y - box_height

    # rectangles
    c.rect(left_margin, bottom_box_y, box_w, box_height, stroke=1, fill=0)
    c.rect(left_margin + box_w + gap, bottom_box_y, box_w, box_height, stroke=1, fill=0)

    # BILL TO
    c.setFont("Helvetica-Bold", 9)
    c.drawString(left_margin + 4, top_box_y - 10, "BILL TO")
    c.setFont("Helvetica", 9)
    bt_y = top_box_y - 20
    cust_display = cust_name if cust_name else "Cash Sale"
    c.drawString(left_margin + 4, bt_y, cust_display)
    bt_y -= 10
    if cust_phone:
        c.drawString(left_margin + 4, bt_y, f"Mobile: {cust_phone}")
        bt_y -= 10
    c.drawString(left_margin + 4, bt_y, f"Place of Supply: {PLACE_OF_SUPPLY}")

    # SHIP TO
    st_x = left_margin + box_w + gap + 4
    c.setFont("Helvetica-Bold", 9)
    c.drawString(st_x, top_box_y - 10, "SHIP TO")
    c.setFont("Helvetica", 9)
    st_y = top_box_y - 20
    c.drawString(st_x, st_y, "Cash Sale")
    st_y -= 10
    c.drawString(st_x, st_y, f"Place of Supply: {PLACE_OF_SUPPLY}")

    y = bottom_box_y - 16

    # ---------- Items list (NO TABLE LINES) ----------
    if not items:
        items = []

    # column x positions
    x_sno = left_margin
    x_item = left_margin + 15 * mm
    x_qty = left_margin + 100 * mm
    x_rate = left_margin + 120 * mm
    x_tax = left_margin + 145 * mm
    x_amt = left_margin + 165 * mm

    # header line
    c.setLineWidth(0.5)
    c.line(left_margin, y, right_margin, y)
    y -= 10

    c.setFont("Helvetica-Bold", 9)
    c.drawString(x_sno, y, "S.No")
    c.drawString(x_item, y, "ITEMS")
    c.drawString(x_qty, y, "QTY")
    c.drawString(x_rate, y, "RATE")
    c.drawString(x_tax, y, "TAX")
    c.drawString(x_amt, y, "AMOUNT")
    y -= 6
    c.line(left_margin, y, right_margin, y)
    y -= 10

    # per line tax rate
    if subtotal and subtotal != 0:
        tax_rate_global = (tax / subtotal) * 100.0 if tax else 0.0
    else:
        tax_rate_global = 0.0

    c.setFont("Helvetica", 9)
    total_qty = 0
    for idx, (name, qty, price, line_total) in enumerate(items):
        if y < 60 * mm:
            # new page for long bills
            c.showPage()
            c.setFont("Helvetica-Bold", 10)
            y = height - 30 * mm
            c.drawString(left_margin, y, f"{SHOP_NAME} - {INVOICE_TITLE} (contd.)")
            y -= 10
            c.line(left_margin, y, right_margin, y)
            y -= 10

            c.setFont("Helvetica-Bold", 9)
            c.drawString(x_sno, y, "S.No")
            c.drawString(x_item, y, "ITEMS")
            c.drawString(x_qty, y, "QTY")
            c.drawString(x_rate, y, "RATE")
            c.drawString(x_tax, y, "TAX")
            c.drawString(x_amt, y, "AMOUNT")
            y -= 6
            c.line(left_margin, y, right_margin, y)
            y -= 10
            c.setFont("Helvetica", 9)

        total_qty += qty
        c.drawString(x_sno, y, str(idx + 1))
        c.drawString(x_item, y, str(name)[:40])
        c.drawRightString(x_qty + 10, y, str(qty))
        c.drawRightString(x_rate + 20, y, f"{price:,.2f}")

        if tax_rate_global:
            line_tax = line_total * (tax_rate_global / 100.0)
            c.drawRightString(x_tax + 20, y, f"{line_tax:,.2f}")
        else:
            c.drawString(x_tax, y, "-")

        c.drawRightString(x_amt + 20, y, f"{line_total:,.2f}")
        y -= 12

    # underline after items
    y -= 4
    c.line(left_margin, y, right_margin, y)
    y -= 10

    # ---------- Subtotal ----------
    c.setFont("Helvetica-Bold", 9)
    c.drawString(left_margin, y, f"Total Qty: {total_qty}")
    c.drawRightString(right_margin, y, f"Subtotal: {subtotal:,.2f}")
    y -= 10
    c.line(left_margin, y, right_margin, y)
    y -= 12

    # ---------- Bottom: Bank + Tax Summary (CGST/SGST 9%) ----------
    left_col_x = left_margin
    right_col_x = width / 2 + 5 * mm

    # Bank details
    c.setFont("Helvetica-Bold", 9)
    c.drawString(left_col_x, y, "BANK DETAILS")
    y -= 10
    c.setFont("Helvetica", 9)
    c.drawString(left_col_x, y, f"Name       : {BANK_NAME}")
    y -= 10
    c.drawString(left_col_x, y, f"IFSC Code  : {BANK_IFSC}")
    y -= 10
    c.drawString(left_col_x, y, f"Account No.: {BANK_ACCOUNT}")
    y -= 10
    c.drawString(left_col_x, y, f"Bank       : {BANK_BANK}")

    # Tax summary
    ty = y + 40  # move up on right side
    c.setFont("Helvetica-Bold", 9)
    c.drawString(right_col_x, ty, "Tax Summary")
    ty -= 12

    c.setFont("Helvetica", 9)
    c.drawString(right_col_x, ty, "Taxable Amount")
    c.drawRightString(right_margin, ty, f"{subtotal:,.2f}")
    ty -= 10

    gst_rate_each = 9.0
    cgst = sgst = (tax / 2.0) if tax else 0.0

    c.drawString(right_col_x, ty, f"CGST @{gst_rate_each:.0f}%")
    c.drawRightString(right_margin, ty, f"{cgst:,.2f}")
    ty -= 10

    c.drawString(right_col_x, ty, f"SGST @{gst_rate_each:.0f}%")
    c.drawRightString(right_margin, ty, f"{sgst:,.2f}")
    ty -= 10

    c.setFont("Helvetica-Bold", 9)
    c.drawString(right_col_x, ty, "Total Amount")
    c.drawRightString(right_margin, ty, f"{grand_total:,.2f}")
    ty -= 12

    c.setFont("Helvetica", 9)
    c.drawString(right_col_x, ty, "Received Amount")
    c.drawRightString(right_margin, ty, f"{grand_total:,.2f}")
    ty -= 10
    c.drawString(right_col_x, ty, "Balance")
    c.drawRightString(right_margin, ty, "0.00")

    c.showPage()
    c.save()

# ----------------- PRODUCT MANAGER WINDOW -----------------
class ProductManager(tk.Toplevel):
    def __init__(self, master, on_products_changed=None):
        super().__init__(master)
        self.title("Manage Products")
        self.geometry("500x400")
        self.on_products_changed = on_products_changed

        self.selected_product_id = None

        frame_list = tk.Frame(self, padx=10, pady=10)
        frame_list.pack(fill=tk.BOTH, expand=True)

        tk.Label(frame_list, text="Products:", font=("Arial", 11, "bold")).pack(anchor="w")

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
        tk.Entry(form_frame, textvariable=self.name_var, width=25).grid(row=0, column=1, sticky="w")

        tk.Label(form_frame, text="Price:", font=("Arial", 10)).grid(row=1, column=0, sticky="w")
        self.price_var = tk.StringVar()
        tk.Entry(form_frame, textvariable=self.price_var, width=10).grid(row=1, column=1, sticky="w")

        btn_frame = tk.Frame(self, padx=10, pady=5)
        btn_frame.pack(fill=tk.X)

        tk.Button(btn_frame, text="Add New", command=self.add_product).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Update", command=self.update_product).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Delete", command=self.delete_product).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Close", command=self.destroy).pack(side=tk.RIGHT, padx=5)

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


# ----------------- BILL HISTORY WINDOW (PDF REPRINT) -----------------
class BillHistoryWindow(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("View Bills & Reprint (PDF A4)")
        self.geometry("750x470")

        self.selected_bill_id = None

        top_frame = tk.Frame(self, padx=10, pady=10)
        top_frame.pack(fill=tk.BOTH, expand=True)

        tk.Label(top_frame, text="Bills:", font=("Arial", 11, "bold")).grid(row=0, column=0, sticky="w")

        list_holder = tk.Frame(top_frame)
        list_holder.grid(row=1, column=0, sticky="nsw")

        self.listbox = tk.Listbox(list_holder, width=40, height=18)
        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.listbox.bind("<<ListboxSelect>>", self.on_select_bill)

        scroll_y_list = tk.Scrollbar(list_holder, orient=tk.VERTICAL, command=self.listbox.yview)
        scroll_y_list.pack(side=tk.RIGHT, fill=tk.Y)
        self.listbox.configure(yscrollcommand=scroll_y_list.set)

        details_holder = tk.Frame(top_frame)
        details_holder.grid(row=1, column=1, padx=10, sticky="nsew")

        self.details_text = tk.Text(details_holder, width=60, height=18, wrap="none", font=("Consolas", 10))
        self.details_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scroll_y_details = tk.Scrollbar(details_holder, orient=tk.VERTICAL, command=self.details_text.yview)
        scroll_y_details.pack(side=tk.RIGHT, fill=tk.Y)
        self.details_text.configure(yscrollcommand=scroll_y_details.set)

        top_frame.columnconfigure(1, weight=1)
        top_frame.rowconfigure(1, weight=1)

        btn_frame = tk.Frame(self, padx=10, pady=5)
        btn_frame.pack(fill=tk.X)

        tk.Button(btn_frame, text="Reprint Selected (A4 PDF)", command=self.reprint_selected_bill).pack(
            side=tk.LEFT, padx=5
        )
        tk.Button(btn_frame, text="Close", command=self.destroy).pack(side=tk.RIGHT, padx=5)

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

        pdf_filename = f"bill_{bill_id}_duplicate.pdf"
        create_invoice_pdf(pdf_filename, bill_id, header, items, copy_label="DUPLICATE COPY")

        try:
            os.startfile(pdf_filename)
            messagebox.showinfo("PDF Generated", f"Duplicate bill PDF created:\n{pdf_filename}")
        except Exception as e:
            messagebox.showerror("Open Error", f"Could not open PDF.\n{e}")


# ----------------- MAIN BILLING APP (STEP 7) -----------------
class BillingAppStep7:
    def __init__(self, root):
        self.root = root
        self.root.title("Billing Software")
        self.root.geometry("980x600")

        self.items = []  # (name, qty, price, line_total)

        # ---------- TITLE + Buttons ----------
        title_frame = tk.Frame(root)
        title_frame.pack(fill=tk.X)

        title = tk.Label(
            title_frame,
            text="Billing Software",
            font=("Arial", 14, "bold"),
            pady=5
        )
        title.pack(side=tk.LEFT, padx=10, pady=5)

        btn_manage_products = tk.Button(
            title_frame,
            text="Manage Products",
            command=self.open_product_manager
        )
        btn_manage_products.pack(side=tk.RIGHT, padx=10, pady=10)

        btn_view_bills = tk.Button(
            title_frame,
            text="View Bills",
            command=self.open_bill_history
        )
        btn_view_bills.pack(side=tk.RIGHT, padx=10, pady=10)

        # ---------- BILL INFO + CUSTOMER ----------
        top_frame = tk.Frame(root, padx=10, pady=5)
        top_frame.pack(fill=tk.X)

        tk.Label(top_frame, text="Date:", font=("Arial", 10)).grid(row=0, column=0, sticky="w")
        self.date_var = tk.StringVar()
        self.date_var.set(datetime.datetime.now().strftime("%d-%m-%Y %H:%M"))
        tk.Label(top_frame, textvariable=self.date_var, font=("Arial", 10, "bold")).grid(
            row=0, column=1, sticky="w", padx=(0, 20)
        )

        tk.Label(top_frame, text="Customer Name:", font=("Arial", 10)).grid(row=1, column=0, sticky="w")
        self.customer_name_var = tk.StringVar()
        tk.Entry(top_frame, textvariable=self.customer_name_var, width=25).grid(row=1, column=1, sticky="w")

        tk.Label(top_frame, text="Customer Phone:", font=("Arial", 10)).grid(
            row=1, column=2, sticky="w", padx=(20, 0)
        )
        self.customer_phone_var = tk.StringVar()
        tk.Entry(top_frame, textvariable=self.customer_phone_var, width=20).grid(row=1, column=3, sticky="w")

        # ---------- PRODUCT ENTRY ----------
        mid_top_frame = tk.Frame(root, padx=10, pady=5)
        mid_top_frame.pack(fill=tk.X)

        tk.Label(mid_top_frame, text="Product:", font=("Arial", 10)).grid(row=0, column=0, sticky="w")
        self.product_var = tk.StringVar()
        self.product_dropdown = tk.OptionMenu(mid_top_frame, self.product_var, "")
        self.product_dropdown.config(width=25)
        self.product_dropdown.grid(row=0, column=1, sticky="w")

        tk.Label(mid_top_frame, text="Qty:", font=("Arial", 10)).grid(row=0, column=2, sticky="w", padx=(20, 0))
        self.qty_var = tk.StringVar(value="1")
        tk.Entry(mid_top_frame, textvariable=self.qty_var, width=8).grid(row=0, column=3, sticky="w")

        btn_add_item = tk.Button(mid_top_frame, text="Add Item", command=self.add_item)
        btn_add_item.grid(row=0, column=4, padx=10)

        btn_new_bill = tk.Button(mid_top_frame, text="New Bill", command=self.new_bill)
        btn_new_bill.grid(row=0, column=5, padx=10)

        # ---------- ITEMS LIST ----------
        items_frame = tk.Frame(root, padx=10, pady=5)
        items_frame.pack(fill=tk.BOTH, expand=True)

        tk.Label(items_frame, text="Bill Items:", font=("Arial", 11, "bold")).pack(anchor="w")

        text_holder = tk.Frame(items_frame)
        text_holder.pack(fill=tk.BOTH, expand=True)

        self.items_text = tk.Text(text_holder, height=12, wrap="none", font=("Consolas", 10))
        self.items_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scroll_y = tk.Scrollbar(text_holder, orient=tk.VERTICAL, command=self.items_text.yview)
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        self.items_text.configure(yscrollcommand=scroll_y.set)

        # ---------- TOTALS + PAYMENT ----------
        bottom_frame = tk.Frame(root, padx=10, pady=5)
        bottom_frame.pack(fill=tk.X)

        totals_frame = tk.Frame(bottom_frame)
        totals_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)

        tk.Label(totals_frame, text="Subtotal:", font=("Arial", 11, "bold")).grid(row=0, column=0, sticky="w")
        self.subtotal_var = tk.StringVar(value="0.00")
        tk.Label(totals_frame, textvariable=self.subtotal_var, font=("Arial", 11, "bold")).grid(
            row=0, column=1, sticky="w", padx=(5, 20)
        )

        tk.Label(totals_frame, text="Tax %:", font=("Arial", 10)).grid(row=1, column=0, sticky="w")
        self.tax_rate_var = tk.StringVar(value="0")
        tk.Entry(totals_frame, textvariable=self.tax_rate_var, width=8).grid(row=1, column=1, sticky="w")

        tk.Label(totals_frame, text="Tax Amount:", font=("Arial", 10)).grid(
            row=1, column=2, sticky="w", padx=(20, 0)
        )
        self.tax_amount_var = tk.StringVar(value="0.00")
        tk.Label(totals_frame, textvariable=self.tax_amount_var, font=("Arial", 10, "bold")).grid(
            row=1, column=3, sticky="w"
        )

        tk.Label(totals_frame, text="Discount:", font=("Arial", 10)).grid(row=2, column=0, sticky="w")
        self.discount_var = tk.StringVar(value="0")
        tk.Entry(totals_frame, textvariable=self.discount_var, width=10).grid(row=2, column=1, sticky="w")

        tk.Label(totals_frame, text="Grand Total:", font=("Arial", 11, "bold")).grid(
            row=3, column=0, sticky="w", pady=(5, 0)
        )
        self.grand_total_var = tk.StringVar(value="0.00")
        tk.Label(totals_frame, textvariable=self.grand_total_var, font=("Arial", 12, "bold")).grid(
            row=3, column=1, sticky="w", pady=(5, 0)
        )

        btn_update_totals = tk.Button(totals_frame, text="Update Totals", command=self.recalculate_totals)
        btn_update_totals.grid(row=3, column=3, padx=10, pady=(5, 0))

        btn_save_print = tk.Button(
            totals_frame,
            text="Save & Open A4 PDF",
            command=self.save_and_print_bill
        )
        btn_save_print.grid(row=4, column=0, columnspan=2, pady=(10, 0), sticky="w")

        # Payment mode
        payment_frame = tk.Frame(bottom_frame)
        payment_frame.pack(side=tk.RIGHT, padx=20)

        tk.Label(payment_frame, text="Payment Mode:", font=("Arial", 11, "bold")).pack(anchor="w")
        self.payment_mode_var = tk.StringVar(value="Cash")
        tk.Radiobutton(payment_frame, text="Cash", variable=self.payment_mode_var, value="Cash").pack(anchor="w")
        tk.Radiobutton(payment_frame, text="Card", variable=self.payment_mode_var, value="Card").pack(anchor="w")
        tk.Radiobutton(payment_frame, text="UPI", variable=self.payment_mode_var, value="UPI").pack(anchor="w")

        # Status bar
        self.status_var = tk.StringVar(value="Ready.")
        status_label = tk.Label(root, textvariable=self.status_var, anchor="w")
        status_label.pack(fill=tk.X, side=tk.BOTTOM)

        self.load_products_into_dropdown()
        self.new_bill()

    # ---------- EXTRA WINDOWS ----------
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

    # ---------- DB + PDF ----------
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

    def save_and_print_bill(self):
        if not self.items:
            messagebox.showwarning("Empty Bill", "Add at least one item before saving.")
            return

        bill_id = self.save_bill_to_db()
        if bill_id is None:
            return

        # Load from DB again for PDF (ensures consistency)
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

        pdf_filename = f"bill_{bill_id}.pdf"
        create_invoice_pdf(pdf_filename, bill_id, header, items, copy_label="ORIGINAL FOR RECIPIENT")

        try:
            os.startfile(pdf_filename)
            messagebox.showinfo("PDF Generated", f"Invoice PDF created:\n{pdf_filename}")
            self.status_var.set(f"Bill {bill_id} saved & PDF opened.")
        except Exception as e:
            messagebox.showerror("Open Error", f"Could not open PDF.\n{e}")
            self.status_var.set("Error while opening PDF.")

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
    app = BillingAppStep7(root)
    root.mainloop()
