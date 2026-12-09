"""Google orqali kirish, sessiyalar, foydalanuvchilar bazasi va admin amallari.

Baza: DATABASE_URL berilsa PostgreSQL (Neon/Supabase), aks holda SQLite fayl (faqat sinov uchun).
Obyektivka mazmuni bazaga yozilmaydi — faqat foydalanuvchi ma'lumoti va hisoblagichlar.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import os
import secrets
import sqlite3
import threading
import time
import urllib.parse
import urllib.request

SUPER = (os.environ.get("SUPER_ADMIN_EMAIL") or "").strip().lower()
CLIENT_ID = (os.environ.get("GOOGLE_CLIENT_ID") or "").strip()
DEV = os.environ.get("DEV_LOGIN") == "1"            # faqat kompyuterda sinash uchun
DB_URL = os.environ.get("DATABASE_URL", "")
SQLITE_PATH = os.environ.get("USERS_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "users.sqlite3"))
_SECRET = (os.environ.get("SESSION_SECRET") or secrets.token_hex(32)).encode()
SESSION_DAYS = 14
ACTIVE_SEC = 120
COOKIE = "andoza_sid"
_lock = threading.Lock()
_ready = False


class AuthError(Exception):
    def __init__(self, msg, code=401):
        super().__init__(msg)
        self.code = code


# ---------------------------------------------------------------- baza
def _conn():
    if DB_URL:
        import psycopg  # requirements.txt da bor
        return psycopg.connect(DB_URL, autocommit=True), True
    c = sqlite3.connect(SQLITE_PATH, timeout=10)
    c.row_factory = sqlite3.Row
    return c, False


def _q(sql: str, args=(), one=False, write=False):
    c, pg = _conn()
    try:
        if pg:
            sql = sql.replace("?", "%s")
        cur = c.cursor()
        cur.execute(sql, args)
        rows = None
        if not write:
            cols = [d[0] for d in cur.description]
            rows = [dict(zip(cols, r)) for r in cur.fetchall()]
        if not pg:
            c.commit()
        return (rows[0] if rows else None) if one and rows is not None else rows
    finally:
        c.close()


def init_db():
    global _ready
    with _lock:
        if _ready:
            return
        _q("""CREATE TABLE IF NOT EXISTS users (
              email TEXT PRIMARY KEY, name TEXT, picture TEXT,
              role TEXT DEFAULT 'user', blocked INTEGER DEFAULT 0, approved INTEGER DEFAULT 1,
              created BIGINT, last_login BIGINT, last_seen BIGINT,
              logins INTEGER DEFAULT 0, downloads INTEGER DEFAULT 0)""", write=True)
        _q("CREATE TABLE IF NOT EXISTS settings (k TEXT PRIMARY KEY, v TEXT)", write=True)
        _q("CREATE TABLE IF NOT EXISTS subs (email TEXT PRIMARY KEY, plan TEXT, until BIGINT)", write=True)
        _q("""CREATE TABLE IF NOT EXISTS payments (
              id TEXT PRIMARY KEY, email TEXT, provider TEXT, plan TEXT, days INTEGER,
              amount BIGINT, status TEXT, note TEXT, created BIGINT)""", write=True)
        _q("""CREATE TABLE IF NOT EXISTS requests (
              id TEXT PRIMARY KEY, email TEXT, plan TEXT, days INTEGER, amount BIGINT,
              status TEXT, created BIGINT, done BIGINT)""", write=True)
        _q("""CREATE TABLE IF NOT EXISTS sms_log (
              id TEXT PRIMARY KEY, created BIGINT, sender TEXT, text TEXT, status TEXT, email TEXT, digest TEXT)""", write=True)
        _q("CREATE TABLE IF NOT EXISTS usage (email TEXT, day TEXT, n INTEGER DEFAULT 0, PRIMARY KEY (email, day))", write=True)
        _ready = True


def get_setting(k, default="0"):
    init_db()
    r = _q("SELECT v FROM settings WHERE k=?", (k,), one=True)
    return r["v"] if r else default


def set_setting(k, v):
    init_db()
    if _q("SELECT k FROM settings WHERE k=?", (k,), one=True):
        _q("UPDATE settings SET v=? WHERE k=?", (str(v), k), write=True)
    else:
        _q("INSERT INTO settings (k, v) VALUES (?, ?)", (k, str(v)), write=True)


# ---------------------------------------------------------------- sessiya
def _sign(payload: str) -> str:
    return hmac.new(_SECRET, payload.encode(), hashlib.sha256).hexdigest()


def make_cookie(email: str, secure: bool) -> str:
    exp = int(time.time()) + SESSION_DAYS * 86400
    p = base64.urlsafe_b64encode(json.dumps({"e": email, "x": exp}).encode()).decode()
    val = f"{p}.{_sign(p)}"
    return (f"{COOKIE}={val}; Path=/; HttpOnly; SameSite=Lax; Max-Age={SESSION_DAYS * 86400}"
            + ("; Secure" if secure else ""))


def clear_cookie() -> str:
    return f"{COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0"


def _email_from_cookie(header: str) -> str | None:
    for part in (header or "").split(";"):
        k, _, v = part.strip().partition("=")
        if k == COOKIE and "." in v:
            p, sig = v.rsplit(".", 1)
            if hmac.compare_digest(sig, _sign(p)):
                try:
                    d = json.loads(base64.urlsafe_b64decode(p.encode()))
                except Exception:
                    return None
                if d.get("x", 0) > time.time():
                    return d.get("e")
    return None


def _eff_role(u: dict) -> str:
    if u["email"] == SUPER and SUPER:
        return "super"
    return "admin" if u.get("role") == "admin" else "user"


def _public(u: dict, subs: dict | None = None) -> dict:
    until = (subs.get(u["email"], 0) if subs is not None else _sub_until(u["email"]))
    return {"email": u["email"], "name": u.get("name") or "", "picture": u.get("picture") or "",
            "role": _eff_role(u), "approved": bool(u.get("approved")) or _eff_role(u) != "user",
            "blocked": bool(u.get("blocked")),
            "pro": until > time.time() or _eff_role(u) != "user", "pro_until": until}


def current_user(environ) -> dict | None:
    email = _email_from_cookie(environ.get("HTTP_COOKIE", ""))
    if not email:
        return None
    init_db()
    u = _q("SELECT * FROM users WHERE email=?", (email,), one=True)
    return u


def require_user(environ, need_ok=True) -> dict:
    u = current_user(environ)
    if not u:
        raise AuthError("login", 401)
    if need_ok:
        if u.get("blocked") and _eff_role(u) != "super":
            raise AuthError("blocked", 403)
        if not u.get("approved") and _eff_role(u) == "user":
            raise AuthError("pending", 403)
    return u


def optional_user(environ):
    """Yuklash uchun: kirgan bo'lsa tekshiradi; kirmagan bo'lsa — 'majburiy login' o'chiq bo'lsa mehmon sifatida o'tkazadi."""
    u = current_user(environ)
    if u:
        return require_user(environ)
    if get_setting("require_login") == "1":
        raise AuthError("login", 401)
    return None


