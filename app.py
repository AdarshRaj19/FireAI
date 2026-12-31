
from flask import Flask, render_template
import csv
from datetime import date
from pathlib import Path

app = Flask(__name__)

DATA_FILE = Path(__file__).parent / "data.csv"


def get_products():
    products = []
    errors = []

    if not DATA_FILE.exists():
        return [], ["data.csv file was not found."]

    with open(DATA_FILE, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        required_columns = {
            "product_name", "pack_size", "quantity", "expiry_date"
        }

        if not reader.fieldnames or not required_columns.issubset(
            set(reader.fieldnames)
        ):
            return [], [
                "CSV is missing one or more required columns."
            ]

        for row_number, row in enumerate(reader, start=2):
            try:
                name = (row.get("product_name") or "").strip()
                pack_size = (row.get("pack_size") or "").strip()
                quantity = int(row.get("quantity", "").strip())
                expiry = date.fromisoformat(
                    row.get("expiry_date", "").strip()
                )

                if not name or not pack_size or quantity < 0:
                    raise ValueError("Missing product details or invalid quantity.")

                days_left = (expiry - date.today()).days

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

                products.append({
                    "name": name,
                    "pack_size": pack_size,
                    "quantity": quantity,
                    "expiry_date": expiry.strftime("%d %b %Y"),
                    "days_left": days_left,
                    "status": status
                })

            except (ValueError, TypeError, AttributeError) as error:
                errors.append(
                    f"Row {row_number}: Invalid data ({error})"
                )

    products.sort(key=lambda item: item["days_left"])
    return products, errors


@app.route("/")
def dashboard():
    products, errors = get_products()

    alerts = [
        product for product in products
        if product["status"] != "Safe"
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
        errors=errors,
        today=date.today().strftime("%d %b %Y")
    )


if __name__ == "__main__":
    app.run(debug=True)
