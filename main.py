import os
import asyncio
import smtplib
import json
import random
import time
import logging
from email.mime.text import MIMEText
from datetime import datetime, timedelta
import pytz
from supabase import create_client, Client
from telethon import TelegramClient, events, Button, errors
from telethon.sessions import StringSession
from telethon.tl import types, functions
from telethon.tl.functions.account import ReportPeerRequest
from telethon.tl.functions.channels import JoinChannelRequest
from telethon.tl.functions.messages import ReportRequest, CheckChatInviteRequest
from telethon.tl.types import (
    InputReportReasonSpam, InputReportReasonViolence, InputReportReasonPornography,
    InputReportReasonFake, InputReportReasonChildAbuse, InputReportReasonCopyright,
    InputReportReasonPersonalDetails, InputReportReasonOther, InputReportReasonIllegalDrugs,
)

# ============ CONFIG ============
API_ID = 35194080
API_HASH = "f4cb660f6808cd53af4c68e4c984a7e7"
BOT_TOKEN = "9191566843:AAFdbDrWH2H3z3tTXsjzYLCUTlnJr0EzOlw"
OWNER_IDS = [9188314856, 9150532081]
LOG_CHAT_ID = -1005979843911
SUPPORT_USERNAME = "@ID_MAMAD_KURD"

SUPABASE_URL = "https://ijulnezpyywywqxmthjo.supabase.co"
SUPABASE_KEY = "sb_secret_y-f3YotITpB96cq8aJqQTw_ptzi6reL"

SESSIONS_DIR = "sessions"
INSTA_SESSIONS_DIR = "insta_sessions"
os.makedirs(SESSIONS_DIR, exist_ok=True)
os.makedirs(INSTA_SESSIONS_DIR, exist_ok=True)

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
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

# ============ REASONS ============
TG_CHANNEL_REASONS = {
    "1": ("🚫 Spam", types.InputReportReasonSpam(), "This channel contains spam content."),
    "2": ("📝 Other", types.InputReportReasonOther(), "This channel violates Telegram Terms of Service."),
    "3": ("🔪 Violence", types.InputReportReasonViolence(), "This channel contains violent content."),
    "4": ("🔞 Pornography", types.InputReportReasonPornography(), "This channel has pornographic content."),
    "5": ("©️ Copyright", types.InputReportReasonCopyright(), "Block this channel due to copyright."),
    "6": ("❌ Fake", types.InputReportReasonFake(), "Block this channel due to scam and impersonation."),
    "7": ("🌍 Geo Irrelevant", types.InputReportReasonGeoIrrelevant(), "Block this channel due to irrelevant geo."),
    "8": ("💊 Illegal Drugs", types.InputReportReasonIllegalDrugs(), "Block this channel because of Illegal Drugs."),
    "9": ("📋 Personal Details", types.InputReportReasonPersonalDetails(), "Block this channel because of Personal Details."),
}

TG_ACCOUNT_REASONS = {
    "1": ("🚫 Spam", types.InputReportReasonSpam(), "This user is spamming."),
    "2": ("🔞 Pornography", types.InputReportReasonPornography(), "This user posts pornographic content."),
    "3": ("🔪 Violence", types.InputReportReasonViolence(), "This user promotes violence."),
    "4": ("👶 Child Abuse", types.InputReportReasonChildAbuse(), "This user is suspected of child abuse."),
    "5": ("📝 Other", types.InputReportReasonOther(), "This user violates Telegram Terms of Service."),
    "6": ("©️ Copyright", types.InputReportReasonCopyright(), "This user is suspected of copyright violation."),
    "7": ("❌ Fake", types.InputReportReasonFake(), "This user is suspected of fake."),
    "8": ("🌍 Geo Irrelevant", types.InputReportReasonGeoIrrelevant(), "This user is suspected of Geo Irrelevant."),
    "9": ("💊 Illegal Drugs", types.InputReportReasonIllegalDrugs(), "This user is suspected of Illegal Drugs."),
    "10": ("📋 Personal Details", types.InputReportReasonPersonalDetails(), "This user is suspected of Personal Details."),
}

TG_POST_REASONS = {
    "1": ("🚫 Spam", types.InputReportReasonSpam(), "This post is spam."),
    "2": ("🔞 Pornography", types.InputReportReasonPornography(), "This post contains pornographic content."),
    "3": ("🔪 Violence", types.InputReportReasonViolence(), "This post promotes violence."),
    "4": ("👶 Child Abuse", types.InputReportReasonChildAbuse(), "This post involves child abuse."),
    "5": ("📝 Other", types.InputReportReasonOther(), "This post violates Telegram Terms of Service."),
    "6": ("©️ Copyright", types.InputReportReasonCopyright(), "This post violates copyright."),
    "7": ("❌ Fake", types.InputReportReasonFake(), "This post is fake or scam."),
    "8": ("💊 Illegal Drugs", types.InputReportReasonIllegalDrugs(), "This post promotes illegal drugs."),
    "9": ("📋 Personal Details", types.InputReportReasonPersonalDetails(), "This post exposes personal details."),
}

INSTA_REASONS = {
    "1": ("🚫 Spam", 1, "This account is spamming"),
    "2": ("❌ Scam", 4, "This account is a scam/fraud"),
    "3": ("🔞 Nudity", 7, "This account posts nudity/sexual content"),
    "4": ("🔪 Violence", 9, "This account promotes violence"),
    "5": ("💊 Drugs", 11, "This account promotes illegal drugs"),
    "6": ("🎭 Impersonation", 4, "This account impersonates someone"),
    "7": ("💬 Harassment", 8, "This account is bullying/harassing"),
    "8": ("©️ Copyright", 12, "This account violates copyright"),
}

# ============ SETTINGS ============
_SETTINGS_CACHE = {"ts": 0, "data": {}}

def get_settings(force=False):
    now = time.time()
    if not force and now - _SETTINGS_CACHE["ts"] < 30 and _SETTINGS_CACHE["data"]:
        return _SETTINGS_CACHE["data"]
    try:
        r = supabase.table("bot_settings").select("*").execute()
        d = {row["key"]: row["value"] for row in (r.data or [])}
    except Exception as e:
        logger.error(f"get_settings: {e}")
        d = {}
    defaults = {
        "report_delay_min": "0.3",
        "report_delay_max": "1.0",
        "support_username": SUPPORT_USERNAME,
        "subscription_required": "true",
        "global_smtp_status": "on",
        "bot_status": "on",
    }
    for k, v in defaults.items():
        d.setdefault(k, v)
    _SETTINGS_CACHE["ts"] = now
    _SETTINGS_CACHE["data"] = d
    return d

def update_setting(key, value):
    try:
        supabase.table("bot_settings").upsert({
            "key": key, "value": str(value),
            "updated_at": datetime.now(TEHRAN).isoformat(),
        }, on_conflict="key").execute()
        _SETTINGS_CACHE["ts"] = 0
        return True
    except Exception as e:
        logger.error(f"update_setting: {e}")
        return False

# ============ SUBSCRIPTION ============
def has_subscription(uid):
    if is_owner(uid):
        return True
    s = get_settings()
    if s.get("subscription_required") != "true":
        return True
    try:
        r = supabase.table("subscriptions").select("active,expires").eq("user_id", uid).execute()
        if not r.data:
            return False
        row = r.data[0]
        if not row.get("active"):
            return False
        exp = row.get("expires")
        if not exp:
            return True
        exp_dt = datetime.fromisoformat(exp.replace("Z", "+00:00"))
        if exp_dt.tzinfo is None:
            exp_dt = TEHRAN.localize(exp_dt)
        return exp_dt > datetime.now(TEHRAN)
    except Exception as e:
        logger.error(f"has_subscription: {e}")
        return False

def db_set_subscription(uid, active=True, expires=None, note=""):
    try:
        supabase.table("subscriptions").upsert({
            "user_id": uid, "active": active,
            "expires": expires.isoformat() if isinstance(expires, datetime) else None,
            "note": note,
            "updated_at": datetime.now(TEHRAN).isoformat(),
        }).execute()
        return True
    except Exception as e:
        logger.error(f"db_set_subscription: {e}")
        return False

def db_list_subscriptions():
    try:
        r = supabase.table("subscriptions").select("*").order("updated_at", desc=True).limit(50).execute()
        return r.data or []
    except Exception as e:
        logger.error(f"db_list_subscriptions: {e}")
        return []

def no_sub_message():
    s = get_settings()
    sup = s.get("support_username", SUPPORT_USERNAME)
    return (
        "⛔ شما اشتراک ندارید!\n\n"
        "برای خرید اشتراک به پشتیبانی پیام بدید:\n"
        f"👤 {sup}\n\n"
        "پس از خرید، مالک اشتراک را برای شما فعال می‌کند."
    )

# ============ USERS / ADMINS ============
def db_add_user(uid):
    try:
        r = supabase.table("users").select("user_id").eq("user_id", uid).execute()
        if not r.data:
            supabase.table("users").insert({"user_id": uid, "lang": "fa"}).execute()
    except Exception as e:
        logger.error(f"db_add_user: {e}")

def db_get_lang(uid):
    try:
        r = supabase.table("users").select("lang").eq("user_id", uid).execute()
        if r.data:
            return r.data[0].get("lang", "fa")
    except Exception as e:
        logger.error(f"db_get_lang: {e}")
    return "fa"

def db_set_lang(uid, lang):
    try:
        supabase.table("users").update({"lang": lang}).eq("user_id", uid).execute()
    except Exception as e:
        logger.error(f"db_set_lang: {e}")

def db_is_blocked(uid):
    try:
        r = supabase.table("users").select("blocked").eq("user_id", uid).execute()
        if r.data:
            return bool(r.data[0].get("blocked"))
    except Exception as e:
        logger.error(f"db_is_blocked: {e}")
    return False

def db_block_user(uid, blocked=True):
    try:
        supabase.table("users").update({"blocked": blocked}).eq("user_id", uid).execute()
    except Exception as e:
        logger.error(f"db_block: {e}")

def db_get_users(limit=50):
    try:
        r = supabase.table("users").select("user_id").order("created_at", desc=True).limit(limit).execute()
        return [u["user_id"] for u in r.data]
    except Exception as e:
        logger.error(f"db_get_users: {e}")
        return []

def db_count_users():
    try:
        r = supabase.table("users").select("user_id", count="exact").execute()
        return r.count or 0
    except Exception as e:
        logger.error(f"db_count_users: {e}")
        return 0

def db_get_all_users():
    try:
        r = supabase.table("users").select("user_id").execute()
        return [u["user_id"] for u in r.data]
    except Exception as e:
        logger.error(f"db_get_all_users: {e}")
        return []

def db_get_blocked_users():
    try:
        r = supabase.table("users").select("user_id").eq("blocked", True).execute()
        return [u["user_id"] for u in r.data]
    except Exception as e:
        logger.error(f"db_get_blocked_users: {e}")
        return []

def db_is_admin(uid):
    try:
        r = supabase.table("admins").select("expires").eq("user_id", uid).execute()
        if not r.data:
            return False
        exp = r.data[0].get("expires")
        if not exp:
            return False
        exp_dt = datetime.fromisoformat(exp.replace("Z", "+00:00"))
        if exp_dt.tzinfo is None:
            exp_dt = TEHRAN.localize(exp_dt)
        return exp_dt > datetime.now(TEHRAN)
    except Exception as e:
        logger.error(f"db_is_admin: {e}")
        return False

def db_add_admin(uid, expires_dt):
    try:
        supabase.table("admins").upsert({
            "user_id": uid, "expires": expires_dt.isoformat(),
            "activated": datetime.now(TEHRAN).isoformat(),
        }).execute()
    except Exception as e:
        logger.error(f"db_add_admin: {e}")

def db_remove_admin(uid):
    try:
        supabase.table("admins").delete().eq("user_id", uid).execute()
    except Exception as e:
        logger.error(f"db_remove_admin: {e}")

def db_list_admins():
    try:
        r = supabase.table("admins").select("*").execute()
        return r.data or []
    except Exception as e:
        logger.error(f"db_list_admins: {e}")
        return []

def is_owner(uid):
    return uid in OWNER_IDS

def is_authorized(uid):
    return is_owner(uid) or db_is_admin(uid)

# ============ TG SESSIONS ============
def session_path(uid, phone):
    safe = "".join(c for c in phone if c.isalnum())
    return os.path.join(SESSIONS_DIR, f"{uid}_{safe}.session")