def require_admin(environ) -> dict:
    u = require_user(environ, need_ok=False)
    if _eff_role(u) not in ("admin", "super"):
        raise AuthError("forbidden", 403)
    return u


def require_super(environ) -> dict:
    u = require_user(environ, need_ok=False)
    if _eff_role(u) != "super":
        raise AuthError("forbidden", 403)
    return u


# ---------------------------------------------------------------- kirish
def _verify_google(credential: str) -> dict:
    if not CLIENT_ID:
        raise AuthError("Google sozlanmagan (GOOGLE_CLIENT_ID)", 503)
    url = "https://oauth2.googleapis.com/tokeninfo?" + urllib.parse.urlencode({"id_token": credential})
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            d = json.loads(r.read().decode())
    except Exception:
        raise AuthError("Google tokeni tasdiqlanmadi", 401)
    if d.get("aud") != CLIENT_ID or str(d.get("email_verified")) != "true" or not d.get("email"):
        raise AuthError("Google tokeni yaroqsiz", 401)
    if d.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
        raise AuthError("Google tokeni yaroqsiz", 401)
    if int(d.get("exp", 0)) < time.time():
        raise AuthError("Google tokeni eskirgan", 401)
    return {"email": d["email"].lower(), "name": d.get("name", ""), "picture": d.get("picture", "")}


