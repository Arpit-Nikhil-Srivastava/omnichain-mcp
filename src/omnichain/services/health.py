"""System health: is everything working, and if not, what to do about it."""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timedelta

from omnichain import __version__, config
from omnichain.db import connect


def _check(name: str, status: str, detail: str, fix: str = "") -> dict:
    return {"name": name, "status": status, "detail": detail, "fix": fix}


def system_health(timings: dict[str, list[float]] | None = None, started: float | None = None, lang: str = "en") -> dict:
    from omnichain.backup import backups_dir, list_backups
    from omnichain.cache import stats
    from omnichain.forecasting.predict import load_bundle
    from omnichain.forecasting.train import METRICS_FILE
    from omnichain.services.activity import read_events
    from omnichain.services.notify import email_settings

    hi = lang == "hi"

    def L(en: str, hindi: str) -> str:
        return hindi if hi else en

    checks = []
    # Database
    try:
        with connect() as conn:
            ok = conn.execute("PRAGMA quick_check").fetchone()[0]
            mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
            n = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("skus", "shipments", "inventory_batches", "daily_sales")}
        size = config.db_path().stat().st_size / 1e6
        good = ok == "ok"
        checks.append(_check("database", "ok" if good else "fail",
                             L(f"{'Healthy' if good else ok}. {size:.1f} MB, {mode.upper()} mode, {n['shipments']} shipments, "
                               f"{n['inventory_batches']} batches, {n['daily_sales']:,} daily sales records.",
                               f"{'ठीक है' if good else ok}। {size:.1f} MB, {mode.upper()} मोड, {n['shipments']} शिपमेंट, "
                               f"{n['inventory_batches']} बैच, {n['daily_sales']:,} दैनिक बिक्री रिकॉर्ड।"),
                             "" if good else L("Restore the latest backup: python -m omnichain.backup list",
                                               "आख़िरी बैकअप वापस लाएँ: python -m omnichain.backup list")))
    except Exception as exc:  # report, never crash the health page
        checks.append(_check("database", "fail", L(f"Cannot open the database: {exc}", f"डेटाबेस नहीं खुल रहा: {exc}"),
                             L("Restore the latest backup: python -m omnichain.backup list",
                               "आख़िरी बैकअप वापस लाएँ: python -m omnichain.backup list")))

    # Forecast model
    bundle = load_bundle()
    mf = config.models_dir() / METRICS_FILE
    if bundle is None:
        checks.append(_check("model", "warn", L("Not trained: forecasts use a 28-day average.", "ट्रेन नहीं हुआ: अनुमान 28 दिन के औसत से बन रहे हैं।"),
                             L("Run omnichain-train", "omnichain-train चलाएँ")))
    else:
        through = str(bundle.get("trained_through", "?"))
        age = (config.today() - datetime.fromisoformat(through).date()).days if through != "?" else 0
        m = json.loads(mf.read_text()) if mf.exists() else {}
        imp = m.get("wape_improvement_vs_moving_avg_pct", "?")
        acc = L(f" Backtest: {imp}% better than a 28-day average.", f" बैकटेस्ट: 28 दिन के औसत से {imp}% बेहतर।") if m else ""
        checks.append(_check("model", "ok" if age <= 30 else "warn",
                             L(f"Trained on sales up to {through} ({age} day{'' if age == 1 else 's'} ago).{acc}",
                               f"{through} तक की बिक्री पर ट्रेन ({age} दिन पहले)।{acc}"),
                             "" if age <= 30 else L("Retrain with recent sales: omnichain-train", "नई बिक्री के साथ फिर ट्रेन करें: omnichain-train")))

    # Backups
    bks = list_backups()
    if not bks:
        checks.append(_check("backup", "warn", L("No backup yet.", "अभी कोई बैकअप नहीं।"), L("Press Back up now.", "'अभी बैकअप लें' दबाएँ।")))
    else:
        hours = (datetime.now() - datetime.fromisoformat(bks[0]["at"])).total_seconds() / 3600
        checks.append(_check("backup", "ok" if hours < 30 else "warn",
                             L(f"Last backup {bks[0]['name']} ({bks[0]['size_kb']:,} KB); {len(bks)} kept.",
                               f"आख़िरी बैकअप {bks[0]['name']} ({bks[0]['size_kb']:,} KB); {len(bks)} रखे हैं।"),
                             "" if hours < 30 else L("Press Back up now. The dashboard makes one every day while it runs.",
                                                     "'अभी बैकअप लें' दबाएँ। डैशबोर्ड चलते समय रोज़ एक बनाता है।")))

    # AI assistant (MCP server) activity
    ai = [e for e in read_events(2000) if e["actor"] == "AI assistant"]
    today = datetime.now().date().isoformat()
    if ai:
        n_today = sum(1 for e in ai if e["at"].startswith(today))
        refused = sum(1 for e in ai if not e["ok"] and e["at"].startswith(today))
        what = ai[0]["summary"] if len(ai[0]["summary"]) <= 90 else ai[0]["summary"][:90].rsplit(" ", 1)[0] + "…"
        when = ai[0]["at"].replace("T", " ")[:16]
        checks.append(_check("ai", "ok", L(f"Last action {when}: {what} {n_today} actions today, {refused} refused by guardrails.",
                                           f"आख़िरी काम {when}: {what} आज {n_today} काम, {refused} गार्डरेल ने रोके।")))
    else:
        checks.append(_check("ai", "info", L("The AI assistant hasn't used OmniChain yet.", "AI असिस्टेंट ने अभी OmniChain इस्तेमाल नहीं किया।"),
                             L("Open Claude Desktop and check that omnichain-control-tower is on under + > Connectors.",
                               "Claude Desktop खोलें और देखें कि + > Connectors में omnichain-control-tower चालू है।")))

    # Errors
    ef = config.home_dir() / "data" / "errors.log"
    recent, last_err = 0, ""
    if ef.exists():
        since = datetime.now() - timedelta(hours=24)
        for line in ef.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("--- "):
                try:
                    when = datetime.fromisoformat(line[4:23])
                except ValueError:
                    continue
                if when >= since:
                    recent, last_err = recent + 1, line[4:]
    checks.append(_check("errors", "ok" if recent == 0 else "warn",
                         L("No errors in the last 24 hours.", "पिछले 24 घंटे में कोई एरर नहीं।") if recent == 0
                         else L(f"{recent} error(s) in the last 24 hours; last: {last_err}", f"पिछले 24 घंटे में {recent} एरर; आख़िरी: {last_err}"),
                         "" if recent == 0 else L("Details are in data/errors.log.", "विवरण data/errors.log में है।")))

    # Email
    es = email_settings()
    if not es["enabled"]:
        checks.append(_check("email", "info", L("Email alerts are off.", "ईमेल अलर्ट बंद हैं।"),
                             L("Turn them on in Settings, Email alerts.", "सेटिंग्स, ईमेल अलर्ट में चालू करें।")))
    else:
        sent = es["last_sent_at"].replace("T", " ")[:16] if es["last_sent_at"] else None
        detail = L(f"Daily summary at {es['daily_time']} to {len(es['recipients'])} recipient(s).",
                   f"रोज़ का सारांश {es['daily_time']} पर {len(es['recipients'])} लोगों को।")
        detail += L(f" Last sent {sent}." if sent else " Nothing sent yet.", f" आख़िरी ईमेल {sent}।" if sent else " अभी कुछ नहीं भेजा।")
        if es["last_error"]:
            detail += L(f" Last problem: {es['last_error']}", f" पिछली दिक़्क़त: {es['last_error']}")
        checks.append(_check("email", "warn" if es["last_error"] else "ok", detail,
                             L("Check the mail server settings and press Send test email.", "मेल सर्वर सेटिंग जाँचें और 'टेस्ट ईमेल भेजें' दबाएँ।")
                             if es["last_error"] else ""))

    # WhatsApp
    from omnichain.services.whatsapp import whatsapp_settings
    ws = whatsapp_settings()
    if ws["enabled"]:
        sent = ws["last_sent_at"].replace("T", " ")[:16] if ws["last_sent_at"] else None
        checks.append(_check("whatsapp", "warn" if ws["last_error"] else "ok",
                             L(f"{len(ws['recipients'])} phone(s), daily summary at {ws['daily_time']}."
                               + (f" Last sent {sent}." if sent else " Nothing sent yet.")
                               + (f" Last problem: {ws['last_error']}" if ws["last_error"] else ""),
                               f"{len(ws['recipients'])} फ़ोन, रोज़ का सारांश {ws['daily_time']} पर।"
                               + (f" आख़िरी संदेश {sent}।" if sent else " अभी कुछ नहीं भेजा।")
                               + (f" पिछली दिक़्क़त: {ws['last_error']}" if ws["last_error"] else "")),
                             L("Check the WhatsApp settings and press Send test WhatsApp.", "WhatsApp सेटिंग जाँचें और 'टेस्ट WhatsApp भेजें' दबाएँ।")
                             if ws["last_error"] else ""))

    # Disk
    free_gb = shutil.disk_usage(config.home_dir()).free / 1e9
    checks.append(_check("disk", "ok" if free_gb > 1 else "warn", L(f"{free_gb:.1f} GB free.", f"{free_gb:.1f} GB ख़ाली।"),
                         "" if free_gb > 1 else L("Free up disk space; backups need room.", "डिस्क में जगह बनाएँ; बैकअप को जगह चाहिए।")))

    speed = []
    for path, ms in sorted((timings or {}).items()):
        if ms:
            srt = sorted(ms)
            speed.append({"path": path, "count": len(srt), "p50_ms": round(srt[len(srt) // 2], 1),
                          "p95_ms": round(srt[min(len(srt) - 1, int(len(srt) * 0.95))], 1)})
    worst = max((x["p95_ms"] for x in speed), default=0)
    rate = stats["hits"] / max(stats["hits"] + stats["misses"], 1) * 100
    checks.append(_check("speed", "ok" if worst < 300 else "warn",
                         L(f"Slowest page {worst:.0f} ms (target under 300 ms). {rate:.0f}% of answers came from the cache.",
                           f"सबसे धीमा पेज {worst:.0f} ms (लक्ष्य 300 ms से कम)। {rate:.0f}% जवाब कैश से आए।"),
                         "" if worst < 300 else L("Something is slow; see the table below.", "कुछ धीमा है; नीचे की टेबल देखें।")))
    order = {"fail": 0, "warn": 1, "info": 2, "ok": 3}
    overall = min((c["status"] for c in checks), key=lambda s: order[s])
    return {"overall": "ok" if overall in ("ok", "info") else overall, "checks": checks, "speed": speed,
            "version": __version__, "uptime_min": round((datetime.now().timestamp() - started) / 60) if started else None,
            "backups": bks[:7], "home": str(config.home_dir()), "backups_dir": str(backups_dir())}