def save_tg_session_to_supabase(uid, phone, session_file):
    try:
        if not os.path.exists(session_file):
            logger.error(f"save_tg_session_to_supabase: file not exists {session_file}")
            return False
        with open(session_file, "r", encoding="utf-8") as f:
            content = f.read()
        if not content.strip():
            return False
        supabase.table("tg_sessions_data").upsert({
            "owner_id": uid, "phone": phone,
            "session_content": content,
            "updated_at": datetime.now(TEHRAN).isoformat(),
        }, on_conflict="owner_id,phone").execute()
        return True
    except Exception as e:
        logger.error(f"save_tg_session_to_supabase: {e}")
        return False

def restore_tg_session_from_supabase(uid, phone, session_file):
    if os.path.exists(session_file):
        return True
    try:
        r = supabase.table("tg_sessions_data").select("session_content").eq("owner_id", uid).eq("phone", phone).execute()
        if r.data and r.data[0].get("session_content"):
            os.makedirs(os.path.dirname(session_file) or ".", exist_ok=True)
            with open(session_file, "w", encoding="utf-8") as f:
                f.write(r.data[0]["session_content"])
            logger.info(f"session restored from Supabase: {phone}")
            return True
    except Exception as e:
        logger.error(f"restore_tg_session_from_supabase: {e}")
    return False

def db_get_tg_accounts(uid):
    try:
        r = supabase.table("tg_accounts").select("*").eq("owner_id", uid).execute()
        logger.info(f"db_get_tg_accounts uid={uid} -> {len(r.data or [])}")
        return r.data or []
    except Exception as e:
        logger.error(f"db_get_tg_accounts: {e}")
        return []

def db_add_tg_account(uid, phone, session_file, api_id, api_hash, name="", username="", tg_user_id=""):
    try:
        r = supabase.table("tg_accounts").select("id").eq("owner_id", uid).eq("phone", phone).execute()
        payload = {
            "owner_id": uid, "phone": phone, "session_file": session_file,
            "api_id": api_id, "api_hash": api_hash,
            "name": name, "username": username, "tg_user_id": tg_user_id,
        }
        if r.data:
            supabase.table("tg_accounts").update(payload).eq("owner_id", uid).eq("phone", phone).execute()
            logger.info(f"tg account updated uid={uid} phone={phone}")
        else:
            supabase.table("tg_accounts").insert(payload).execute()
            logger.info(f"tg account inserted uid={uid} phone={phone}")
    except Exception as e:
        logger.error(f"db_add_tg_account: {e}")

def db_remove_tg_account(uid, phone):
    try:
        supabase.table("tg_sessions_data").delete().eq("owner_id", uid).eq("phone", phone).execute()
        r = supabase.table("tg_accounts").select("session_file").eq("owner_id", uid).eq("phone", phone).execute()
        for row in r.data or []:
            sf = row.get("session_file")
            if sf and os.path.exists(sf):
                try:
                    os.remove(sf)
                except Exception:
                    pass
        supabase.table("tg_accounts").delete().eq("owner_id", uid).eq("phone", phone).execute()
    except Exception as e:
        logger.error(f"db_remove_tg_account: {e}")

def active_accounts(uid):
    res = []
    for a in db_get_tg_accounts(uid):
        phone = a.get("phone")
        sf = a.get("session_file") or session_path(uid, phone)
        if not os.path.exists(sf):
            restore_tg_session_from_supabase(uid, phone, sf)
        if os.path.exists(sf):
            res.append(a)
    return res

# ============ STATS / TICKETS / FORCE CHANNELS ============
def db_get_stats():
    try:
        r = supabase.table("stats").select("*").eq("id", 1).execute()
        if r.data:
            return r.data[0]
    except Exception as e:
        logger.error(f"db_get_stats: {e}")
    return {"total_reports": 0, "total_operations": 0}

def db_inc_reports(n):
    try:
        cur = db_get_stats()
        supabase.table("stats").update({"total_reports": cur.get("total_reports", 0) + n}).eq("id", 1).execute()
    except Exception as e:
        logger.error(f"db_inc_reports: {e}")

def db_inc_operations():
    try:
        cur = db_get_stats()
        supabase.table("stats").update({"total_operations": cur.get("total_operations", 0) + 1}).eq("id", 1).execute()
    except Exception as e:
        logger.error(f"db_inc_operations: {e}")

def db_reset_stats():
    try:
        supabase.table("stats").update({"total_reports": 0, "total_operations": 0}).eq("id", 1).execute()
    except Exception as e:
        logger.error(f"db_reset_stats: {e}")

def db_get_force_channels():
    try:
        r = supabase.table("force_channels").select("channel").execute()
        return [row["channel"] for row in (r.data or [])]
    except Exception as e:
        logger.error(f"db_get_force_channels: {e}")
        return []

def db_add_force_channel(ch):
    try:
        supabase.table("force_channels").upsert({"channel": ch}).execute()
    except Exception as e:
        logger.error(f"db_add_force_channel: {e}")

def db_clear_force_channels():
    try:
        supabase.table("force_channels").delete().neq("channel", "").execute()
    except Exception as e:
        logger.error(f"db_clear_force_channels: {e}")

def db_add_ticket(uid, msg):
    try:
        supabase.table("support_tickets").insert({"user_id": uid, "msg": msg}).execute()
    except Exception as e:
        logger.error(f"db_add_ticket: {e}")

def db_get_tickets(limit=20):
    try:
        r = supabase.table("support_tickets").select("*").order("created_at", desc=True).limit(limit).execute()
        return r.data or []
    except Exception as e:
        logger.error(f"db_get_tickets: {e}")
        return []

def db_log_operation(uid, op_type, target, success, failed):
    try:
        supabase.table("operation_logs").insert({
            "user_id": uid, "op_type": op_type,
            "target": target, "success": success, "failed": failed,
        }).execute()
    except Exception as e:
        logger.error(f"db_log_operation: {e}")

# ============ SMTP / RECIPIENTS ============
def db_get_smtp(uid):
    try:
        r = supabase.table("admin_smtp").select("*").eq("owner_id", uid).execute()
        return r.data or []
    except Exception as e:
        logger.error(f"db_get_smtp: {e}")
        return []

def db_add_smtp(uid, email, password):
    try:
        supabase.table("admin_smtp").upsert({
            "owner_id": uid, "email": email, "password": password,
            "active": True,
            "created_at": datetime.now(TEHRAN).isoformat(),
        }, on_conflict="owner_id,email").execute()
    except Exception as e:
        logger.error(f"db_add_smtp: {e}")

def db_del_smtp(uid, email):
    try:
        supabase.table("admin_smtp").delete().eq("owner_id", uid).eq("email", email).execute()
    except Exception as e:
        logger.error(f"db_del_smtp: {e}")

def db_set_smtp_active(uid, email, active):
    try:
        supabase.table("admin_smtp").update({"active": active}).eq("owner_id", uid).eq("email", email).execute()
    except Exception as e:
        logger.error(f"db_set_smtp_active: {e}")

def db_get_recipients(uid):
    try:
        r = supabase.table("admin_recipients").select("email").eq("owner_id", uid).execute()
        return [x["email"] for x in (r.data or [])]
    except Exception as e:
        logger.error(f"db_get_recipients: {e}")
        return []

def db_add_recipient(uid, email):
    try:
        supabase.table("admin_recipients").upsert({
            "owner_id": uid, "email": email,
        }, on_conflict="owner_id,email").execute()
    except Exception as e:
        logger.error(f"db_add_recipient: {e}")

def db_clear_recipients(uid):
    try:
        supabase.table("admin_recipients").delete().eq("owner_id", uid).execute()
    except Exception as e:
        logger.error(f"db_clear_recipients: {e}")

async def send_support_to_owner(bot, uid, sender_name, text):
    for oid in OWNER_IDS:
        try:
            kb = [
                [Button.inline("🚫 بلاک کاربر", f"sup_block_{uid}", style="danger")],
                [Button.inline("✍️ پاسخ دادن", f"sup_reply_{uid}", style="primary")],
            ]
            await bot.send_message(
                oid,
                "🎧 **پیام جدید از پشتیبانی**\n\n"
                f"👤 از: `{uid}`\n"
                f"📛 نام: {sender_name or 'نامشخص'}\n\n"
                f"💬 محتوای پیام:\n{text}",
                buttons=kb
            )
        except Exception as e:
            logger.error(f"send_support_to_owner: {e}")

# ============ INSTAGRAM CORE ============
def insta_session_file(username):
    safe = "".join(c for c in username if c.isalnum() or c in "._-")
    return os.path.join(INSTA_SESSIONS_DIR, safe + ".txt")

def db_get_insta_accounts():
    try:
        r = supabase.table("insta_accounts").select("*").execute()
        return {row["username"]: row for row in (r.data or [])}
    except Exception as e:
        logger.error(f"db_get_insta_accounts: {e}")
        return {}

def db_add_insta_account(username, session_file, source="login"):
    try:
        supabase.table("insta_accounts").upsert({
            "username": username, "session_file": session_file,
            "source": source,
            "added_at": datetime.now(TEHRAN).isoformat(),
        }).execute()
    except Exception as e:
        logger.error(f"db_add_insta_account: {e}")

def db_remove_insta_account(username):
    try:
        supabase.table("insta_sessions_data").delete().eq("username", username).execute()
        r = supabase.table("insta_accounts").select("session_file").eq("username", username).execute()
        for row in r.data or []:
            sf = row.get("session_file")
            if sf and os.path.exists(sf):
                try:
                    os.remove(sf)
                except Exception:
                    pass
        supabase.table("insta_accounts").delete().eq("username", username).execute()
    except Exception as e:
        logger.error(f"db_remove_insta_account: {e}")

def save_insta_session_to_supabase(username, session_file):
    try:
        if not os.path.exists(session_file):
            return False
        with open(session_file, "r", encoding="utf-8") as f:
            content = f.read()
        if not content.strip():
            return False
        supabase.table("insta_sessions_data").upsert({
            "username": username, "session_content": content,
            "updated_at": datetime.now(TEHRAN).isoformat(),
        }, on_conflict="username").execute()
        return True
    except Exception as e:
        logger.error(f"save_insta_session_to_supabase: {e}")
        return False

def restore_insta_session_from_supabase(username, session_file):
    if os.path.exists(session_file):
        return True
    try:
        r = supabase.table("insta_sessions_data").select("session_content").eq("username", username).execute()
        if r.data and r.data[0].get("session_content"):
            os.makedirs(os.path.dirname(session_file) or ".", exist_ok=True)
            with open(session_file, "w", encoding="utf-8") as f:
                f.write(r.data[0]["session_content"])
            logger.info(f"IG session restored: {username}")
            return True
    except Exception as e:
        logger.error(f"restore_insta_session_from_supabase: {e}")
    return False

def save_insta_session_txt(username, settings_dict):
    path = insta_session_file(username)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(settings_dict, f, ensure_ascii=False, indent=2)
        save_insta_session_to_supabase(username, path)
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
        restore_insta_session_from_supabase(username, sf)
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
    ok = 0
    fail = 0
    for i in range(count):
        try:
            cl.user_stories(uid)
            ok += 1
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
    ok = 0
    fail = 0
    for i in range(count):
        try:
            cl.user_follow(uid)
            ok += 1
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
    ok = 0
    fail = 0
    for i in range(count):
        try:
            cl.media_like(pk)
            ok += 1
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
    ok = 0
    fail = 0
    for i, c in enumerate(comments_list):
        try:
            cl.media_comment(pk, c)
            ok += 1
        except PleaseWaitFewMinutes:
            return ok, fail + (len(comments_list) - i), "PleaseWait"
        except Exception:
            fail += 1
        if i < len(comments_list) - 1:
            time.sleep(random.uniform(delay_min, delay_max))
    return ok, fail, None

def ig_seen_blocking(key, target_username, count, delay_min=1.0, delay_max=3.0):
    cl, err = insta_load_client(key)
    if err:
        return 0, count, err
    try:
        uid = cl.user_id_from_username(target_username)
    except UserNotFound:
        return 0, count, "کاربر هدف پیدا نشد"
    except Exception as e:
        return 0, count, str(e)[:80]
    ok = 0
    fail = 0
    for i in range(count):
        try:
            cl.user_stories(uid)
            ok += 1
        except Exception:
            fail += 1
        if i < count - 1:
            time.sleep(random.uniform(delay_min, delay_max))
    return ok, fail, None

def ig_share_blocking(key, media_url_or_pk, count, delay_min=2.0, delay_max=5.0):
    cl, err = insta_load_client(key)
    if err:
        return 0, count, err
    try:
        pk = cl.media_pk_from_url(media_url_or_pk) if "instagram.com" in media_url_or_pk else media_url_or_pk
    except Exception:
        return 0, count, "لینک پست نامعتبر"
    ok = 0
    fail = 0
    for i in range(count):
        try:
            cl.media_share(pk, "")
            ok += 1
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
    ok = 0
    fail = 0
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
    ok = 0
    fail = 0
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