def _verify_access_token(token: str) -> dict:
    if not CLIENT_ID:
        raise AuthError("Google sozlanmagan (GOOGLE_CLIENT_ID)", 503)
    try:
        with urllib.request.urlopen("https://oauth2.googleapis.com/tokeninfo?" + urllib.parse.urlencode({"access_token": token}), timeout=10) as r:
            ti = json.loads(r.read().decode())
        req = urllib.request.Request("https://www.googleapis.com/oauth2/v3/userinfo", headers={"Authorization": "Bearer " + token})
        with urllib.request.urlopen(req, timeout=10) as r:
            ui = json.loads(r.read().decode())
    except Exception:
        raise AuthError("Google tokeni tasdiqlanmadi", 401)
    if CLIENT_ID not in (ti.get("aud"), ti.get("azp")):
        raise AuthError("Google tokeni bu ilova uchun emas", 401)
    if not ui.get("email") or str(ui.get("email_verified")).lower() != "true":
        raise AuthError("Google email tasdiqlanmagan", 401)
    if ti.get("email") and ti["email"].lower() != ui["email"].lower():
        raise AuthError("Google tokeni yaroqsiz", 401)
    return {"email": ui["email"].lower(), "name": ui.get("name", ""), "picture": ui.get("picture", "")}


def login_google_token(token: str) -> dict:
    return _upsert(_verify_access_token(token))


def login_google(credential: str) -> dict:
    return _upsert(_verify_google(credential))


def login_dev(email: str, name: str = "") -> dict:
    if not DEV:
        raise AuthError("topilmadi", 404)
    return _upsert({"email": email.strip().lower(), "name": name or email.split("@")[0], "picture": ""})


def _upsert(info: dict) -> dict:
    init_db()
    now = int(time.time())
    u = _q("SELECT * FROM users WHERE email=?", (info["email"],), one=True)
    if u:
        _q("UPDATE users SET name=?, picture=?, last_login=?, last_seen=?, logins=logins+1 WHERE email=?",
           (info["name"], info["picture"], now, now, info["email"]), write=True)
    else:
        approved = 0 if get_setting("require_approval") == "1" and info["email"] != SUPER else 1
        role = "admin" if info["email"] == SUPER else "user"
        _q("INSERT INTO users (email,name,picture,role,blocked,approved,created,last_login,last_seen,logins,downloads)"
           " VALUES (?,?,?,?,0,?,?,?,?,1,0)",
           (info["email"], info["name"], info["picture"], role, approved, now, now, now), write=True)
    return _q("SELECT * FROM users WHERE email=?", (info["email"],), one=True)


def ping(u: dict):
    _q("UPDATE users SET last_seen=? WHERE email=?", (int(time.time()), u["email"]), write=True)


def count_download(u, n: int = 1):
    if u is None:
        set_setting("guest_downloads", int(get_setting("guest_downloads", "0")) + n)
        return
    _q("UPDATE users SET downloads=downloads+? WHERE email=?", (n, u["email"]), write=True)


# ---------------------------------------------------------------- tarif, limit, obuna
PLANS = {"month": 30, "year": 365}


def _sub_until(email: str) -> int:
    r = _q("SELECT until FROM subs WHERE email=?", (email,), one=True)
    return int(r["until"] or 0) if r else 0


def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(time.time() + 5 * 3600))   # Toshkent kuni


def paywall_on() -> bool:
    return get_setting("paywall") == "1"


def billing_settings() -> dict:
    return {"paywall": paywall_on(),
            "free_daily": int(get_setting("free_daily", "3") or 3),
            "zip_pro": get_setting("zip_pro", "1") == "1",
            "price_month": int(get_setting("price_month", "0") or 0),
            "price_year": int(get_setting("price_year", "0") or 0),
            "pay_note": get_setting("pay_note", ""),
            "pay_card": get_setting("pay_card", ""),
            "pay_contact": get_setting("pay_contact", "")}


