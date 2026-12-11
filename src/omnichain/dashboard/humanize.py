"""Turn technical alerts into plain-language cards for the dashboard (English or Hindi)."""

from __future__ import annotations

import re
import sqlite3
from datetime import date

from omnichain import config
from omnichain.services.inventory import forecast_stockout_and_expiry
from omnichain.services.procurement import PENDING, list_drafts
from omnichain.services.shipments import cold_chain_status, shipment_row, timing_status

LEVEL = {
    "en": {"CRITICAL": "Act now", "HIGH": "Handle today", "MEDIUM": "Keep an eye on"},
    "hi": {"CRITICAL": "अभी करें", "HIGH": "आज निपटाएँ", "MEDIUM": "ध्यान रखें"},
}
CITY_HI = {"Nagpur": "नागपुर", "Gurugram": "गुरुग्राम", "Patna": "पटना", "Pune": "पुणे",
           "Hyderabad": "हैदराबाद", "Indore": "इंदौर"}

T = {
    "en": {
        "warm_t": "{p} shipment got too warm",
        "warm": "{qty} units from {sup} ({o} to {d}) reached {peak} °C for {mins} minutes. The safe limit is {max} °C. "
                "Keep it aside when it arrives and raise a claim with the supplier.",
        "blip_t": "{p} had a short temperature blip",
        "blip": "It touched {peak} °C for {mins} minutes on the way. The quality team should check it before it goes on the shelf.",
        "late_t": "{p} shipment is {days} late",
        "late": "{qty} units from {sup} were due on {date}. Ask the transporter for a new arrival time.",
        "low_t": "Running low on {p}",
        "low": "Only {n} left. We like to keep at least {s} as a buffer.",
        "out_t": "{p} will run out on {date}",
        "out": "That's in {days}. The best supplier, {sup}, needs {lead} to deliver.{late} {next}",
        "too_late": " That is sooner than any delivery can arrive.",
        "suggest": "Suggested order: {q} units.",
        "on_order": "{q} units are already on order, arriving {date}. ",
        "more": "Order {q} more.",
        "enough": "No new order needed.",
        "pending": "A purchase order for {q} units is waiting for your approval.",
        "waste_t": "{n} units of {p} will expire before they sell",
        "waste": "They are worth {v} at cost. The clearance plan saves {r}{first}.",
        "w_DISCOUNT": ": start with {pct}% off batch {b} in {c}",
        "w_TRANSFER": ": start by moving {q} from {c} to {to}",
        "w_DONATE": ": start by donating {q} from {c} today",
        "w_SUPPLIER_RETURN": ": ask the supplier to take back {q} from {c}",
        "near_t": "{p} batch expires in {days}",
        "near": "{qty} units in bin {bin} (batch {ref}). Pick these first.",
        "exp_t": "Expired {p} is still on the shelf",
        "exp": "{qty} units in bin {bin} expired on {date}. Remove them.",
        "move_t": "Move {p} from {f} to {to}",
        "move": "{to} has {cover} of stock left while {f} has spare. Send {q} units ({trip}-day truck, arrives {date}){cold}.",
        "cold": "; use a refrigerated truck",
        "day": "day", "days": "days", "less_than_a_day": "less than a day",
    },
    "hi": {
        "warm_t": "{p} की शिपमेंट ज़्यादा गर्म हो गई",
        "warm": "{sup} से आई {qty} यूनिट ({o} से {d}) {mins} मिनट तक {peak} °C पर रहीं। सुरक्षित सीमा {max} °C है। "
                "पहुँचने पर इसे अलग रखें और सप्लायर से क्लेम करें।",
        "blip_t": "{p} में थोड़ी देर तापमान बढ़ा",
        "blip": "रास्ते में {mins} मिनट तक तापमान {peak} °C तक गया। शेल्फ़ पर रखने से पहले क्वालिटी टीम जाँच करे।",
        "late_t": "{p} की शिपमेंट {days} देर से है",
        "late": "{sup} की {qty} यूनिट {date} तक आनी थीं। ट्रांसपोर्टर से नया समय पूछें।",
        "low_t": "{p} का स्टॉक कम है",
        "low": "सिर्फ़ {n} बचे हैं। हम कम से कम {s} बफ़र में रखना चाहते हैं।",
        "out_t": "{p} {date} को ख़त्म हो जाएगा",
        "out": "यानी {days} में। सबसे अच्छे सप्लायर {sup} को डिलीवरी में {lead} लगते हैं।{late} {next}",
        "too_late": " इससे पहले कोई डिलीवरी नहीं पहुँच सकती।",
        "suggest": "सुझाया गया ऑर्डर: {q} यूनिट।",
        "on_order": "{q} यूनिट पहले से ऑर्डर पर हैं, {date} तक आएँगी। ",
        "more": "और {q} ऑर्डर करें।",
        "enough": "नया ऑर्डर ज़रूरी नहीं।",
        "pending": "{q} यूनिट का ख़रीद ऑर्डर आपकी मंज़ूरी का इंतज़ार कर रहा है।",
        "waste_t": "{p} की {n} यूनिट बिकने से पहले एक्सपायर होंगी",
        "waste": "लागत के हिसाब से इनकी क़ीमत {v} है। क्लियरेंस प्लान से {r} बचते हैं{first}।",
        "w_DISCOUNT": ": शुरुआत {c} में बैच {b} पर {pct}% छूट से करें",
        "w_TRANSFER": ": शुरुआत {q} यूनिट {c} से {to} भेजकर करें",
        "w_DONATE": ": आज ही {c} से {q} यूनिट दान करें",
        "w_SUPPLIER_RETURN": ": {c} से {q} यूनिट वापस लेने के लिए सप्लायर से बात करें",
        "near_t": "{p} का बैच {days} में एक्सपायर होगा",
        "near": "बिन {bin} में {qty} यूनिट (बैच {ref})। इन्हें पहले निकालें।",
        "exp_t": "एक्सपायर हुआ {p} अभी भी शेल्फ़ पर है",
        "exp": "बिन {bin} की {qty} यूनिट {date} को एक्सपायर हो गईं। इन्हें हटाएँ।",
        "move_t": "{p}: {f} से {to} भेजें",
        "move": "{to} में सिर्फ़ {cover} का स्टॉक बचा है, जबकि {f} में ज़्यादा है। {q} यूनिट भेजें ({trip} दिन का सफ़र, {date} तक पहुँचेगा){cold}।",
        "cold": "; रेफ्रिजरेटेड ट्रक इस्तेमाल करें",
        "day": "दिन", "days": "दिन", "less_than_a_day": "एक दिन से कम",
    },
}

