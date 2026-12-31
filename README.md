# KiranaCare – Kirana Shop Loss Tracker

**KiranaCare** is a simple, local web application built with Flask and SQLite to help a small neighbourhood kirana shop track **upcoming product expiry dates**, **rat-damage losses**, and **customer-reported milk complaints** in one place.

> **Scope note:** KiranaCare is a small loss-tracking tool, **not** a complete inventory, billing, or accounting system. It is designed to sit beside a shop's existing manual notebooks without replacing them.

---

## 1. The Real Problem Observed at Gupta Kirana Store, Mandawali, Delhi

During fieldwork at **Gupta Kirana Store, Mandawali, Delhi** (owner: Suresh Gupta, ~10 years in business; visit date: 31 December 2026), the following real problems were observed and documented in [research.md](research.md) and [fieldwork.md](fieldwork.md):

1. The shop owner is busy serving customers and handling dealer bills, so it is hard to check every product's expiry date regularly.
2. Sometimes a customer notices an expired product before the shop owner does.
3. Rats damage packets and sacks in the shop, and the owner bears the loss. Some items are completely damaged, while only part of other batches becomes unusable.
4. Some customers report that milk curdled after taking it home and heating it, and the shop owner may refund or replace it.
5. These losses are not recorded together, making it hard to see how much money is lost over time.

The shop already runs on a manual notebook system that both the owner and staff understand. During busy hours, only short notes (date, amount, one or two product names) are written, and full details are filled in later. The shopkeeper prefers a simple tool that avoids complicated processes and repeated data entry.

> **Adoption status:** This project was built as a student prototype based on fieldwork observations. The shopkeeper has **not** adopted or started regularly using this application.

---

## 2. Project Demonstration

The following video demonstrates the main features of KiranaCare, including the dashboard, product expiry alerts, product batch management, rat-damage tracking, milk complaint tracking, and monthly loss reports.