def quota_info(u) -> dict:
    """Foydalanuvchi uchun joriy holat (me javobiga qo'shiladi)."""
    b = billing_settings()
    out = {"paywall": b["paywall"], "free_daily": b["free_daily"], "zip_pro": b["zip_pro"],
           "price_month": b["price_month"], "price_year": b["price_year"],
           "pay_note": b["pay_note"], "pay_card": b["pay_card"], "pay_contact": b["pay_contact"], "used": 0}
    out["pending"] = None
    if u:
        r = _q("SELECT n FROM usage WHERE email=? AND day=?", (u["email"], _today()), one=True)
        out["used"] = int(r["n"]) if r else 0
        pr = _q("SELECT id,plan,days,amount,created FROM requests WHERE email=? AND status='pending'", (u["email"],), one=True)
        out["pending"] = pr
    return out


def _is_pro(u) -> bool:
    return _eff_role(u) != "user" or _sub_until(u["email"]) > time.time()


def check_quota(u, n: int = 1, zip_mode: bool = False):
    """Yuklashdan oldin. Pullik rejim o'chiq bo'lsa — hech narsa cheklanmaydi."""
    if not paywall_on():
        return
    if u is None:
        raise AuthError("login", 401)          # limitni hisoblash uchun kirish kerak
    if _is_pro(u):
        return
    b = billing_settings()
    if zip_mode and b["zip_pro"]:
        raise AuthError("pro", 402)
    used = quota_info(u)["used"]
    if used + n > b["free_daily"]:
        raise AuthError("limit", 402)


def record_usage(u, n: int = 1):
    if u is None:
        return
    d = _today()
    if _q("SELECT n FROM usage WHERE email=? AND day=?", (u["email"], d), one=True):
        _q("UPDATE usage SET n=n+? WHERE email=? AND day=?", (n, u["email"], d), write=True)
    else:
        _q("INSERT INTO usage (email, day, n) VALUES (?,?,?)", (u["email"], d, n), write=True)


def grant_sub(actor: dict, email: str, days: int, amount: int = 0, note: str = ""):
    """Qo'lda obuna berish (yoki days<=0 bo'lsa bekor qilish). Hamma admin qila oladi, hammasi payments'da qayd etiladi."""
    if _eff_role(actor) != "super":
        raise AuthError("Obunani faqat super admin beradi", 403)
    _grant(actor["email"], email, days, amount, note)


def _grant(by: str, email: str, days: int, amount: int = 0, note: str = ""):
    email = (email or "").strip().lower()
    if not _q("SELECT email FROM users WHERE email=?", (email,), one=True):
        raise AuthError("Foydalanuvchi topilmadi", 404)
    now = int(time.time())
    days = int(days)
    if days > 3660 or days < -1:
        raise AuthError("Kun soni noto'g'ri", 400)
    cur = _sub_until(email)
    if days <= 0:
        new = 0
    else:
        new = max(now, cur) + days * 86400
    if _q("SELECT email FROM subs WHERE email=?", (email,), one=True):
        _q("UPDATE subs SET plan=?, until=? WHERE email=?", ("pro", new, email), write=True)
    else:
        _q("INSERT INTO subs (email, plan, until) VALUES (?,?,?)", (email, "pro", new), write=True)
    _q("INSERT INTO payments (id,email,provider,plan,days,amount,status,note,created) VALUES (?,?,?,?,?,?,?,?,?)",
       (secrets.token_hex(8), email, "manual", "pro", days, max(0, int(amount or 0)),
        "paid" if days > 0 else "revoked", f"{by}: {note}"[:200], now), write=True)


