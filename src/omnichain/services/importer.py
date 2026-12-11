"""Bring in a business's own data from Excel (.xlsx) or CSV.

Order to load a new business: hubs -> bins -> products -> suppliers -> prices (who sells what)
-> stock -> sales history. Each kind has a template with example rows, headers are matched
loosely ("Product Code", "SKU", "Item ID" all mean sku_id), and nothing is written until the
person has seen a preview with every problem listed by row. Importing first makes a backup,
then writes everything in one transaction (all rows or none), and is recorded in the activity log.

Rows whose ID already exists are updated; new IDs are added. Sales rows replace the units for
that product and day (and, with a hub column, feed the per-hub forecasts too).
"""

from __future__ import annotations

import base64
import csv
import io
import re
import sqlite3
import zipfile
from datetime import date, datetime, timedelta
from xml.etree import ElementTree as ET

from omnichain.services import OmniChainError
from omnichain.services.activity import log_event

MAX_BYTES = 10 * 1024 * 1024
MAX_ROWS = 200_000

# kind -> columns: (name, type, required, synonyms)
KINDS: dict[str, dict] = {
    "hubs": {"label": "Hubs (warehouses)", "key": ["hub_name"], "cols": [
        ("hub_name", "str", True, ["hub", "warehouse", "warehouse name", "location"]),
        ("city", "str", True, ["town"]),
        ("lat", "float", True, ["latitude"]),
        ("lon", "float", True, ["lng", "long", "longitude"])]},
    "bins": {"label": "Bins (rack places)", "key": ["bin_id"], "cols": [
        ("bin_id", "str", True, ["bin", "location code", "slot"]),
        ("hub_name", "str", True, ["hub", "warehouse"]),
        ("aisle", "int", True, ["row", "gali"]),
        ("rack", "int", True, ["position", "level"]),
        ("is_cold_storage", "bool", False, ["cold", "cold room", "chilled"])]},
    "products": {"label": "Products", "key": ["sku_id"], "cols": [
        ("sku_id", "str", True, ["sku", "product code", "item code", "item id", "product id", "code"]),
        ("sku_name", "str", True, ["name", "product", "product name", "item", "item name", "description"]),
        ("category", "str", False, ["group", "type"]),
        ("storage", "storage", False, ["temperature", "storage type"]),
        ("min_temp_c", "float", False, ["min temp", "min temperature"]),
        ("max_temp_c", "float", False, ["max temp", "max temperature"]),
        ("shelf_life_days", "int", True, ["shelf life", "shelf life days", "expiry days"]),
        ("safety_stock", "int", False, ["buffer", "safety stock", "min stock", "reorder level"])]},
    "suppliers": {"label": "Suppliers", "key": ["supplier_id"], "cols": [
        ("supplier_id", "str", True, ["supplier", "vendor id", "vendor code", "supplier code"]),
        ("name", "str", True, ["supplier name", "vendor", "vendor name"]),
        ("origin_city", "str", True, ["city", "from"]),
        ("lat", "float", True, ["latitude"]),
        ("lon", "float", True, ["lng", "long", "longitude"])]},
    "prices": {"label": "Prices (who sells what)", "key": ["supplier_id", "sku_id"], "cols": [
        ("supplier_id", "str", True, ["supplier", "vendor id", "vendor code"]),
        ("sku_id", "str", True, ["sku", "product code", "item code", "product id"]),
        ("unit_cost_inr", "money", True, ["price", "cost", "unit cost", "rate", "unit price"]),
        ("moq_units", "int", False, ["moq", "minimum order", "min order qty"]),
        ("lead_time_days", "int", True, ["lead time", "delivery days", "lead days"])]},
    "stock": {"label": "Stock on hand", "key": ["batch_id"], "cols": [
        ("batch_id", "str", True, ["batch", "lot", "lot number", "batch no"]),
        ("sku_id", "str", True, ["sku", "product code", "item code", "product id"]),
        ("bin_id", "str", False, ["bin", "location code", "slot"]),
        ("hub_name", "str", False, ["hub", "warehouse"]),
        ("quantity_on_hand", "int", True, ["qty", "quantity", "units", "stock", "on hand"]),
        ("received_date", "date", False, ["received", "receipt date", "grn date"]),
        ("expiry_date", "date", True, ["expiry", "expires", "best before", "exp date"])]},
    "sales": {"label": "Sales history (units per day)", "key": ["sku_id", "sale_date"], "cols": [
        ("sku_id", "str", True, ["sku", "product code", "item code", "product id"]),
        ("sale_date", "date", True, ["date", "day", "invoice date", "bill date"]),
        ("units", "int", True, ["qty", "quantity", "units sold", "sold"]),
        ("hub_name", "str", False, ["hub", "warehouse", "branch"])]},
}
ORDER = ["hubs", "bins", "products", "suppliers", "prices", "stock", "sales"]
EXAMPLES = {
    "hubs": [["Central-Hub", "Nagpur", "21.1458", "79.0882"]],
    "bins": [["CEN-A1-R01", "Central-Hub", "1", "1", "yes"], ["CEN-A3-R01", "Central-Hub", "3", "1", "no"]],
    "products": [["SKU-GHEE-11", "Desi Ghee 1L Tin", "Dairy", "AMBIENT", "", "", "270", "40"],
                 ["SKU-CURD-12", "Curd 400g Cup (Case)", "Dairy", "COLD", "2", "6", "14", "30"]],
    "suppliers": [["SUP-11", "Shree Dairy Pvt Ltd", "Anand", "22.5645", "72.9289"]],
    "prices": [["SUP-11", "SKU-GHEE-11", "5400", "10", "4"]],
    "stock": [["LOT-24-118", "SKU-GHEE-11", "", "Central-Hub", "60", "2026-12-01", "2027-08-28"]],
    "sales": [["SKU-GHEE-11", "2026-12-01", "14", "Central-Hub"], ["SKU-GHEE-11", "2026-12-01", "6", "North-Hub"]],
}