**Project Demo Video:** [Watch KiranaCare Demonstration](https://drive.google.com/file/d/1OaqNRszjGcI8O5Ujav4IMAgnIMndghN4/view?usp=sharing)

**Note:** The rat-damage and milk complaint records shown in the video are demonstration data created for testing. They are not actual losses reported by Gupta Kirana Store.

---
## 3. Who the Tool Is Built For

- **Small kirana shop owners** who want a simple, low-effort way to check upcoming expiry dates and see recorded stock losses.
- **Shop staff** who already help track day-to-day issues (such as damaged packets) and report them to the owner.

It intentionally avoids heavy ERP features like GST billing, user accounts, or multi-step workflows that would slow down a busy local shop.

---

## 4. Main Features

All features listed below exist directly in [app.py](app.py) and [templates/index.html](templates/index.html):

### Product Expiry Tracking and Alerts
- Reads all batches from the `product_batches` SQLite table ordered by expiry date.
- Calculates `days_left` relative to today's date (`date.today()`) and assigns a status label:
  - **Expired:** `days_left < 0`
  - **Critical:** `0` to `3` days left
  - **Urgent:** `4` to `7` days left
  - **Warning:** `8` to `15` days left
  - **Upcoming:** `16` to `20` days left
  - **Safe:** more than `20` days left
- Shows summary cards for **Total Product Entries**, **Expired Products**, **Critical Alerts**, and **Upcoming Alerts** (count of `Urgent`, `Warning`, and `Upcoming`).
- Lists every product whose status is not `Safe` in the **Expiry Alerts** table.

### Add, Update, and Delete Product Batches
- **Add** (`POST /add`): Enter product name, pack size, non-negative quantity, and expiry date.
- **Update** (`POST /update/<batch_id>`): Change available quantity inline with validation (`quantity >= 0`).
- **Delete** (`POST /delete/<batch_id>`): Remove incorrect or cleared batches with a browser confirmation prompt.

### Rat-Damage Records and Loss Calculation
- **Add** (`POST /add-damage`): Record product name, damaged quantity, unusable quantity, unit cost (₹), optional dealer recovery (₹), incident date, and optional notes.
- **Validation:** Requires `damaged_quantity > 0`, `0 <= unusable_quantity <= damaged_quantity`, `unit_cost >= 0`, and `0 <= dealer_recovery <= gross_loss`.
- **Automatic calculation:**
  - Gross loss = `unusable_quantity × unit_cost`
  - Net loss = `gross_loss − dealer_recovery`
- **Delete** (`POST /delete-damage/<record_id>`): Remove an entry with confirmation.

### Customer-Reported Milk Complaints with Verification Status
- **Add** (`POST /add-milk-complaint`): Record complaint date, quantity (packs), resolution (`Refund`, `Replacement`, or `None`), actual cost (₹), verification status (`Pending`, `Verified`, or `Not Verified`), and optional notes.
- **Validation:** Requires `quantity > 0`, `amount >= 0`, valid resolution/status values, and `amount == 0` when resolution is `None`.
- A customer complaint is **not** automatically counted as a confirmed product defect. Only complaints marked **Verified** are included in confirmed milk complaint costs; **Pending** and **Not Verified** entries are tracked separately.
- **Delete** (`POST /delete-milk-complaint/<record_id>`): Remove a complaint record with confirmation.

### Monthly Loss Reports and Charts
Located in the **Monthly Reports and Analytics** section (`#monthly-reports`, reachable from the top navbar link):
- **Date filters:** **Current Month** (default), **Previous Month** (handles January-to-December rollover and leap years), and **Custom Start/End Date** range with a **Reset** button. Invalid, missing, or reversed date ranges display a warning banner and fall back safely to the current month.
- **Four summary cards:**
  1. **Rat-Damage Gross Loss** (with net loss after recovery shown below)
  2. **Dealer Recovery** (shown separately; deducted from loss, not counted as a loss)
  3. **Verified Milk Complaint Cost** (with verified complaint count)
  4. **Overall Recorded Loss** (`net_damage_loss + verified_milk_loss`)
- **Excluded complaints note:** Displays `Pending` and `Not Verified` milk complaint counts and amounts separately whenever any exist in the selected range.
- **Charts using Chart.js (via CDN):**
  - **Monthly Total Loss (₹)** — bar chart (shown when at least one month has net loss `> 0`)
  - **Rat-Damage vs Milk Complaint Costs (₹)** — bar chart comparing net rat damage vs verified milk loss (shown when either is `> 0`)
  - **Monthly Loss Trend (₹)** — line chart with total net loss, net rat-damage loss, and verified milk loss (shown only when **at least two months** have records and net loss `> 0`)
  - Shows clear empty-state messages instead of misleading charts when there is no confirmed loss data.
- **Monthly Loss Breakdown table:** Month-by-month figures for damage entries, rat gross loss, dealer recovery, net rat loss, verified milk loss, pending/not-verified complaints, total net loss, and a `Total` footer row.
- An **all-time Recorded Financial Loss Summary** card is also shown above the monthly report section.

---

## 5. Technologies Used

- **Backend:** Python 3.12 (tested on `3.12.9`), Flask (`3.1.3` installed in `venv`)
- **Database:** SQLite (`sqlite3` from Python's standard library), stored locally in `kirana.db`
- **Frontend:** HTML5, Jinja2 templates, Bootstrap 5.3.3 (CDN), custom CSS (`static/style.css`)
- **Charts:** Chart.js 4.4.4 (CDN)
- **Standard-library helpers:** `calendar`, `contextlib.contextmanager`, `csv`, `datetime`, `pathlib`

Connection handling in `app.py` uses a `@contextmanager` wrapper (`get_db()`) that commits on success, rolls back on error, and always closes the SQLite connection.

---

## 6. Project Folder Structure

```text
FireAI/
├── app.py                     # Flask app, SQLite setup, CSV import, CRUD & report logic
├── data.csv                   # 20 real product batches collected from the shop
├── requirements.txt           # Python dependency (Flask)
├── kirana.db                  # Local SQLite database (auto-created; ignored by Git)
├── research.md                # Problem summary and existing-solution research
├── fieldwork.md               # Observations and notes from Gupta Kirana Store
├── README.md                  # Project documentation
├── .gitignore                 # Ignores venv/, __pycache__/, *.pyc, and kirana.db
├── img/
│   ├── fieldwork_shop_exterior.jpg
│   └── fieldwork_shop_interior.jpg
├── static/
│   └── style.css              # Custom styling for cards, charts, empty states, tables
└── templates/
    └── index.html             # Single-page dashboard template and Chart.js script
```

---

## 7. Installation Instructions for Windows

Make sure **Python 3** is installed on your Windows machine, then open PowerShell inside the project folder (`FireAI`):

1. **Create a virtual environment:**
   ```powershell
   python -m venv venv
   ```

2. **Activate the virtual environment:**
   ```powershell
   .\venv\Scripts\Activate.ps1
   ```
   *(If PowerShell blocks script execution, you can either use Command Prompt with `venv\Scripts\activate.bat` or run the virtual environment's Python directly as shown below.)*

3. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

---

## 8. How to Run the Flask Application

With the virtual environment activated:

```powershell
python app.py
```

Or without activating it:

```powershell
.\venv\Scripts\python.exe app.py
```

Then open your browser and go to:

```text
http://127.0.0.1:5000
```

Press `Ctrl + C` in the terminal to stop the server.

---

## 9. How `data.csv` Is Used and Imported into SQLite

When `app.py` starts, `initialize_database()` automatically creates four SQLite tables in `kirana.db` if they do not already exist:

| Table | Purpose |
| --- | --- |
| `product_batches` | Stores `product_name`, `pack_size`, `quantity`, `expiry_date`, and `created_at` |
| `app_settings` | Stores key-value flags (`csv_import_completed`) |
| `damage_records` | Stores rat-damage incidents, unusable quantity, unit cost, dealer recovery, date, and notes |
| `milk_complaints` | Stores milk complaint date, quantity, resolution, actual cost, verification status, and notes |

### One-Time CSV Import
- `data.csv` contains the **20 actual product entries** collected from Gupta Kirana Store (`product_name`, `pack_size`, `quantity`, `expiry_date`). No customer names, phone numbers, or private credit records are included.
- On the first run, `initialize_database()` checks `app_settings` for `csv_import_completed`.
- If that flag is missing and `data.csv` exists with the four required columns, valid rows are inserted into `product_batches` and `csv_import_completed` is set to `'yes'`.
- On later restarts, `data.csv` is **not** re-imported, so edits and deletions made in the app are preserved. (Invalid rows inside the CSV are skipped safely.)
- Because `kirana.db` is listed in `.gitignore`, deleting `kirana.db` and restarting the app will create a fresh database from `data.csv` (and clear any manually added records).

---

## 10. Actual Sample Output (From the Existing Database)

The values below were read directly from the existing `kirana.db` on **31 December 2026** and contain **only real collected product data** (no test records):

### Dashboard Summary (`31 Dec 2026`)
| Metric | Value |
| --- | --- |
| Total Product Entries | `20` |
| Expired Products | `0` |
| Critical Alerts (`0–3` days) | `0` |
| Upcoming Alerts (`4–20` days) | `1` |
| Safe Products (`> 20` days) | `19` |

### Expiry Alerts Shown
| Product | Quantity | Expiry Date | Days Left | Status |
| --- | --- | --- | --- | --- |
| Amul Butter | `8 100 g` | `15 Jan 2027` | `15 days` | `Warning` |

*(The other 19 entries from `data.csv` have expiry dates between `18 Apr 2027` and `10 Jun 2028`, so they appear as `Safe` in Product Batch Management and do not trigger an alert on `31 Dec 2026`.)*

### Recorded Loss Tables in `kirana.db`
- **Rat Damage Records:** `0` entries (`₹0.00`)
- **Milk Customer Complaints:** `0` entries (`₹0.00`)
- **Overall Recorded Loss:** `₹0.00`
- **Monthly Reports:** Displays clear empty-state messages for all three charts and the breakdown table until real damage or milk complaint incidents are entered.

> **Important distinction:** All sample damage records, milk complaints, and multi-month chart checks used during development were run exclusively on **temporary test databases** and were **never** inserted into `kirana.db`. Actual rupee losses at the shop have **not** been recorded in the database.

---

## 11. Screenshots

Fieldwork photographs already present in the repository:
- Shop exterior: [img/fieldwork_shop_exterior.jpg](img/fieldwork_shop_exterior.jpg)
- Shop interior: [img/fieldwork_shop_interior.jpg](img/fieldwork_shop_interior.jpg)

---

## 12. What the Application Gets Wrong / Limitations

Being honest about the current limits of this prototype:

1. **Not a full inventory or accounting tool:** It does not track sales, purchases, dealer payments, profit/loss, GST, or customer credit notebooks.
2. **Damage records do not update batch quantities:** Recording a rat-damaged item in `damage_records` does not automatically subtract stock from `product_batches`.
3. **No edit button for damage or milk records:** Product batch quantities can be edited inline, but damage records and milk complaints can only be deleted and re-added if a mistake is made (for example, changing a milk complaint from `Pending` to `Verified`).
4. **No login or staff/owner permissions:** Anyone opening the local web page can add or delete entries, even though fieldwork showed the owner makes final decisions while staff handle routine entries.
5. **No product-level expiry cost or barcode/photo input:** Expiry alerts track quantity and date only, not unit cost of expiring stock.
6. **Manual data entry required:** Every batch, damage event, and complaint must be typed in, which can still be hard during busy shop hours.
7. **Single-device local Flask app:** Debug mode is disabled by default (enabled only when `FLASK_DEBUG` is explicitly set to `1`, `true`, or `yes`). When the `SECRET_KEY` environment variable is not configured, a random secret key is generated on startup, so sessions may not persist across restarts; configure a persistent `SECRET_KEY` environment variable for stable sessions. It is still intended for local student/development use—not public hosting.
8. **CDN dependency:** Bootstrap 5.3.3 and Chart.js 4.4.4 load from `cdn.jsdelivr.net`, so an internet connection is needed for full styling and chart rendering.
9. **No backups or exports:** There is no CSV/PDF export or automatic database backup button.
10. **Expiry reminders do not guarantee product safety:** Damaged packaging, improper storage, or heat can spoil products before the printed expiry date; the dashboard explicitly reminds users to check physical labels.

---

## 13. Future Improvements

- Add an **edit option** for milk complaints (especially updating `Pending` → `Verified` or `Not Verified` without deleting and re-entering) and damage records.
- Optionally link rat-damage entries to `product_batches` so stock quantities can be reduced automatically when needed.
- Add **owner vs. staff roles** (or simple PIN protection) so routine entries and deletions are controlled.
- Add **CSV / PDF export** and a simple one-click backup for `kirana.db`.
- Bundle Bootstrap and Chart.js locally so the dashboard and charts work completely offline.
- Add unit cost / estimated value at risk for upcoming-expiry batches.
- Support quick search or filtering in the **Product Batch Management** table as the number of entries grows.
- Configure a persistent `SECRET_KEY` environment variable before deployment so user sessions remain stable across application restarts.

---

## 14. Fieldwork Acknowledgement

Thank you to **Suresh Gupta**, owner of **Gupta Kirana Store, Mandawali, Delhi**, and the **shop staff** for generously sharing their time, explaining their manual notebook workflow, and allowing physical observation of the 20 product entries recorded in [data.csv](data.csv) and the shop photographs referenced in [fieldwork.md](fieldwork.md). No customer names, phone numbers, or private credit records were collected.