def create_request(u: dict, plan: str) -> dict:
    """Karta orqali to'lov uchun so'rov: har so'rovga takrorlanmas summa (narx + 1..99 so'm)."""
    if plan not in PLANS:
        raise AuthError("Tarif noto'g'ri", 400)
    b = billing_settings()
    base = b["price_month"] if plan == "month" else b["price_year"]
    if not base:
        raise AuthError("Narx hali belgilanmagan", 400)
    old = _q("SELECT id,plan,days,amount,created FROM requests WHERE email=? AND status='pending'", (u["email"],), one=True)
    if old and old["plan"] == plan:
        return old
    if old:
        _q("UPDATE requests SET status='cancelled', done=? WHERE id=?", (int(time.time()), old["id"]), write=True)
    used = {int(r["amount"]) for r in (_q("SELECT amount FROM requests WHERE status='pending'") or [])}
    free = [k for k in range(1, 100) if base + k not in used]
    if not free:
        raise AuthError("Hozir band, birozdan keyin urinib ko'ring", 503)
    amount = base + secrets.choice(free)
    rid = secrets.token_hex(6)
    now = int(time.time())
    _q("INSERT INTO requests (id,email,plan,days,amount,status,created,done) VALUES (?,?,?,?,?,'pending',?,0)",
       (rid, u["email"], plan, PLANS[plan], amount, now), write=True)
    return {"id": rid, "plan": plan, "days": PLANS[plan], "amount": amount, "created": now}


def pending_requests() -> list:
    return _q("""SELECT r.id, r.email, r.plan, r.days, r.amount, r.created, u.name AS name
                 FROM requests r LEFT JOIN users u ON u.email = r.email
                 WHERE r.status='pending' ORDER BY r.created""") or []


def act_request(actor: dict, rid: str, action: str):
    if _eff_role(actor) != "super":
        raise AuthError("Faqat super admin", 403)
    r = _q("SELECT * FROM requests WHERE id=?", (rid,), one=True)
    if not r or r["status"] != "pending":
        raise AuthError("So'rov topilmadi yoki allaqachon ko'rib chiqilgan", 404)
    if action == "approve":
        _q("UPDATE requests SET status='approved', done=? WHERE id=? AND status='pending'", (int(time.time()), rid), write=True)
        grant_sub(actor, r["email"], int(r["days"]), int(r["amount"]), "karta, so'rov " + rid)
    elif action == "reject":
        _q("UPDATE requests SET status='rejected', done=? WHERE id=?", (int(time.time()), rid), write=True)
    else:
        raise AuthError("Noma'lum amal", 400)


# ---------------------------------------------------------------- SMS orqali avto-tasdiq
_IN_WORDS = ("+", "kirim", "tushdi", "tushum", "o'tkazma", "otkazma", "o‘tkazma", "o`tkazma", "popolnen", "пополнен",
             "перевод", "поступлен", "зачислен", "kelib tushdi", "credit", "received", "p2p", "пополн")
_OUT_WORDS = ("spisanie", "списание", "chiqim", "to'lov amalga", "oplata", "оплата", "pokupka", "покупка", "debit", "yechildi", "снятие", "withdraw")


def sms_key(create: bool = True) -> str:
    k = get_setting("sms_key", "")
    if not k and create:
        k = secrets.token_urlsafe(24)
        set_setting("sms_key", k)
    return k


def sms_key_reset() -> str:
    k = secrets.token_urlsafe(24)
    set_setting("sms_key", k)
    return k


def _amounts_in(text: str) -> set:
    """Matndagi barcha summa ko'rinishidagi sonlar (49 077 / 49,077.00 / 49077)."""
    out = set()
    for m in re.finditer(r"(?<![\d.,])(\d{1,3}(?:[ \u00a0\u202f,.]\d{3})+|\d+)(?:[.,]\d{1,2})?(?![\d])", text or ""):
        raw = re.sub(r"[ \u00a0\u202f,.]", "", m.group(1))
        if raw.isdigit() and 1000 <= int(raw) <= 100000000:
            out.add(int(raw))
    return out


