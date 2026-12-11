"""People who use the dashboard: sign-in, roles and what each role may do.

Sign-in is off until the first admin account is made (Settings, Users, or
`python -m omnichain.users add`). From then on every page asks who you are, your
name goes on every action automatically, and each role can do only its own job:

    picker    receive trucks, mark picks done, mark issues handled
    sales     + promise orders to customers
    manager   + draft and approve purchase orders up to the director limit,
                transfers, buffers, retrain the forecast
    director  + approve orders above the director limit
    admin     + people, business rules, alerts, data import, backups

Passwords are stored only as salted PBKDF2-SHA256 hashes (200,000 rounds) in
data/users.json. Sessions are signed cookies (HMAC-SHA256 with a random key in
data/secret.key) that expire after 12 hours; deactivating a person ends their
session at once. Five wrong passwords lock the account for 10 minutes.
"""

from __future__ import annotations

import argparse
import base64
import getpass
import hashlib
import hmac
import json
import os
import re
import secrets
import sys
import time
from datetime import datetime

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.activity import log_event

ROLES = ["picker", "sales", "manager", "director", "admin"]
RANK = {r: i for i, r in enumerate(ROLES)}
ROLE_LABELS = {"picker": "Warehouse", "sales": "Sales", "manager": "Manager", "director": "Director", "admin": "Admin"}
SESSION_HOURS = 12
ITERATIONS = 200_000
MAX_FAILS, LOCK_SECONDS = 5, 600
_FAILS: dict[str, list[float]] = {}


def _file():
    return config.home_dir() / "data" / "users.json"


def _secret() -> bytes:
    f = config.home_dir() / "data" / "secret.key"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(secrets.token_hex(32), encoding="utf-8")
    return bytes.fromhex(f.read_text(encoding="utf-8").strip())


def _read() -> list[dict]:
    try:
        return json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _write(users: list[dict]) -> None:
    from omnichain.safe_io import write_json
    write_json(_file(), users)


def enabled() -> bool:
    return any(u.get("active", True) for u in _read())


def _hash(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def _check(password: str, stored: str) -> bool:
    try:
        _, n, salt, dk = stored.split("$")
        got = hashlib.pbkdf2_hmac("sha256", password.encode(), base64.b64decode(salt), int(n))
        return hmac.compare_digest(got, base64.b64decode(dk))
    except (ValueError, TypeError):
        return False


def _public(u: dict) -> dict:
    return {k: u.get(k) for k in ("username", "name", "role", "active", "created", "last_login")} | \
        {"role_label": ROLE_LABELS.get(u.get("role"), u.get("role"))}


def list_users() -> list[dict]:
    return [_public(u) for u in _read()]


def get(username: str) -> dict | None:
    username = (username or "").strip().lower()
    return next((u for u in _read() if u["username"] == username), None)


def _validate_password(pw: str) -> None:
    if len(pw or "") < 8:
        raise OmniChainError("Use a password of at least 8 characters.")
    if pw.lower() in ("password", "12345678", "omnichain", "qwertyui"):
        raise OmniChainError("That password is too easy to guess.")


def add_user(username: str, name: str, role: str, password: str, by: str) -> dict:
    username = (username or "").strip().lower()
    name = (name or "").strip()
    if not re.fullmatch(r"[a-z0-9._-]{3,32}", username):
        raise OmniChainError("Username: 3 to 32 letters, digits, dot, dash or underscore.")
    if len(name) < 2:
        raise OmniChainError("Enter the person's name, as it should appear on actions.")
    if role not in ROLES:
        raise OmniChainError(f"Role must be one of: {', '.join(ROLES)}.")
    _validate_password(password)
    users = _read()
    if any(u["username"] == username for u in users):
        raise OmniChainError(f"The username {username} is taken.")
    if not users and role != "admin":
        raise OmniChainError("The first account must be an admin, so someone can manage the others.")
    u = {"username": username, "name": name, "role": role, "pw": _hash(password), "active": True,
         "created": datetime.now().isoformat(timespec="seconds"), "last_login": None}
    users.append(u)
    _write(users)
    log_event(by or name, "user_added", f"Added {name} ({username}) as {ROLE_LABELS[role]}"
              + (". Sign-in is now required." if len(users) == 1 else ""), username)
    return _public(u)


def update_user(username: str, by: str, role: str | None = None, active: bool | None = None,
                password: str | None = None, name: str | None = None) -> dict:
    users = _read()
    u = next((x for x in users if x["username"] == (username or "").lower()), None)
    if u is None:
        raise OmniChainError(f"No user {username}.")
    changes = []
    if role is not None and role != u["role"]:
        if role not in ROLES:
            raise OmniChainError(f"Role must be one of: {', '.join(ROLES)}.")
        changes.append(f"role {ROLE_LABELS[u['role']]} -> {ROLE_LABELS[role]}")
        u["role"] = role
    if active is not None and active != u.get("active", True):
        changes.append("activated" if active else "deactivated")
        u["active"] = bool(active)
    if name:
        u["name"] = name.strip()
    if password:
        _validate_password(password)
        u["pw"] = _hash(password)
        _FAILS.pop(u["username"], None)   # a reset also lifts a lock-out
        changes.append("password reset")
    if not any(x.get("active", True) and x["role"] == "admin" for x in users):
        raise OmniChainError("Keep at least one active admin, or nobody can manage people any more.")
    _write(users)
    if changes:
        log_event(by, "user_changed", f"{u['name']} ({username}): {', '.join(changes)}", username)
    return _public(u)


def authenticate(username: str, password: str) -> dict:
    key = (username or "").strip().lower()
    now = time.time()
    fails = [t for t in _FAILS.get(key, []) if now - t < LOCK_SECONDS]
    if len(fails) >= MAX_FAILS:
        raise OmniChainError(f"Too many wrong passwords. Try again in {int((LOCK_SECONDS - (now - fails[0])) // 60) + 1} minutes.")
    u = get(key)
    if not u or not u.get("active", True) or not _check(password or "", u["pw"]):
        _FAILS[key] = fails + [now]
        raise OmniChainError("Wrong username or password.")
    _FAILS.pop(key, None)
    users = _read()
    for x in users:
        if x["username"] == key:
            x["last_login"] = datetime.now().isoformat(timespec="seconds")
    _write(users)
    return _public(u)


def change_own_password(username: str, old: str, new: str) -> None:
    u = get(username)
    if not u or not _check(old or "", u["pw"]):
        raise OmniChainError("Your current password is wrong.")
    update_user(username, u["name"], password=new)


# ---------------------------------------------------------------- sessions (signed cookies)
def make_token(username: str) -> str:
    exp = int(time.time()) + SESSION_HOURS * 3600
    payload = f"{username}|{exp}"
    sig = hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}|{sig}"


