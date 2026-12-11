"""WhatsApp alerts: the daily summary and each new 'act now' issue, sent to a list of people.

Two ways to send (pick one on Settings, Alerts):

* Meta WhatsApp Cloud API (for a business): a WhatsApp Business phone number ID and an
  access token from developers.facebook.com. WhatsApp only lets a business start a chat
  with an approved message template; free text works only within 24 hours of the person
  last messaging the business number. So set a template with one {{1}} text slot if you
  have one; otherwise plain text is sent (fine for testing with your own number).
* CallMeBot (free, for personal testing): each person sends "I allow callmebot to send me
  messages" to the CallMeBot number once and gets an API key; enter "phone, apikey" per line.

WhatsApp's official API can't post into normal groups, so each person on the list gets the
message. For a team group, the dashboard's 'Copy as message' buttons open WhatsApp to share.
Tokens and keys stay in data/whatsapp.json on this computer and are never sent back to the browser.
"""

from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.activity import log_event

GRAPH = "https://graph.facebook.com/v21.0"
CALLMEBOT = "https://api.callmebot.com/whatsapp.php"
DEFAULTS = {"enabled": False, "provider": "meta", "phone_number_id": "", "token": "", "template": "", "template_lang": "en",
            "recipients": [], "daily_time": "08:30", "instant_critical": True}
MAX_LEN = 1000   # WhatsApp text and template parameters are kept short


def _file():
    return config.home_dir() / "data" / "whatsapp.json"


def _state_file():
    return config.home_dir() / "data" / "whatsapp_state.json"