def _log_sms(sender, text, status, email="", digest=""):
    _q("INSERT INTO sms_log (id,created,sender,text,status,email,digest) VALUES (?,?,?,?,?,?,?)",
       (secrets.token_hex(6), int(time.time()), (sender or "")[:40], (text or "")[:300], status, email, digest), write=True)
    old = _q("SELECT id FROM sms_log ORDER BY created DESC") or []
    for r in old[60:]:
        _q("DELETE FROM sms_log WHERE id=?", (r["id"],), write=True)


def handle_sms(key: str, text: str, sender: str = "") -> dict:
    """Telefon (SMS-forwarder) yuboradi. Faqat kalit to'g'ri bo'lsa. Yagona mos so'rov bo'lsa avtomatik tasdiqlanadi."""
    real = sms_key(create=False)
    if not real or not key or not hmac.compare_digest(key, real):
        raise AuthError("forbidden", 403)
    text = (text or "").strip()
    if not text:
        return {"status": "empty"}
    dig = hashlib.sha256(text.encode()).hexdigest()[:16]
    now = int(time.time())
    if _q("SELECT id FROM sms_log WHERE digest=? AND created>?", (dig, now - 600), one=True):
        return {"status": "duplicate"}                      # ilova ikki marta yuborgan bo'lishi mumkin
    low = text.lower()
    if any(w in low for w in _OUT_WORDS) and not any(w in low for w in ("kirim", "tushdi", "popolnen", "пополнен", "поступлен", "перевод на карту")):
        _log_sms(sender, text, "outgoing", digest=dig)
        return {"status": "outgoing"}
    if not any(w in low for w in _IN_WORDS):
        _log_sms(sender, text, "unrecognized", digest=dig)
        return {"status": "unrecognized"}
    nums = _amounts_in(text)
    pend = _q("SELECT * FROM requests WHERE status='pending' AND created>?", (now - 72 * 3600,)) or []
    hit = [r for r in pend if int(r["amount"]) in nums]
    if len(hit) != 1:
        _log_sms(sender, text, "nomatch" if not hit else "multi", digest=dig)
        return {"status": "nomatch" if not hit else "multi"}
    r = hit[0]
    _q("UPDATE requests SET status='approved', done=? WHERE id=? AND status='pending'", (now, r["id"]), write=True)
    _grant("sms-avto", r["email"], int(r["days"]), int(r["amount"]), "SMS, so'rov " + r["id"])
    _log_sms(sender, text, "auto", r["email"], dig)
    return {"status": "auto"}


def sms_log_list(limit: int = 30) -> list:
    return _q("SELECT created, sender, text, status, email FROM sms_log ORDER BY created DESC LIMIT ?", (int(limit),)) or []


def list_payments(limit: int = 100) -> list:
    return _q("SELECT id,email,provider,plan,days,amount,status,note,created FROM payments ORDER BY created DESC LIMIT ?", (int(limit),)) or []


def revenue_stats() -> dict:
    now = int(time.time())
    rows = _q("SELECT amount, created FROM payments WHERE status='paid'") or []
    subs = _q("SELECT until FROM subs") or []
    return {"pro_now": sum(1 for r in subs if (r["until"] or 0) > now),
            "paid_total": sum(int(r["amount"] or 0) for r in rows),
            "paid_30d": sum(int(r["amount"] or 0) for r in rows if now - (r["created"] or 0) < 30 * 86400)}


def set_billing(**kw):
    if kw.get("sms_reset"):
        sms_key_reset()
    ints = ("free_daily", "price_month", "price_year")
    for k in ints:
        if k in kw:
            v = int(kw[k])
            if v < 0 or v > 100000000:
                raise AuthError("Qiymat noto'g'ri", 400)
            set_setting(k, v)
    for k in ("paywall", "zip_pro"):
        if k in kw:
            set_setting(k, "1" if kw[k] else "0")
    if "pay_card" in kw:
        set_setting("pay_card", re.sub(r"[^0-9 ]", "", str(kw["pay_card"]))[:25].strip())
    for k, mx in (("pay_note", 600), ("pay_contact", 120)):
        if k in kw:
            set_setting(k, str(kw[k])[:mx])