# ============ KEYBOARDS ============
def main_menu_keyboard(user_id):
    lang = db_get_lang(user_id) or "fa"
    if not (is_owner(user_id) or db_is_admin(user_id)):
        return None
    kb = [
        [
            Button.inline("📧 ایمیل ریپورتر" if lang == "fa" else "📧 Email Reporter", "menu_email", style="primary"),
            Button.inline("🚫 تلگرام ریپورتر" if lang == "fa" else "🚫 Telegram Reporter", "menu_telegram", style="primary"),
        ],
        [
            Button.inline("📸 خدمات اینستاگرام" if lang == "fa" else "📸 Instagram Services", "menu_ig", style="primary"),
            Button.inline("🌐 تغییر زبان" if lang == "fa" else "🌐 Change Language", "change_lang", style="primary"),
        ],
        [
            Button.inline("🎧 پشتیبانی" if lang == "fa" else "🎧 Support", "support_menu", style="primary"),
            Button.inline("📊 آمار من" if lang == "fa" else "📊 My Stats", "my_stats", style="primary"),
        ],
    ]
    if is_owner(user_id):
        kb.append([Button.inline("👑 پنل مالک" if lang == "fa" else "👑 Owner Panel", "owner_panel", style="primary")])
        kb.append([Button.inline("➕ افزودن ادمین" if lang == "fa" else "➕ Add Admin", "add_admin", style="primary")])
    return kb

def owner_panel_keyboard(user_id):
    lang = db_get_lang(user_id) or "fa"
    return [
        [
            Button.inline("📢 پیام همگانی" if lang == "fa" else "📢 Broadcast", "em_broadcast", style="primary"),
            Button.inline("👤 پیام به کاربر" if lang == "fa" else "👤 Message User", "em_msg_user", style="primary"),
        ],
        [
            Button.inline("🚫 بلاک کاربر" if lang == "fa" else "🚫 Block User", "em_block", style="primary"),
            Button.inline("✅ آنبلاک کاربر" if lang == "fa" else "✅ Unblock User", "em_unblock", style="primary"),
        ],
        [
            Button.inline("➕ افزودن ادمین جدید" if lang == "fa" else "➕ Add New Admin", "add_admin", style="primary"),
            Button.inline("📋 لیست ادمین‌ها" if lang == "fa" else "📋 Admin List", "list_admins", style="primary"),
        ],
        [
            Button.inline("📢 مدیریت کانال اجباری" if lang == "fa" else "📢 Manage Force Channel", "em_force_channel", style="primary"),
        ],
        [
            Button.inline("🎫 تیکت‌های پشتیبانی" if lang == "fa" else "🎫 Support Tickets", "owner_tickets", style="primary"),
        ],
        [
            Button.inline("📊 آمار کلی ربات" if lang == "fa" else "📊 Bot Stats", "owner_stats", style="primary"),
            Button.inline("⚠️ کاربران بلاک‌شده" if lang == "fa" else "⚠️ Blocked Users", "owner_blocked_list", style="primary"),
        ],
        [
            Button.inline("🗑 حذف ادمین" if lang == "fa" else "🗑 Remove Admin", "owner_remove_admin", style="primary"),
            Button.inline("📅 تمدید اشتراک ادمین" if lang == "fa" else "📅 Extend Admin", "owner_extend_admin", style="primary"),
        ],
        [
            Button.inline("💎 اشتراک‌ها" if lang == "fa" else "💎 Subscriptions", "owner_subs", style="success"),
            Button.inline("🎁 فعال‌سازی اشتراک" if lang == "fa" else "🎁 Activate Sub", "owner_sub_add", style="success"),
        ],
        [
            Button.inline("⚙️ تنظیمات سرعت" if lang == "fa" else "⚙️ Speed Settings", "owner_settings", style="primary"),
            Button.inline("🎧 پشتیبانی" if lang == "fa" else "🎧 Support Username", "owner_support", style="primary"),
        ],
        [
            Button.inline("📸 اکانت IG" if lang == "fa" else "📸 IG Accounts", "owner_ig", style="primary"),
            Button.inline("📱 سشن TG" if lang == "fa" else "📱 TG Sessions", "owner_tg", style="primary"),
        ],
        [
            Button.inline("♻️ ریست" if lang == "fa" else "♻️ Reset", "owner_reset", style="primary"),
        ],
        [Button.inline("🔙 بازگشت به منوی اصلی" if lang == "fa" else "🔙 Back to Main Menu", "back_main", style="primary")],
    ]

def email_menu_keyboard(user_id):
    lang = db_get_lang(user_id) or "fa"
    kb = []
    if lang == "fa":
        kb.append([Button.inline("➕ افزودن SMTP", "em_smtp_add", style="primary"),
                   Button.inline("📋 لیست SMTP", "em_smtp_list", style="primary")])
        kb.append([Button.inline("🟢 فعال‌سازی ارسال‌کننده", "em_activate", style="primary"),
                   Button.inline("📧 ارسال تکی", "em_single_send", style="primary")])
        kb.append([Button.inline("📨 ارسال گروهی", "em_bulk_send", style="primary"),
                   Button.inline("👥 لیست گیرنده‌ها", "em_recips", style="primary")])
        kb.append([Button.inline("➕ افزودن گیرنده", "em_add_recip", style="primary"),
                   Button.inline("🗑 پاک‌کردن گیرنده‌ها", "em_clear_recip", style="primary")])
        kb.append([Button.inline("📊 آمار زنده", "em_stats", style="primary")])
        kb.append([Button.inline("🔙 بازگشت به منوی اصلی", "back_main", style="primary")])
    else:
        kb.append([Button.inline("➕ ADD SMTP", "em_smtp_add", style="primary"),
                   Button.inline("📋 SMTP LIST", "em_smtp_list", style="primary")])
        kb.append([Button.inline("🟢 ACTIVATE SENDER", "em_activate", style="primary"),
                   Button.inline("📧 SEND SINGLE", "em_single_send", style="primary")])
        kb.append([Button.inline("📨 BULK SEND", "em_bulk_send", style="primary"),
                   Button.inline("👥 RECIPIENTS LIST", "em_recips", style="primary")])
        kb.append([Button.inline("➕ ADD RECIPIENT", "em_add_recip", style="primary"),
                   Button.inline("🗑 CLEAR RECIPIENTS", "em_clear_recip", style="primary")])
        kb.append([Button.inline("📊 LIVE STATS", "em_stats", style="primary")])
        kb.append([Button.inline("🔙 BACK TO MAIN MENU", "back_main", style="primary")])
    return kb

def force_channel_keyboard(user_id):
    lang = db_get_lang(user_id) or "fa"
    return [
        [
            Button.inline("➕ افزودن کانال" if lang == "fa" else "➕ ADD CHANNEL", "em_fc_add", style="primary"),
            Button.inline("➖ حذف کانال" if lang == "fa" else "➖ REMOVE CHANNEL", "em_fc_remove", style="primary"),
        ],
        [
            Button.inline("📋 لیست کانال‌ها" if lang == "fa" else "📋 CHANNEL LIST", "em_fc_list", style="primary"),
            Button.inline("🔙 بازگشت" if lang == "fa" else "🔙 BACK", "em_back", style="primary"),
        ],
    ]

def telegram_menu_keyboard(user_id):
    lang = db_get_lang(user_id) or "fa"
    kb = []
    kb.append([
        Button.inline("🚫 ریپورت کانال/گروه" if lang == "fa" else "🚫 REPORT CHANNEL/GROUP", "tg_report", style="primary"),
        Button.inline("📝 ریپورت پست" if lang == "fa" else "📝 REPORT POST", "tg_report_post", style="primary"),
    ])
    kb.append([
        Button.inline("👤 ریپورت پروفایل" if lang == "fa" else "👤 REPORT PROFILE", "tg_report_profile", style="primary"),
        Button.inline("🤖 ریپورت ربات" if lang == "fa" else "🤖 REPORT BOT", "tg_report_bot", style="primary"),
    ])
    kb.append([
        Button.inline("👤 ریپورت اکانت" if lang == "fa" else "👤 REPORT ACCOUNT", "tg_report_account", style="primary"),
        Button.inline("📋 ریپورت دستی" if lang == "fa" else "📋 MANUAL REPORT", "tg_manual_report", style="primary"),
    ])
    kb.append([
        Button.inline("➕ افزودن اکانت" if lang == "fa" else "➕ ADD ACCOUNT", "tg_add_acc", style="primary"),
        Button.inline("📋 لیست اکانت‌ها" if lang == "fa" else "📋 LIST ACCOUNTS", "tg_list_all", style="primary"),
    ])
    kb.append([
        Button.inline("🗑 حذف اکانت" if lang == "fa" else "🗑 DELETE ACCOUNT", "tg_del_acc", style="primary"),
        Button.inline("🔙 بازگشت به منوی اصلی" if lang == "fa" else "🔙 BACK TO MAIN MENU", "back_main", style="primary"),
    ])
    return kb

def ig_services_menu_keyboard(user_id):
    lang = db_get_lang(user_id) or "fa"
    if lang == "fa":
        kb = [
            [Button.inline("👁 ویو", "ig_srv_view", style="primary"),
             Button.inline("👥 فالوور", "ig_srv_followers", style="primary")],
            [Button.inline("❤️ لایک", "ig_srv_likes", style="primary"),
             Button.inline("💬 کامنت", "ig_srv_comments", style="primary")],
            [Button.inline("📖 سین", "ig_srv_seen", style="primary"),
             Button.inline("🔄 ریپست/شیر", "ig_srv_share", style="primary")],
            [Button.inline("📸 ریپورت پست", "ig_srv_report_post", style="primary"),
             Button.inline("👤 ریپورت پروفایل", "ig_srv_report_profile", style="primary")],
            [Button.inline("➕ افزودن اکانت IG", "ig_add", style="primary"),
             Button.inline("📋 لیست اکانت‌ها", "ig_list", style="primary")],
            [Button.inline("🗑 حذف اکانت IG", "ig_del", style="primary")],
            [Button.inline("🔙 بازگشت به منوی اصلی", "back_main", style="primary")],
        ]
    else:
        kb = [
            [Button.inline("👁 VIEW", "ig_srv_view", style="primary"),
             Button.inline("👥 FOLLOWERS", "ig_srv_followers", style="primary")],
            [Button.inline("❤️ LIKES", "ig_srv_likes", style="primary"),
             Button.inline("💬 COMMENTS", "ig_srv_comments", style="primary")],
            [Button.inline("📖 SEEN", "ig_srv_seen", style="primary"),
             Button.inline("🔄 SHARE", "ig_srv_share", style="primary")],
            [Button.inline("📸 REPORT POST", "ig_srv_report_post", style="primary"),
             Button.inline("👤 REPORT PROFILE", "ig_srv_report_profile", style="primary")],
            [Button.inline("➕ ADD IG ACCOUNT", "ig_add", style="primary"),
             Button.inline("📋 LIST ACCOUNTS", "ig_list", style="primary")],
            [Button.inline("🗑 DELETE IG ACCOUNT", "ig_del", style="primary")],
            [Button.inline("🔙 BACK TO MAIN MENU", "back_main", style="primary")],
        ]
    return kb

def ig_account_select_keyboard(user_id, action_code):
    lang = db_get_lang(user_id) or "fa"
    accs = db_get_insta_accounts()
    kb = []
    for u in list(accs.keys())[:30]:
        kb.append([Button.inline(f"@{u}", f"ig_pick_{action_code}_{u}", style="primary")])
    kb.append([Button.inline("✅ همه" if lang == "fa" else "✅ All", f"ig_pick_{action_code}_ALL", style="success")])
    kb.append([Button.inline("🔙 بازگشت" if lang == "fa" else "🔙 BACK", "menu_ig", style="primary")])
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

