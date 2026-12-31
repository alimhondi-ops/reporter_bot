import os
import asyncio
import smtplib
import json
import random
import time
import logging
import sqlite3
from email.mime.text import MIMEText
from datetime import datetime, timedelta
import pytz
from telethon import TelegramClient, events, Button, errors
from telethon.sessions import StringSession
from telethon.tl import types, functions
from telethon.tl.functions.account import ReportPeerRequest
from telethon.tl.functions.channels import JoinChannelRequest

# ============ CONFIG ============
API_ID = 35194080
API_HASH = "f4cb660f6808cd53af4c68e4c984a7e7"
BOT_TOKEN = "9191566843:AAFdbDrWH2H3z3tTXsjzYLCUTlnJr0EzOlw"
OWNER_IDS = [9188314856, 9150532081]
LOG_CHAT_ID = -1005979843911
SUPPORT_USERNAME = "@ID_MAMAD_KURD"

# ============ DATA DIR (Railway Volume) ============
DATA_DIR = os.environ.get("DATA_DIR", "/data")
os.makedirs(DATA_DIR, exist_ok=True)

DB_FILE = os.path.join(DATA_DIR, "bot_data.db")
INSTA_SESSIONS_DIR = os.path.join(DATA_DIR, "insta_sessions")
os.makedirs(INSTA_SESSIONS_DIR, exist_ok=True)

TEHRAN = pytz.timezone("Asia/Tehran")
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

try:
    from instagrapi import Client as InstaClient
    from instagrapi.exceptions import (
        LoginRequired, ChallengeRequired, TwoFactorRequired,
        BadPassword, PleaseWaitFewMinutes, UserNotFound,
    )
    INSTAGRAPI_OK = True
except ImportError:
    INSTAGRAPI_OK = False