def template_csv(kind: str) -> str:
    if kind not in KINDS:
        raise OmniChainError(f"Unknown kind {kind}.")
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow([c[0] for c in KINDS[kind]["cols"]])
    w.writerows(EXAMPLES[kind])
    return out.getvalue()


# ---------------------------------------------------------------- reading files
def _read_xlsx(data: bytes) -> list[list[str]]:
    """First worksheet of an .xlsx as rows of text (enough for exported tables; no formulas evaluated)."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise OmniChainError("That isn't a valid .xlsx file. In Excel use File, Save As, Excel Workbook or CSV.") from None
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
            shared.append("".join(t.text or "" for t in si.iter("{%s}t" % ns["m"])))
    sheets = sorted(n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n))
    if not sheets:
        raise OmniChainError("No worksheet found in that file.")
    root = ET.fromstring(z.read(sheets[0]))
    rows = []
    for r in root.iter("{%s}row" % ns["m"]):
        cells: dict[int, str] = {}
        for c in r.findall("m:c", ns):
            ref = c.get("r", "")
            col = 0
            for ch in re.match(r"[A-Z]*", ref).group(0):
                col = col * 26 + ord(ch) - 64
            v = c.find("m:v", ns)
            t = c.get("t")
            if t == "s" and v is not None:
                val = shared[int(v.text)]
            elif t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter("{%s}t" % ns["m"]))
            else:
                val = v.text if v is not None and v.text is not None else ""
            cells[max(col - 1, 0)] = val
        if cells:
            row = [""] * (max(cells) + 1)
            for i, v in cells.items():
                row[i] = v
            rows.append(row)
    return rows


def read_table(filename: str, data: bytes) -> list[list[str]]:
    if len(data) > MAX_BYTES:
        raise OmniChainError("That file is over 10 MB. Split it into smaller files.")
    if filename.lower().endswith((".xlsx", ".xlsm")):
        rows = _read_xlsx(data)
    elif filename.lower().endswith(".xls"):
        raise OmniChainError("Old .xls files aren't supported. In Excel use File, Save As, Excel Workbook (.xlsx) or CSV.")
    else:
        text = None
        for enc in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                text = data.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        sample = text[:4096]
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|") if sample.strip() else csv.excel
        rows = list(csv.reader(io.StringIO(text), dialect))
    rows = [r for r in rows if any(str(c).strip() for c in r)]
    if len(rows) < 2:
        raise OmniChainError("The file needs a header row and at least one row of data.")
    if len(rows) > MAX_ROWS + 1:
        raise OmniChainError(f"At most {MAX_ROWS:,} rows per file.")
    return rows


# ---------------------------------------------------------------- understanding columns and values
def _norm(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(h).lower()).strip()


def match_columns(kind: str, header: list[str]) -> tuple[dict[str, int], list[str], list[str]]:
    """Map our column names to positions in the file. Returns (mapping, missing required, ignored headers)."""
    spec = KINDS[kind]["cols"]
    normed = [_norm(h) for h in header]
    mapping: dict[str, int] = {}
    for name, _, _, syn in spec:
        for cand in [name, name.replace("_", " "), *syn]:
            c = _norm(cand)
            if c in normed and normed.index(c) not in mapping.values():
                mapping[name] = normed.index(c)
                break
    missing = [n for n, _, req, _ in spec if req and n not in mapping]
    ignored = [header[i] for i in range(len(header)) if i not in mapping.values() and str(header[i]).strip()]
    return mapping, missing, ignored


def _date(v: str) -> str:
    v = v.strip()
    if re.fullmatch(r"\d{4,6}(\.0+)?", v):              # Excel serial day number
        n = int(float(v))
        if 20000 < n < 80000:
            return (date(1899, 12, 30) + timedelta(days=n)).isoformat()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%d-%b-%Y", "%d %b %Y", "%Y/%m/%d", "%d-%m-%y", "%d/%m/%y"):
        try:
            return datetime.strptime(v, fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError(f"'{v}' isn't a date (use 2026-12-31 or 31/12/2026)")


def _value(kind_type: str, v: str):
    v = (v or "").strip()
    if v == "":
        return None
    if kind_type == "str":
        return v
    if kind_type in ("int", "float", "money"):
        clean = re.sub(r"[₹,\s]|rs\.?|inr", "", v, flags=re.I)
        try:
            n = float(clean)
        except ValueError:
            raise ValueError(f"'{v}' isn't a number") from None
        if kind_type == "int":
            if abs(n - round(n)) > 1e-9:
                raise ValueError(f"'{v}' must be a whole number")
            return int(round(n))
        return n
    if kind_type == "bool":
        if v.lower() in ("1", "yes", "y", "true", "cold", "haan", "हाँ"):
            return 1
        if v.lower() in ("0", "no", "n", "false", "ambient", "nahi", "नहीं"):
            return 0
        raise ValueError(f"'{v}' should be yes or no")
    if kind_type == "storage":
        u = v.upper()
        if u in ("COLD", "CHILLED", "FROZEN", "COLD CHAIN", "REFRIGERATED"):
            return "COLD"
        if u in ("AMBIENT", "DRY", "NORMAL", "ROOM"):
            return "AMBIENT"
        raise ValueError(f"'{v}' should be COLD or AMBIENT")
    if kind_type == "date":
        return _date(v)
    return v


# ---------------------------------------------------------------- checking rows against the database
def _exists(conn, table, col, value) -> bool:
    return conn.execute(f"SELECT 1 FROM {table} WHERE {col} = ?", (value,)).fetchone() is not None


def _check_row(conn, kind: str, r: dict, ctx: dict) -> list[str]:
    errs = []
    if kind == "bins":
        if not _exists(conn, "hubs", "hub_name", r["hub_name"]) and r["hub_name"] not in ctx["new_hubs"]:
            errs.append(f"hub {r['hub_name']} doesn't exist (import hubs first)")
        if (r["aisle"] or 0) < 1 or (r["rack"] or 0) < 1:
            errs.append("aisle and rack start at 1")
    elif kind == "products":
        st = r.get("storage") or "AMBIENT"
        if st == "COLD" and (r.get("min_temp_c") is None or r.get("max_temp_c") is None or r["min_temp_c"] >= r["max_temp_c"]):
            errs.append("cold products need min_temp_c below max_temp_c")
        if (r["shelf_life_days"] or 0) <= 0:
            errs.append("shelf_life_days must be above 0")
        if (r.get("safety_stock") or 0) < 0:
            errs.append("safety_stock can't be negative")
    elif kind in ("hubs", "suppliers"):
        if not (6 <= r["lat"] <= 38 and 68 <= r["lon"] <= 98):
            errs.append("lat/lon is outside India: check the order (lat about 8-37, lon about 68-97)")
    elif kind == "prices":
        if not _exists(conn, "suppliers", "supplier_id", r["supplier_id"]):
            errs.append(f"supplier {r['supplier_id']} doesn't exist (import suppliers first)")
        if not _exists(conn, "skus", "sku_id", r["sku_id"]):
            errs.append(f"product {r['sku_id']} doesn't exist (import products first)")
        if r["unit_cost_inr"] <= 0 or (r.get("moq_units") or 1) <= 0 or r["lead_time_days"] <= 0:
            errs.append("price, MOQ and lead time must be above 0")
    elif kind == "stock":
        sku = conn.execute("SELECT storage FROM skus WHERE sku_id = ?", (r["sku_id"],)).fetchone()
        if sku is None:
            errs.append(f"product {r['sku_id']} doesn't exist (import products first)")
        if not r.get("bin_id") and not r.get("hub_name"):
            errs.append("give a bin_id, or a hub_name to put it in a free bin")
        if r.get("bin_id"):
            w = conn.execute("SELECT is_cold_storage FROM warehouse_bins WHERE bin_id = ?", (r["bin_id"],)).fetchone()
            if w is None:
                errs.append(f"bin {r['bin_id']} doesn't exist")
            elif sku is not None and bool(w[0]) != (sku[0] == "COLD"):
                errs.append(f"bin {r['bin_id']} is {'cold' if w[0] else 'ambient'} but the product is {sku[0].lower()}")
        elif r.get("hub_name") and not _exists(conn, "hubs", "hub_name", r["hub_name"]):
            errs.append(f"hub {r['hub_name']} doesn't exist")
        if r["quantity_on_hand"] < 0:
            errs.append("quantity can't be negative")
        rec = r.get("received_date") or ctx["today"]
        if r["expiry_date"] <= rec:
            errs.append("expiry_date must be after received_date")
    elif kind == "sales":
        if not _exists(conn, "skus", "sku_id", r["sku_id"]):
            errs.append(f"product {r['sku_id']} doesn't exist (import products first)")
        if r["units"] < 0:
            errs.append("units can't be negative")
        if r["sale_date"] > ctx["today"]:
            errs.append("sale_date is in the future")
        if r.get("hub_name") and not _exists(conn, "hubs", "hub_name", r["hub_name"]):
            errs.append(f"hub {r['hub_name']} doesn't exist")
    return errs


def parse(conn: sqlite3.Connection, kind: str, filename: str, data: bytes) -> dict:
    """Read and check a file without changing anything. Returns rows, errors and a preview."""
    from omnichain import config
    if kind not in KINDS:
        raise OmniChainError(f"Choose what the file holds: {', '.join(ORDER)}.")
    rows = read_table(filename, data)
    header, body = rows[0], rows[1:]
    mapping, missing, ignored = match_columns(kind, header)
    if missing:
        raise OmniChainError(f"These columns are missing: {', '.join(missing)}. Download the template to see the headers "
                             f"(found: {', '.join(str(h) for h in header)}).")
    spec = KINDS[kind]["cols"]
    ctx = {"today": config.today().isoformat(), "new_hubs": set()}
    good, errors, seen = [], [], set()
    for n, raw in enumerate(body, start=2):
        rec, problems = {}, []
        for name, typ, req, _ in spec:
            cell = raw[mapping[name]] if name in mapping and mapping[name] < len(raw) else ""
            try:
                rec[name] = _value(typ, str(cell))
            except ValueError as exc:
                problems.append(f"{name}: {exc}")
                rec[name] = None
            if req and rec[name] is None and not any(p.startswith(name) for p in problems):
                problems.append(f"{name} is empty")
        if not problems:
            problems = _check_row(conn, kind, rec, ctx)
        key = tuple(rec.get(k) for k in KINDS[kind]["key"]) + ((rec.get("hub_name"),) if kind == "sales" else ())
        if not problems and key in seen:
            problems = ["duplicate of an earlier row"]
        if problems:
            errors.append({"row": n, "problems": problems})
        else:
            seen.add(key)
            good.append(rec)
            if kind == "hubs":
                ctx["new_hubs"].add(rec["hub_name"])
    existing = 0
    keycols = KINDS[kind]["key"]
    table = {"hubs": "hubs", "bins": "warehouse_bins", "products": "skus", "suppliers": "suppliers",
             "prices": "supplier_catalogue", "stock": "inventory_batches", "sales": "daily_sales"}[kind]
    for r in good[:20000]:
        where = " AND ".join(f"{k} = ?" for k in keycols)
        if conn.execute(f"SELECT 1 FROM {table} WHERE {where}", tuple(r[k] for k in keycols)).fetchone():
            existing += 1
    return {"kind": kind, "label": KINDS[kind]["label"], "columns": [c[0] for c in spec],
            "matched": {k: str(header[v]) for k, v in mapping.items()}, "ignored_columns": ignored,
            "rows": len(body), "valid": len(good), "updates": existing, "new": len(good) - existing,
            "errors": errors[:200], "error_count": len(errors), "preview": good[:8], "_good": good}


# ---------------------------------------------------------------- writing
def _free_bin(conn, hub: str, cold: bool, taken: set) -> str:
    for (b,) in conn.execute(
            """SELECT w.bin_id FROM warehouse_bins w WHERE w.hub_name = ? AND w.is_cold_storage = ?
               AND NOT EXISTS (SELECT 1 FROM inventory_batches i WHERE i.bin_id = w.bin_id AND i.quantity_on_hand > 0)
               ORDER BY w.aisle, w.rack""", (hub, int(cold))):
        if b not in taken:
            return b
    raise OmniChainError(f"No free {'cold-room' if cold else 'ambient'} bin left in {hub}. Import more bins first.")


def apply(conn: sqlite3.Connection, kind: str, filename: str, data: bytes, by: str) -> dict:
    by = (by or "").strip()
    if not by:
        raise OmniChainError("Please enter your name: every import is recorded.")
    p = parse(conn, kind, filename, data)
    if p["error_count"]:
        raise OmniChainError(f"{p['error_count']} row(s) have problems. Fix them (see the preview) and try again.")
    if not p["valid"]:
        raise OmniChainError("Nothing to import.")
    from omnichain.backup import make_backup
    from omnichain import config
    backup = make_backup(f"before importing {p['label'].lower()}", by)["name"]
    rows = p["_good"]
    today = config.today().isoformat()
    try:
        if conn.in_transaction:
            conn.commit()
        conn.execute("BEGIN")
        if kind == "hubs":
            conn.executemany("INSERT INTO hubs VALUES (:hub_name,:city,:lat,:lon) ON CONFLICT(hub_name) DO UPDATE SET "
                             "city=excluded.city, lat=excluded.lat, lon=excluded.lon", rows)
        elif kind == "bins":
            conn.executemany("INSERT INTO warehouse_bins VALUES (:bin_id,:hub_name,:aisle,:rack,:cold) ON CONFLICT(bin_id) DO UPDATE SET "
                             "hub_name=excluded.hub_name, aisle=excluded.aisle, rack=excluded.rack, is_cold_storage=excluded.is_cold_storage",
                             [{**r, "cold": r.get("is_cold_storage") or 0} for r in rows])
        elif kind == "products":
            conn.executemany(
                "INSERT INTO skus VALUES (:sku_id,:sku_name,:category,:storage,:min_temp_c,:max_temp_c,:shelf_life_days,:safety_stock) "
                "ON CONFLICT(sku_id) DO UPDATE SET sku_name=excluded.sku_name, category=excluded.category, storage=excluded.storage, "
                "min_temp_c=excluded.min_temp_c, max_temp_c=excluded.max_temp_c, shelf_life_days=excluded.shelf_life_days, "
                "safety_stock=excluded.safety_stock",
                [{**r, "category": r.get("category") or "General", "storage": r.get("storage") or "AMBIENT",
                  "min_temp_c": r.get("min_temp_c") if (r.get("storage") == "COLD") else None,
                  "max_temp_c": r.get("max_temp_c") if (r.get("storage") == "COLD") else None,
                  "safety_stock": r.get("safety_stock") or 0} for r in rows])
        elif kind == "suppliers":
            conn.executemany("INSERT INTO suppliers VALUES (:supplier_id,:name,:origin_city,:lat,:lon) ON CONFLICT(supplier_id) DO UPDATE SET "
                             "name=excluded.name, origin_city=excluded.origin_city, lat=excluded.lat, lon=excluded.lon", rows)
        elif kind == "prices":
            conn.executemany("INSERT INTO supplier_catalogue VALUES (:supplier_id,:sku_id,:unit_cost_inr,:moq,:lead_time_days) "
                             "ON CONFLICT(supplier_id, sku_id) DO UPDATE SET unit_cost_inr=excluded.unit_cost_inr, "
                             "moq_units=excluded.moq_units, lead_time_days=excluded.lead_time_days",
                             [{**r, "moq": r.get("moq_units") or 1} for r in rows])
        elif kind == "stock":
            taken: set = set()
            out = []
            for r in rows:
                b = r.get("bin_id")
                if not b:
                    cold = conn.execute("SELECT storage FROM skus WHERE sku_id = ?", (r["sku_id"],)).fetchone()[0] == "COLD"
                    b = _free_bin(conn, r["hub_name"], cold, taken)
                taken.add(b)
                out.append({**r, "bin_id": b, "received_date": r.get("received_date") or today})
            conn.executemany("INSERT INTO inventory_batches VALUES (:batch_id,:sku_id,:bin_id,:quantity_on_hand,:received_date,:expiry_date) "
                             "ON CONFLICT(batch_id) DO UPDATE SET sku_id=excluded.sku_id, bin_id=excluded.bin_id, "
                             "quantity_on_hand=excluded.quantity_on_hand, received_date=excluded.received_date, expiry_date=excluded.expiry_date",
                             out)
        elif kind == "sales":
            totals: dict[tuple, int] = {}
            by_hub = [r for r in rows if r.get("hub_name")]
            for r in rows:
                totals[(r["sku_id"], r["sale_date"])] = totals.get((r["sku_id"], r["sale_date"]), 0) + r["units"]
            conn.executemany("INSERT INTO daily_sales VALUES (?,?,?) ON CONFLICT(sku_id, sale_date) DO UPDATE SET units=excluded.units",
                             [(s, d, u) for (s, d), u in totals.items()])
            if by_hub:
                conn.executemany("INSERT INTO hub_daily_sales VALUES (:sku_id,:hub_name,:sale_date,:units) "
                                 "ON CONFLICT(sku_id, hub_name, sale_date) DO UPDATE SET units=excluded.units", by_hub)
        conn.commit()
    except sqlite3.Error as exc:
        conn.rollback()
        raise OmniChainError(f"Nothing was imported: the database refused it ({exc}).") from exc
    summary = f"Imported {p['valid']} {p['label'].lower()} rows from {filename} ({p['new']} new, {p['updates']} updated)"
    log_event(by, "data_imported", summary + f". Backup before import: {backup}", kind)
    out = {k: v for k, v in p.items() if k != "_good"}
    return out | {"imported": p["valid"], "backup": backup, "summary": summary}


def decode_upload(b: dict) -> tuple[str, str, bytes]:
    kind = str(b.get("kind", ""))
    name = str(b.get("filename", "data.csv"))
    try:
        data = base64.b64decode(str(b.get("content_b64", "")), validate=True)
    except (ValueError, TypeError):
        raise OmniChainError("The file couldn't be read. Try again.") from None
    return kind, name, data


def export_csv(conn: sqlite3.Connection, kind: str) -> str:
    """Current data in the same columns as the template, to edit in Excel and import back."""
    q = {"hubs": "SELECT hub_name, city, lat, lon FROM hubs ORDER BY hub_name",
         "bins": "SELECT bin_id, hub_name, aisle, rack, CASE is_cold_storage WHEN 1 THEN 'yes' ELSE 'no' END FROM warehouse_bins ORDER BY bin_id",
         "products": "SELECT sku_id, sku_name, category, storage, min_temp_c, max_temp_c, shelf_life_days, safety_stock FROM skus ORDER BY sku_id",
         "suppliers": "SELECT supplier_id, name, origin_city, lat, lon FROM suppliers ORDER BY supplier_id",
         "prices": "SELECT supplier_id, sku_id, unit_cost_inr, moq_units, lead_time_days FROM supplier_catalogue ORDER BY supplier_id, sku_id",
         "stock": "SELECT b.batch_id, b.sku_id, b.bin_id, w.hub_name, b.quantity_on_hand, b.received_date, b.expiry_date "
                  "FROM inventory_batches b JOIN warehouse_bins w USING (bin_id) WHERE b.quantity_on_hand > 0 ORDER BY b.batch_id",
         "sales": "SELECT h.sku_id, h.sale_date, h.units, h.hub_name FROM hub_daily_sales h ORDER BY h.sale_date, h.sku_id"}
    if kind not in q:
        raise OmniChainError(f"Unknown kind {kind}.")
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow([c[0] for c in KINDS[kind]["cols"]])
    w.writerows(conn.execute(q[kind]).fetchall())
    return out.getvalue()


def data_summary(conn: sqlite3.Connection) -> dict:
    counts = {k: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for k, t in
              (("hubs", "hubs"), ("bins", "warehouse_bins"), ("products", "skus"), ("suppliers", "suppliers"),
               ("prices", "supplier_catalogue"), ("stock", "inventory_batches"), ("sales", "daily_sales"))}
    first, last = conn.execute("SELECT MIN(sale_date), MAX(sale_date) FROM daily_sales").fetchone()
    return {"counts": counts, "sales_from": first, "sales_to": last,
            "kinds": [{"kind": k, "label": KINDS[k]["label"], "columns": [c[0] for c in KINDS[k]["cols"]],
                       "required": [c[0] for c in KINDS[k]["cols"] if c[2]]} for k in ORDER]}