def reason_keyboard():
    buttons = []
    row = []
    for i in range(1, 11):
        reason_name = TG_CHANNEL_REASONS[str(i)][0] if str(i) in TG_CHANNEL_REASONS else "?"
        row.append(Button.inline(reason_name, "tg_reason_" + str(i), style="primary"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([Button.inline("🔙 Back", "tg_back", style="primary")])
    return buttons

def join_question_keyboard(lang):
    return [
        [
            Button.inline("✅ جوین شوند" if lang == "fa" else "✅ JOIN", "join_yes", style="primary"),
            Button.inline("❌ جوین نشوند" if lang == "fa" else "❌ NO JOIN", "join_no", style="primary"),
        ]
    ]

def cancel_keyboard(lang):
    return [[Button.inline("🛑 لغو عملیات" if lang == "fa" else "🛑 CANCEL OPERATION", "cancel_operation", style="danger")]]

def admin_duration_keyboard(lang):
    return [
        [Button.inline("1 ساعت" if lang == "fa" else "1 hour", "adm_1h", style="primary"),
         Button.inline("1 روز" if lang == "fa" else "1 day", "adm_1d", style="primary")],
        [Button.inline("1 هفته" if lang == "fa" else "1 week", "adm_1w", style="primary"),
         Button.inline("1 ماه" if lang == "fa" else "1 month", "adm_1m", style="primary")],
        [Button.inline("3 ماه" if lang == "fa" else "3 months", "adm_3m", style="primary"),
         Button.inline("6 ماه" if lang == "fa" else "6 months", "adm_6m", style="primary")],
        [Button.inline("1 سال" if lang == "fa" else "1 year", "adm_1y", style="primary"),
         Button.inline("🔙 برگشت" if lang == "fa" else "🔙 Back", "owner_panel", style="primary")],
    ]

def extend_duration_keyboard(lang):
    return [
        [Button.inline("+1 ساعت" if lang == "fa" else "+1 hour", "ext_1h", style="primary"),
         Button.inline("+1 روز" if lang == "fa" else "+1 day", "ext_1d", style="primary")],
        [Button.inline("+1 هفته" if lang == "fa" else "+1 week", "ext_1w", style="primary"),
         Button.inline("+1 ماه" if lang == "fa" else "+1 month", "ext_1m", style="primary")],
        [Button.inline("+3 ماه" if lang == "fa" else "+3 months", "ext_3m", style="primary"),
         Button.inline("+6 ماه" if lang == "fa" else "+6 months", "ext_6m", style="primary")],
        [Button.inline("+1 سال" if lang == "fa" else "+1 year", "ext_1y", style="primary"),
         Button.inline("🔙 برگشت" if lang == "fa" else "🔙 Back", "owner_panel", style="primary")],
    ]

def sub_duration_keyboard():
    return [
        [Button.inline("1 روز", "sub_1d", style="primary"), Button.inline("1 هفته", "sub_1w", style="primary")],
        [Button.inline("1 ماه", "sub_1m", style="primary"), Button.inline("3 ماه", "sub_3m", style="primary")],
        [Button.inline("6 ماه", "sub_6m", style="primary"), Button.inline("1 سال", "sub_1y", style="primary")],
        [Button.inline("دائمی", "sub_forever", style="success")],
        [Button.inline("🔙", "owner_panel", style="primary")],
    ]

def support_menu_keyboard(lang):
    return [
        [Button.inline("✍️ ارسال پیام به پشتیبانی" if lang == "fa" else "✍️ Send Message to Support", "support_new", style="primary")],
        [Button.inline("📋 تیکت‌های من" if lang == "fa" else "📋 My Tickets", "support_my", style="primary")],
        [Button.inline("🔙 بازگشت" if lang == "fa" else "🔙 BACK", "back_main", style="primary")],
    ]

def insta_reason_kb():
    kb, row = [], []
    for k in sorted(INSTA_REASONS.keys(), key=int):
        row.append(Button.inline(INSTA_REASONS[k][0], f"ig_reason_{k}", style="primary"))
        if len(row) == 2:
            kb.append(row)
            row = []
    if row:
        kb.append(row)
    kb.append([Button.inline("🔙", "menu_ig", style="primary")])
    return kb

# ============ STATE ============
USER_STATE = {}
ACTIVE_OPS = {}
REPORT_OPERATIONS = {}
RUNNING_TASKS = {}

def cancel_user_task(uid):
    t = RUNNING_TASKS.pop(uid, None)
    if t and not t.done():
        t.cancel()
    ACTIVE_OPS[uid] = False

def gen_op_id():
    return str(random.randint(100000, 999999))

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

async def send_log(bot, text):
    if not LOG_CHAT_ID:
        return
    try:
        await bot.send_message(LOG_CHAT_ID, text)
    except Exception as e:
        logger.error(f"log err: {e}")

# ============ START ============
async def start_handler(event):
    uid = event.sender_id
    USER_STATE.pop(uid, None)
    ACTIVE_OPS.pop(uid, None)
    cancel_user_task(uid)

    if db_is_blocked(uid):
        await event.reply("🚫 بلاک هستید" if db_get_lang(uid) == "fa" else "🚫 You are blocked")
        return
    db_add_user(uid)
    lang = db_get_lang(uid)

    if not has_subscription(uid):
        await event.reply(
            "👋 خوش آمدید!\n\n" + no_sub_message(),
            buttons=main_menu_keyboard(uid))
        return

    if not is_authorized(uid):
        await event.reply("⛔ دسترسی ندارید.")
        return

    await event.reply(
        "✅ به ربات Report gram خوش امدید" if lang == "fa" else "✅ Welcome to SHIKH REPORTER Bot",
        buttons=main_menu_keyboard(uid)
    )

# ============ CALLBACK ============
async def callback_handler(event):
    data = event.data.decode('utf-8')
    uid = event.sender_id
    lang = db_get_lang(uid) or "fa"

    if data in ("lang_fa", "lang_en", "set_lang_fa", "set_lang_en"):
        l = "fa" if data.endswith("fa") else "en"
        db_set_lang(uid, l)
        await event.edit("✅", buttons=main_menu_keyboard(uid))
        return

    if data == "change_lang":
        await event.edit("🌍", buttons=[[
            Button.inline("فارسی", "set_lang_fa", style="primary"),
            Button.inline("English", "set_lang_en", style="primary")]])
        return

    if data == "support_menu":
        await event.edit(
            "🎧 **پشتیبانی**\n\n"
            "هر سوال یا مشکلی دارید، همین‌جا بپرسید. پیام شما مستقیم برای مالک ارسال می‌شود.",
            buttons=support_menu_keyboard(lang))
        return

    if data == "support_new":
        USER_STATE[uid] = {"section": "support", "step": "waiting_message"}
        await event.edit(
            "🎧 پیام خود را بنویسید و ارسال کنید:",
            buttons=[[Button.inline("🔙 بازگشت" if lang == "fa" else "BACK", "support_menu", style="primary")]])
        return

    if data == "support_my":
        tickets = db_get_tickets(50)
        mine = [t for t in tickets if t.get("user_id") == uid]
        if not mine:
            await event.edit("📭 تیکتی ندارید" if lang == "fa" else "📭 No tickets",
                             buttons=[[Button.inline("🔙", "support_menu", style="primary")]])
            return
        text = "📋 تیکت‌های شما:\n\n"
        for i, t in enumerate(mine[-10:], 1):
            text += str(i) + ") " + str(t.get("msg", ""))[:80] + "\n---\n"
        await event.edit(text, buttons=[[Button.inline("🔙", "support_menu", style="primary")]])
        return

    if data == "back_main":
        USER_STATE.pop(uid, None)
        ACTIVE_OPS.pop(uid, None)
        cancel_user_task(uid)
        await event.edit("✅ منوی اصلی" if lang == "fa" else "✅ Main Menu",
                         buttons=main_menu_keyboard(uid))
        return

    if not has_subscription(uid):
        await event.answer("⛔ اشتراک ندارید! با پشتیبانی تماس بگیرید.", alert=True)
        await event.edit("⛔ **دسترسی محدود**\n\n" + no_sub_message(),
                         buttons=main_menu_keyboard(uid))
        return

    if not is_authorized(uid):
        await event.answer("⛔ دسترسی ندارید", alert=True)
        return

    if data == "menu_email":
        await event.edit("📧 **ایمیل ریپورتر**" if lang == "fa" else "📧 **Email Reporter**",
                         buttons=email_menu_keyboard(uid))
        return

    if data == "menu_telegram":
        await event.edit("🚫 **تلگرام ریپورتر**" if lang == "fa" else "🚫 **Telegram Reporter**",
                         buttons=telegram_menu_keyboard(uid))
        return

    if data == "menu_ig":
        if not INSTAGRAPI_OK:
            await event.answer("instagrapi نصب نیست", alert=True)
            return
        await event.edit("📸 **خدمات اینستاگرام**" if lang == "fa" else "📸 **Instagram Services**",
                         buttons=ig_services_menu_keyboard(uid))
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
        if not INSTAGRAPI_OK:
            await event.answer("instagrapi نصب نیست", alert=True)
            return
        USER_STATE[uid] = {"section": "ig_add", "step": "creds"}
        await event.edit(
            "📝 یوزرنیم و پسورد اکانت‌های IG را بفرستید:\n\n"
            "فرمت هر خط:\n`username:password`\n\n"
            "می‌توانید چند خط بفرستید تا همه اضافه شوند.\n"
            "یا فایل txt آپلود کنید.",
            buttons=[[Button.inline("🔙", "menu_ig", style="primary")]])
        return

    if data == "ig_list":
        await _ig_list(event, uid)
        return

    if data == "ig_del":
        await _ig_del_menu(event, uid)
        return

    if data.startswith("ig_delacc_"):
        u = data.replace("ig_delacc_", "")
        db_remove_insta_account(u)
        await event.answer("✅ حذف شد", alert=True)
        await _ig_del_menu(event, uid)
        return

    if data.startswith("tg_"):
        await telegram_callback(event, data, uid, lang)
        return

    if data == "my_stats":
        s = db_get_stats()
        await event.edit(f"📊 آمار شما\n\n📱 TG: {len(db_get_tg_accounts(uid))}\n"
                         f"📸 IG: {len(db_get_insta_accounts())}\n"
                         f"✅ کل: {s.get('total_reports', 0)}\n"
                         f"🚀 عملیات: {s.get('total_operations', 0)}",
                         buttons=[[Button.inline("🔙", "back_main", style="primary")]])
        return

    if data == "owner_panel" and is_owner(uid):
        await event.edit("👑 پنل مالک" if lang == "fa" else "👑 Owner Panel",
                         buttons=owner_panel_keyboard(uid))
        return

    if data.startswith("owner_"):
        await owner_callback(event, data, uid, lang)
        return

    if data.startswith("adm_"):
        await adm_callback(event, data, uid, lang)
        return

    if data.startswith("sub_"):
        await sub_callback(event, data, uid, lang)
        return

    if data.startswith("ext_"):
        await ext_callback(event, data, uid, lang)
        return

    if data.startswith("em_"):
        await email_callback(event, data, uid, lang)
        return

    if data == "cancel_operation":
        ACTIVE_OPS[uid] = False
        USER_STATE.pop(uid, None)
        cancel_user_task(uid)
        await event.answer("🛑 لغو شد" if lang == "fa" else "🛑 Cancelled", alert=True)
        await event.edit("🛑 لغو" if lang == "fa" else "🛑 Cancelled",
                         buttons=[[Button.inline("🔙", "back_main", style="primary")]])
        return

    if data.startswith("sup_block_"):
        if not is_owner(uid):
            await event.answer("⛔ Unauthorized", alert=True)
            return
        target = int(data.replace("sup_block_", ""))
        db_block_user(target, True)
        await event.answer("🚫 بلاک شد", alert=True)
        try:
            await event.edit(event.message.text + "\n\n🚫 بلاک شده")
        except Exception:
            pass
        return

    if data.startswith("sup_reply_"):
        if not is_owner(uid):
            await event.answer("⛔ Unauthorized", alert=True)
            return
        target = int(data.replace("sup_reply_", ""))
        USER_STATE[uid] = {"action": "reply_user", "step": "waiting_reply", "target_user": target}
        await event.answer("✍️ پاسخ خود را بنویسید و ارسال کنید", alert=True)
        return

    await event.answer("؟")

# ============ IG SERVICE CALLBACKS ============
IG_SERVICE_MAP = {
    "ig_srv_view": ("view", "👁 ویو", "username"),
    "ig_srv_followers": ("followers", "👥 فالوور", "username"),
    "ig_srv_likes": ("likes", "❤️ لایک", "media"),
    "ig_srv_comments": ("comments", "💬 کامنت", "media"),
    "ig_srv_seen": ("seen", "📖 سین", "username"),
    "ig_srv_share": ("share", "🔄 شیر", "media"),
    "ig_srv_report_post": ("report_post", "📸 ریپورت پست", "media"),
    "ig_srv_report_profile": ("report_profile", "👤 ریپورت پروفایل", "username"),
}

async def ig_service_callback(event, data, uid, lang):
    if data not in IG_SERVICE_MAP:
        await event.answer("؟")
        return
    action, label, target_type = IG_SERVICE_MAP[data]
    accs = db_get_insta_accounts()
    if not accs:
        await event.answer("❌ اکانت IG ندارید. اول اضافه کنید", alert=True)
        return
    USER_STATE[uid] = {"section": "ig_service", "action": action, "label": label,
                       "target_type": target_type, "step": "select_account"}
    await event.edit(
        f"{label}\n\n👥 انتخاب اکانت:",
        buttons=ig_account_select_keyboard(uid, action))

async def ig_pick_callback(event, data, uid, lang):
    state = USER_STATE.get(uid)
    if not state or state.get("section") != "ig_service":
        await event.answer("منقضی", alert=True)
        return
    parts = data.split("_", 3)
    if len(parts) < 4:
        await event.answer("؟")
        return
    action = parts[2]
    who = parts[3]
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
        await event.edit("🔗 لینک پست هدف:")
    return

async def ig_count_callback(event, data, uid, lang):
    state = USER_STATE.get(uid)
    if not state or state.get("section") != "ig_service":
        await event.answer("منقضی", alert=True)
        return
    parts = data.split("_", 3)
    if len(parts) < 4:
        await event.answer("؟")
        return
    action = parts[2]
    n = int(parts[3])
    if state.get("action") != action:
        await event.answer("منقضی", alert=True)
        return
    state["count"] = n
    if action == "comments":
        state["step"] = "comments_text"
        await event.edit("💬 کامنت‌ها را خط به خط بفرستید:")
    elif action in ("report_profile", "report_post"):
        state["step"] = "reason"
        await event.edit("📝 دلیل:", buttons=insta_reason_kb())
    else:
        await run_ig_service(event, state, uid, lang)
        USER_STATE.pop(uid, None)
    return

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
    return

async def run_ig_service(event, state, uid, lang):
    action = state["action"]
    label = state["label"]
    target = state.get("target", "")
    selected = state.get("selected_accounts", [])
    count = state.get("count", 1)
    reason_key = state.get("reason_key", "1")
    comments = state.get("comments", [])

    if not selected:
        await event.reply("❌ اکانتی انتخاب نشده")
        return

    await event.reply(
        f"🚀 {label}\n🎯 {target}\n👥 {len(selected)} اکانت × {count}\n⏳ شروع...",
        buttons=cancel_keyboard(lang))

    ACTIVE_OPS[uid] = True
    loop = asyncio.get_event_loop()
    total_ok = 0
    total_fail = 0
    errs = []
    lock = asyncio.Lock()

    async def worker(acc_key):
        nonlocal total_ok, total_fail
        if ACTIVE_OPS.get(uid) is False:
            return
        try:
            if action == "view":
                s, f, err = await loop.run_in_executor(None, ig_view_blocking, acc_key, target, count)
            elif action == "followers":
                s, f, err = await loop.run_in_executor(None, ig_followers_blocking, acc_key, target, count)
            elif action == "likes":
                s, f, err = await loop.run_in_executor(None, ig_likes_blocking, acc_key, target, count)
            elif action == "comments":
                s, f, err = await loop.run_in_executor(None, ig_comments_blocking, acc_key, target, comments)
            elif action == "seen":
                s, f, err = await loop.run_in_executor(None, ig_seen_blocking, acc_key, target, count)
            elif action == "share":
                s, f, err = await loop.run_in_executor(None, ig_share_blocking, acc_key, target, count)
            elif action == "report_post":
                reason = INSTA_REASONS[reason_key]
                s, f, err = await loop.run_in_executor(None, insta_report_media_blocking,
                                                       acc_key, target, reason[1], reason[2], count)
            elif action == "report_profile":
                reason = INSTA_REASONS[reason_key]
                s, f, err = await loop.run_in_executor(None, insta_report_user_blocking,
                                                       acc_key, target, reason[1], reason[2], count)
            else:
                s, f, err = 0, count, "action?"
        except Exception as e:
            s, f, err = 0, count, str(e)[:80]
        async with lock:
            total_ok += s
            total_fail += f
            if err:
                errs.append(f"@{acc_key}: {err}")

    await asyncio.gather(*[worker(a) for a in selected])

    db_inc_reports(total_ok)
    db_inc_operations()
    db_log_operation(uid, "ig_" + action, target, total_ok, total_fail)
    result = f"📊 پایان\n{label}\n🎯 {target}\n✅ {total_ok}\n❌ {total_fail}"
    if errs:
        result += "\n\n⚠️ " + " | ".join(errs[:3])
    await event.reply(result)
    await send_log(event.client, f"📸 IG {action} | uid={uid} | {target} | ✅{total_ok} ❌{total_fail}")
    ACTIVE_OPS[uid] = False

async def _ig_list(event, uid):
    accs = db_get_insta_accounts()
    if not accs:
        await event.edit("📭 اکانتی ندارید", buttons=[[Button.inline("🔙", "menu_ig", style="primary")]])
        return
    txt = "📸 اکانت‌های IG:\n\n"
    for u, info in accs.items():
        sf = info.get("session_file", "") or insta_session_file(u)
        exists = "🟢" if os.path.exists(sf) else "🔴"
        try:
            r = supabase.table("insta_sessions_data").select("username").eq("username", u).execute()
            in_db = "☁️" if r.data else "❌"
        except Exception:
            in_db = "?"
        txt += f"{exists}{in_db} @{u}\n"
    txt += "\n🟢=فایل هست ☁️=در Supabase هست"
    await event.edit(txt, buttons=[
        [Button.inline("🔄 بازیابی از Supabase", "restore_ig", style="success")],
        [Button.inline("🔙", "menu_ig", style="primary")]
    ])

async def _ig_del_menu(event, uid):
    accs = db_get_insta_accounts()
    if not accs:
        await event.answer("اکانتی نیست", alert=True)
        return
    kb = [[Button.inline(f"🗑 @{u}", f"ig_delacc_{u}", style="danger")] for u in list(accs.keys())[:30]]
    kb.append([Button.inline("🔙", "menu_ig", style="primary")])
    await event.edit("حذف اکانت IG:", buttons=kb)

# ============ MESSAGE HANDLER ============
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
        if not text:
            await event.reply("❌ متن خالی است")
            return
        db_add_ticket(uid, text)
        await send_support_to_owner(event.client, uid, event.sender.first_name or "", text)
        USER_STATE.pop(uid, None)
        await event.reply(
            "✅ پیام شما برای پشتیبانی ارسال شد. به‌زودی پاسخ داده می‌شود.",
            buttons=[[Button.inline("🔙 بازگشت", "back_main", style="primary")]]
        )
        return

    if state.get("action") == "reply_user" and state.get("step") == "waiting_reply":
        target = state.get("target_user")
        if target and text:
            try:
                await event.client.send_message(target, "🎧 **پاسخ پشتیبانی:**\n\n" + text)
                await event.reply("✅ پاسخ ارسال شد به کاربر `" + str(target) + "`")
            except Exception as e:
                await event.reply("❌ ارسال نشد: " + str(e)[:100])
        USER_STATE.pop(uid, None)
        return

    if not (is_owner(uid) or db_is_admin(uid)):
        USER_STATE.pop(uid, None)
        return

    if state.get("action") == "add_admin" and state.get("step") == "waiting_user_id":
        if not text.isdigit():
            await event.reply("❌ آیدی عددی وارد کنید")
            return
        state["target_user"] = int(text)
        state["step"] = "waiting_duration"
        await event.reply("⏰ مدت ادمین:", buttons=admin_duration_keyboard(lang))
        return

    if state.get("action") == "extend_admin" and state.get("step") == "waiting_user_id":
        if not text.isdigit():
            await event.reply("❌ آیدی عددی وارد کنید")
            return
        target = int(text)
        admins = db_list_admins()
        if not any(int(a["user_id"]) == target for a in admins):
            await event.reply("❌ این کاربر ادمین نیست")
            USER_STATE.pop(uid, None)
            return
        state["target_user"] = target
        state["step"] = "waiting_duration"
        await event.reply("📅 مدت تمدید:", buttons=extend_duration_keyboard(lang))
        return

    if state.get("section") == "ig_add":
        if state.get("step") == "creds":
            creds = parse_ig_credentials(text)
            if hasattr(event, "document") and event.document:
                try:
                    raw = await event.download_media(bytes)
                    if raw:
                        content = raw.decode("utf-8", errors="ignore")
                        creds += parse_ig_credentials(content)
                except Exception as e:
                    logger.error(f"download ig txt: {e}")
            if not creds:
                await event.reply("❌ فرمت اشتباه. `username:password` خط به خط.")
                return

            total = len(creds)
            status_msg = await event.reply(
                f"⏳ شروع لوگین موازی {total} اکانت...\n"
                "برای لغو /start بزن."
            )
            USER_STATE.pop(uid, None)

            sem = asyncio.Semaphore(10)
            loop = asyncio.get_event_loop()
            ok_list = []
            fail_list = []
            done = 0
            lock = asyncio.Lock()

            async def worker(u, p):
                nonlocal done
                async with sem:
                    try:
                        cl, err = await asyncio.wait_for(
                            loop.run_in_executor(None, insta_login_blocking, u, p),
                            timeout=45
                        )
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
                            pct = int(done * 100 / total)
                            try:
                                await status_msg.edit(
                                    f"⏳ لوگین IG\n"
                                    f"📊 {done}/{total} ({pct}%)\n"
                                    f"✅ {len(ok_list)} | ❌ {len(fail_list)}"
                                )
                            except Exception:
                                pass

            task = asyncio.create_task(asyncio.gather(*[worker(u, p) for (u, p) in creds]))
            RUNNING_TASKS[uid] = task
            try:
                await task
            except asyncio.CancelledError:
                await event.reply("🛑 عملیات لغو شد")
                return

            txt = f"✅ لوگین شد: {len(ok_list)}\n❌ ناموفق: {len(fail_list)}"
            if ok_list:
                txt += "\n\n" + "\n".join("✅ " + x for x in ok_list[:10])
            if fail_list:
                txt += "\n\n" + "\n".join("❌ " + x for x in fail_list[:10])
            try:
                await status_msg.edit(txt)
            except Exception:
                await event.reply(txt)
            return

    if state.get("section") == "ig_service":
        step = state.get("step")
        action = state.get("action")

        if step == "target":
            state["target"] = text.strip().lstrip("@")
            if action == "comments":
                state["step"] = "comments_text"
                await event.reply("💬 کامنت‌ها را خط به خط بفرستید:")
            elif action in ("report_profile", "report_post"):
                state["step"] = "reason"
                await event.reply("📝 دلیل:", buttons=insta_reason_kb())
            else:
                state["step"] = "count"
                await event.reply("🔢 تعداد:", buttons=ig_service_count_keyboard(action))
            return

        if step == "comments_text":
            lines = [l.strip() for l in text.splitlines() if l.strip()]
            if not lines:
                await event.reply("❌ خالی")
                return
            state["comments"] = lines
            state["count"] = len(lines)
            await run_ig_service(event, state, uid, lang)
            USER_STATE.pop(uid, None)
            return

        if step == "count":
            if not text.isdigit() or not (1 <= int(text) <= 100):
                await event.reply("❌ 1-100")
                return
            state["count"] = int(text)
            if action == "comments":
                state["step"] = "comments_text"
                await event.reply("💬 کامنت‌ها را خط به خط بفرستید:")
            elif action in ("report_profile", "report_post"):
                state["step"] = "reason"
                await event.reply("📝 دلیل:", buttons=insta_reason_kb())
            else:
                await run_ig_service(event, state, uid, lang)
                USER_STATE.pop(uid, None)
            return

    if state.get("section") == "telegram":
        await telegram_message_handler(event, state, text, uid, lang)
        return

    if state.get("section") == "owner":
        await owner_message_handler(event, state, text, uid, lang)
        return

    if state.get("section") == "email":
        await email_message_handler(event, state, text, uid, lang)
        return

    await event.reply("؟")

# ============ TELEGRAM CALLBACKS ============
async def telegram_callback(event, data, uid, lang):
    if not (is_owner(uid) or db_is_admin(uid)):
        await event.answer("⛔ Unauthorized", alert=True)
        return

    if data in ("tg_report", "tg_report_post", "tg_report_profile", "tg_report_bot",
                "tg_report_account", "tg_manual_report"):
        accounts = active_accounts(uid)
        if not accounts:
            await event.answer("❌ اکانت TG ندارید. اول اضافه کنید", alert=True)
            return
        type_map = {
            "tg_report": "report",
            "tg_report_post": "report_post",
            "tg_report_profile": "report_profile",
            "tg_report_bot": "report_bot",
            "tg_report_account": "report_account",
            "tg_manual_report": "manual_report",
        }
        USER_STATE[uid] = {"section": "telegram", "type": type_map[data],
                           "step": "count", "accounts": accounts}
        await event.edit(f"🔢 تعداد اکانت؟ (1-{len(accounts)})")
        return

    if data == "tg_add_acc":
        if is_owner(uid):
            USER_STATE[uid] = {"section": "telegram", "step": "select_admin"}
            await event.edit("🆔 آیدی عددی ادمین مقصد را وارد کنید (یا 0 برای خودتان)")
        else:
            USER_STATE[uid] = {"section": "telegram", "step": "phone", "target_admin": uid,
                               "api_id": API_ID, "api_hash": API_HASH}
            await event.edit("📱 شماره با + :")
        return

    if data == "tg_list_all":
        accounts = db_get_tg_accounts(uid)
        logger.info(f"tg_list_all uid={uid} accounts_count={len(accounts)}")
        if not accounts:
            await event.edit("📭 اکانتی ندارید", buttons=[[Button.inline("🔙", "menu_telegram", style="primary")]])
            return
        txt = "📱 اکانت‌های TG شما:\n\n"
        for i, a in enumerate(accounts, 1):
            phone = a.get("phone", "?")
            sf = a.get("session_file") or session_path(uid, phone)
            alive = "🟢" if os.path.exists(sf) else "🔴"
            txt += f"{alive} {i}. {a.get('name','?')} ({phone})\n"
        await event.edit(txt, buttons=[[Button.inline("🔙", "menu_telegram", style="primary")]])
        return

    if data == "tg_del_acc":
        accounts = db_get_tg_accounts(uid)
        if not accounts:
            await event.answer("اکانتی نیست", alert=True)
            return
        kb = [[Button.inline(f"🗑 {a.get('name','?')} ({a.get('phone','?')})",
                             f"tg_delacc_{a['phone']}", style="danger")] for a in accounts]
        kb.append([Button.inline("🔙", "menu_telegram", style="primary")])
        await event.edit("حذف اکانت TG:", buttons=kb)
        return

    if data.startswith("tg_delacc_"):
        phone = data.replace("tg_delacc_", "")
        db_remove_tg_account(uid, phone)
        await event.answer("✅ حذف شد", alert=True)
        accounts = db_get_tg_accounts(uid)
        kb = [[Button.inline(f"🗑 {a.get('name','?')} ({a.get('phone','?')})",
                             f"tg_delacc_{a['phone']}", style="danger")] for a in accounts]
        kb.append([Button.inline("🔙", "menu_telegram", style="primary")])
        await event.edit("حذف اکانت TG:", buttons=kb)
        return

    if data == "tg_back":
        await event.edit("🚫 **تلگرام ریپورتر**" if lang == "fa" else "🚫 **Telegram Reporter**",
                         buttons=telegram_menu_keyboard(uid))
        return

    if data.startswith("tg_reason_"):
        key = data.replace("tg_reason_", "")
        state = USER_STATE.get(uid)
        if not state:
            await event.answer("منقضی", alert=True)
            return
        state["reason_key"] = key
        state["step"] = "count_per_account"
        await event.edit("🔢 تعداد ریپورت هر اکانت؟ (1-50)")
        return

    await event.answer("؟")

# ============ TELEGRAM MESSAGE HANDLER ============
async def telegram_message_handler(event, state, text, uid, lang):
    step = state.get("step")

    if step == "select_admin":
        if text == "0":
            target = uid
        elif text.isdigit():
            target = int(text)
            if target != uid and not is_owner(target) and not db_is_admin(target):
                await event.reply("❌ ادمین یافت نشد")
                return
        else:
            await event.reply("❌ آیدی نامعتبر")
            return
        state["target_admin"] = target
        state["api_id"] = API_ID
        state["api_hash"] = API_HASH
        state["step"] = "phone"
        await event.reply("📱 شماره با + :")
        return

    if step == "api_id":
        state["api_id"] = API_ID
        state["step"] = "phone"
        await event.reply("📱 شماره با + :")
        return

    if step == "api_hash":
        state["api_hash"] = API_HASH
        state["step"] = "phone"
        await event.reply("📱 شماره با + :")
        return

    if step == "phone":
        if not text.startswith("+"):
            await event.reply("❌ با +")
            return
        phone = text.strip()
        target = state.get("target_admin") or uid
        aid = state.get("api_id") or API_ID
        ah = state.get("api_hash") or API_HASH
        sf = session_path(target, phone)
        try:
            client = TelegramClient(sf, aid, ah)
            await client.connect()
            await client.send_code_request(phone)
            state["phone"] = phone
            state["client"] = client
            state["step"] = "code"
            await event.reply("✅ کد ارسال شد. کد را وارد کنید:")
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
        target = state.get("target_admin") or uid
        aid = state.get("api_id") or API_ID
        ah = state.get("api_hash") or API_HASH
        try:
            await client.sign_in(phone, text.strip())
            me = await client.get_me()
            sf = session_path(target, phone)
            db_add_tg_account(target, phone, sf, aid, ah,
                              name=((me.first_name or "") + " " + (me.last_name or "")).strip(),
                              username=me.username or "", tg_user_id=str(me.id))
            save_tg_session_to_supabase(target, phone, sf)
            await client.disconnect()
            await event.reply(f"✅ {me.first_name} | {me.id}\n☁️ سشن ذخیره شد")
            USER_STATE.pop(uid, None)
        except errors.SessionPasswordNeededError:
            state["step"] = "password"
            await event.reply("🔐 رمز دو مرحله‌ای:")
        except errors.PhoneCodeInvalidError:
            await event.reply("❌ کد اشتباه")
        except errors.PhoneCodeExpiredError:
            await event.reply("❌ کد منقضی")
            await client.disconnect()
            USER_STATE.pop(uid, None)
        except Exception as e:
            await event.reply(f"❌ {e}")
            await client.disconnect()
            USER_STATE.pop(uid, None)
        return

    if step == "password":
        client = state.get("client")
        phone = state.get("phone")
        if not client:
            USER_STATE.pop(uid, None)
            return
        target = state.get("target_admin") or uid
        aid = state.get("api_id") or API_ID
        ah = state.get("api_hash") or API_HASH
        try:
            await client.sign_in(password=text.strip())
            me = await client.get_me()
            sf = session_path(target, phone)
            db_add_tg_account(target, phone, sf, aid, ah,
                              name=((me.first_name or "") + " " + (me.last_name or "")).strip(),
                              username=me.username or "", tg_user_id=str(me.id))
            save_tg_session_to_supabase(target, phone, sf)
            await client.disconnect()
            await event.reply(f"✅ {me.first_name} | {me.id}\n☁️ سشن ذخیره شد")
        except Exception as e:
            await event.reply(f"❌ {e}")
        USER_STATE.pop(uid, None)
        return

    if step == "count":
        if not text.isdigit() or not (1 <= int(text) <= 100):
            await event.reply("❌ 1-100")
            return
        accounts = state.get("accounts", [])
        n = int(text)
        if n > len(accounts):
            n = len(accounts)
        state["selected_accounts"] = accounts[:n]
        state["count_accounts"] = n
        await event.reply("🔗 لینک/یوزرنیم هدف:")
        state["step"] = "target"
        return

    if step == "target":
        target = text.strip()
        if not target:
            await event.reply("❌ خالی")
            return
        if state.get("type") == "report_post" and "/" not in target:
            await event.reply("❌ لینک پست معتبر بده (مثل t.me/channel/123)")
            return
        state["target"] = target
        state["step"] = "delay_time"
        await event.reply("⏱ تاخیر بین ریپورت‌ها چند ثانیه؟ (1-10)")
        return

    if step == "delay_time":
        if not text.isdigit() or not (1 <= int(text) <= 10):
            await event.reply("❌ 1-10")
            return
        state["delay_seconds"] = int(text)
        state["step"] = "join_question"
        await event.reply("❓ اکانت‌ها اول جوین شن؟", buttons=join_question_keyboard(lang))
        return

    if step == "count_per_account":
        if not text.isdigit() or not (1 <= int(text) <= 50):
            await event.reply("❌ 1-50")
            return
        state["count_per_account"] = int(text)
        state["step"] = "custom_reason"
        await event.reply("📝 متن دلخواه (یا /skip):")
        return

    if step == "custom_reason":
        reason_key = state.get("reason_key", "1")
        msg = TG_CHANNEL_REASONS[reason_key][2] if text.strip() == "/skip" else text.strip()
        state["custom_reason"] = msg
        state["step"] = "delay_time"
        await event.reply("⏱ تاخیر بین ریپورت‌ها؟ (1-10)")
        return

# ============ JOIN CALLBACK ============
async def join_callback(event):
    data = event.data.decode()
    uid = event.sender_id
    state = USER_STATE.get(uid)
    if not state or state.get("step") != "join_question":
        await event.answer("منقضی", alert=True)
        return
    state["should_join"] = (data == "join_yes")
    if state.get("reason_key") and state.get("count_per_account"):
        state["step"] = "custom_reason"
        await event.edit("📝 متن دلخواه (یا /skip):")
    else:
        await event.edit("📝 دلیل:", buttons=reason_keyboard())

# ============ TG OPERATION RUNNER ============
async def _do_tg_report_one(sf, aid, ah, target, reason_obj, msg, count, uid, do_join, op_type, msg_id=None):
    ok = 0
    fail = 0
    last_err = None
    s = get_settings()
    try:
        dmin = max(0.0, float(s.get("report_delay_min", 0.3)))
        dmax = max(dmin, float(s.get("report_delay_max", 1.0)))
    except Exception:
        dmin, dmax = 0.3, 1.0

    client = TelegramClient(sf, aid, ah)
    try:
        await client.connect()
        if not await client.is_user_authorized():
            await client.disconnect()
            return 0, count, "سشن منقضی"

        try:
            entity = await client.get_entity(target)
        except Exception:
            try:
                entity = await client.get_entity("@" + target.lstrip("@"))
            except Exception:
                await client.disconnect()
                return 0, count, "هدف پیدا نشد"

        if do_join and op_type in ("report", "report_post"):
            try:
                await client(JoinChannelRequest(entity))
                await asyncio.sleep(random.uniform(0.5, 1.5))
            except errors.UserAlreadyParticipantError:
                pass
            except Exception:
                pass

        input_peer = await client.get_input_entity(entity)

        for i in range(int(count)):
            if ACTIVE_OPS.get(uid) is False:
                break
            try:
                if op_type == "report_post" and msg_id:
                    await client(functions.messages.ReportRequest(
                        peer=input_peer, id=[msg_id], reason=reason_obj, message=msg))
                else:
                    await client(ReportPeerRequest(peer=input_peer, reason=reason_obj, message=msg))
                ok += 1
            except errors.FloodWaitError as e:
                await asyncio.sleep(min(e.seconds, 30))
                try:
                    await client(ReportPeerRequest(peer=input_peer, reason=reason_obj, message=msg))
                    ok += 1
                except Exception as e2:
                    fail += 1
                    last_err = str(e2)[:80]
            except errors.ChatAdminRequiredError:
                fail += 1
                last_err = "ادمین لازم"
                break
            except errors.PeerIdInvalidError:
                fail += 1
                last_err = "PeerIdInvalid"
                break
            except Exception as e:
                fail += 1
                last_err = str(e)[:80]
            if i < int(count) - 1:
                await asyncio.sleep(random.uniform(dmin, dmax))
        await client.disconnect()
    except Exception as e:
        fail += int(count)
        last_err = str(e)[:80]
        try:
            await client.disconnect()
        except Exception:
            pass
    return ok, fail, last_err

async def run_tg_operation(event, state, uid, lang):
    accounts = state.get("selected_accounts", [])
    target = state.get("target", "")
    reason_key = state.get("reason_key", "1")
    count_per = state.get("count_per_account", 1)
    do_join = state.get("should_join", False)
    custom_msg = state.get("custom_reason") or TG_CHANNEL_REASONS[reason_key][2]
    op_type = state.get("type", "report")
    msg_id = None
    if op_type == "report_post" and "/" in target:
        parts = target.replace("https://t.me/", "").replace("t.me/", "").split("/")
        if len(parts) >= 2 and parts[-1].isdigit():
            target = "@" + parts[0]
            msg_id = int(parts[-1])

    reason_name = TG_CHANNEL_REASONS[reason_key][0]
    _, reason_obj, _ = TG_CHANNEL_REASONS[reason_key]

    ACTIVE_OPS[uid] = True
    await event.reply(
        f"🚀 شروع\n🎯 {target}\n📝 {reason_name}\n👥 {len(accounts)} × {count_per}",
        buttons=cancel_keyboard(lang))

    total_ok = 0
    total_fail = 0
    errs = []
    lock = asyncio.Lock()

    async def worker(acc):
        nonlocal total_ok, total_fail
        if ACTIVE_OPS.get(uid) is False:
            return
        phone = acc.get("phone", "?")
        sf = acc.get("session_file") or session_path(uid, phone)
        if not os.path.exists(sf):
            restore_tg_session_from_supabase(uid, phone, sf)
        if not os.path.exists(sf):
            async with lock:
                total_fail += count_per
                errs.append(f"{phone}: سشن نیست")
            return
        aid = acc.get("api_id") or API_ID
        ah = acc.get("api_hash") or API_HASH
        ok, fail, err = await _do_tg_report_one(sf, aid, ah, target, reason_obj, custom_msg,
                                                count_per, uid, do_join, op_type, msg_id)
        save_tg_session_to_supabase(uid, phone, sf)
        async with lock:
            total_ok += ok
            total_fail += fail
            if err:
                errs.append(f"{phone}: {err}")

    await asyncio.gather(*[worker(a) for a in accounts])

    db_inc_reports(total_ok)
    db_inc_operations()
    db_log_operation(uid, op_type, target, total_ok, total_fail)

    result = f"📊 پایان\n🎯 {target}\n📝 {reason_name}\n✅ {total_ok}\n❌ {total_fail}"
    if errs:
        result += "\n\n⚠️ " + " | ".join(errs[:3])
    await event.reply(result)
    await send_log(event.client, f"📢 {op_type} | uid={uid} | {target} | ✅{total_ok} ❌{total_fail}")
    ACTIVE_OPS[uid] = False

# ============ OWNER CALLBACKS ============
async def owner_callback(event, data, uid, lang):
    if not is_owner(uid):
        await event.answer("فقط مالک", alert=True)
        return

    if data == "owner_stats":
        s = db_get_stats()
        txt = (f"📊 آمار کلی\n\n"
               f"👥 کاربران: {db_count_users()}\n"
               f"📋 ادمین‌ها: {len(db_list_admins())}\n"
               f"✅ ریپورت‌های موفق: {s.get('total_reports', 0)}\n"
               f"🚀 عملیات: {s.get('total_operations', 0)}\n"
               f"📸 اکانت IG: {len(db_get_insta_accounts())}")
        await event.edit(txt, buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
        return

    if data == "owner_users":
        users = db_get_users(50)
        txt = "👥 کاربران اخیر:\n\n" + "\n".join(f"• `{u}`" for u in users) if users else "📭"
        await event.edit(txt, buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
        return

    if data == "owner_block":
        USER_STATE[uid] = {"section": "owner", "step": "block"}
        await event.edit("🚫 آیدی:")
        return

    if data == "owner_unblock":
        USER_STATE[uid] = {"section": "owner", "step": "unblock"}
        await event.edit("✅ آیدی:")
        return

    if data == "owner_blocked_list":
        blocked = db_get_blocked_users()
        if not blocked:
            await event.edit("📭", buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
            return
        txt = "⚠️ بلاک‌شده‌ها:\n\n" + "\n".join(f"• `{u}`" for u in blocked[:30])
        await event.edit(txt, buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
        return

    if data == "owner_add_admin":
        USER_STATE[uid] = {"section": "owner", "step": "add_admin_id"}
        await event.edit("🆔 آیدی:")
        return

    if data == "owner_list_admins":
        admins = db_list_admins()
        if not admins:
            await event.edit("📭", buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
            return
        now = datetime.now(TEHRAN)
        txt = "📋 ادمین‌ها:\n\n"
        for a in admins:
            exp = a.get("expires")
            try:
                exp = datetime.fromisoformat(exp.replace("Z", "+00:00"))
                if exp.tzinfo is None:
                    exp = TEHRAN.localize(exp)
            except Exception:
                exp = None
            status = "🟢" if exp and exp > now else "🔴"
            txt += f"{status} `{a['user_id']}` — {exp.strftime('%Y-%m-%d %H:%M') if exp else '?'}\n"
        await event.edit(txt, buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
        return

    if data == "owner_remove_admin":
        admins = db_list_admins()
        if not admins:
            await event.answer("ادمینی نیست", alert=True)
            return
        kb = [[Button.inline(f"🗑 {a['user_id']}", f"owner_deladm_{a['user_id']}", style="danger")] for a in admins[:30]]
        kb.append([Button.inline("🔙", "owner_panel", style="primary")])
        await event.edit("حذف:", buttons=kb)
        return

    if data.startswith("owner_deladm_"):
        t = int(data.replace("owner_deladm_", ""))
        db_remove_admin(t)
        await event.answer("✅", alert=True)
        await event.edit("🗑 حذف شد", buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
        return

    if data == "owner_extend_admin":
        USER_STATE[uid] = {"section": "owner", "step": "extend_id"}
        await event.edit("🆔 آیدی:")
        return

    if data == "owner_fc":
        fc = db_get_force_channels()
        txt = "📢 کانال‌ها:\n\n" + ("\n".join(f"• {c}" for c in fc) if fc else "(خالی)")
        kb = [[Button.inline("➕", "owner_fc_add", style="primary")],
              [Button.inline("🗑 پاک کردن", "owner_fc_clear", style="danger")],
              [Button.inline("🔙", "owner_panel", style="primary")]]
        await event.edit(txt, buttons=kb)
        return

    if data == "owner_fc_add":
        USER_STATE[uid] = {"section": "owner", "step": "fc_add"}
        await event.edit("یوزرنیم کانال:")
        return

    if data == "owner_fc_clear":
        db_clear_force_channels()
        await event.answer("✅", alert=True)
        return

    if data == "owner_broadcast":
        USER_STATE[uid] = {"section": "owner", "step": "broadcast"}
        await event.edit("📨 متن:")
        return

    if data == "owner_msg_user":
        USER_STATE[uid] = {"section": "owner", "step": "msg_user_id"}
        await event.edit("🆔 آیدی:")
        return

    if data == "owner_tickets":
        tickets = db_get_tickets(20)
        if not tickets:
            await event.edit("📭", buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
            return
        txt = "🎫 تیکت‌ها:\n\n"
        for t in tickets:
            txt += f"از `{t.get('user_id')}`:\n{str(t.get('msg',''))[:100]}\n---\n"
        await event.edit(txt, buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
        return

    if data == "owner_ig":
        accs = db_get_insta_accounts()
        if not accs:
            await event.edit("📭", buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
            return
        txt = "📸 اکانت‌های IG:\n\n"
        for u, info in accs.items():
            sf = info.get("session_file", "")
            exists = "🟢" if os.path.exists(sf) else "🔴"
            txt += f"{exists} @{u} ({info.get('source','?')})\n"
        await event.edit(txt[:4000], buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
        return

    if data == "owner_tg":
        txt = "📱 سشن‌های TG:\n\n"
        for u in db_get_all_users()[:30]:
            for a in db_get_tg_accounts(u):
                phone = a.get("phone", "?")
                sf = a.get("session_file") or session_path(u, phone)
                alive = "🟢" if os.path.exists(sf) else "🔴"
                txt += f"{alive} `{u}` → {phone}\n"
        await event.edit(txt[:4000], buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
        return

    if data == "owner_reset":
        db_reset_stats()
        await event.answer("✅", alert=True)
        await event.edit("♻️ ریست", buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
        return

    if data == "owner_subs":
        subs = db_list_subscriptions()
        if not subs:
            await event.edit("📭 اشتراکی نیست", buttons=[
                [Button.inline("🎁 فعال‌سازی", "owner_sub_add", style="success")],
                [Button.inline("🔙", "owner_panel", style="primary")]])
            return
        txt = "💎 اشتراک‌ها:\n\n"
        for s in subs:
            exp = s.get("expires")
            exp_s = "دائمی" if not exp else str(exp)[:16]
            active = "🟢" if s.get("active") else "🔴"
            txt += f"{active} `{s.get('user_id')}` — {exp_s}\n"
        await event.edit(txt, buttons=[
            [Button.inline("🎁 فعال‌سازی جدید", "owner_sub_add", style="success")],
            [Button.inline("🔙", "owner_panel", style="primary")]])
        return

    if data == "owner_sub_add":
        USER_STATE[uid] = {"section": "owner", "step": "sub_id"}
        await event.edit("🆔 آیدی کاربر:")
        return

    if data == "owner_settings":
        s = get_settings(force=True)
        txt = (f"⚙️ تنظیمات:\n\n"
               f"⏱ min: `{s.get('report_delay_min')}`\n"
               f"⏱ max: `{s.get('report_delay_max')}`\n"
               f"🔒 اشتراک اجباری: `{s.get('subscription_required')}`\n"
               f"🎧 پشتیبانی: `{s.get('support_username')}`")
        kb = [
            [Button.inline("⏱ تنظیم تاخیر", "owner_set_delay", style="primary")],
            [Button.inline("🔒 اشتراک: " + ("روشن" if s.get("subscription_required") == "true" else "خاموش"),
                           "owner_toggle_sub", style="danger" if s.get("subscription_required") == "true" else "success")],
            [Button.inline("🔙", "owner_panel", style="primary")]]
        await event.edit(txt, buttons=kb)
        return

    if data == "owner_set_delay":
        USER_STATE[uid] = {"section": "owner", "step": "set_delay"}
        await event.edit("⏱ دو عدد با فاصله: `0.3 1.0`")
        return

    if data == "owner_toggle_sub":
        s = get_settings(force=True)
        cur = s.get("subscription_required", "true")
        new = "false" if cur == "true" else "true"
        update_setting("subscription_required", new)
        await event.answer(f"✅ اشتراک: {new}", alert=True)
        return await owner_callback(event, "owner_settings", uid, lang)

    if data == "owner_support":
        USER_STATE[uid] = {"section": "owner", "step": "set_support"}
        await event.edit("🎧 یوزرنیم پشتیبانی:")
        return

    await event.answer("؟")

async def adm_callback(event, data, uid, lang):
    if not is_owner(uid):
        await event.answer("فقط مالک", alert=True)
        return
    state = USER_STATE.get(uid)
    if not state or state.get("step") != "waiting_duration":
        await event.answer("منقضی", alert=True)
        return
    target = state.get("target_user")
    dur_map = {"adm_1h": timedelta(hours=1), "adm_1d": timedelta(days=1),
               "adm_1w": timedelta(weeks=1), "adm_1m": timedelta(days=30),
               "adm_3m": timedelta(days=90), "adm_6m": timedelta(days=180),
               "adm_1y": timedelta(days=365)}
    delta = dur_map.get(data)
    if not delta:
        await event.answer("?", alert=True)
        return
    exp = datetime.now(TEHRAN) + delta
    db_add_admin(target, exp)
    await event.edit(f"✅ ادمین `{target}` تا {exp.strftime('%Y-%m-%d %H:%M')}",
                     buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
    USER_STATE.pop(uid, None)

async def ext_callback(event, data, uid, lang):
    if not is_owner(uid):
        await event.answer("فقط مالک", alert=True)
        return
    state = USER_STATE.get(uid)
    if not state or state.get("step") != "waiting_duration":
        await event.answer("منقضی", alert=True)
        return
    target = state.get("target_user")
    dur_map = {"ext_1h": timedelta(hours=1), "ext_1d": timedelta(days=1),
               "ext_1w": timedelta(weeks=1), "ext_1m": timedelta(days=30),
               "ext_3m": timedelta(days=90), "ext_6m": timedelta(days=180),
               "ext_1y": timedelta(days=365)}
    delta = dur_map.get(data)
    if not delta:
        await event.answer("?", alert=True)
        return
    admins = db_list_admins()
    cur = None
    for a in admins:
        if int(a["user_id"]) == int(target):
            exp = a.get("expires")
            try:
                cur = datetime.fromisoformat(exp.replace("Z", "+00:00"))
                if cur.tzinfo is None:
                    cur = TEHRAN.localize(cur)
            except Exception:
                cur = None
            break
    base = max(cur, datetime.now(TEHRAN)) if cur else datetime.now(TEHRAN)
    new_exp = base + delta
    db_add_admin(target, new_exp)
    await event.edit(f"✅ تمدید شد تا {new_exp.strftime('%Y-%m-%d %H:%M')}",
                     buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
    USER_STATE.pop(uid, None)

async def sub_callback(event, data, uid, lang):
    if not is_owner(uid):
        await event.answer("فقط مالک", alert=True)
        return
    state = USER_STATE.get(uid)
    if not state or state.get("step") != "sub_duration":
        await event.answer("منقضی", alert=True)
        return
    target = state.get("target_user")
    now = datetime.now(TEHRAN)
    if data == "sub_forever":
        db_set_subscription(target, active=True, expires=None)
        await event.edit(f"✅ اشتراک دائمی برای `{target}`",
                         buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
    else:
        dur_map = {"sub_1d": timedelta(days=1), "sub_1w": timedelta(weeks=1),
                   "sub_1m": timedelta(days=30), "sub_3m": timedelta(days=90),
                   "sub_6m": timedelta(days=180), "sub_1y": timedelta(days=365)}
        delta = dur_map.get(data)
        if not delta:
            await event.answer("?", alert=True)
            return
        exp = now + delta
        db_set_subscription(target, active=True, expires=exp)
        await event.edit(f"✅ اشتراک `{target}` تا {exp.strftime('%Y-%m-%d %H:%M')}",
                         buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
    USER_STATE.pop(uid, None)
    try:
        await event.client.send_message(int(target),
            "🎉 اشتراک شما فعال شد!\n\nاز منو می‌تونید از ربات استفاده کنید.\n/start")
    except Exception:
        pass

async def owner_message_handler(event, state, text, uid, lang):
    step = state.get("step")

    if step == "block":
        if not text.isdigit():
            await event.reply("❌ عدد")
            return
        db_block_user(int(text), True)
        await event.reply("🚫 بلاک شد")
        USER_STATE.pop(uid, None)
        return

    if step == "unblock":
        if not text.isdigit():
            await event.reply("❌ عدد")
            return
        db_block_user(int(text), False)
        await event.reply("✅ آنبلاک شد")
        USER_STATE.pop(uid, None)
        return

    if step == "add_admin_id":
        if not text.isdigit():
            await event.reply("❌ عدد")
            return
        state["target_user"] = int(text)
        state["step"] = "waiting_duration"
        await event.reply("📅 مدت:", buttons=admin_duration_keyboard(lang))
        return

    if step == "extend_id":
        if not text.isdigit():
            await event.reply("❌ عدد")
            return
        state["target_user"] = int(text)
        state["step"] = "waiting_duration"
        await event.reply("📅 مدت:", buttons=extend_duration_keyboard(lang))
        return

    if step == "sub_id":
        if not text.isdigit():
            await event.reply("❌ عدد")
            return
        state["target_user"] = int(text)
        state["step"] = "sub_duration"
        await event.reply("📅 مدت اشتراک:", buttons=sub_duration_keyboard())
        return

    if step == "set_delay":
        parts = text.split()
        if len(parts) != 2:
            await event.reply("❌ دو عدد با فاصله")
            return
        try:
            dmin = float(parts[0])
            dmax = float(parts[1])
        except Exception:
            await event.reply("❌ عدد")
            return
        update_setting("report_delay_min", dmin)
        update_setting("report_delay_max", dmax)
        await event.reply(f"✅ تاخیر: {dmin} تا {dmax} ثانیه")
        USER_STATE.pop(uid, None)
        return

    if step == "set_support":
        ch = text if text.startswith("@") else "@" + text
        update_setting("support_username", ch)
        await event.reply(f"✅ پشتیبانی: {ch}")
        USER_STATE.pop(uid, None)
        return

    if step == "fc_add":
        ch = text if text.startswith("@") else "@" + text
        db_add_force_channel(ch)
        await event.reply("✅")
        USER_STATE.pop(uid, None)
        return

    if step == "broadcast":
        users = db_get_all_users()
        sent = 0
        for u in users:
            try:
                await event.client.send_message(int(u), text)
                sent += 1
            except Exception:
                pass
        await event.reply(f"✅ {sent}/{len(users)}")
        USER_STATE.pop(uid, None)
        return

    if step == "msg_user_id":
        if not text.isdigit():
            await event.reply("❌ عدد")
            return
        state["target_user"] = int(text)
        state["step"] = "msg_user_text"
        await event.reply("✉️ متن:")
        return

    if step == "msg_user_text":
        try:
            await event.client.send_message(state["target_user"], text)
            await event.reply("✅")
        except Exception as e:
            await event.reply(f"❌ {e}")
        USER_STATE.pop(uid, None)
        return

# ============ EMAIL CALLBACKS ============
async def email_callback(event, data, uid, lang):
    smtp_list = db_get_smtp(uid)

    if data == "em_smtp_add":
        USER_STATE[uid] = {"section": "email", "flow": "smtp", "step": "waiting_email"}
        await event.edit("📧 آدرس Gmail:")
        return

    if data == "em_smtp_list":
        if not smtp_list:
            await event.edit("❌ SMTP ثبت نشده",
                             buttons=[[Button.inline("🔙", "menu_email", style="primary")]])
            return
        kb = []
        row = []
        for s in smtp_list:
            em = s.get("email", "")
            row.append(Button.inline(em, "em_smtp_view_" + em, style="primary"))
            if len(row) == 2:
                kb.append(row)
                row = []
        if row:
            kb.append(row)
        kb.append([Button.inline("🔙", "menu_email", style="primary")])
        await event.edit("📋 SMTP:", buttons=kb)
        return

    if data.startswith("em_smtp_view_"):
        email = data.replace("em_smtp_view_", "", 1)
        await event.edit(f"📧 {email}\n\nحذف شود؟", buttons=[
            [Button.inline("🗑 حذف", "em_smtp_del_" + email, style="danger")],
            [Button.inline("🔙", "em_smtp_list", style="primary")]])
        return

    if data.startswith("em_smtp_del_"):
        email = data.replace("em_smtp_del_", "", 1)
        db_del_smtp(uid, email)
        await event.answer("✅ حذف شد", alert=True)
        return await email_callback(event, "em_smtp_list", uid, lang)

    if data == "em_activate":
        if not smtp_list:
            await event.answer("SMTP ندارید", alert=True)
            return
        kb = []
        for s in smtp_list:
            em = s.get("email", "")
            status = "🟢" if s.get("active") else "🔴"
            kb.append([Button.inline(status + " " + em, "em_toggle_" + em, style="primary")])
        kb.append([Button.inline("🔙", "menu_email", style="primary")])
        await event.edit("🟢 انتخاب SMTP فعال:", buttons=kb)
        return

    if data.startswith("em_toggle_"):
        email = data.replace("em_toggle_", "", 1)
        for s in smtp_list:
            if s.get("email") == email:
                db_set_smtp_active(uid, email, not s.get("active"))
                break
        await event.answer("✅", alert=True)
        return await email_callback(event, "em_activate", uid, lang)

    if data == "em_single_send":
        USER_STATE[uid] = {"section": "email", "flow": "single", "step": "to"}
        await event.edit("📧 گیرنده:")
        return

    if data == "em_bulk_send":
        USER_STATE[uid] = {"section": "email", "flow": "bulk", "step": "subject"}
        await event.edit("✏️ موضوع:")
        return

    if data == "em_add_recip":
        USER_STATE[uid] = {"section": "email", "step": "add_recipient"}
        await event.edit("📧 ایمیل‌ها (خط به خط):")
        return

    if data == "em_clear_recip":
        db_clear_recipients(uid)
        await event.edit("🗑 پاک شد", buttons=[[Button.inline("🔙", "menu_email", style="primary")]])
        return

    if data == "em_recips":
        recips = db_get_recipients(uid)
        txt = "\n".join(recips) if recips else "خالی"
        await event.edit(txt, buttons=[[Button.inline("🔙", "menu_email", style="primary")]])
        return

    if data == "em_stats":
        s = db_get_stats()
        await event.edit(
            f"📊 کل ریپورت‌ها: {s.get('total_reports', 0)}\n"
            f"🚀 عملیات: {s.get('total_operations', 0)}",
            buttons=[[Button.inline("🔙", "menu_email", style="primary")]])
        return

    if data == "em_back":
        await event.edit("📧 **ایمیل ریپورتر**", buttons=email_menu_keyboard(uid))
        return

    await event.answer("؟")

async def email_message_handler(event, state, text, uid, lang):
    flow = state.get("flow")
    step = state.get("step")

    if flow == "smtp":
        if step == "waiting_email":
            if "@" not in text:
                await event.reply("❌ ایمیل معتبر نیست")
                return
            state["email"] = text
            state["step"] = "waiting_password"
            await event.reply("🔑 App Password:")
            return
        if step == "waiting_password":
            email = state["email"]
            pw = text.replace(" ", "")
            server = None
            try:
                server = smtplib.SMTP("smtp.gmail.com", 587, timeout=15)
                server.ehlo()
                server.starttls()
                server.login(email, pw)
                server.quit()
                server = None
            except Exception as e:
                await event.reply("❌ اتصال ناموفق: " + str(e)[:100])
                if server:
                    try:
                        server.quit()
                    except Exception:
                        pass
                return
            db_add_smtp(uid, email, pw)
            await event.reply("✅ SMTP ذخیره شد")
            USER_STATE.pop(uid, None)
            return

    if flow == "single":
        if step == "to":
            if "@" not in text:
                await event.reply("❌ ایمیل معتبر نیست")
                return
            state["to"] = text
            state["step"] = "subject"
            await event.reply("📝 موضوع:")
            return
        if step == "subject":
            state["subject"] = text
            state["step"] = "body"
            await event.reply("📝 متن:")
            return
        if step == "body":
            smtp_list = db_get_smtp(uid)
            if not smtp_list:
                await event.reply("❌ SMTP ندارید")
                USER_STATE.pop(uid, None)
                return
            sender = next((s for s in smtp_list if s.get("active")), smtp_list[0])
            server = None
            try:
                msg = MIMEText(text, "plain", "utf-8")
                msg["From"] = sender["email"]
                msg["To"] = state["to"]
                msg["Subject"] = state["subject"]
                server = smtplib.SMTP("smtp.gmail.com", 587)
                server.starttls()
                server.login(sender["email"], sender["password"])
                server.sendmail(sender["email"], state["to"], msg.as_string())
                server.quit()
                await event.reply("✅ ارسال شد")
            except Exception as e:
                await event.reply("❌ خطا: " + str(e)[:100])
                if server:
                    try:
                        server.quit()
                    except Exception:
                        pass
            USER_STATE.pop(uid, None)
            return

    if flow == "bulk":
        if step == "subject":
            state["subject"] = text
            state["step"] = "body"
            await event.reply("📝 متن:")
            return
        if step == "body":
            recips = db_get_recipients(uid)
            smtp_list = db_get_smtp(uid)
            if not smtp_list or not recips:
                await event.reply("❌ SMTP یا گیرنده ندارید")
                USER_STATE.pop(uid, None)
                return
            sender = next((s for s in smtp_list if s.get("active")), smtp_list[0])
            sent = 0
            failed = 0
            for r in recips:
                try:
                    msg = MIMEText(text, "plain", "utf-8")
                    msg["From"] = sender["email"]
                    msg["To"] = r
                    msg["Subject"] = state["subject"]
                    server = smtplib.SMTP("smtp.gmail.com", 587)
                    server.starttls()
                    server.login(sender["email"], sender["password"])
                    server.sendmail(sender["email"], r, msg.as_string())
                    server.quit()
                    sent += 1
                except Exception:
                    failed += 1
                await asyncio.sleep(1)
            await event.reply(f"✅ {sent} | ❌ {failed}")
            USER_STATE.pop(uid, None)
            return

    if step == "add_recipient":
        added = 0
        for line in text.splitlines():
            em = line.strip()
            if not em or "@" not in em:
                continue
            db_add_recipient(uid, em)
            added += 1
        await event.reply(f"✅ {added} اضافه شد")
        USER_STATE.pop(uid, None)
        return

# ============ MAIN ============
async def main():
    bot = TelegramClient("bot_session", API_ID, API_HASH)
    await bot.start(bot_token=BOT_TOKEN)
    logger.info("Bot started — combined Supabase + IG parallel login + TG parallel")

    bot.add_event_handler(start_handler, events.NewMessage(pattern=r"/start"))
    bot.add_event_handler(callback_handler, events.CallbackQuery())
    bot.add_event_handler(join_callback, events.CallbackQuery(pattern=r"^(join_yes|join_no)$"))
    bot.add_event_handler(message_handler,
                          events.NewMessage(func=lambda e: e.is_private and not (e.text or "").startswith("/")))
    await bot.run_until_disconnected()

if __name__ == "__main__":
    asyncio.run(main())