# ============ SQLITE SETUP ============
def get_conn():
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_conn()
    c = conn.cursor()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        lang TEXT DEFAULT 'fa',
        blocked INTEGER DEFAULT 0,
        created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS admins (
        user_id INTEGER PRIMARY KEY,
        expires TEXT,
        activated TEXT
    );
    CREATE TABLE IF NOT EXISTS subscriptions (
        user_id INTEGER PRIMARY KEY,
        active INTEGER DEFAULT 1,
        expires TEXT,
        note TEXT,
        updated_at TEXT
    );
    CREATE TABLE IF NOT EXISTS tg_accounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        owner_id INTEGER,
        phone TEXT,
        session_string TEXT,
        api_id INTEGER,
        api_hash TEXT,
        name TEXT,
        username TEXT,
        tg_user_id TEXT,
        UNIQUE(owner_id, phone)
    );
    CREATE TABLE IF NOT EXISTS insta_accounts (
        username TEXT PRIMARY KEY,
        session_file TEXT,
        source TEXT,
        added_at TEXT
    );
    CREATE TABLE IF NOT EXISTS insta_sessions (
        username TEXT PRIMARY KEY,
        session_content TEXT,
        updated_at TEXT
    );
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT,
        updated_at TEXT
    );
    CREATE TABLE IF NOT EXISTS stats (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        total_reports INTEGER DEFAULT 0,
        total_operations INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS force_channels (
        channel TEXT PRIMARY KEY
    );
    CREATE TABLE IF NOT EXISTS support_tickets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        msg TEXT,
        created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS operation_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        op_type TEXT,
        target TEXT,
        success INTEGER,
        failed INTEGER,
        created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS admin_smtp (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        owner_id INTEGER,
        email TEXT,
        password TEXT,
        active INTEGER DEFAULT 1,
        UNIQUE(owner_id, email)
    );
    CREATE TABLE IF NOT EXISTS admin_recipients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        owner_id INTEGER,
        email TEXT,
        UNIQUE(owner_id, email)
    );
    """)
    try:
        c.execute("INSERT OR IGNORE INTO stats (id, total_reports, total_operations) VALUES (1, 0, 0)")
    except Exception:
        pass
    conn.commit()
    conn.close()

init_db()

# ============ SETTINGS ============
def get_settings(force=False):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT key, value FROM settings")
    d = {r["key"]: r["value"] for r in c.fetchall()}
    conn.close()
    defaults = {
        "report_delay_min": "0.3",
        "report_delay_max": "1.0",
        "support_username": SUPPORT_USERNAME,
        "subscription_required": "true",
    }
    for k, v in defaults.items():
        d.setdefault(k, v)
    return d

def update_setting(key, value):
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
        (key, str(value), datetime.now(TEHRAN).isoformat())
    )
    conn.commit()
    conn.close()
    return True

# ============ USERS ============
def db_add_user(uid):
    conn = get_conn()
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO users (user_id, lang, blocked, created_at) VALUES (?, 'fa', 0, ?)",
              (uid, datetime.now(TEHRAN).isoformat()))
    conn.commit()
    conn.close()

def db_get_lang(uid):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT lang FROM users WHERE user_id = ?", (uid,))
    row = c.fetchone()
    conn.close()
    return row["lang"] if row and row["lang"] else "fa"

def db_set_lang(uid, lang):
    conn = get_conn()
    c = conn.cursor()
    c.execute("UPDATE users SET lang = ? WHERE user_id = ?", (lang, uid))
    conn.commit()
    conn.close()

def db_is_blocked(uid):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT blocked FROM users WHERE user_id = ?", (uid,))
    row = c.fetchone()
    conn.close()
    return bool(row["blocked"]) if row else False

def db_block_user(uid, blocked=True):
    conn = get_conn()
    c = conn.cursor()
    c.execute("UPDATE users SET blocked = ? WHERE user_id = ?", (1 if blocked else 0, uid))
    conn.commit()
    conn.close()

def db_get_users(limit=50):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT user_id FROM users ORDER BY created_at DESC LIMIT ?", (limit,))
    rows = c.fetchall()
    conn.close()
    return [r["user_id"] for r in rows]

def db_count_users():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) as cnt FROM users")
    row = c.fetchone()
    conn.close()
    return row["cnt"] if row else 0

def db_get_all_users():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT user_id FROM users")
    rows = c.fetchall()
    conn.close()
    return [r["user_id"] for r in rows]

def db_get_blocked_users():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT user_id FROM users WHERE blocked = 1")
    rows = c.fetchall()
    conn.close()
    return [r["user_id"] for r in rows]

# ============ ADMINS ============
def db_is_admin(uid):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT expires FROM admins WHERE user_id = ?", (uid,))
    row = c.fetchone()
    conn.close()
    if not row or not row["expires"]:
        return False
    try:
        exp_dt = datetime.fromisoformat(row["expires"])
        if exp_dt.tzinfo is None:
            exp_dt = TEHRAN.localize(exp_dt)
        return exp_dt > datetime.now(TEHRAN)
    except Exception:
        return False

def db_add_admin(uid, expires_dt):
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "INSERT INTO admins (user_id, expires, activated) VALUES (?, ?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET expires=excluded.expires, activated=excluded.activated",
        (uid, expires_dt.isoformat(), datetime.now(TEHRAN).isoformat())
    )
    conn.commit()
    conn.close()

def db_remove_admin(uid):
    conn = get_conn()
    c = conn.cursor()
    c.execute("DELETE FROM admins WHERE user_id = ?", (uid,))
    conn.commit()
    conn.close()

def db_list_admins():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM admins")
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows

def is_owner(uid):
    return uid in OWNER_IDS

def is_authorized(uid):
    return is_owner(uid) or db_is_admin(uid)

# ============ SUBSCRIPTIONS ============
def has_subscription(uid):
    if is_owner(uid):
        return True
    s = get_settings()
    if s.get("subscription_required") != "true":
        return True
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT active, expires FROM subscriptions WHERE user_id = ?", (uid,))
    row = c.fetchone()
    conn.close()
    if not row:
        return False
    if not row["active"]:
        return False
    exp = row["expires"]
    if not exp:
        return True
    try:
        exp_dt = datetime.fromisoformat(exp)
        if exp_dt.tzinfo is None:
            exp_dt = TEHRAN.localize(exp_dt)
        return exp_dt > datetime.now(TEHRAN)
    except Exception:
        return False

def db_set_subscription(uid, active=True, expires=None, note=""):
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "INSERT INTO subscriptions (user_id, active, expires, note, updated_at) VALUES (?, ?, ?, ?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET active=excluded.active, expires=excluded.expires, note=excluded.note, updated_at=excluded.updated_at",
        (uid, 1 if active else 0, expires.isoformat() if isinstance(expires, datetime) else None,
         note, datetime.now(TEHRAN).isoformat())
    )
    conn.commit()
    conn.close()
    return True

def db_list_subscriptions():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM subscriptions ORDER BY updated_at DESC LIMIT 50")
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows

def no_sub_message():
    s = get_settings()
    sup = s.get("support_username", SUPPORT_USERNAME)
    return (
        "⛔ شما اشتراک ندارید!\n\n"
        "برای خرید اشتراک به پشتیبانی پیام بدید:\n"
        f"👤 {sup}\n\n"
        "پس از خرید، مالک اشتراک را برای شما فعال می‌کند."
    )

# ============ TG ACCOUNTS ============
def db_add_tg_account(uid, phone, session_string, api_id, api_hash, name="", username="", tg_user_id=""):
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "INSERT INTO tg_accounts (owner_id, phone, session_string, api_id, api_hash, name, username, tg_user_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
        "ON CONFLICT(owner_id, phone) DO UPDATE SET "
        "session_string=excluded.session_string, api_id=excluded.api_id, api_hash=excluded.api_hash, "
        "name=excluded.name, username=excluded.username, tg_user_id=excluded.tg_user_id",
        (uid, phone, session_string, api_id, api_hash, name, username, tg_user_id)
    )
    conn.commit()
    conn.close()
    logger.info(f"TG account saved: {phone}")

def db_get_tg_accounts(uid):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM tg_accounts WHERE owner_id = ?", (uid,))
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows

def db_remove_tg_account(uid, phone):
    conn = get_conn()
    c = conn.cursor()
    c.execute("DELETE FROM tg_accounts WHERE owner_id = ? AND phone = ?", (uid, phone))
    conn.commit()
    conn.close()

def active_accounts(uid):
    return db_get_tg_accounts(uid)

# ============ STATS ============
def db_get_stats():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM stats WHERE id = 1")
    row = c.fetchone()
    conn.close()
    return dict(row) if row else {"total_reports": 0, "total_operations": 0}

def db_inc_reports(n):
    conn = get_conn()
    c = conn.cursor()
    c.execute("UPDATE stats SET total_reports = total_reports + ? WHERE id = 1", (n,))
    conn.commit()
    conn.close()

def db_inc_operations():
    conn = get_conn()
    c = conn.cursor()
    c.execute("UPDATE stats SET total_operations = total_operations + 1 WHERE id = 1")
    conn.commit()
    conn.close()

def db_reset_stats():
    conn = get_conn()
    c = conn.cursor()
    c.execute("UPDATE stats SET total_reports = 0, total_operations = 0 WHERE id = 1")
    conn.commit()
    conn.close()

# ============ FORCE CHANNELS ============
def db_get_force_channels():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT channel FROM force_channels")
    rows = c.fetchall()
    conn.close()
    return [r["channel"] for r in rows]

def db_add_force_channel(ch):
    conn = get_conn()
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO force_channels (channel) VALUES (?)", (ch,))
    conn.commit()
    conn.close()

def db_clear_force_channels():
    conn = get_conn()
    c = conn.cursor()
    c.execute("DELETE FROM force_channels")
    conn.commit()
    conn.close()

# ============ TICKETS / LOGS ============
def db_add_ticket(uid, msg):
    conn = get_conn()
    c = conn.cursor()
    c.execute("INSERT INTO support_tickets (user_id, msg, created_at) VALUES (?, ?, ?)",
              (uid, msg, datetime.now(TEHRAN).isoformat()))
    conn.commit()
    conn.close()

def db_get_tickets(limit=20):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM support_tickets ORDER BY created_at DESC LIMIT ?", (limit,))
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows

def db_log_operation(uid, op_type, target, success, failed):
    conn = get_conn()
    c = conn.cursor()
    c.execute("INSERT INTO operation_logs (user_id, op_type, target, success, failed, created_at) VALUES (?, ?, ?, ?, ?, ?)",
              (uid, op_type, target, success, failed, datetime.now(TEHRAN).isoformat()))
    conn.commit()
    conn.close()

# ============ SMTP / RECIPIENTS ============
def db_get_smtp(uid):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM admin_smtp WHERE owner_id = ?", (uid,))
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows

def db_add_smtp(uid, email, password):
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "INSERT INTO admin_smtp (owner_id, email, password, active) VALUES (?, ?, ?, 1) "
        "ON CONFLICT(owner_id, email) DO UPDATE SET password=excluded.password, active=1",
        (uid, email, password)
    )
    conn.commit()
    conn.close()

def db_del_smtp(uid, email):
    conn = get_conn()
    c = conn.cursor()
    c.execute("DELETE FROM admin_smtp WHERE owner_id = ? AND email = ?", (uid, email))
    conn.commit()
    conn.close()

def db_set_smtp_active(uid, email, active):
    conn = get_conn()
    c = conn.cursor()
    c.execute("UPDATE admin_smtp SET active = ? WHERE owner_id = ? AND email = ?",
              (1 if active else 0, uid, email))
    conn.commit()
    conn.close()

def db_get_recipients(uid):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT email FROM admin_recipients WHERE owner_id = ?", (uid,))
    rows = c.fetchall()
    conn.close()
    return [r["email"] for r in rows]

def db_add_recipient(uid, email):
    conn = get_conn()
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO admin_recipients (owner_id, email) VALUES (?, ?)", (uid, email))
    conn.commit()
    conn.close()

def db_clear_recipients(uid):
    conn = get_conn()
    c = conn.cursor()
    c.execute("DELETE FROM admin_recipients WHERE owner_id = ?", (uid,))
    conn.commit()
    conn.close()

# ============ IG STORAGE ============
def insta_session_file(username):
    safe = "".join(c for c in username if c.isalnum() or c in "._-")
    return os.path.join(INSTA_SESSIONS_DIR, safe + ".txt")

def db_add_insta_account(username, session_file, source="login"):
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "INSERT INTO insta_accounts (username, session_file, source, added_at) VALUES (?, ?, ?, ?) "
        "ON CONFLICT(username) DO UPDATE SET session_file=excluded.session_file, source=excluded.source",
        (username, session_file, source, datetime.now(TEHRAN).isoformat())
    )
    conn.commit()
    conn.close()

def db_get_insta_accounts():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM insta_accounts")
    rows = c.fetchall()
    conn.close()
    return {r["username"]: dict(r) for r in rows}

def db_remove_insta_account(username):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT session_file FROM insta_accounts WHERE username = ?", (username,))
    row = c.fetchone()
    if row and row["session_file"] and os.path.exists(row["session_file"]):
        try:
            os.remove(row["session_file"])
        except Exception:
            pass
    c.execute("DELETE FROM insta_sessions WHERE username = ?", (username,))
    c.execute("DELETE FROM insta_accounts WHERE username = ?", (username,))
    conn.commit()
    conn.close()

def save_insta_session_to_db(username, session_file):
    try:
        if not os.path.exists(session_file):
            return False
        with open(session_file, "r", encoding="utf-8") as f:
            content = f.read()
        if not content.strip():
            return False
        conn = get_conn()
        c = conn.cursor()
        c.execute(
            "INSERT INTO insta_sessions (username, session_content, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(username) DO UPDATE SET session_content=excluded.session_content, updated_at=excluded.updated_at",
            (username, content, datetime.now(TEHRAN).isoformat())
        )
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        logger.error(f"save_insta_session_to_db: {e}")
        return False

def save_insta_session_txt(username, settings_dict):
    path = insta_session_file(username)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(settings_dict, f, ensure_ascii=False, indent=2)
        save_insta_session_to_db(username, path)
        return path
    except Exception as e:
        logger.error(f"save_insta_session_txt: {e}")
        return None

def load_insta_session_txt(username):
    accs = db_get_insta_accounts()
    info = accs.get(username)
    if not info:
        return None
    sf = info.get("session_file") or insta_session_file(username)
    if not os.path.exists(sf):
        try:
            conn = get_conn()
            c = conn.cursor()
            c.execute("SELECT session_content FROM insta_sessions WHERE username = ?", (username,))
            row = c.fetchone()
            conn.close()
            if row and row["session_content"]:
                with open(sf, "w", encoding="utf-8") as f:
                    f.write(row["session_content"])
        except Exception as e:
            logger.error(f"restore insta session: {e}")
    if not os.path.exists(sf):
        return None
    try:
        with open(sf, "r", encoding="utf-8") as f:
            raw = f.read().strip()
        try:
            return json.loads(raw)
        except Exception:
            return {"session": raw}
    except Exception as e:
        logger.error(f"load_insta_session_txt: {e}")
        return None

def insta_login_blocking(login_id, password):
    if not INSTAGRAPI_OK:
        return None, "instagrapi نصب نیست"
    cl = InstaClient()
    cl.delay_range = [1, 3]
    try:
        cl.login(login_id, password)
    except TwoFactorRequired:
        return None, "2FA فعاله"
    except ChallengeRequired:
        return None, "Challenge/Checkpoint"
    except BadPassword:
        return None, "پسورد اشتباه"
    except PleaseWaitFewMinutes:
        return None, "چند دقیقه صبر کن"
    except Exception as e:
        return None, str(e)[:120]
    try:
        settings = cl.get_settings()
        sf = save_insta_session_txt(login_id, settings)
        if sf:
            db_add_insta_account(login_id, sf, source="login")
    except Exception as e:
        logger.error(f"save session err: {e}")
    return cl, None

def insta_load_client(key):
    settings = load_insta_session_txt(key)
    if not settings:
        return None, "سشن پیدا نشد"
    cl = InstaClient()
    cl.delay_range = [1, 3]
    try:
        cl.set_settings(settings)
        if "session" in settings and not settings.get("authorization_data"):
            cl.session = settings["session"]
        cl.get_timeline_feed()
    except LoginRequired:
        return None, "سشن منقضی شده"
    except Exception as e:
        return None, str(e)[:100]
    return cl, None

# ============ IG SERVICES ============
def ig_view_blocking(key, target_username, count, delay_min=1.0, delay_max=3.0):
    cl, err = insta_load_client(key)
    if err:
        return 0, count, err
    try:
        uid = cl.user_id_from_username(target_username)
    except UserNotFound:
        return 0, count, "کاربر هدف پیدا نشد"
    except Exception as e:
        return 0, count, str(e)[:80]
    ok = 0; fail = 0
    for i in range(count):
        try:
            cl.user_stories(uid); ok += 1
        except Exception:
            fail += 1
        if i < count - 1:
            time.sleep(random.uniform(delay_min, delay_max))
    return ok, fail, None

def ig_followers_blocking(key, target_username, count, delay_min=2.0, delay_max=5.0):
    cl, err = insta_load_client(key)
    if err:
        return 0, count, err
    try:
        uid = cl.user_id_from_username(target_username)
    except UserNotFound:
        return 0, count, "کاربر هدف پیدا نشد"
    except Exception as e:
        return 0, count, str(e)[:80]
    ok = 0; fail = 0
    for i in range(count):
        try:
            cl.user_follow(uid); ok += 1
        except PleaseWaitFewMinutes:
            return ok, fail + (count - i), "PleaseWait"
        except Exception:
            fail += 1
        if i < count - 1:
            time.sleep(random.uniform(delay_min, delay_max))
    return ok, fail, None

def ig_likes_blocking(key, media_url_or_pk, count, delay_min=1.5, delay_max=4.0):
    cl, err = insta_load_client(key)
    if err:
        return 0, count, err
    try:
        pk = cl.media_pk_from_url(media_url_or_pk) if "instagram.com" in media_url_or_pk else media_url_or_pk
    except Exception:
        return 0, count, "لینک پست نامعتبر"
    ok = 0; fail = 0
    for i in range(count):
        try:
            cl.media_like(pk); ok += 1
        except PleaseWaitFewMinutes:
            return ok, fail + (count - i), "PleaseWait"
        except Exception:
            fail += 1
        if i < count - 1:
            time.sleep(random.uniform(delay_min, delay_max))
    return ok, fail, None

def ig_comments_blocking(key, media_url_or_pk, comments_list, delay_min=3.0, delay_max=8.0):
    cl, err = insta_load_client(key)
    if err:
        return 0, len(comments_list), err
    try:
        pk = cl.media_pk_from_url(media_url_or_pk) if "instagram.com" in media_url_or_pk else media_url_or_pk
    except Exception:
        return 0, len(comments_list), "لینک پست نامعتبر"
    ok = 0; fail = 0
    for i, c in enumerate(comments_list):
        try:
            cl.media_comment(pk, c); ok += 1
        except PleaseWaitFewMinutes:
            return ok, fail + (len(comments_list) - i), "PleaseWait"
        except Exception:
            fail += 1
        if i < len(comments_list) - 1:
            time.sleep(random.uniform(delay_min, delay_max))
    return ok, fail, None

def ig_seen_blocking(key, target_username, count, delay_min=1.0, delay_max=3.0):
    return ig_view_blocking(key, target_username, count, delay_min, delay_max)

def ig_share_blocking(key, media_url_or_pk, count, delay_min=2.0, delay_max=5.0):
    cl, err = insta_load_client(key)
    if err:
        return 0, count, err
    try:
        pk = cl.media_pk_from_url(media_url_or_pk) if "instagram.com" in media_url_or_pk else media_url_or_pk
    except Exception:
        return 0, count, "لینک پست نامعتبر"
    ok = 0; fail = 0
    for i in range(count):
        try:
            cl.media_share(pk, ""); ok += 1
        except Exception:
            fail += 1
        if i < count - 1:
            time.sleep(random.uniform(delay_min, delay_max))
    return ok, fail, None

def insta_report_user_blocking(key, target_username, reason_id, text, count, delay_min=0.3, delay_max=1.0):
    cl, err = insta_load_client(key)
    if err:
        return 0, count, err
    try:
        uid = cl.user_id_from_username(target_username)
    except UserNotFound:
        return 0, count, "کاربر هدف پیدا نشد"
    except Exception as e:
        return 0, count, str(e)[:80]
    ok = 0; fail = 0
    for i in range(count):
        try:
            cl.private_request(f"users/{uid}/report/",
                               data={"reason_id": reason_id, "text": text, "is_disabled": "false"})
            ok += 1
        except PleaseWaitFewMinutes:
            return ok, fail + (count - i), "PleaseWait"
        except Exception:
            fail += 1
        if i < count - 1:
            time.sleep(random.uniform(delay_min, delay_max))
    return ok, fail, None

def insta_report_media_blocking(key, media_url_or_pk, reason_id, text, count, delay_min=0.3, delay_max=1.0):
    cl, err = insta_load_client(key)
    if err:
        return 0, count, err
    try:
        pk = cl.media_pk_from_url(media_url_or_pk) if "instagram.com" in media_url_or_pk else media_url_or_pk
    except Exception:
        return 0, count, "لینک پست نامعتبر"
    ok = 0; fail = 0
    for i in range(count):
        try:
            cl.private_request(f"media/{pk}/report/", data={"reason_id": reason_id, "text": text})
            ok += 1
        except PleaseWaitFewMinutes:
            return ok, fail + (count - i), "PleaseWait"
        except Exception:
            fail += 1
        if i < count - 1:
            time.sleep(random.uniform(delay_min, delay_max))
    return ok, fail, None

# ============ REASONS ============
TG_CHANNEL_REASONS = {
    "1": ("🚫 Spam", types.InputReportReasonSpam(), "Spam"),
    "2": ("📝 Other", types.InputReportReasonOther(), "Violation"),
    "3": ("🔪 Violence", types.InputReportReasonViolence(), "Violence"),
    "4": ("🔞 Pornography", types.InputReportReasonPornography(), "Pornography"),
    "5": ("©️ Copyright", types.InputReportReasonCopyright(), "Copyright"),
    "6": ("❌ Fake", types.InputReportReasonFake(), "Fake"),
    "7": ("🌍 Geo", types.InputReportReasonGeoIrrelevant(), "Geo"),
    "8": ("💊 Drugs", types.InputReportReasonIllegalDrugs(), "Drugs"),
    "9": ("📋 Personal", types.InputReportReasonPersonalDetails(), "Personal"),
}
TG_ACCOUNT_REASONS = {k: v for k, v in TG_CHANNEL_REASONS.items()}
TG_POST_REASONS = {k: v for k, v in TG_CHANNEL_REASONS.items()}
INSTA_REASONS = {
    "1": ("🚫 Spam", 1, "spam"),
    "2": ("❌ Scam", 4, "scam"),
    "3": ("🔞 Nudity", 7, "nudity"),
    "4": ("🔪 Violence", 9, "violence"),
    "5": ("💊 Drugs", 11, "drugs"),
    "6": ("🎭 Impersonation", 4, "impersonation"),
    "7": ("💬 Harassment", 8, "harassment"),
    "8": ("©️ Copyright", 12, "copyright"),
}

# ============ STATE ============
USER_STATE = {}
ACTIVE_OPS = {}
RUNNING_TASKS = {}

def cancel_user_task(uid):
    t = RUNNING_TASKS.pop(uid, None)
    if t and not t.done():
        t.cancel()
    ACTIVE_OPS[uid] = False

def parse_ig_credentials(text):
    creds = []
    for line in text.splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        parts = line.split(":", 1)
        u = parts[0].strip().lstrip("@")
        p = parts[1].strip()
        if u and p:
            creds.append((u, p))
    return creds

# ============ KEYBOARDS ============
def main_menu_keyboard(uid):
    lang = db_get_lang(uid) or "fa"
    kb = [
        [Button.inline("📧 ایمیل ریپورتر" if lang == "fa" else "📧 Email", "menu_email", style="primary"),
         Button.inline("🚫 تلگرام ریپورتر" if lang == "fa" else "🚫 Telegram", "menu_telegram", style="primary")],
        [Button.inline("📸 خدمات اینستاگرام" if lang == "fa" else "📸 Instagram", "menu_ig", style="primary"),
         Button.inline("🌐 تغییر زبان" if lang == "fa" else "🌐 Lang", "change_lang", style="primary")],
        [Button.inline("🎧 پشتیبانی" if lang == "fa" else "🎧 Support", "support_menu", style="primary"),
         Button.inline("📊 آمار من" if lang == "fa" else "📊 Stats", "my_stats", style="primary")],
    ]
    if is_owner(uid):
        kb.append([Button.inline("👑 پنل مالک" if lang == "fa" else "👑 Owner", "owner_panel", style="primary")])
    return kb

def telegram_menu_keyboard(uid):
    lang = db_get_lang(uid) or "fa"
    return [
        [Button.inline("🚫 ریپورت کانال" if lang == "fa" else "🚫 Channel", "tg_report", style="primary"),
         Button.inline("📝 ریپورت پست" if lang == "fa" else "📝 Post", "tg_report_post", style="primary")],
        [Button.inline("👤 ریپورت اکانت" if lang == "fa" else "👤 Account", "tg_report_account", style="primary")],
        [Button.inline("➕ افزودن اکانت" if lang == "fa" else "➕ Add", "tg_add_acc", style="primary"),
         Button.inline("📋 لیست اکانت‌ها" if lang == "fa" else "📋 List", "tg_list_all", style="primary")],
        [Button.inline("🗑 حذف اکانت" if lang == "fa" else "🗑 Delete", "tg_del_acc", style="primary"),
         Button.inline("🔙 بازگشت" if lang == "fa" else "🔙 Back", "back_main", style="primary")],
    ]

def ig_services_menu_keyboard(uid):
    lang = db_get_lang(uid) or "fa"
    return [
        [Button.inline("👁 ویو", "ig_srv_view", style="primary"),
         Button.inline("👥 فالوور", "ig_srv_followers", style="primary")],
        [Button.inline("❤️ لایک", "ig_srv_likes", style="primary"),
         Button.inline("💬 کامنت", "ig_srv_comments", style="primary")],
        [Button.inline("📖 سین", "ig_srv_seen", style="primary"),
         Button.inline("🔄 شیر", "ig_srv_share", style="primary")],
        [Button.inline("📸 ریپورت پست", "ig_srv_report_post", style="primary"),
         Button.inline("👤 ریپورت پروفایل", "ig_srv_report_profile", style="primary")],
        [Button.inline("➕ افزودن اکانت IG", "ig_add", style="primary"),
         Button.inline("📋 لیست اکانت‌ها", "ig_list", style="primary")],
        [Button.inline("🗑 حذف اکانت IG", "ig_del", style="primary"),
         Button.inline("🔙 بازگشت", "back_main", style="primary")],
    ]

def ig_account_select_keyboard(uid, action_code):
    accs = db_get_insta_accounts()
    kb = []
    for u in list(accs.keys())[:30]:
        kb.append([Button.inline(f"@{u}", f"ig_pick_{action_code}_{u}", style="primary")])
    kb.append([Button.inline("✅ همه", f"ig_pick_{action_code}_ALL", style="success")])
    kb.append([Button.inline("🔙 بازگشت", "menu_ig", style="primary")])
    return kb

def ig_service_count_keyboard(action_code):
    return [
        [Button.inline("1", f"ig_cnt_{action_code}_1", style="primary"),
         Button.inline("5", f"ig_cnt_{action_code}_5", style="primary"),
         Button.inline("10", f"ig_cnt_{action_code}_10", style="primary")],
        [Button.inline("25", f"ig_cnt_{action_code}_25", style="primary"),
         Button.inline("50", f"ig_cnt_{action_code}_50", style="primary"),
         Button.inline("100", f"ig_cnt_{action_code}_100", style="primary")],
        [Button.inline("🔙 بازگشت", "menu_ig", style="primary")],
    ]

def insta_reason_kb():
    kb, row = [], []
    for k in sorted(INSTA_REASONS.keys(), key=int):
        row.append(Button.inline(INSTA_REASONS[k][0], f"ig_reason_{k}", style="primary"))
        if len(row) == 2:
            kb.append(row); row = []
    if row:
        kb.append(row)
    kb.append([Button.inline("🔙", "menu_ig", style="primary")])
    return kb

def reason_keyboard():
    buttons = []; row = []
    for i in range(1, 10):
        row.append(Button.inline(TG_CHANNEL_REASONS[str(i)][0], f"tg_reason_{i}", style="primary"))
        if len(row) == 2:
            buttons.append(row); row = []
    if row:
        buttons.append(row)
    buttons.append([Button.inline("🔙", "tg_back", style="primary")])
    return buttons

def join_question_keyboard(lang):
    return [[Button.inline("✅ جوین", "join_yes", style="primary"),
             Button.inline("❌ نه", "join_no", style="primary")]]

def cancel_keyboard(lang):
    return [[Button.inline("🛑 لغو", "cancel_operation", style="danger")]]

# ============ HANDLERS ============
async def start_handler(event):
    uid = event.sender_id
    USER_STATE.pop(uid, None)
    ACTIVE_OPS.pop(uid, None)
    cancel_user_task(uid)
    if db_is_blocked(uid):
        await event.reply("🚫 بلاک هستید")
        return
    db_add_user(uid)
    if not has_subscription(uid):
        await event.reply("👋 خوش آمدید!\n\n" + no_sub_message(), buttons=main_menu_keyboard(uid))
        return
    if not is_authorized(uid):
        await event.reply("⛔ دسترسی ندارید.")
        return
    await event.reply("✅ خوش آمدید!", buttons=main_menu_keyboard(uid))

async def callback_handler(event):
    data = event.data.decode('utf-8')
    uid = event.sender_id
    lang = db_get_lang(uid) or "fa"

    if data == "back_main":
        USER_STATE.pop(uid, None)
        await event.edit("✅ منوی اصلی", buttons=main_menu_keyboard(uid))
        return

    if data == "support_menu":
        await event.edit("🎧 پشتیبانی", buttons=[[Button.inline("✍️ پیام به پشتیبانی", "support_new", style="primary")],
                                                  [Button.inline("🔙", "back_main", style="primary")]])
        return

    if data == "support_new":
        USER_STATE[uid] = {"section": "support", "step": "waiting_message"}
        await event.edit("🎧 پیام خود را بنویسید:")
        return

    if not has_subscription(uid):
        await event.answer("⛔ اشتراک ندارید", alert=True)
        return

    if not is_authorized(uid):
        await event.answer("⛔ دسترسی ندارید", alert=True)
        return

    if data == "menu_telegram":
        await event.edit("🚫 تلگرام ریپورتر", buttons=telegram_menu_keyboard(uid))
        return

    if data == "menu_ig":
        if not INSTAGRAPI_OK:
            await event.answer("instagrapi نصب نیست", alert=True)
            return
        await event.edit("📸 خدمات اینستاگرام", buttons=ig_services_menu_keyboard(uid))
        return

    if data == "menu_email":
        await event.edit("📧 ایمیل ریپورتر", buttons=[[Button.inline("🔙", "back_main", style="primary")]])
        return

    if data == "my_stats":
        s = db_get_stats()
        await event.edit(f"📊 آمار شما\nTG: {len(db_get_tg_accounts(uid))}\nIG: {len(db_get_insta_accounts())}\n✅ کل: {s.get('total_reports', 0)}",
                         buttons=[[Button.inline("🔙", "back_main", style="primary")]])
        return

    if data.startswith("tg_"):
        await telegram_callback(event, data, uid, lang)
        return

    if data.startswith("ig_srv_"):
        await ig_service_callback(event, data, uid, lang)
        return

    if data.startswith("ig_pick_"):
        await ig_pick_callback(event, data, uid, lang)
        return

    if data.startswith("ig_cnt_"):
        await ig_count_callback(event, data, uid, lang)
        return

    if data.startswith("ig_reason_"):
        await ig_reason_callback(event, data, uid, lang)
        return

    if data == "ig_add":
        USER_STATE[uid] = {"section": "ig_add", "step": "creds"}
        await event.edit("📝 یوزرنیم:پسورد خط به خط یا فایل txt:")
        return

    if data == "ig_list":
        await _ig_list(event, uid)
        return

    if data == "ig_del":
        await _ig_del_menu(event, uid)
        return

    if data.startswith("ig_delacc_"):
        db_remove_insta_account(data.replace("ig_delacc_", ""))
        await event.answer("✅ حذف شد", alert=True)
        await _ig_del_menu(event, uid)
        return

    if data == "owner_panel" and is_owner(uid):
        await event.edit("👑 پنل مالک", buttons=[[Button.inline("📊 آمار", "owner_stats", style="primary")],
                                                   [Button.inline("🔙", "back_main", style="primary")]])
        return

    if data == "owner_stats":
        s = db_get_stats()
        await event.edit(f"📊 آمار کلی\n👥 کاربران: {db_count_users()}\n✅ ریپورت: {s.get('total_reports', 0)}\n🚀 عملیات: {s.get('total_operations', 0)}",
                         buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
        return

    if data == "cancel_operation":
        ACTIVE_OPS[uid] = False
        cancel_user_task(uid)
        await event.answer("🛑 لغو شد", alert=True)
        return

    await event.answer("؟")

async def telegram_callback(event, data, uid, lang):
    if data in ("tg_report", "tg_report_post", "tg_report_account"):
        accounts = active_accounts(uid)
        if not accounts:
            await event.answer("❌ اکانت TG ندارید. اول اضافه کنید", alert=True)
            return
        type_map = {"tg_report": "report", "tg_report_post": "report_post", "tg_report_account": "report_account"}
        USER_STATE[uid] = {"section": "telegram", "type": type_map[data], "step": "count", "accounts": accounts}
        await event.edit(f"🔢 تعداد اکانت؟ (1-{len(accounts)})")
        return

    if data == "tg_add_acc":
        USER_STATE[uid] = {"section": "telegram", "step": "phone"}
        await event.edit("📱 شماره با +:")
        return

    if data == "tg_list_all":
        accounts = db_get_tg_accounts(uid)
        if not accounts:
            await event.edit("📭 اکانتی ندارید", buttons=[[Button.inline("🔙", "menu_telegram", style="primary")]])
            return
        txt = "📱 اکانت‌های TG:\n\n"
        for i, a in enumerate(accounts, 1):
            txt += f"{i}. {a.get('name','?')} ({a.get('phone','?')})\n"
        await event.edit(txt, buttons=[[Button.inline("🔙", "menu_telegram", style="primary")]])
        return

    if data == "tg_del_acc":
        accounts = db_get_tg_accounts(uid)
        if not accounts:
            await event.answer("اکانتی نیست", alert=True)
            return
        kb = [[Button.inline(f"🗑 {a.get('phone','?')}", f"tg_delacc_{a['phone']}", style="danger")] for a in accounts]
        kb.append([Button.inline("🔙", "menu_telegram", style="primary")])
        await event.edit("حذف:", buttons=kb)
        return

    if data.startswith("tg_delacc_"):
        db_remove_tg_account(uid, data.replace("tg_delacc_", ""))
        await event.answer("✅ حذف شد", alert=True)
        await telegram_callback(event, "tg_del_acc", uid, lang)
        return

    if data == "tg_back":
        await event.edit("🚫 تلگرام ریپورتر", buttons=telegram_menu_keyboard(uid))
        return

    if data.startswith("tg_reason_"):
        state = USER_STATE.get(uid)
        if not state:
            await event.answer("منقضی", alert=True)
            return
        state["reason_key"] = data.replace("tg_reason_", "")
        state["step"] = "count_per_account"
        await event.edit("🔢 تعداد ریپورت هر اکانت؟ (1-50)")
        return

    await event.answer("؟")

async def ig_service_callback(event, data, uid, lang):
    svc_map = {
        "ig_srv_view": ("view", "👁 ویو", "username"),
        "ig_srv_followers": ("followers", "👥 فالوور", "username"),
        "ig_srv_likes": ("likes", "❤️ لایک", "media"),
        "ig_srv_comments": ("comments", "💬 کامنت", "media"),
        "ig_srv_seen": ("seen", "📖 سین", "username"),
        "ig_srv_share": ("share", "🔄 شیر", "media"),
        "ig_srv_report_post": ("report_post", "📸 ریپورت پست", "media"),
        "ig_srv_report_profile": ("report_profile", "👤 ریپورت پروفایل", "username"),
    }
    if data not in svc_map:
        await event.answer("؟")
        return
    action, label, target_type = svc_map[data]
    accs = db_get_insta_accounts()
    if not accs:
        await event.answer("❌ اکانت IG ندارید", alert=True)
        return
    USER_STATE[uid] = {"section": "ig_service", "action": action, "label": label,
                       "target_type": target_type, "step": "select_account"}
    await event.edit(f"{label}\n\n👥 انتخاب اکانت:", buttons=ig_account_select_keyboard(uid, action))

async def ig_pick_callback(event, data, uid, lang):
    state = USER_STATE.get(uid)
    if not state or state.get("section") != "ig_service":
        await event.answer("منقضی", alert=True)
        return
    parts = data.split("_", 3)
    if len(parts) < 4:
        await event.answer("؟")
        return
    action = parts[2]; who = parts[3]
    if state.get("action") != action:
        await event.answer("منقضی", alert=True)
        return
    accs = list(db_get_insta_accounts().keys())
    if who == "ALL":
        state["selected_accounts"] = accs
    else:
        if who not in accs:
            await event.answer("اکانت پیدا نشد", alert=True)
            return
        state["selected_accounts"] = [who]
    state["step"] = "target"
    if state["target_type"] == "username":
        await event.edit("🎯 یوزرنیم هدف (بدون @):")
    else:
        await event.edit("🔗 لینک پست:")

async def ig_count_callback(event, data, uid, lang):
    state = USER_STATE.get(uid)
    if not state or state.get("section") != "ig_service":
        await event.answer("منقضی", alert=True)
        return
    parts = data.split("_", 3)
    if len(parts) < 4:
        await event.answer("؟")
        return
    action = parts[2]; n = int(parts[3])
    if state.get("action") != action:
        await event.answer("منقضی", alert=True)
        return
    state["count"] = n
    if action == "comments":
        state["step"] = "comments_text"
        await event.edit("💬 کامنت‌ها خط به خط:")
    elif action in ("report_profile", "report_post"):
        state["step"] = "reason"
        await event.edit("📝 دلیل:", buttons=insta_reason_kb())
    else:
        await run_ig_service(event, state, uid, lang)
        USER_STATE.pop(uid, None)

async def ig_reason_callback(event, data, uid, lang):
    state = USER_STATE.get(uid)
    if not state or state.get("section") != "ig_service":
        await event.answer("منقضی", alert=True)
        return
    key = data.replace("ig_reason_", "")
    if key not in INSTA_REASONS:
        await event.answer("؟")
        return
    state["reason_key"] = key
    await run_ig_service(event, state, uid, lang)
    USER_STATE.pop(uid, None)

async def run_ig_service(event, state, uid, lang):
    action = state["action"]
    label = state["label"]
    target = state.get("target", "")
    selected = state.get("selected_accounts", [])
    count = state.get("count", 1)
    reason_key = state.get("reason_key", "1")
    comments = state.get("comments", [])
    await event.reply(f"🚀 {label}\n🎯 {target}\n👥 {len(selected)} × {count}",
                      buttons=cancel_keyboard(lang))
    ACTIVE_OPS[uid] = True
    loop = asyncio.get_event_loop()
    total_ok = 0; total_fail = 0
    lock = asyncio.Lock()

    async def worker(acc_key):
        nonlocal total_ok, total_fail
        if ACTIVE_OPS.get(uid) is False:
            return
        try:
            if action == "view":
                s, f, _ = await loop.run_in_executor(None, ig_view_blocking, acc_key, target, count)
            elif action == "followers":
                s, f, _ = await loop.run_in_executor(None, ig_followers_blocking, acc_key, target, count)
            elif action == "likes":
                s, f, _ = await loop.run_in_executor(None, ig_likes_blocking, acc_key, target, count)
            elif action == "comments":
                s, f, _ = await loop.run_in_executor(None, ig_comments_blocking, acc_key, target, comments)
            elif action == "seen":
                s, f, _ = await loop.run_in_executor(None, ig_seen_blocking, acc_key, target, count)
            elif action == "share":
                s, f, _ = await loop.run_in_executor(None, ig_share_blocking, acc_key, target, count)
            elif action == "report_post":
                r = INSTA_REASONS[reason_key]
                s, f, _ = await loop.run_in_executor(None, insta_report_media_blocking,
                                                     acc_key, target, r[1], r[2], count)
            elif action == "report_profile":
                r = INSTA_REASONS[reason_key]
                s, f, _ = await loop.run_in_executor(None, insta_report_user_blocking,
                                                     acc_key, target, r[1], r[2], count)
            else:
                s, f = 0, count
        except Exception:
            s, f = 0, count
        async with lock:
            total_ok += s; total_fail += f

    await asyncio.gather(*[worker(a) for a in selected])
    db_inc_reports(total_ok)
    db_inc_operations()
    db_log_operation(uid, "ig_" + action, target, total_ok, total_fail)
    await event.reply(f"📊 پایان\n✅ {total_ok}\n❌ {total_fail}")
    ACTIVE_OPS[uid] = False

async def _ig_list(event, uid):
    accs = db_get_insta_accounts()
    if not accs:
        await event.edit("📭 اکانتی ندارید", buttons=[[Button.inline("🔙", "menu_ig", style="primary")]])
        return
    txt = "📸 اکانت‌های IG:\n\n" + "\n".join(f"@{u}" for u in accs.keys())
    await event.edit(txt, buttons=[[Button.inline("🔙", "menu_ig", style="primary")]])

async def _ig_del_menu(event, uid):
    accs = db_get_insta_accounts()
    if not accs:
        await event.answer("اکانتی نیست", alert=True)
        return
    kb = [[Button.inline(f"🗑 @{u}", f"ig_delacc_{u}", style="danger")] for u in list(accs.keys())[:30]]
    kb.append([Button.inline("🔙", "menu_ig", style="primary")])
    await event.edit("حذف:", buttons=kb)

async def message_handler(event):
    if event.text and event.text.startswith("/"):
        return
    uid = event.sender_id
    text = (event.text or "").strip()
    lang = db_get_lang(uid) or "fa"
    state = USER_STATE.get(uid, {})
    if not state:
        return
    if state.get("section") == "support" and state.get("step") == "waiting_message":
        db_add_ticket(uid, text)
        USER_STATE.pop(uid, None)
        await event.reply("✅ پیام ارسال شد")
        return
    if not is_authorized(uid):
        USER_STATE.pop(uid, None)
        return
    if state.get("section") == "ig_add" and state.get("step") == "creds":
        creds = parse_ig_credentials(text)
        if hasattr(event, "document") and event.document:
            try:
                raw = await event.download_media(bytes)
                if raw:
                    creds += parse_ig_credentials(raw.decode("utf-8", errors="ignore"))
            except Exception as e:
                logger.error(f"download: {e}")
        if not creds:
            await event.reply("❌ فرمت اشتباه")
            return
        total = len(creds)
        status_msg = await event.reply(f"⏳ لوگین {total} اکانت...")
        USER_STATE.pop(uid, None)
        sem = asyncio.Semaphore(10)
        loop = asyncio.get_event_loop()
        ok_list = []; fail_list = []; done = 0
        lock = asyncio.Lock()
        async def worker(u, p):
            nonlocal done
            async with sem:
                try:
                    cl, err = await asyncio.wait_for(loop.run_in_executor(None, insta_login_blocking, u, p), timeout=45)
                except asyncio.TimeoutError:
                    err = "تایم‌اوت"
                except Exception as e:
                    err = str(e)[:80]
                async with lock:
                    done += 1
                    if err:
                        fail_list.append(f"{u}: {err}")
                    else:
                        ok_list.append(u)
                    if done % 25 == 0 or done == total:
                        try:
                            await status_msg.edit(f"⏳ {done}/{total}\n✅ {len(ok_list)} | ❌ {len(fail_list)}")
                        except Exception:
                            pass
        task = asyncio.create_task(asyncio.gather(*[worker(u, p) for (u, p) in creds]))
        RUNNING_TASKS[uid] = task
        try:
            await task
        except asyncio.CancelledError:
            await event.reply("🛑 لغو شد")
            return
        txt = f"✅ لوگین: {len(ok_list)}\n❌ ناموفق: {len(fail_list)}"
        try:
            await status_msg.edit(txt)
        except Exception:
            await event.reply(txt)
        return
    if state.get("section") == "ig_service":
        step = state.get("step")
        action = state.get("action")
        if step == "target":
            state["target"] = text.lstrip("@")
            if action == "comments":
                state["step"] = "comments_text"
                await event.reply("💬 کامنت‌ها:")
            elif action in ("report_profile", "report_post"):
                state["step"] = "reason"
                await event.reply("📝 دلیل:", buttons=insta_reason_kb())
            else:
                state["step"] = "count"
                await event.reply("🔢 تعداد:", buttons=ig_service_count_keyboard(action))
            return
        if step == "comments_text":
            lines = [l.strip() for l in text.splitlines() if l.strip()]
            state["comments"] = lines
            state["count"] = len(lines)
            await run_ig_service(event, state, uid, lang)
            USER_STATE.pop(uid, None)
            return
        if step == "count":
            if not text.isdigit():
                await event.reply("❌ عدد")
                return
            state["count"] = int(text)
            if action in ("report_profile", "report_post"):
                state["step"] = "reason"
                await event.reply("📝 دلیل:", buttons=insta_reason_kb())
            else:
                await run_ig_service(event, state, uid, lang)
                USER_STATE.pop(uid, None)
            return
    if state.get("section") == "telegram":
        await telegram_message_handler(event, state, text, uid, lang)
        return
    await event.reply("؟")

async def telegram_message_handler(event, state, text, uid, lang):
    step = state.get("step")
    if step == "phone":
        if not text.startswith("+"):
            await event.reply("❌ با +")
            return
        phone = text.strip()
        sf = StringSession()
        try:
            client = TelegramClient(sf, API_ID, API_HASH)
            await client.connect()
            await client.send_code_request(phone)
            state["phone"] = phone
            state["client"] = client
            state["step"] = "code"
            await event.reply("✅ کد ارسال شد:")
        except Exception as e:
            await event.reply(f"❌ {e}")
            USER_STATE.pop(uid, None)
        return
    if step == "code":
        client = state.get("client")
        phone = state.get("phone")
        if not client or not phone:
            USER_STATE.pop(uid, None)
            return
        try:
            await client.sign_in(phone, text.strip())
            me = await client.get_me()
            session_str = client.session.save()
            db_add_tg_account(uid, phone, session_str, API_ID, API_HASH,
                              name=((me.first_name or "") + " " + (me.last_name or "")).strip(),
                              username=me.username or "", tg_user_id=str(me.id))
            await client.disconnect()
            await event.reply(f"✅ {me.first_name} | {me.id}\n💾 ذخیره شد")
            USER_STATE.pop(uid, None)
        except errors.SessionPasswordNeededError:
            state["step"] = "password"
            await event.reply("🔐 رمز 2FA:")
        except errors.PhoneCodeInvalidError:
            await event.reply("❌ کد اشتباه")
        except Exception as e:
            await event.reply(f"❌ {e}")
            try:
                await client.disconnect()
            except Exception:
                pass
            USER_STATE.pop(uid, None)
        return
    if step == "password":
        client = state.get("client")
        phone = state.get("phone")
        if not client:
            USER_STATE.pop(uid, None)
            return
        try:
            await client.sign_in(password=text.strip())
            me = await client.get_me()
            session_str = client.session.save()
            db_add_tg_account(uid, phone, session_str, API_ID, API_HASH,
                              name=((me.first_name or "") + " " + (me.last_name or "")).strip(),
                              username=me.username or "", tg_user_id=str(me.id))
            await client.disconnect()
            await event.reply(f"✅ {me.first_name} | {me.id}\n💾 ذخیره شد")
        except Exception as e:
            await event.reply(f"❌ {e}")
        USER_STATE.pop(uid, None)
        return
    if step == "count":
        if not text.isdigit() or not (1 <= int(text) <= 100):
            await event.reply("❌ 1-100")
            return
        accounts = state.get("accounts", [])
        n = min(int(text), len(accounts))
        state["selected_accounts"] = accounts[:n]
        state["step"] = "target"
        await event.reply("🔗 هدف:")
        return
    if step == "target":
        state["target"] = text.strip()
        state["step"] = "count_per_account"
        await event.reply("🔢 ریپورت هر اکانت؟ (1-50)")
        return
    if step == "count_per_account":
        if not text.isdigit():
            await event.reply("❌ عدد")
            return
        state["count_per_account"] = int(text)
        state["step"] = "delay_time"
        await event.reply("⏱ تاخیر ثانیه؟ (1-10)")
        return
    if step == "delay_time":
        if not text.isdigit():
            await event.reply("❌ عدد")
            return
        state["delay_seconds"] = int(text)
        state["step"] = "join_question"
        await event.reply("❓ جوین شن؟", buttons=join_question_keyboard(lang))
        return

async def join_callback(event):
    data = event.data.decode()
    uid = event.sender_id
    state = USER_STATE.get(uid)
    if not state or state.get("step") != "join_question":
        await event.answer("منقضی", alert=True)
        return
    state["should_join"] = (data == "join_yes")
    await event.edit("📝 دلیل:", buttons=reason_keyboard())

async def run_tg_operation(event, state, uid, lang):
    accounts = state.get("selected_accounts", [])
    target = state.get("target", "")
    reason_key = state.get("reason_key", "1")
    count_per = state.get("count_per_account", 1)
    do_join = state.get("should_join", False)
    reason_name, reason_obj, custom_msg = TG_CHANNEL_REASONS[reason_key]
    op_type = state.get("type", "report")
    ACTIVE_OPS[uid] = True
    await event.reply(f"🚀 شروع\n🎯 {target}\n👥 {len(accounts)} × {count_per}",
                      buttons=cancel_keyboard(lang))
    total_ok = 0; total_fail = 0
    lock = asyncio.Lock()

    async def worker(acc):
        nonlocal total_ok, total_fail
        if ACTIVE_OPS.get(uid) is False:
            return
        session_str = acc.get("session_string")
        if not session_str:
            async with lock:
                total_fail += count_per
            return
        client = TelegramClient(StringSession(session_str), API_ID, API_HASH)
        ok = 0; fail = 0
        try:
            await client.connect()
            if not await client.is_user_authorized():
                await client.disconnect()
                async with lock:
                    total_fail += count_per
                return
            entity = await client.get_entity(target)
            if do_join:
                try:
                    await client(JoinChannelRequest(entity))
                except Exception:
                    pass
            peer = await client.get_input_entity(entity)
            for i in range(count_per):
                if ACTIVE_OPS.get(uid) is False:
                    break
                try:
                    await client(ReportPeerRequest(peer=peer, reason=reason_obj, message=custom_msg))
                    ok += 1
                except Exception:
                    fail += 1
                if i < count_per - 1:
                    await asyncio.sleep(random.uniform(0.5, 1.5))
            await client.disconnect()
        except Exception:
            fail = count_per
            try:
                await client.disconnect()
            except Exception:
                pass
        async with lock:
            total_ok += ok; total_fail += fail

    await asyncio.gather(*[worker(a) for a in accounts])
    db_inc_reports(total_ok)
    db_inc_operations()
    db_log_operation(uid, op_type, target, total_ok, total_fail)
    await event.reply(f"📊 پایان\n✅ {total_ok}\n❌ {total_fail}")
    ACTIVE_OPS[uid] = False

async def main():
    bot = TelegramClient(os.path.join(DATA_DIR, "bot_session"), API_ID, API_HASH)
    await bot.start(bot_token=BOT_TOKEN)
    logger.info(f"Bot started — SQLite at {DB_FILE}")
    bot.add_event_handler(start_handler, events.NewMessage(pattern=r"/start"))
    bot.add_event_handler(callback_handler, events.CallbackQuery())
    bot.add_event_handler(join_callback, events.CallbackQuery(pattern=r"^(join_yes|join_no)$"))
    bot.add_event_handler(message_handler,
                          events.NewMessage(func=lambda e: e.is_private and not (e.text or "").startswith("/")))
    await bot.run_until_disconnected()

if __name__ == "__main__":
    asyncio.run(main())