# Plain-English "what to do" lines from the shipment audit, and their Hindi versions
ACTIONS_HI = [
    (r"^Quarantine this lot on arrival; do not put away to sellable stock\.$", "पहुँचने पर इस लॉट को अलग (क्वारंटीन) रखें; बिक्री वाले स्टॉक में न रखें।"),
    (r"^Raise a quality claim with the supplier using the logger trace\.$", "तापमान के रिकॉर्ड के साथ सप्लायर से क्वालिटी क्लेम करें।"),
    (r"^Exclude it from available inbound and check if a replacement PO is needed\.$", "इसे आने वाले स्टॉक में न गिनें और देखें कि नया ऑर्डर चाहिए या नहीं।"),
    (r"^Hold for QA inspection at receiving before put-away\.$", "शेल्फ़ पर रखने से पहले क्वालिटी जाँच के लिए रोकें।"),
    (r"^No logger data: request the data-logger file from the carrier before receiving\.$", "तापमान का रिकॉर्ड नहीं है: माल लेने से पहले ट्रांसपोर्टर से डेटा-लॉगर फ़ाइल माँगें।"),
    (r"^Shipment is (\d+) day\(s\) overdue: chase the carrier for a new ETA and warn customers whose orders depend on it\.$",
     r"शिपमेंट \1 दिन देर से है: ट्रांसपोर्टर से नया समय पूछें और जिन ग्राहकों के ऑर्डर इस पर निर्भर हैं उन्हें बताएँ।"),
    (r"^Short-shipped by (\d+) units: request a debit note or the balance quantity\.$", r"\1 यूनिट कम आईं: डेबिट नोट या बाक़ी माल माँगें।"),
    (r"^Weather risk on the route: confirm reefer settings and expect possible delay\.$", "रास्ते में मौसम का जोखिम: रीफ़र सेटिंग जाँचें और देरी की संभावना मानें।"),
    (r"^No issues: clear for standard receiving\.$", "कोई समस्या नहीं: सामान्य तरीक़े से माल लें।"),
]
ACTIONS_EN = [(r"^Shipment is 1 day\(s\) overdue", "Shipment is 1 day overdue"), (r"day\(s\)", "days")]