# ---------------------------------------------------------------- admin
def list_users(actor: dict) -> dict:
    """Super admin hammani ko'radi; oddiy admin faqat oddiy foydalanuvchilarni (adminlarni emas)."""
    init_db()
    now = int(time.time())
    is_super = _eff_role(actor) == "super"
    rows = _q("SELECT * FROM users ORDER BY last_seen DESC")
    if not is_super:
        rows = [u for u in rows if _eff_role(u) == "user"]
    subs = {r["email"]: int(r["until"] or 0) for r in (_q("SELECT email, until FROM subs") or [])}
    users = []
    for u in rows:
        p = _public(u, subs)
        p.update({"created": u["created"], "last_login": u["last_login"], "last_seen": u["last_seen"],
                  "logins": u["logins"], "downloads": u["downloads"],
                  "active": bool(u["last_seen"] and now - u["last_seen"] <= ACTIVE_SEC)})
        users.append(p)
    return {"users": users,
            "stats": {"total": len(users), "active": sum(1 for x in users if x["active"]),
                      "today": sum(1 for x in users if x["last_login"] and now - x["last_login"] < 86400),
                      "downloads": sum(x["downloads"] or 0 for x in users),
                      "pending": sum(1 for x in users if not x["approved"]),
                      "blocked": sum(1 for x in users if x["blocked"]),
                      "guests": int(get_setting("guest_downloads", "0"))},
            "settings": {"require_approval": get_setting("require_approval") == "1",
                         "require_login": get_setting("require_login") == "1"},
            "billing": billing_settings(), "revenue": revenue_stats(),
            "requests": pending_requests() if is_super else [],
            "sms": ({"key": sms_key(), "log": sms_log_list()} if is_super else None),
            "payments": list_payments(50) if is_super else [],
            "viewer": "super" if is_super else "admin"}


def admin_action(actor: dict, email: str, action: str):
    email = (email or "").strip().lower()
    t = _q("SELECT * FROM users WHERE email=?", (email,), one=True)
    if not t:
        raise AuthError("Foydalanuvchi topilmadi", 404)
    actor_role, target_role = _eff_role(actor), _eff_role(t)
    if target_role == "super":
        raise AuthError("Super adminni o'zgartirib bo'lmaydi", 403)
    if action in ("make_admin", "remove_admin"):
        if actor_role != "super":
            raise AuthError("Faqat super admin adminlarni boshqaradi", 403)
        _q("UPDATE users SET role=? WHERE email=?", ("admin" if action == "make_admin" else "user", email), write=True)
        return
    if target_role == "admin" and actor_role != "super":
        raise AuthError("Adminni faqat super admin o'zgartira oladi", 403)
    if action == "delete" and actor_role != "super":
        raise AuthError("O'chirishni faqat super admin qiladi", 403)
    if action == "block":
        _q("UPDATE users SET blocked=1 WHERE email=?", (email,), write=True)
    elif action == "unblock":
        _q("UPDATE users SET blocked=0 WHERE email=?", (email,), write=True)
    elif action == "approve":
        _q("UPDATE users SET approved=1 WHERE email=?", (email,), write=True)
    elif action == "delete":
        _q("DELETE FROM users WHERE email=?", (email,), write=True)
    else:
        raise AuthError("Noma'lum amal", 400)


def add_admin_by_email(actor: dict, email: str):
    """Super admin hali kirmagan odamni ham admin qilib qo'yishi mumkin (u Google bilan kirganda admin bo'ladi)."""
    if _eff_role(actor) != "super":
        raise AuthError("Faqat super admin adminlarni boshqaradi", 403)
    email = (email or "").strip().lower()
    if "@" not in email:
        raise AuthError("Email noto'g'ri", 400)
    if not _q("SELECT email FROM users WHERE email=?", (email,), one=True):
        now = int(time.time())
        _q("INSERT INTO users (email,name,picture,role,blocked,approved,created,last_login,last_seen,logins,downloads)"
           " VALUES (?,?,?,?,0,1,?,0,0,0,0)", (email, "", "", "admin", now), write=True)
    else:
        _q("UPDATE users SET role='admin' WHERE email=?", (email,), write=True)