def read_token(token: str | None) -> dict | None:
    if not token or token.count("|") != 2:
        return None
    username, exp, sig = token.split("|")
    good = hmac.new(_secret(), f"{username}|{exp}".encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, good) or not exp.isdigit() or int(exp) < time.time():
        return None
    u = get(username)
    return _public(u) if u and u.get("active", True) else None


# ---------------------------------------------------------------- what each role may do
# (method, path pattern, lowest role allowed). First match wins; GETs are open to anyone signed in.
RULES = [
    ("POST", r"^/api/users", "admin"),
    ("POST", r"^/api/settings", "admin"),
    ("POST", r"^/api/email", "admin"),
    ("POST", r"^/api/whatsapp", "admin"),
    ("POST", r"^/api/backup", "admin"),
    ("POST", r"^/api/import", "admin"),
    ("POST", r"^/api/purchase-orders/[^/]+/(decision|undo)$", "manager"),
    ("POST", r"^/api/purchase-orders$", "manager"),
    ("POST", r"^/api/sku/[^/]+/buffer$", "manager"),
    ("POST", r"^/api/model/retrain$", "manager"),
    ("POST", r"^/api/promise$", "sales"),
    ("POST", r"^/api/shipments/[^/]+/receive$", "picker"),
    ("POST", r"^/api/warehouse/picked$", "picker"),
    ("POST", r"^/api/handled", "picker"),
    ("POST", r"^/api/orders$", "sales"),
    ("POST", r"^/api/orders/[^/]+/cancel$", "sales"),
    ("POST", r"^/api/orders/[^/]+/dispatch$", "picker"),
    ("POST", r"^/api/returns$", "sales"),
    ("POST", r"^/api/live/keys", "admin"),
    ("POST", r"^/api/live/simulate$", "sales"),
    ("POST", r"^/api/counts$", "picker"),
    ("POST", r"^/api/counts/[^/]+/(line|close)$", "picker"),
    ("POST", r"^/api/counts/[^/]+/decide$", "manager"),
    ("POST", r"^/api/transfers/[^/]+/receive$", "picker"),
    ("POST", r"^/api/writeoffs$", "picker"),
    ("POST", r"^/api/", "manager"),        # anything else that changes data
]


def allowed(role: str, method: str, path: str) -> bool:
    if method in ("GET", "HEAD", "OPTIONS"):
        return True
    for m, pattern, lowest in RULES:
        if m == method and re.match(pattern, path):
            return RANK.get(role, -1) >= RANK[lowest]
    return True


def required_role(method: str, path: str) -> str | None:
    for m, pattern, lowest in RULES:
        if m == method and re.match(pattern, path):
            return lowest
    return None


# ---------------------------------------------------------------- command line (recovery)
def main() -> None:
    ap = argparse.ArgumentParser(description="Manage OmniChain dashboard users.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add", help="add a person")
    a.add_argument("username")
    a.add_argument("--name", required=True)
    a.add_argument("--role", choices=ROLES, default="admin")
    r = sub.add_parser("reset-password", help="set a new password for someone")
    r.add_argument("username")
    sub.add_parser("list", help="list people")
    off = sub.add_parser("turn-off", help="remove all accounts, so the dashboard opens without sign-in again")
    off.add_argument("--yes", action="store_true")
    args = ap.parse_args()
    try:
        if args.cmd == "add":
            pw = getpass.getpass("Password (8+ characters): ")
            print("Added:", add_user(args.username, args.name, args.role, pw, "command line"))
        elif args.cmd == "reset-password":
            pw = getpass.getpass("New password: ")
            update_user(args.username, "command line", password=pw)
            print("Password changed.")
        elif args.cmd == "list":
            for u in list_users():
                print(f"{u['username']:<16}{u['name']:<24}{u['role_label']:<10}{'active' if u['active'] else 'off'}")
        elif args.cmd == "turn-off":
            if not args.yes:
                sys.exit("This removes every account. Run again with --yes to confirm.")
            f = _file()
            if f.exists():
                os.replace(f, f.with_name(f"users-removed-{datetime.now():%Y%m%d-%H%M%S}.json"))
            log_event("command line", "users_off", "Sign-in turned off (accounts file set aside)")
            print("Sign-in is off. The old accounts file was kept next to it.")
    except OmniChainError as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