def _read(f, default):
    try:
        return {**default, **json.loads(f.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(default)


def _write(f, data):
    from omnichain.safe_io import write_json
    write_json(f, data)


def _update_state(**changes):
    from omnichain.safe_io import LOCK
    with LOCK:
        st = _read(_state_file(), {})
        for k, v in changes.items():
            if k == "notified":
                week_ago = (datetime.now().date() - timedelta(days=7)).isoformat()
                st["notified"] = {a: d for a, d in {**(st.get("notified") or {}), **v}.items() if d >= week_ago}
            else:
                st[k] = v
        _write(_state_file(), st)


def normalize_phone(raw: str) -> str:
    """'98765 43210' -> '+919876543210'; keeps a given country code."""
    digits = re.sub(r"[^\d+]", "", raw or "")
    if digits.startswith("00"):
        digits = "+" + digits[2:]
    if not digits.startswith("+"):
        digits = digits.lstrip("0")
        digits = ("+91" + digits) if len(digits) == 10 else ("+" + digits)
    if not re.fullmatch(r"\+\d{10,15}", digits):
        raise OmniChainError(f"Not a valid phone number: {raw}")
    return digits


def _parse_recipients(raw, provider: str) -> list[dict]:
    lines = raw if isinstance(raw, list) else [ln for ln in re.split(r"[\n;]+", str(raw or "")) if ln.strip()]
    out = []
    for ln in lines:
        if isinstance(ln, dict):
            out.append({"phone": normalize_phone(ln.get("phone", "")), "apikey": str(ln.get("apikey", "")).strip()})
            continue
        if provider == "callmebot":
            parts = [p.strip() for p in str(ln).split(",")]
            if len(parts) > 2:
                raise OmniChainError(f"For CallMeBot write one person per line as 'phone, apikey': {ln}")
            out.append({"phone": normalize_phone(parts[0]), "apikey": parts[1] if len(parts) == 2 else ""})
        else:
            for p in str(ln).split(","):
                if p.strip():
                    out.append({"phone": normalize_phone(p), "apikey": ""})
    return out


def whatsapp_settings(with_secrets: bool = False) -> dict:
    s = _read(_file(), DEFAULTS)
    st = _read(_state_file(), {})
    out = {k: v for k, v in s.items() if k != "token"}
    out["has_token"] = bool(s.get("token"))
    out["recipients"] = [{"phone": r["phone"], "has_key": bool(r.get("apikey"))} for r in s["recipients"]]
    out.update(last_digest=st.get("last_digest"), last_error=st.get("last_error"), last_sent_at=st.get("last_sent_at"))
    if with_secrets:
        out["token"] = s.get("token", "")
        out["recipients"] = s["recipients"]
    return out


def save_whatsapp_settings(values: dict, by: str) -> dict:
    by = (by or "").strip()
    if not by:
        raise OmniChainError("Please enter your name: every change is recorded.")
    cur = _read(_file(), DEFAULTS)
    new = dict(cur)
    if "provider" in values:
        if values["provider"] not in ("meta", "callmebot"):
            raise OmniChainError("Choose Meta WhatsApp Cloud API or CallMeBot.")
        new["provider"] = values["provider"]
    for k in ("enabled", "instant_critical"):
        if k in values:
            new[k] = bool(values[k])
    for k in ("phone_number_id", "template", "template_lang"):
        if k in values:
            new[k] = str(values[k] or "").strip()
    if values.get("token"):
        new["token"] = str(values["token"]).strip()
    if "recipients" in values and values["recipients"] not in (None, ""):
        old = {r["phone"]: r.get("apikey", "") for r in cur["recipients"]}
        parsed = _parse_recipients(values["recipients"], new["provider"])
        for r in parsed:  # a blank key keeps the saved one for that phone
            if not r["apikey"] and old.get(r["phone"]):
                r["apikey"] = old[r["phone"]]
        new["recipients"] = parsed
    elif "recipients" in values:
        new["recipients"] = []
    if "daily_time" in values:
        if not re.match(r"^([01]\d|2[0-3]):[0-5]\d$", str(values["daily_time"])):
            raise OmniChainError("Daily time must look like 08:30.")
        new["daily_time"] = values["daily_time"]
    if new["phone_number_id"] and not new["phone_number_id"].isdigit():
        raise OmniChainError("The phone number ID is the long number from the WhatsApp API setup page, digits only.")
    if new["enabled"]:
        missing = []
        if not new["recipients"]:
            missing.append("at least one phone number")
        if new["provider"] == "meta":
            if not new["phone_number_id"]:
                missing.append("the phone number ID")
            if not new["token"]:
                missing.append("the access token")
        elif any(not r.get("apikey") for r in new["recipients"]):
            missing.append("a CallMeBot API key for every phone")
        if missing:
            raise OmniChainError("To turn WhatsApp on, fill in: " + ", ".join(missing) + ".")
    _write(_file(), new)
    log_event(by, "settings_changed", "Changed WhatsApp alert settings"
              + (f": on via {'Meta Cloud API' if new['provider'] == 'meta' else 'CallMeBot'}, {len(new['recipients'])} phone(s)"
                 if new["enabled"] else ": off"), "whatsapp")
    return whatsapp_settings()


def _post(url: str, data: bytes | None = None, headers: dict | None = None) -> str:
    req = urllib.request.Request(url, data=data, headers=headers or {}, method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=20) as r:  # noqa: S310 - fixed https endpoints
        return r.read().decode("utf-8", "replace")


def send_whatsapp(text: str, to: list[dict] | None = None) -> int:
    s = whatsapp_settings(with_secrets=True)
    to = to or s["recipients"]
    if not to:
        raise OmniChainError("Add at least one phone number first.")
    if os.environ.get("OMNICHAIN_OFFLINE") == "1":
        raise OmniChainError("Offline mode is on (OMNICHAIN_OFFLINE), so nothing can be sent.")
    text = text if len(text) <= MAX_LEN else text[:MAX_LEN - 1] + "…"
    sent, errors = 0, []
    for r in to:
        try:
            if s["provider"] == "callmebot":
                q = urllib.parse.urlencode({"phone": r["phone"].lstrip("+"), "text": text, "apikey": r.get("apikey", "")})
                body = _post(f"{CALLMEBOT}?{q}")
                if "ERROR" in body.upper()[:400] and "MESSAGE QUEUED" not in body.upper():
                    raise OmniChainError(re.sub(r"<[^>]+>", " ", body)[:160].strip())
            else:
                msg = {"messaging_product": "whatsapp", "to": r["phone"].lstrip("+")}
                if s["template"]:
                    msg |= {"type": "template", "template": {"name": s["template"], "language": {"code": s["template_lang"] or "en"},
                            "components": [{"type": "body", "parameters": [{"type": "text", "text": text.replace("\n", " · ")}]}]}}
                else:
                    msg |= {"type": "text", "text": {"body": text}}
                _post(f"{GRAPH}/{s['phone_number_id']}/messages", json.dumps(msg).encode(),
                      {"Authorization": f"Bearer {s['token']}", "Content-Type": "application/json"})
            sent += 1
        except Exception as exc:  # each phone is tried; failures are reported together
            detail = exc.read().decode("utf-8", "replace")[:200] if hasattr(exc, "read") else str(exc)
            errors.append(f"{r['phone']}: {detail}")
    if errors:
        _update_state(last_error=f"{datetime.now().isoformat(timespec='seconds')}: {'; '.join(errors)[:300]}")
        log_event("System", "whatsapp_failed", f"WhatsApp to {len(errors)} phone(s) failed: {'; '.join(errors)[:200]}", "whatsapp", ok=False)
        if not sent:
            raise OmniChainError("WhatsApp refused the message: " + "; ".join(errors)[:300])
    if sent:
        _update_state(last_error=None if not errors else _read(_state_file(), {}).get("last_error"),
                      last_sent_at=datetime.now().isoformat(timespec="seconds"))
        log_event("System", "whatsapp_sent", f"WhatsApp sent to {sent} phone(s): {text.splitlines()[0][:80]}", "whatsapp")
    return sent


def digest_text() -> str:
    from omnichain.services.notify import build_digest
    _, text, _ = build_digest()
    return text.replace("\n\n", "\n")


def send_digest_wa(day: str | None = None) -> str:
    n = send_whatsapp(digest_text())
    _update_state(last_digest=day or datetime.now().date().isoformat())
    return f"daily summary to {n} phone(s)"


def check_and_send(now: datetime | None = None) -> list[str]:
    """Called every minute by the dashboard."""
    s = whatsapp_settings()
    if not s["enabled"]:
        return []
    now = now or datetime.now()
    out = []
    st = _read(_state_file(), {})
    if st.get("last_digest") != now.date().isoformat() and now.strftime("%H:%M") >= s["daily_time"]:
        try:
            out.append(send_digest_wa(day=now.date().isoformat()))
        except OmniChainError:
            pass
    if s["instant_critical"]:
        from omnichain.services.notify import open_critical_cards
        new = open_critical_cards(_read(_state_file(), {}).get("notified") or {})
        if new:
            text = "OmniChain - act now:\n" + "\n".join(f"• {c['title']}: {c['text']}" for c in new)
            try:
                send_whatsapp(text)
                _update_state(notified={f"{c['type']}:{c['ref']}": now.date().isoformat() for c in new})
                out.append(f"{len(new)} urgent issue(s)")
            except OmniChainError:
                pass
    return out