def translate_action(text: str, lang: str) -> str:
    if lang == "hi":
        for pat, rep in ACTIONS_HI:
            if re.match(pat, text):
                return re.sub(pat, rep, text)
        return text
    for pat, rep in ACTIONS_EN:
        text = re.sub(pat, rep, text)
    return text


def _inr(v: float) -> str:
    v = round(v)
    if abs(v) >= 100_000:
        return f"₹{v / 100_000:.2f} lakh"
    s = f"{abs(v):,}"
    if abs(v) >= 1000:  # Indian grouping: 1,23,456
        head, tail = f"{abs(v)}"[:-3], f"{abs(v)}"[-3:]
        head = ",".join([head[max(i - 2, 0):i] for i in range(len(head), 0, -2)][::-1])
        s = f"{head},{tail}"
    return ("-" if v < 0 else "") + "₹" + s


MONTHS_HI = ["जन॰", "फ़र॰", "मार्च", "अप्रैल", "मई", "जून", "जुल॰", "अग॰", "सित॰", "अक्टू॰", "नव॰", "दिस॰"]
DAYS_HI = ["सोम", "मंगल", "बुध", "गुरु", "शुक्र", "शनि", "रवि"]


def nice_date(iso: str | None, lang: str = "en") -> str:
    if not iso:
        return "-"
    d = date.fromisoformat(iso[:10])
    if lang == "hi":
        return f"{DAYS_HI[d.weekday()]}, {d.day} {MONTHS_HI[d.month - 1]}"
    return d.strftime("%a, %d %b").replace(" 0", " ")


def short_name(sku_name: str) -> str:
    """'Organic Greek Yogurt (Case)' -> 'Organic Greek Yogurt'."""
    return sku_name.split(" (")[0]


def city(name: str, lang: str) -> str:
    return CITY_HI.get(name, name) if lang == "hi" else name


