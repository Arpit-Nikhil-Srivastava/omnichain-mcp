"""Backups, the System health page, and alerts that reach people (email + desktop pop-up data).

Email tests use a fake SMTP server: nothing is really sent."""

from datetime import datetime

import pytest
from starlette.testclient import TestClient

from omnichain import backup
from omnichain.dashboard.app import create_app
from omnichain.db import connect
from omnichain.services import OmniChainError, notify
from omnichain.services.activity import read_events


@pytest.fixture
def client():
    return TestClient(create_app())


# ---------------------------------------------------------------- backups
def test_backup_restores_exactly_what_was_saved():
    from omnichain.services.activity import log_event
    log_event("Ravi", "note", "something worth keeping")
    b = backup.make_backup("test", "Ravi")
    folder = backup.backups_dir() / b["name"]
    assert (folder / "omnichain.db").exists() and (folder / "data" / "activity.jsonl").exists()
    with connect() as conn:
        before = conn.execute("SELECT SUM(quantity_on_hand) FROM inventory_batches").fetchone()[0]
        conn.execute("UPDATE inventory_batches SET quantity_on_hand = 0")
    out = backup.restore(b["name"], "Ravi")
    with connect() as conn:
        assert conn.execute("SELECT SUM(quantity_on_hand) FROM inventory_batches").fetchone()[0] == before
    # the state before restoring was saved too, so the restore itself can be undone
    assert (backup.backups_dir() / out["safety_backup"]).exists()
    kinds = [e["kind"] for e in read_events(20)]
    assert "restore" in kinds and "backup" in kinds


def test_daily_backup_once_a_day_and_keeps_only_the_last_14():
    assert backup.ensure_daily_backup() is not None
    assert backup.ensure_daily_backup() is None          # already done today
    for i in range(20):
        (backup.backups_dir() / f"2026-01-{i + 1:02d}_080000").mkdir()
    backup.prune()
    assert len(backup.list_backups()) == backup.KEEP


def test_restore_unknown_backup_is_refused():
    with pytest.raises(OmniChainError):
        backup.restore("1999-01-01_000000")


def test_back_up_now_button_needs_a_name(client):
    assert client.post("/api/backup", json={"by": ""}).status_code == 400
    r = client.post("/api/backup", json={"by": "Meera"})
    assert r.status_code == 200 and r.json()["size_kb"] > 0


# ---------------------------------------------------------------- health
def test_health_page_reports_every_check(client):
    client.get("/api/overview")
    h = client.get("/api/health").json()
    names = {c["name"]: c for c in h["checks"]}
    assert set(names) == {"database", "model", "backup", "ai", "errors", "email", "disk", "speed"}
    assert names["database"]["status"] == "ok" and "WAL" in names["database"]["detail"]
    assert names["model"]["status"] == "ok"
    assert names["backup"]["status"] == "warn"                 # no backup yet in a fresh test folder
    assert names["email"]["status"] == "info"                  # off by default
    assert any(s["path"] == "/api/overview" for s in h["speed"])
    client.post("/api/backup", json={"by": "Meera"})
    h = client.get("/api/health").json()
    assert next(c for c in h["checks"] if c["name"] == "backup")["status"] == "ok"
    assert h["backups"]


def test_health_counts_recent_errors(client, monkeypatch):
    import omnichain.dashboard.app as app_mod
    monkeypatch.setattr(app_mod, "list_drafts", lambda *a, **k: 1 / 0)
    c = TestClient(create_app(), raise_server_exceptions=False)
    assert c.get("/api/purchase-orders").status_code == 500
    errors = next(x for x in c.get("/api/health").json()["checks"] if x["name"] == "errors")
    assert errors["status"] == "warn" and "1 error" in errors["detail"]


# ---------------------------------------------------------------- email
class FakeSMTP:
    sent: list = []
    fail = False

    def __init__(self, host, port, timeout=None, context=None):
        self.host, self.port = host, port

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def starttls(self, context=None):
        pass

    def login(self, u, p):
        if FakeSMTP.fail:
            import smtplib
            raise smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted")
        self.user = (u, p)

    def send_message(self, msg):
        FakeSMTP.sent.append(msg)


