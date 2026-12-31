
from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
import csv
from pathlib import Path
from contextlib import contextmanager
from datetime import date

app = Flask(__name__)
app.secret_key = "kirana-care-local-secret"

BASE_DIR = Path(__file__).parent
DB_FILE = BASE_DIR / "kirana.db"
CSV_FILE = BASE_DIR / "data.csv"


@contextmanager
def get_db():
    connection = sqlite3.connect(DB_FILE)
    connection.row_factory = sqlite3.Row

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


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

        db.execute("""
            CREATE TABLE IF NOT EXISTS damage_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_name TEXT NOT NULL,
                damaged_quantity INTEGER NOT NULL,
                unusable_quantity INTEGER NOT NULL,
                unit_cost REAL NOT NULL,
                dealer_recovery REAL NOT NULL DEFAULT 0,
                incident_date TEXT NOT NULL,
                notes TEXT DEFAULT ''
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS milk_complaints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                complaint_date TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                resolution TEXT NOT NULL,
                amount REAL NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'Pending',
                notes TEXT DEFAULT ''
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

    with get_db() as db:
        damage_rows = db.execute("""
            SELECT * FROM damage_records ORDER BY incident_date DESC
        """).fetchall()

        milk_rows = db.execute("""
            SELECT * FROM milk_complaints ORDER BY complaint_date DESC
        """).fetchall()

    damage_records = []
    for row in damage_rows:
        item = dict(row)
        item["gross_loss"] = (
            item["unusable_quantity"] * item["unit_cost"]
        )
        item["net_loss"] = (
            item["gross_loss"] - item["dealer_recovery"]
        )
        damage_records.append(item)

    milk_complaints = [dict(row) for row in milk_rows]

    damage_loss = sum(item["net_loss"] for item in damage_records)

    verified_milk_loss = sum(
        item["amount"] for item in milk_complaints
        if item["status"] == "Verified"
    )

    loss_summary = {
        "damage": damage_loss,
        "milk": verified_milk_loss,
        "total": damage_loss + verified_milk_loss
    }

    return render_template(
        "index.html",
        products=products,
        alerts=alerts,
        summary=summary,
        damage_records=damage_records,
        milk_complaints=milk_complaints,
        loss_summary=loss_summary,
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


@app.route("/add-damage", methods=["POST"])
def add_damage():
    try:
        product_name = request.form.get("product_name", "").strip()
        damaged = int(request.form.get("damaged_quantity", ""))
        unusable = int(request.form.get("unusable_quantity", ""))
        unit_cost = float(request.form.get("unit_cost", ""))
        recovery = float(request.form.get("dealer_recovery", "0"))
        incident_date = date.fromisoformat(
            request.form.get("incident_date", "")
        )
        notes = request.form.get("notes", "").strip()

        if (
            not product_name or damaged <= 0 or unusable < 0
            or unusable > damaged or unit_cost < 0 or recovery < 0
        ):
            raise ValueError

        gross_loss = unusable * unit_cost
        if recovery > gross_loss:
            raise ValueError

        with get_db() as db:
            db.execute("""
                INSERT INTO damage_records
                (product_name, damaged_quantity, unusable_quantity,
                 unit_cost, dealer_recovery, incident_date, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                product_name, damaged, unusable, unit_cost,
                recovery, incident_date.isoformat(), notes
            ))

        flash("Damage record saved successfully.", "success")

    except (ValueError, TypeError):
        flash("Please check the damage details and actual costs.", "danger")

    return redirect(url_for("dashboard"))


@app.route("/add-milk-complaint", methods=["POST"])
def add_milk_complaint():
    try:
        complaint_date = date.fromisoformat(
            request.form.get("complaint_date", "")
        )
        quantity = int(request.form.get("quantity", ""))
        resolution = request.form.get("resolution", "")
        amount = float(request.form.get("amount", ""))
        status = request.form.get("status", "Pending")
        notes = request.form.get("notes", "").strip()

        if (
            quantity <= 0 or amount < 0
            or resolution not in ["Refund", "Replacement", "None"]
            or status not in ["Pending", "Verified", "Not Verified"]
        ):
            raise ValueError

        if resolution == "None" and amount != 0:
            raise ValueError

        with get_db() as db:
            db.execute("""
                INSERT INTO milk_complaints
                (complaint_date, quantity, resolution, amount, status, notes)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                complaint_date.isoformat(), quantity, resolution,
                amount, status, notes
            ))

        flash("Milk complaint recorded successfully.", "success")

    except (ValueError, TypeError):
        flash("Please enter valid complaint details.", "danger")

    return redirect(url_for("dashboard"))


@app.route("/delete-damage/<int:record_id>", methods=["POST"])
def delete_damage(record_id):
    with get_db() as db:
        db.execute(
            "DELETE FROM damage_records WHERE id = ?",
            (record_id,)
        )

    flash("Damage record deleted.", "success")
    return redirect(url_for("dashboard"))


@app.route("/delete-milk-complaint/<int:record_id>", methods=["POST"])
def delete_milk_complaint(record_id):
    with get_db() as db:
        db.execute(
            "DELETE FROM milk_complaints WHERE id = ?",
            (record_id,)
        )

    flash("Milk complaint deleted.", "success")
    return redirect(url_for("dashboard"))


initialize_database()

if __name__ == "__main__":
    app.run(debug=True)