def humanize_alerts(conn: sqlite3.Connection, alerts: list[dict], lang: str = "en") -> list[dict]:
    t = T.get(lang, T["en"])
    level = LEVEL.get(lang, LEVEL["en"])

    def days(n: float) -> str:
        if n < 1:
            return t["less_than_a_day"]
        n = int(round(n)) if isinstance(n, float) else n
        return f"{n} {t['day'] if n == 1 else t['days']}"

    def nd(iso):
        return nice_date(iso, lang)

    forecasts: dict[str, dict] = {}
    pending = list_drafts(PENDING)

    def fc(sku_id: str) -> dict:
        if sku_id not in forecasts:
            forecasts[sku_id] = forecast_stockout_and_expiry(conn, sku_id, copy=False)
        return forecasts[sku_id]

    out = []
    for a in alerts:
        typ, ref = a["type"], a["ref"]
        card = {"severity": a["severity"], "level": level[a["severity"]], "type": typ, "ref": ref,
                "title": a["detail"], "text": "", "link": None}
        if typ in ("COLD_CHAIN_EXCURSION", "COLD_CHAIN_BLIP", "SHIPMENT_OVERDUE"):
            row = shipment_row(conn, ref)
            p = short_name(row["sku_name"])
            card["link"] = {"tab": "shipments", "id": ref}
            if typ == "SHIPMENT_OVERDUE":
                tm = timing_status(row)
                card["title"] = t["late_t"].format(p=p, days=days(tm["overdue_days"]))
                card["text"] = t["late"].format(qty=row["qty_ordered"], sup=row["supplier_name"],
                                                date=nd(row["expected_arrival"]))
            else:
                cold = cold_chain_status(conn, row)
                key = "warm" if typ == "COLD_CHAIN_EXCURSION" else "blip"
                card["title"] = t[key + "_t"].format(p=p)
                card["text"] = t[key].format(qty=row["qty_ordered"], sup=row["supplier_name"],
                                             o=city(row["origin_city"], lang), d=city(row["dest_city"], lang),
                                             peak=cold["peak_c"], mins=cold["minutes_outside_range"],
                                             max=f"{cold['allowed_range_c'][1]:g}")
        elif typ in ("BELOW_SAFETY_STOCK", "PROJECTED_STOCKOUT", "PROJECTED_WASTE"):
            f = fc(ref)
            p = short_name(f["sku_name"])
            card["link"] = {"tab": "stock", "id": ref}
            if typ == "BELOW_SAFETY_STOCK":
                card["title"] = t["low_t"].format(p=p)
                card["text"] = t["low"].format(n=f["stock"]["on_hand_usable"], s=f["stock"]["safety_stock"])
            elif typ == "PROJECTED_STOCKOUT":
                pr, r = f["projection"], f["replenishment"]
                sup = r["recommended_supplier"]
                on_order = sum(o["qty"] for o in f["stock"]["on_order"])
                if on_order:
                    first = min(o["arrives"] for o in f["stock"]["on_order"])
                    nxt = t["on_order"].format(q=on_order, date=nd(first)) + (
                        t["more"].format(q=r["suggested_order_qty"]) if r["suggested_order_qty"] else t["enough"])
                else:
                    nxt = t["suggest"].format(q=r["suggested_order_qty"])
                waiting = sum(d["quantity"] for d in pending if d["sku_id"] == ref)
                if waiting:
                    nxt = t["pending"].format(q=waiting)
                card["title"] = t["out_t"].format(p=p, date=nd(pr["stockout_date"]))
                card["text"] = t["out"].format(days=days(pr["days_until_stockout"]), sup=sup["name"],
                                               lead=days(sup["lead_time_days"]),
                                               late=t["too_late"] if r["urgency"] == "CRITICAL" else "", next=nxt)
            else:
                cl = a["clearance"]
                b = cl["first"]
                rec = b["recommended"] or {}
                first = ""
                if rec.get("type") in ("DISCOUNT", "TRANSFER", "DONATE", "SUPPLIER_RETURN"):
                    first = t["w_" + rec["type"]].format(
                        pct=rec.get("discount_pct"), b=b["batch_id"], c=city(b["city"], lang),
                        q=rec.get("units_moved") or rec.get("units") or b["units_at_risk"],
                        to=city(rec.get("to_city", ""), lang))
                card["link"] = {"tab": "clearance", "id": ref}
                card["title"] = t["waste_t"].format(n=cl["units"], p=p)
                card["text"] = t["waste"].format(v=_inr(cl["value"]), r=_inr(cl["recover"]), first=first)
        elif typ in ("NEAR_EXPIRY", "EXPIRED_STOCK"):
            b = conn.execute(
                "SELECT b.*, s.sku_name FROM inventory_batches b JOIN skus s USING (sku_id) WHERE batch_id = ?", (ref,)
            ).fetchone()
            p = short_name(b["sku_name"])
            card["link"] = {"tab": "stock", "id": b["sku_id"]}
            if typ == "NEAR_EXPIRY":
                left = (date.fromisoformat(b["expiry_date"]) - config.today()).days
                card["title"] = t["near_t"].format(p=p, days=days(max(left, 1)) if left >= 1 else t["less_than_a_day"])
                card["text"] = t["near"].format(qty=b["quantity_on_hand"], bin=b["bin_id"], ref=ref)
            else:
                card["title"] = t["exp_t"].format(p=p)
                card["text"] = t["exp"].format(qty=b["quantity_on_hand"], bin=b["bin_id"], date=nd(b["expiry_date"]))
        elif typ == "TRANSFER_SUGGESTED":
            tr = a["transfer"]
            p = short_name(tr["sku_name"])
            card["link"] = {"tab": "stock", "id": ref}
            f_city, to_city = city(tr["from_city"], lang), city(tr["to_city"], lang)
            card["title"] = t["move_t"].format(p=p, f=f_city, to=to_city)
            card["text"] = t["move"].format(to=to_city, f=f_city, cover=days(tr["receiver_cover_days_now"]),
                                            q=tr["qty"], trip=config.HUB_TRANSFER_DAYS, date=nd(tr["arrives"]),
                                            cold=t["cold"] if tr["needs_refrigerated_truck"] else "")
        out.append(card)
    return out
