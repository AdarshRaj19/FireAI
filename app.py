
from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
import csv
from pathlib import Path
from datetime import date

app = Flask(__name__)
app.secret_key = "kirana-care-local-secret"

BASE_DIR = Path(__file__).parent
DB_FILE = BASE_DIR / "kirana.db"
CSV_FILE = BASE_DIR / "data.csv"


def get_db():
    connection = sqlite3.connect(DB_FILE)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS product_batches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_name TEXT NOT NULL,
                pack_size TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                expiry_date TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS app_settings (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT NOT NULL
            )
        """)

        imported = db.execute("""
            SELECT setting_value FROM app_settings
            WHERE setting_key = 'csv_import_completed'
        """).fetchone()

        # Import the original fieldwork CSV only once.
        if not imported and CSV_FILE.exists():
            with open(CSV_FILE, "r", encoding="utf-8-sig",
                      newline="") as file:
                reader = csv.DictReader(file)

                required = {
                    "product_name", "pack_size", "quantity", "expiry_date"
                }

                if reader.fieldnames and required.issubset(
                    set(reader.fieldnames)
                ):
                    for row in reader:
                        try:
                            name = row["product_name"].strip()
                            pack = row["pack_size"].strip()
                            quantity = int(row["quantity"])
                            expiry = date.fromisoformat(
                                row["expiry_date"].strip()
                            )

                            if name and pack and quantity >= 0:
                                db.execute("""
                                    INSERT INTO product_batches
                                    (product_name, pack_size, quantity,
                                     expiry_date)
                                    VALUES (?, ?, ?, ?)
                                """, (name, pack, quantity, expiry.isoformat()))

                        except (ValueError, TypeError, AttributeError):
                            continue

                    db.execute("""
                        INSERT OR REPLACE INTO app_settings
                        (setting_key, setting_value)
                        VALUES ('csv_import_completed', 'yes')
                    """)


def calculate_status(expiry_date):
    days_left = (expiry_date - date.today()).days

    if days_left < 0:
        status = "Expired"
    elif days_left <= 3:
        status = "Critical"
    elif days_left <= 7:
        status = "Urgent"
    elif days_left <= 15:
        status = "Warning"
    elif days_left <= 20:
        status = "Upcoming"
    else:
        status = "Safe"

    return days_left, status


def get_products():
    products = []

    with get_db() as db:
        rows = db.execute("""
            SELECT * FROM product_batches
            ORDER BY expiry_date ASC
        """).fetchall()

    for row in rows:
        product = dict(row)
        expiry = date.fromisoformat(product["expiry_date"])
        days_left, status = calculate_status(expiry)

        product["days_left"] = days_left
        product["status"] = status
        product["display_expiry"] = expiry.strftime("%d %b %Y")

        products.append(product)

    return products


@app.route("/")
def dashboard():
    products = get_products()

    alerts = [
        p for p in products if p["status"] != "Safe"
    ]

    summary = {
        "total": len(products),
        "expired": sum(p["status"] == "Expired" for p in products),
        "critical": sum(p["status"] == "Critical" for p in products),
        "upcoming": sum(
            p["status"] in ("Urgent", "Warning", "Upcoming")
            for p in products
        )
    }

    return render_template(
        "index.html",
        products=products,
        alerts=alerts,
        summary=summary,
        today=date.today().strftime("%d %b %Y")
    )


@app.route("/add", methods=["POST"])
def add_product():
    name = request.form.get("product_name", "").strip()
    pack_size = request.form.get("pack_size", "").strip()
    quantity_text = request.form.get("quantity", "").strip()
    expiry_text = request.form.get("expiry_date", "").strip()

    try:
        quantity = int(quantity_text)
        expiry = date.fromisoformat(expiry_text)

        if not name or not pack_size or quantity < 0:
            raise ValueError

        with get_db() as db:
            db.execute("""
                INSERT INTO product_batches
                (product_name, pack_size, quantity, expiry_date)
                VALUES (?, ?, ?, ?)
            """, (name, pack_size, quantity, expiry.isoformat()))

        flash("Product batch added successfully.", "success")

    except (ValueError, TypeError):
        flash("Please enter valid product details and quantity.", "danger")

    return redirect(url_for("dashboard"))


@app.route("/update/<int:batch_id>", methods=["POST"])
def update_quantity(batch_id):
    try:
        quantity = int(request.form.get("quantity", ""))

        if quantity < 0:
            raise ValueError

        with get_db() as db:
            result = db.execute("""
                UPDATE product_batches
                SET quantity = ?
                WHERE id = ?
            """, (quantity, batch_id))

        if result.rowcount:
            flash("Quantity updated successfully.", "success")
        else:
            flash("Product batch not found.", "danger")

    except (ValueError, TypeError):
        flash("Please enter a valid non-negative quantity.", "danger")

    return redirect(url_for("dashboard"))


@app.route("/delete/<int:batch_id>", methods=["POST"])
def delete_product(batch_id):
    with get_db() as db:
        result = db.execute("""
            DELETE FROM product_batches WHERE id = ?
        """, (batch_id,))

    if result.rowcount:
        flash("Product batch deleted.", "success")
    else:
        flash("Product batch not found.", "danger")

    return redirect(url_for("dashboard"))


initialize_database()

if __name__ == "__main__":
    app.run(debug=True)
