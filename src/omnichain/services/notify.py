"""Alerts that reach people by email.

* Daily summary at a time you choose (what needs action, orders waiting, stock to clear).
* Instant email when a NEW "act now" issue appears (each issue is emailed once).

Settings live in data/email.json on this computer only. The password is never sent
back to the browser or written to the activity log. Works with any SMTP server;
for Gmail, turn on 2-step verification and use an App Password.

The dashboard checks once a minute (see dashboard.app). For a computer that is not
always on, Windows Task Scheduler can also run:  python -m omnichain.services.notify --send-digest
"""

from __future__ import annotations

import argparse
import json
import re
import smtplib
import ssl
from datetime import datetime, timedelta
from email.message import EmailMessage
from html import escape

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.activity import log_event

DEFAULTS = {"enabled": False, "host": "", "port": 587, "security": "starttls", "username": "", "password": "",
            "sender": "", "recipients": [], "daily_time": "08:30", "instant_critical": True}
EMAIL_RE = re.compile(r"^[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+$")


def _file():
    return config.home_dir() / "data" / "email.json"


def _state_file():
    return config.home_dir() / "data" / "notify_state.json"


def _read(f, default):
    try:
        return {**default, **json.loads(f.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(default)


def _update_state(**changes):
    from omnichain.safe_io import LOCK
    with LOCK:
        st = _read(_state_file(), {})
        for k, v in changes.items():
            if k == "notified":
                # an issue that comes back after a week is emailed again
                week_ago = (datetime.now().date() - timedelta(days=7)).isoformat()
                st["notified"] = {k: d for k, d in {**(st.get("notified") or {}), **v}.items() if d >= week_ago}
            else:
                st[k] = v
        _write(_state_file(), st)


def _write(f, data):
    from omnichain.safe_io import write_json
    write_json(f, data)


def email_settings(with_password: bool = False) -> dict:
    s = _read(_file(), DEFAULTS)
    st = _read(_state_file(), {"last_digest": None, "last_error": None, "last_sent_at": None})
    out = {k: v for k, v in s.items() if k != "password"}
    out["has_password"] = bool(s.get("password"))
    out.update(last_digest=st.get("last_digest"), last_error=st.get("last_error"), last_sent_at=st.get("last_sent_at"))
    if with_password:
        out["password"] = s.get("password", "")
    return out


def save_email_settings(values: dict, by: str) -> dict:
    by = (by or "").strip()
    if not by:
        raise OmniChainError("Please enter your name: every change is recorded.")
    cur = _read(_file(), DEFAULTS)
    new = dict(cur)
    for k in ("enabled", "instant_critical"):
        if k in values:
            new[k] = bool(values[k])
    for k in ("host", "username", "sender"):
        if k in values:
            new[k] = str(values[k] or "").strip()
    if values.get("password"):            # blank keeps the saved password
        new["password"] = str(values["password"])
    if "security" in values:
        if values["security"] not in ("starttls", "ssl", "none"):
            raise OmniChainError("Security must be STARTTLS, SSL or none.")
        new["security"] = values["security"]
    if "port" in values:
        try:
            new["port"] = int(values["port"])
        except (TypeError, ValueError):
            raise OmniChainError("Port must be a number, usually 587 (STARTTLS) or 465 (SSL).") from None
        if not 1 <= new["port"] <= 65535:
            raise OmniChainError("Port must be between 1 and 65535.")
    if "recipients" in values:
        raw = values["recipients"]
        items = raw if isinstance(raw, list) else re.split(r"[,;\s]+", str(raw))
        new["recipients"] = [r.strip() for r in items if r.strip()]
        bad = [r for r in new["recipients"] if not EMAIL_RE.match(r)]
        if bad:
            raise OmniChainError(f"Not a valid email address: {', '.join(bad)}")
    if "daily_time" in values:
        if not re.match(r"^([01]\d|2[0-3]):[0-5]\d$", str(values["daily_time"])):
            raise OmniChainError("Daily time must look like 08:30.")
        new["daily_time"] = values["daily_time"]
    if new["sender"] and not EMAIL_RE.match(new["sender"]):
        raise OmniChainError("The 'From' address is not a valid email address.")
    if new["enabled"]:
        missing = [n for n, ok in (("mail server", new["host"]), ("From address", new["sender"]),
                                   ("at least one recipient", new["recipients"])) if not ok]
        if missing:
            raise OmniChainError("To turn email on, fill in: " + ", ".join(missing) + ".")
    _write(_file(), new)
    log_event(by, "settings_changed", "Changed email alert settings"
              + (f": on, daily at {new['daily_time']} to {len(new['recipients'])} recipient(s)" if new["enabled"] else ": off"),
              "email")
    return email_settings()


# ---------------------------------------------------------------------------
def build_digest(lang: str = "en") -> tuple[str, str, str]:
    """(subject, plain text, html) for the daily summary."""
    from omnichain.dashboard.humanize import humanize_alerts
    from omnichain.db import connect
    from omnichain.services.alerts import control_tower_snapshot
    from omnichain.services.clearance import clearance_plan
    from omnichain.services.procurement import PENDING, list_drafts
    from omnichain.services.tasks import active
    with connect() as conn:
        snap = control_tower_snapshot(conn)
        cards = humanize_alerts(conn, snap["alerts"], lang)
        clear = clearance_plan(conn)["totals"]
    done = active()
    open_cards = [c for c in cards if f"{c['type']}:{c['ref']}" not in done]
    crit = [c for c in open_cards if c["severity"] == "CRITICAL"]
    high = [c for c in open_cards if c["severity"] == "HIGH"]
    pend = list_drafts(PENDING, details=True)
    day = config.today().strftime("%a %d %b %Y")
    subject = f"OmniChain daily update, {day}: {len(crit)} to act on now, {len(high)} today"
    lines = [f"OmniChain daily update, {day}", ""]
    sections = [("Act now", crit), ("Handle today", high)]
    for title, items in sections:
        lines.append(f"{title} ({len(items)})")
        lines += [f"  - {c['title']}: {c['text']}" for c in items] or ["  - nothing"]
        lines.append("")
    lines.append(f"Purchase orders waiting for approval ({len(pend)})")
    lines += [f"  - {p['quantity']} x {p['sku_name']} from {p['supplier_name']}, Rs {p['total_value_inr']:,.0f}" for p in pend] or ["  - none"]
    if clear["units_at_risk"]:
        lines += ["", f"Expiry: {clear['units_at_risk']} units at risk; the clearance plan saves Rs {clear['recoverable_inr']:,}."]
    lines += ["", "Open the dashboard to act: http://127.0.0.1:8050"]
    text = "\n".join(lines)

    def li(c, color):
        return (f'<tr><td style="width:6px;background:{color}"></td><td style="padding:8px 12px">'
                f'<b>{escape(c["title"])}</b><br><span style="color:#5b6577">{escape(c["text"])}</span></td></tr>')
    html = [f'<div style="font-family:Segoe UI,Arial,sans-serif;max-width:640px;color:#1f2533">'
            f'<h2 style="margin:0 0 4px">OmniChain daily update</h2><div style="color:#7b8394;margin-bottom:16px">{day}</div>']
    for title, items, color in (("Act now", crit, "#d1342b"), ("Handle today", high, "#f59f0a")):
        html.append(f'<h3 style="margin:18px 0 6px">{title} ({len(items)})</h3>')
        html.append('<table style="border-collapse:collapse;width:100%;border:1px solid #e3e6eb">'
                    + ("".join(li(c, color) for c in items) or '<tr><td style="padding:8px 12px;color:#7b8394">Nothing.</td></tr>') + "</table>")
    html.append(f'<h3 style="margin:18px 0 6px">Waiting for approval ({len(pend)})</h3><ul>'
                + ("".join(f"<li>{p['quantity']} × {escape(p['sku_name'])}, {escape(p['supplier_name'])}, ₹{p['total_value_inr']:,.0f}</li>" for p in pend) or "<li>None.</li>")
                + "</ul>")
    if clear["units_at_risk"]:
        html.append(f"<p>Expiry: {clear['units_at_risk']} units at risk; the clearance plan saves ₹{clear['recoverable_inr']:,}.</p>")
    html.append('<p><a href="http://127.0.0.1:8050" style="background:#1868db;color:#fff;padding:8px 14px;border-radius:6px;'
                'text-decoration:none">Open the dashboard</a></p><p style="color:#7b8394;font-size:12px">Sent by OmniChain. '
                'Change or stop these emails on Settings, Email alerts.</p></div>')
    return subject, text, "".join(html)


def send_email(subject: str, text: str, html: str | None = None, to: list[str] | None = None) -> None:
    s = email_settings(with_password=True)
    to = to or s["recipients"]
    if not (s["host"] and s["sender"] and to):
        raise OmniChainError("Email is not set up yet: fill in the mail server, From address and recipients.")
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, s["sender"], ", ".join(to)
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")
    try:
        if s["security"] == "ssl":
            server = smtplib.SMTP_SSL(s["host"], s["port"], timeout=20, context=ssl.create_default_context())
        else:
            server = smtplib.SMTP(s["host"], s["port"], timeout=20)
        with server:
            if s["security"] == "starttls":
                server.starttls(context=ssl.create_default_context())
            if s["username"]:
                server.login(s["username"], s["password"])
            server.send_message(msg)
    except (OSError, smtplib.SMTPException) as exc:
        _update_state(last_error=f"{datetime.now().isoformat(timespec='seconds')}: {exc}")
        log_event("System", "email_failed", f"Email '{subject}' could not be sent: {exc}", "email", ok=False)
        raise OmniChainError(f"The mail server refused or could not be reached: {exc}") from exc
    _update_state(last_error=None, last_sent_at=datetime.now().isoformat(timespec="seconds"))
    log_event("System", "email_sent", f"Emailed '{subject}' to {', '.join(to)}.", "email")


def send_digest(by: str = "System", day: str | None = None) -> str:
    subject, text, html = build_digest()
    send_email(subject, text, html)
    _update_state(last_digest=day or datetime.now().date().isoformat())
    return subject


def send_test(by: str) -> None:
    send_email("OmniChain test email", f"This is a test from OmniChain, sent by {by}. Email alerts are working.",
               f"<p>This is a test from OmniChain, sent by <b>{escape(by)}</b>. Email alerts are working.</p>")


def open_critical_cards(already: dict) -> list[dict]:
    """'Act now' issues nobody has handled or snoozed and that aren't in `already` (key -> date)."""
    from omnichain.dashboard.humanize import humanize_alerts
    from omnichain.db import connect
    from omnichain.services.alerts import control_tower_snapshot
    from omnichain.services.tasks import active
    with connect() as conn:
        snap = control_tower_snapshot(conn)
        crit = [a for a in snap["alerts"] if a["severity"] == "CRITICAL"]
        cards = humanize_alerts(conn, crit, "en") if crit else []
    done = active()
    return [c for c in cards if f"{c['type']}:{c['ref']}" not in already and f"{c['type']}:{c['ref']}" not in done]


def check_and_send(now: datetime | None = None) -> list[str]:
    """Called every minute by the dashboard. Returns what was sent (for tests and logs)."""
    s = email_settings()
    if not s["enabled"]:
        return []
    now = now or datetime.now()
    sent = []
    st = _read(_state_file(), {"last_digest": None, "notified": {}})
    if st.get("last_digest") != now.date().isoformat() and now.strftime("%H:%M") >= s["daily_time"]:
        try:
            sent.append(send_digest(day=now.date().isoformat()))
        except OmniChainError:
            pass
    if s["instant_critical"]:
        st = _read(_state_file(), {"notified": {}})
        new = open_critical_cards(st.get("notified") or {})
        if new:
            subject = f"OmniChain: act now - {new[0]['title']}" + (f" (+{len(new) - 1} more)" if len(new) > 1 else "")
            text = "\n\n".join(f"{c['title']}\n{c['text']}" for c in new) + "\n\nOpen the dashboard: http://127.0.0.1:8050"
            html = "".join(f"<p><b>{escape(c['title'])}</b><br>{escape(c['text'])}</p>" for c in new)
            try:
                send_email(subject, text, html)
                _update_state(notified={f"{c['type']}:{c['ref']}": now.date().isoformat() for c in new})
                sent.append(subject)
            except OmniChainError:
                pass
    return sent


def main() -> None:
    ap = argparse.ArgumentParser(description="Send OmniChain email alerts.")
    ap.add_argument("--send-digest", action="store_true", help="send the daily summary now")
    a = ap.parse_args()
    if a.send_digest:
        print("Sent:", send_digest("command line"))
    else:
        print("Sent:", check_and_send() or "nothing new")


if __name__ == "__main__":
    main()