@pytest.fixture
def smtp(monkeypatch):
    FakeSMTP.sent, FakeSMTP.fail = [], False
    monkeypatch.setattr(notify.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(notify.smtplib, "SMTP_SSL", FakeSMTP)
    return FakeSMTP


GOOD = {"enabled": True, "host": "smtp.gmail.com", "port": 587, "security": "starttls", "username": "ops@omnichain.in",
        "password": "app-pass-123", "sender": "ops@omnichain.in", "recipients": "meera@omnichain.in, ravi@omnichain.in",
        "daily_time": "08:30", "instant_critical": True}


def test_password_is_never_sent_back_to_the_browser(client):
    r = client.post("/api/email", json={"values": GOOD, "by": "Meera"}).json()
    assert "password" not in r and r["has_password"] is True
    assert "app-pass-123" not in client.get("/api/email").text
    # saving again with a blank password keeps the old one
    client.post("/api/email", json={"values": {**GOOD, "password": ""}, "by": "Meera"})
    assert notify.email_settings(with_password=True)["password"] == "app-pass-123"
    assert not any("app-pass-123" in e["summary"] for e in read_events(50))


@pytest.mark.parametrize("bad,msg", [
    ({"recipients": "meera@omnichain, x"}, "valid email"),
    ({"daily_time": "8.30"}, "08:30"),
    ({"port": "abc"}, "Port"),
    ({"host": ""}, "mail server"),
])
def test_email_settings_are_checked(bad, msg):
    with pytest.raises(OmniChainError, match=msg):
        notify.save_email_settings({**GOOD, **bad}, "Meera")


def test_email_settings_need_a_name():
    with pytest.raises(OmniChainError, match="name"):
        notify.save_email_settings(GOOD, "")


def test_daily_summary_lists_what_needs_action(smtp):
    notify.save_email_settings(GOOD, "Meera")
    notify.send_digest()
    msg = smtp.sent[0]
    assert msg["To"] == "meera@omnichain.in, ravi@omnichain.in"
    assert "to act on now" in msg["Subject"]
    body = msg.get_body(("plain",)).get_content()
    assert "Act now" in body and "Purchase orders waiting for approval" in body
    assert msg.get_body(("html",)) is not None


def test_scheduler_sends_daily_summary_once_after_the_set_time_and_each_critical_issue_once(smtp):
    notify.save_email_settings(GOOD, "Meera")
    assert notify.check_and_send(datetime(2026, 12, 10, 7, 0)) != []      # instant critical emails go out any time
    instant = len(smtp.sent)
    assert instant == 1 and smtp.sent[0]["Subject"].startswith("OmniChain: act now")
    assert notify.check_and_send(datetime(2026, 12, 10, 7, 30)) == []     # same issues are not emailed twice
    sent = notify.check_and_send(datetime(2026, 12, 10, 8, 31))
    assert len(sent) == 1 and "daily update" in sent[0]
    assert notify.check_and_send(datetime(2026, 12, 10, 9, 0)) == []      # one summary a day
    kinds = [e["kind"] for e in read_events(20)]
    assert kinds.count("email_sent") == 2


def test_handled_issue_is_not_emailed(smtp, client):
    notify.save_email_settings({**GOOD, "daily_time": "23:59"}, "Meera")
    crit = [c for c in client.get("/api/overview").json()["cards"] if c["severity"] == "CRITICAL"]
    for c in crit:
        client.post("/api/handled", json={"key": c["key"], "kind": "handled", "by": "Ravi", "title": c["title"]})
    assert notify.check_and_send(datetime(2026, 12, 10, 7, 0)) == []


def test_mail_server_failure_is_shown_not_hidden(smtp, client):
    smtp.fail = True
    client.post("/api/email", json={"values": GOOD, "by": "Meera"})
    r = client.post("/api/email/test", json={"by": "Meera"})
    assert r.status_code == 400 and "refused" in r.json()["error"]
    assert client.get("/api/email").json()["last_error"]
    health = next(c for c in client.get("/api/health").json()["checks"] if c["name"] == "email")
    assert health["status"] == "warn"
    assert any(e["kind"] == "email_failed" for e in read_events(10))


def test_email_off_sends_nothing(smtp):
    assert notify.check_and_send(datetime(2026, 12, 10, 9, 0)) == []
    assert smtp.sent == []


def test_email_preview_page(client):
    r = client.get("/email-preview")
    assert r.status_code == 200 and "OmniChain daily update" in r.text


# ---------------------------------------------------------------- desktop pop-ups
def test_pulse_lists_open_critical_issues_for_desktop_popups(client):
    p = client.get("/api/pulse").json()
    assert p["critical"] and all({"key", "title", "text", "link"} <= set(c) for c in p["critical"])
    first = p["critical"][0]
    client.post("/api/handled", json={"key": first["key"], "kind": "handled", "by": "Ravi", "title": first["title"]})
    assert first["key"] not in {c["key"] for c in client.get("/api/pulse").json()["critical"]}
    assert client.get("/api/pulse?lang=hi").status_code == 200
