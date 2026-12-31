import os
import asyncio
import json
import random
import time
import logging
from datetime import datetime, timedelta
import pytz
from supabase import create_client, Client
from telethon import TelegramClient, events, Button, errors
from telethon.tl import types, functions
from telethon.tl.functions.channels import JoinChannelRequest

# ============ تنظیمات ============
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

try:
    from instagrapi import Client as InstaClient
    from instagrapi.exceptions import (
        LoginRequired, ChallengeRequired, TwoFactorRequired,
        BadPassword, PleaseWaitFewMinutes, UserNotFound,
    )
    INSTAGRAPI_OK = True
except ImportError:
    INSTAGRAPI_OK = False

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# ============ دلیل‌ها ============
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

# ============ تنظیمات و اشتراک ============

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
        "concurrent_accounts": "true",
        "support_username": SUPPORT_USERNAME,
        "subscription_required": "true",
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

# ============ Supabase Core ============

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

def db_get_tg_accounts(uid):
    try:
        r = supabase.table("tg_accounts").select("*").eq("owner_id", uid).execute()
        return r.data or []
    except Exception as e:
        logger.error(f"db_get_tg_accounts: {e}")
        return []

def db_add_tg_account(uid, phone, session_file, api_id, api_hash, name="", username="", tg_user_id=""):
    try:
        supabase.table("tg_accounts").upsert({
            "owner_id": uid, "phone": phone, "session_file": session_file,
            "api_id": api_id, "api_hash": api_hash,
            "name": name, "username": username, "tg_user_id": tg_user_id,
        }, on_conflict="owner_id,phone").execute()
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

# ============ سشن تلگرام ============

def session_path(uid, phone):
    safe = "".join(c for c in phone if c.isalnum())
    return os.path.join(SESSIONS_DIR, f"{uid}_{safe}.session")

def save_tg_session_to_supabase(uid, phone, session_file):
    try:
        if not os.path.exists(session_file):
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

# ============ سشن اینستاگرام ============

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
            logger.info(f"IG session restored from Supabase: {username}")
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

def is_owner(uid):
    return uid in OWNER_IDS

def is_authorized(uid):
    return is_owner(uid) or db_is_admin(uid)

# ============ اینستاگرام ============

def insta_login_blocking(login_id, password, store_key=None):
    if not INSTAGRAPI_OK:
        return None, "instagrapi نصب نیست"
    key = store_key or login_id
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
        sf = save_insta_session_txt(key, settings)
        if sf:
            db_add_insta_account(key, sf, source="login")
    except Exception as e:
        logger.error(f"save session err: {e}")
    return cl, None

def insta_add_manual_session(username, session_data):
    if isinstance(session_data, str):
        try:
            parsed = json.loads(session_data)
            settings = parsed
        except Exception:
            settings = {"session": session_data}
    elif isinstance(session_data, dict):
        settings = session_data
    else:
        return False, "فرمت نامعتبر"
    sf = save_insta_session_txt(username, settings)
    if not sf:
        return False, "خطا در ذخیره"
    db_add_insta_account(username, sf, source="manual")
    return True, sf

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
    success = 0
    failed = 0
    for i in range(count):
        try:
            cl.private_request(f"users/{uid}/report/",
                data={"reason_id": reason_id, "text": text, "is_disabled": "false"})
            success += 1
        except PleaseWaitFewMinutes:
            return success, failed + (count - i), "PleaseWait"
        except Exception:
            failed += 1
        if i < count - 1:
            time.sleep(random.uniform(delay_min, delay_max))
    return success, failed, None

def insta_report_media_blocking(key, media_url_or_pk, reason_id, text, count, delay_min=0.3, delay_max=1.0):
    cl, err = insta_load_client(key)
    if err:
        return 0, count, err
    try:
        pk = cl.media_pk_from_url(media_url_or_pk) if "instagram.com" in media_url_or_pk else media_url_or_pk
    except Exception:
        return 0, count, "لینک پست نامعتبر"
    success = 0
    failed = 0
    for i in range(count):
        try:
            cl.private_request(f"media/{pk}/report/", data={"reason_id": reason_id, "text": text})
            success += 1
        except PleaseWaitFewMinutes:
            return success, failed + (count - i), "PleaseWait"
        except Exception:
            failed += 1
        if i < count - 1:
            time.sleep(random.uniform(delay_min, delay_max))
    return success, failed, None

# ============ کیبوردها ============

def main_menu(uid, lang="fa"):
    fa = lang == "fa"
    kb = [
        [Button.inline("📢 ریپورت تلگرام" if fa else "📢 Telegram", "tg_menu", style="primary")],
        [Button.inline("📸 ریپورت اینستاگرام" if fa else "📸 Instagram", "ig_menu", style="primary")],
        [Button.inline("📊 آمار من" if fa else "📊 My Stats", "my_stats", style="primary")],
        [Button.inline("🌐 تغییر زبان" if fa else "🌐 Change Language", "change_lang", style="primary")],
        [Button.inline("🎧 پشتیبانی" if fa else "🎧 Support", "support_menu", style="primary")],
    ]
    if is_owner(uid):
        kb.append([Button.inline("👑 پنل مالک" if fa else "👑 Owner Panel", "owner_panel", style="primary")])
    return kb

def tg_menu_kb(lang="fa"):
    fa = lang == "fa"
    return [
        [Button.inline("📢 ریپورت کانال" if fa else "📢 Channel", "mode_channel", style="primary")],
        [Button.inline("👤 ریپورت اکانت" if fa else "👤 Account", "mode_account", style="primary")],
        [Button.inline("📝 ریپورت پست" if fa else "📝 Post", "mode_post", style="primary")],
        [Button.inline("📱 اکانت‌های من" if fa else "📱 My Accounts", "my_accounts", style="primary")],
        [Button.inline("➕ افزودن اکانت" if fa else "➕ Add", "add_account", style="primary")],
        [Button.inline("➖ حذف اکانت" if fa else "➖ Delete", "del_account", style="primary")],
        [Button.inline("🔄 بازیابی سشن‌ها" if fa else "🔄 Restore", "restore_tg", style="success")],
        [Button.inline("🔙 بازگشت" if fa else "🔙 Back", "back_main", style="primary")],
    ]

def ig_menu_kb(lang="fa"):
    fa = lang == "fa"
    return [
        [Button.inline("📸 ریپورت پست" if fa else "📸 Post", "ig_report_post", style="primary"),
         Button.inline("👤 ریپورت پروفایل" if fa else "👤 Profile", "ig_report_profile", style="primary")],
        [Button.inline("➕ افزودن با پسورد" if fa else "➕ Add (login)", "ig_add", style="primary"),
         Button.inline("📝 افزودن دستی" if fa else "📝 Add (manual)", "ig_add_manual", style="primary")],
        [Button.inline("📋 لیست" if fa else "📋 List", "ig_list", style="primary"),
         Button.inline("🗑 حذف" if fa else "🗑 Delete", "ig_del", style="primary")],
        [Button.inline("🔄 بازیابی" if fa else "🔄 Restore", "restore_ig", style="success")],
        [Button.inline("🔙 بازگشت" if fa else "🔙 Back", "back_main", style="primary")],
    ]

def owner_panel_kb(lang="fa"):
    fa = lang == "fa"
    return [
        [Button.inline("📊 آمار" if fa else "📊 Stats", "owner_stats", style="primary"),
         Button.inline("👥 کاربران" if fa else "👥 Users", "owner_users", style="primary")],
        [Button.inline("🚫 بلاک" if fa else "🚫 Block", "owner_block", style="primary"),
         Button.inline("✅ آنبلاک" if fa else "✅ Unblock", "owner_unblock", style="primary")],
        [Button.inline("➕ ادمین" if fa else "➕ Admin", "owner_add_admin", style="primary"),
         Button.inline("📋 ادمین‌ها" if fa else "📋 Admins", "owner_list_admins", style="primary")],
        [Button.inline("🗑 حذف ادمین" if fa else "🗑 Remove", "owner_remove_admin", style="primary"),
         Button.inline("📅 تمدید" if fa else "📅 Extend", "owner_extend_admin", style="primary")],
        [Button.inline("💎 اشتراک‌ها" if fa else "💎 Subscriptions", "owner_subs", style="success"),
         Button.inline("🎁 فعال‌سازی اشتراک" if fa else "🎁 Activate Sub", "owner_sub_add", style="success")],
        [Button.inline("⚙️ تنظیمات سرعت" if fa else "⚙️ Speed Settings", "owner_settings", style="primary"),
         Button.inline("🎧 پشتیبانی" if fa else "🎧 Support Username", "owner_support", style="primary")],
        [Button.inline("📢 کانال اجباری" if fa else "📢 Force Ch", "owner_fc", style="primary"),
         Button.inline("📨 همگانی" if fa else "📨 Broadcast", "owner_broadcast", style="primary")],
        [Button.inline("✉️ پیام" if fa else "✉️ Msg", "owner_msg_user", style="primary"),
         Button.inline("🎫 تیکت‌ها" if fa else "🎫 Tickets", "owner_tickets", style="primary")],
        [Button.inline("📸 اکانت IG" if fa else "📸 IG", "owner_ig", style="primary"),
         Button.inline("📱 سشن TG" if fa else "📱 TG", "owner_tg", style="primary")],
        [Button.inline("♻️ ریست" if fa else "♻️ Reset", "owner_reset", style="primary")],
        [Button.inline("🔙 بازگشت" if fa else "🔙 Back", "back_main", style="primary")],
    ]

def channel_reason_kb(lang="fa"):
    kb, row = [], []
    for k, (name, _, _) in TG_CHANNEL_REASONS.items():
        row.append(Button.inline(name, f"ch_reason_{k}", style="primary"))
        if len(row) == 2:
            kb.append(row)
            row = []
    if row:
        kb.append(row)
    kb.append([Button.inline("🎲 ترکیب" if lang == "fa" else "🎲 Mix", "ch_reason_MIX", style="success")])
    kb.append([Button.inline("🔙", "tg_menu", style="primary")])
    return kb

def account_reason_kb(lang="fa"):
    kb, row = [], []
    for k, (name, _, _) in TG_ACCOUNT_REASONS.items():
        row.append(Button.inline(name, f"ac_reason_{k}", style="primary"))
        if len(row) == 2:
            kb.append(row)
            row = []
    if row:
        kb.append(row)
    kb.append([Button.inline("🎲 ترکیب" if lang == "fa" else "🎲 Mix", "ac_reason_MIX", style="success")])
    kb.append([Button.inline("🔙", "tg_menu", style="primary")])
    return kb

def post_reason_kb(lang="fa"):
    kb, row = [], []
    for k, (name, _, _) in TG_POST_REASONS.items():
        row.append(Button.inline(name, f"po_reason_{k}", style="primary"))
        if len(row) == 2:
            kb.append(row)
            row = []
    if row:
        kb.append(row)
    kb.append([Button.inline("🎲 ترکیب" if lang == "fa" else "🎲 Mix", "po_reason_MIX", style="success")])
    kb.append([Button.inline("🔙", "tg_menu", style="primary")])
    return kb

def insta_reason_kb():
    kb, row = [], []
    for k in sorted(INSTA_REASONS.keys(), key=int):
        row.append(Button.inline(INSTA_REASONS[k][0], f"ig_reason_{k}", style="primary"))
        if len(row) == 2:
            kb.append(row)
            row = []
    if row:
        kb.append(row)
    kb.append([Button.inline("🔙", "ig_menu", style="primary")])
    return kb

def cancel_kb(lang="fa"):
    return [[Button.inline("🛑 لغو" if lang == "fa" else "🛑 Cancel", "cancel_op", style="danger")]]

def account_select_kb(uid, lang="fa"):
    accounts = active_accounts(uid)
    kb = [[Button.inline(f"{i+1}. {a.get('name','?')} ({a.get('phone','?')})",
                         f"choose_acc_{a['phone']}", style="primary")] for i, a in enumerate(accounts)]
    kb.append([Button.inline("✅ همه" if lang == "fa" else "✅ All", "choose_acc_ALL", style="success")])
    kb.append([Button.inline("🔙", "tg_menu", style="primary")])
    return kb

def join_option_kb(lang="fa"):
    return [
        [Button.inline("✅ جوین بشن" if lang == "fa" else "✅ Join", "join_yes", style="success")],
        [Button.inline("❌ جوین نشن" if lang == "fa" else "❌ No Join", "join_no", style="danger")],
    ]

def admin_duration_kb():
    return [
        [Button.inline("1h", "adm_1h", style="primary"), Button.inline("1d", "adm_1d", style="primary")],
        [Button.inline("1w", "adm_1w", style="primary"), Button.inline("1m", "adm_1m", style="primary")],
        [Button.inline("3m", "adm_3m", style="primary"), Button.inline("6m", "adm_6m", style="primary")],
        [Button.inline("1y", "adm_1y", style="primary")],
        [Button.inline("🔙", "owner_panel", style="primary")],
    ]

def extend_duration_kb():
    return [
        [Button.inline("+1h", "ext_1h", style="primary"), Button.inline("+1d", "ext_1d", style="primary")],
        [Button.inline("+1w", "ext_1w", style="primary"), Button.inline("+1m", "ext_1m", style="primary")],
        [Button.inline("+3m", "ext_3m", style="primary"), Button.inline("+6m", "ext_6m", style="primary")],
        [Button.inline("+1y", "ext_1y", style="primary")],
        [Button.inline("🔙", "owner_panel", style="primary")],
    ]

def sub_duration_kb():
    return [
        [Button.inline("1 روز", "sub_1d", style="primary"), Button.inline("1 هفته", "sub_1w", style="primary")],
        [Button.inline("1 ماه", "sub_1m", style="primary"), Button.inline("3 ماه", "sub_3m", style="primary")],
        [Button.inline("6 ماه", "sub_6m", style="primary"), Button.inline("1 سال", "sub_1y", style="primary")],
        [Button.inline("دائمی", "sub_forever", style="success")],
        [Button.inline("🔙", "owner_panel", style="primary")],
    ]

USER_STATE = {}
ACTIVE_OPS = {}

async def send_log(bot, text):
    if not LOG_CHAT_ID:
        return
    try:
        await bot.send_message(LOG_CHAT_ID, text)
    except Exception as e:
        logger.error(f"log err: {e}")

def normalize_target(target):
    t = target.strip()
    if "t.me/" in t:
        t = t.split("t.me/")[1]
    if "telegram.me/" in t:
        t = t.split("telegram.me/")[1]
    t = t.split("?")[0].split("/")[0]
    if not t.startswith("@") and not t.startswith("+") and not t.lstrip("-").isdigit():
        t = "@" + t
    return t

def parse_post_link(link):
    t = link.strip()
    for prefix in ("https://", "http://"):
        if t.startswith(prefix):
            t = t[len(prefix):]
    if "t.me/" in t:
        t = t.split("t.me/")[1]
    elif "telegram.me/" in t:
        t = t.split("telegram.me/")[1]
    parts = t.split("/")
    if len(parts) >= 2 and parts[-1].isdigit():
        return parts[0], int(parts[-1])
    return None, None

def pick_reason(reason_key, reasons_dict, idx):
    if reason_key == "MIX":
        keys = list(reasons_dict.keys())
        return reasons_dict[keys[idx % len(keys)]]
    return reasons_dict[reason_key]

# ============ ریپورت تلگرام (سریع + موازی) ============

def _delay_range():
    s = get_settings()
    try:
        dmin = max(0.0, float(s.get("report_delay_min", 0.3)))
        dmax = max(dmin, float(s.get("report_delay_max", 1.0)))
    except Exception:
        dmin, dmax = 0.3, 1.0
    return dmin, dmax

async def _do_channel_report_one(sf, aid, ah, target, reason_obj, msg, count, uid, do_join=False):
    ok = 0
    fail = 0
    last_err = None
    dmin, dmax = _delay_range()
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
                entity = await client.get_entity(normalize_target(target))
            except Exception:
                await client.disconnect()
                return 0, count, "کانال پیدا نشد"
        if do_join:
            try:
                await client(JoinChannelRequest(entity))
                await asyncio.sleep(random.uniform(0.5, 1.5))
            except errors.UserAlreadyParticipantError:
                pass
            except Exception as e:
                logger.info(f"join err: {e}")
        for i in range(int(count)):
            if ACTIVE_OPS.get(uid) is False:
                break
            try:
                if i % 3 == 2:
                    await client(functions.account.ReportPeerRequest(peer=entity, reason=reason_obj, message=msg))
                else:
                    await client(functions.messages.ReportRequest(peer=entity, id=[42], reason=reason_obj, message=msg))
                ok += 1
            except errors.FloodWaitError as e:
                await asyncio.sleep(min(e.seconds, 30))
                try:
                    await client(functions.messages.ReportRequest(peer=entity, id=[42], reason=reason_obj, message=msg))
                    ok += 1
                except Exception as e2:
                    fail += 1
                    last_err = str(e2)[:80]
            except errors.ChatAdminRequiredError:
                fail += 1
                last_err = "ادمین لازمه"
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

async def _do_account_report_one(sf, aid, ah, target, reason_obj, msg, count, uid):
    ok = 0
    fail = 0
    last_err = None
    dmin, dmax = _delay_range()
    client = TelegramClient(sf, aid, ah)
    try:
        await client.connect()
        if not await client.is_user_authorized():
            await client.disconnect()
            return 0, count, "سشن منقضی"
        try:
            user = await client.get_entity(target)
            peer = types.InputPeerUser(user_id=user.id, access_hash=user.access_hash)
        except Exception:
            try:
                t = target if target.startswith("@") else "@" + target
                user = await client.get_entity(t)
                peer = types.InputPeerUser(user_id=user.id, access_hash=user.access_hash)
            except Exception:
                await client.disconnect()
                return 0, count, "کاربر پیدا نشد"
        for i in range(int(count)):
            if ACTIVE_OPS.get(uid) is False:
                break
            try:
                await client(functions.account.ReportPeerRequest(peer=peer, reason=reason_obj, message=msg))
                ok += 1
            except errors.FloodWaitError as e:
                await asyncio.sleep(min(e.seconds, 30))
                try:
                    await client(functions.account.ReportPeerRequest(peer=peer, reason=reason_obj, message=msg))
                    ok += 1
                except Exception as e2:
                    fail += 1
                    last_err = str(e2)[:80]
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

async def _do_post_report_one(sf, aid, ah, target, msg_id, reason_obj, msg, count, uid):
    ok = 0
    fail = 0
    last_err = None
    dmin, dmax = _delay_range()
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
                entity = await client.get_entity(normalize_target(target))
            except Exception:
                await client.disconnect()
                return 0, count, "کانال پیدا نشد"
        for i in range(int(count)):
            if ACTIVE_OPS.get(uid) is False:
                break
            try:
                await client(functions.messages.ReportRequest(peer=entity, id=[msg_id], reason=reason_obj, message=msg))
                ok += 1
            except errors.FloodWaitError as e:
                await asyncio.sleep(min(e.seconds, 30))
                try:
                    await client(functions.messages.ReportRequest(peer=entity, id=[msg_id], reason=reason_obj, message=msg))
                    ok += 1
                except Exception as e2:
                    fail += 1
                    last_err = str(e2)[:80]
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

# ============ اجرای موازی ============

async def run_tg_operation(event, state, uid, lang):
    section = state["section"]
    accounts = state["selected_accounts"]
    reason_key = state["reason_key"]
    count_per = state["count"]
    do_join = state.get("do_join", False)

    if section == "channel":
        reasons = TG_CHANNEL_REASONS
        target = state["target"]
    elif section == "account":
        reasons = TG_ACCOUNT_REASONS
        target = state["target"]
    else:
        reasons = TG_POST_REASONS
        target = state["target"]

    reason_display = "🎲 Mix" if reason_key == "MIX" else reasons[reason_key][0]
    ACTIVE_OPS[uid] = True

    status_msg = await event.reply(
        f"🚀 شروع موازی {section}\n🎯 {target}\n📝 {reason_display}\n👥 {len(accounts)} اکانت × {count_per}\n⚡ همه همزمان اجرا می‌شن",
        buttons=cancel_kb(lang))

    total_ok = 0
    total_fail = 0
    errs = []
    done_count = 0
    lock = asyncio.Lock()

    async def worker(idx, acc):
        nonlocal total_ok, total_fail, done_count
        if ACTIVE_OPS.get(uid) is False:
            return
        phone = acc.get("phone", "?")
        sf = acc.get("session_file") or session_path(uid, phone)
        if not os.path.exists(sf):
            restore_tg_session_from_supabase(uid, phone, sf)
        if not os.path.exists(sf):
            async with lock:
                total_fail += count_per
                done_count += 1
            errs.append(f"{phone}: سشن نیست")
            return

        aid = acc.get("api_id") or API_ID
        ah = acc.get("api_hash") or API_HASH
        if reason_key == "MIX":
            _, reason_obj, msg = pick_reason("MIX", reasons, idx)
        else:
            _, reason_obj, msg = reasons[reason_key]

        if section == "channel":
            ok, fail, err = await _do_channel_report_one(sf, aid, ah, target, reason_obj, msg, count_per, uid, do_join)
        elif section == "account":
            ok, fail, err = await _do_account_report_one(sf, aid, ah, target, reason_obj, msg, count_per, uid)
        else:
            ok, fail, err = await _do_post_report_one(sf, aid, ah, target, state["msg_id"], reason_obj, msg, count_per, uid)

        save_tg_session_to_supabase(uid, phone, sf)
        async with lock:
            total_ok += ok
            total_fail += fail
            done_count += 1
            if err:
                errs.append(f"{phone}: {err}")
            try:
                await status_msg.edit(
                    f"📊 {done_count}/{len(accounts)}\n✅ {total_ok}\n❌ {total_fail}",
                    buttons=cancel_kb(lang))
            except Exception:
                pass

    await asyncio.gather(*[worker(i, a) for i, a in enumerate(accounts)])

    db_inc_reports(total_ok)
    db_inc_operations()
    db_log_operation(uid, section, target, total_ok, total_fail)

    result = f"📊 پایان\n🎯 {target}\n📝 {reason_display}\n👥 {len(accounts)}\n✅ {total_ok}\n❌ {total_fail}"
    if errs:
        result += "\n\n⚠️ " + " | ".join(errs[:3])
    await event.reply(result)
    await send_log(event.client, f"📢 {section} | uid={uid} | {target} | ✅{total_ok} ❌{total_fail}")
    ACTIVE_OPS[uid] = False

async def _run_insta_report(event, state, uid, lang):
    target = state["target"]
    rk = state.get("reason_key", "1")
    reason_name, reason_id, default_text = INSTA_REASONS[rk]
    selected = state.get("selected", [])
    count_per = state.get("count_per", 1)
    op_type = state.get("type", "profile")
    total_ok = 0
    total_fail = 0
    errs = []
    dmin, dmax = _delay_range()

    await event.reply(
        f"🚀 ریپورت IG موازی\n🎯 {target}\n📝 {reason_name}\n👥 {len(selected)} × {count_per}",
        buttons=cancel_kb(lang))

    ACTIVE_OPS[uid] = True
    loop = asyncio.get_event_loop()
    lock = asyncio.Lock()
    done = 0

    async def worker(acc):
        nonlocal total_ok, total_fail, done
        if ACTIVE_OPS.get(uid) is False:
            return
        if op_type == "profile":
            s, f, err = await loop.run_in_executor(None, insta_report_user_blocking, acc, target, reason_id, default_text, count_per, dmin, dmax)
        else:
            s, f, err = await loop.run_in_executor(None, insta_report_media_blocking, acc, target, reason_id, default_text, count_per, dmin, dmax)
        async with lock:
            total_ok += s
            total_fail += f
            done += 1
            if err:
                errs.append(f"@{acc}: {err}")

    await asyncio.gather(*[worker(a) for a in selected])

    db_inc_reports(total_ok)
    db_inc_operations()
    db_log_operation(uid, "insta_" + op_type, target, total_ok, total_fail)
    result = f"📊 پایان\n🎯 {target}\n📝 {reason_name}\n✅ {total_ok}\n❌ {total_fail}"
    if errs:
        result += "\n\n⚠️ " + "\n".join(errs[:5])
    await event.reply(result)
    await send_log(event.client, f"📸 IG | uid={uid} | {target} | ✅{total_ok} ❌{total_fail}")
    ACTIVE_OPS[uid] = False

# ============ هندلرها ============

async def start_handler(event):
    uid = event.sender_id
    if db_is_blocked(uid):
        await event.reply("🚫 بلاک هستید")
        return
    db_add_user(uid)
    lang = db_get_lang(uid)

    sub_ok = has_subscription(uid)
    if not sub_ok:
        await event.reply(
            "👋 خوش آمدید!\n\n" + no_sub_message(),
            buttons=main_menu(uid, lang))
        return

    if not is_authorized(uid):
        await event.reply("⛔ دسترسی ندارید.")
        return
    await event.reply("✅ خوش آمدید!", buttons=main_menu(uid, lang))

def gate_subscription(uid):
    """چک اشتراک. True=مجاز."""
    if is_owner(uid):
        return True
    return has_subscription(uid)

async def callback_handler(event):
    uid = event.sender_id
    data = event.data.decode()
    lang = db_get_lang(uid)

    if data in ("set_lang_fa", "set_lang_en"):
        l = "fa" if data == "set_lang_fa" else "en"
        db_set_lang(uid, l)
        await event.edit("✅", buttons=main_menu(uid, l))
        return
    if data == "change_lang":
        await event.edit("🌍", buttons=[[Button.inline("فارسی", "set_lang_fa", style="primary"),
                                          Button.inline("English", "set_lang_en", style="primary")]])
        return
    if data == "back_main":
        USER_STATE.pop(uid, None)
        ACTIVE_OPS.pop(uid, None)
        await event.edit("✅ منوی اصلی", buttons=main_menu(uid, lang))
        return
    if data == "support_menu":
        s = get_settings()
        sup = s.get("support_username", SUPPORT_USERNAME)
        await event.edit(
            f"🎧 پشتیبانی\n\n"
            f"برای ارتباط با ما پیام بدید:\n👤 {sup}",
            buttons=[[Button.inline("🔙 بازگشت", "back_main", style="primary")]])
        return

    # 🔒 گیت اشتراک
    if not gate_subscription(uid):
        await event.answer("⛔ شما اشتراک ندارید! با پشتیبانی تماس بگیرید.", alert=True)
        await event.edit(
            "⛔ **دسترسی محدود**\n\n" + no_sub_message(),
            buttons=main_menu(uid, lang))
        return

    if not is_authorized(uid):
        await event.answer("⛔ دسترسی ندارید", alert=True)
        return

    if data == "tg_menu":
        await event.edit("📢 ریپورتر تلگرام", buttons=tg_menu_kb(lang))
        return
    if data == "ig_menu":
        if not INSTAGRAPI_OK:
            await event.answer("instagrapi نصب نیست", alert=True)
            return
        await event.edit("📸 ریپورتر IG", buttons=ig_menu_kb(lang))
        return

    if data == "restore_tg":
        accounts = db_get_tg_accounts(uid)
        restored = 0
        for a in accounts:
            phone = a.get("phone")
            sf = a.get("session_file") or session_path(uid, phone)
            if restore_tg_session_from_supabase(uid, phone, sf):
                restored += 1
        await event.answer(f"✅ {restored} سشن بازیابی شد", alert=True)
        await event.edit(f"🔄 {restored} سشن بازیابی شد", buttons=tg_menu_kb(lang))
        return

    if data == "restore_ig":
        accs = db_get_insta_accounts()
        restored = 0
        for u in accs:
            sf = accs[u].get("session_file") or insta_session_file(u)
            if restore_insta_session_from_supabase(u, sf):
                restored += 1
        await event.answer(f"✅ {restored} سشن IG بازیابی شد", alert=True)
        await event.edit(f"🔄 {restored} سشن بازیابی شد", buttons=ig_menu_kb(lang))
        return

    if data == "mode_channel":
        if not active_accounts(uid):
            await event.answer("اول اکانت اضافه کن", alert=True)
            return
        USER_STATE[uid] = {"section": "channel", "step": "target"}
        await event.edit("🔗 لینک/یوزرنیم کانال:")
        return
    if data == "mode_account":
        if not active_accounts(uid):
            await event.answer("اول اکانت اضافه کن", alert=True)
            return
        USER_STATE[uid] = {"section": "account", "step": "target"}
        await event.edit("🔗 یوزرنیم/آیدی:")
        return
    if data == "mode_post":
        if not active_accounts(uid):
            await event.answer("اول اکانت اضافه کن", alert=True)
            return
        USER_STATE[uid] = {"section": "post", "step": "target"}
        await event.edit("🔗 لینک پست:")
        return

    if data == "my_accounts":
        await _my_accounts(event, uid)
        return
    if data == "add_account":
        USER_STATE[uid] = {"section": "add_account", "step": "api_id"}
        await event.edit("🆔 API ID:")
        return
    if data == "del_account":
        await _del_account_menu(event, uid)
        return
    if data.startswith("del_acc_"):
        db_remove_tg_account(uid, data.replace("del_acc_", ""))
        await event.answer("✅ حذف شد", alert=True)
        await _del_account_menu(event, uid)
        return
    if data == "my_stats":
        await _my_stats(event, uid)
        return

    if data == "cancel_op":
        ACTIVE_OPS[uid] = False
        USER_STATE.pop(uid, None)
        await event.answer("لغو شد", alert=True)
        await event.edit("🛑 لغو", buttons=[[Button.inline("🔙", "back_main", style="primary")]])
        return

    if data.startswith(("ch_reason_", "ac_reason_", "po_reason_")):
        state = USER_STATE.get(uid)
        if not state:
            await event.answer("منقضی", alert=True)
            return
        state["reason_key"] = data.split("_", 2)[2]
        state["step"] = "count"
        await event.edit("🔢 چند ریپورت؟ (1-100)", buttons=cancel_kb(lang))
        return

    if data in ("join_yes", "join_no"):
        state = USER_STATE.get(uid)
        if not state:
            await event.answer("منقضی", alert=True)
            return
        state["do_join"] = data == "join_yes"
        state["step"] = "select_accounts"
        await event.edit("👥 اکانت‌ها:", buttons=account_select_kb(uid, lang))
        return

    if data.startswith("choose_acc_"):
        phone = data.replace("choose_acc_", "")
        state = USER_STATE.get(uid)
        if not state:
            await event.answer("منقضی", alert=True)
            return
        accs = active_accounts(uid)
        state["selected_accounts"] = accs if phone == "ALL" else [a for a in accs if a.get("phone") == phone]
        await run_tg_operation(event, state, uid, lang)
        USER_STATE.pop(uid, None)
        return

    # IG
    if data == "ig_list":
        await _ig_list(event, uid)
        return
    if data == "ig_add":
        USER_STATE[uid] = {"section": "ig_add", "step": "user"}
        await event.edit("👤 یوزرنیم IG:")
        return
    if data == "ig_add_manual":
        USER_STATE[uid] = {"section": "ig_add_manual", "step": "user"}
        await event.edit("📝 یوزرنیم اکانت (بدون @):")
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
    if data in ("ig_report_post", "ig_report_profile"):
        accs = db_get_insta_accounts()
        if not accs:
            await event.answer("اکانت IG نداری", alert=True)
            return
        USER_STATE[uid] = {"section": "ig_report",
            "type": "post" if data == "ig_report_post" else "profile",
            "step": "count", "accounts": list(accs.keys())}
        await event.edit(f"🔢 چند اکانت؟ (1-{len(accs)})")
        return
    if data.startswith("ig_reason_"):
        state = USER_STATE.get(uid)
        if not state:
            await event.answer("منقضی", alert=True)
            return
        state["reason_key"] = data.replace("ig_reason_", "")
        state["step"] = "count_per"
        await event.edit("🔢 چند ریپورت هر اکانت؟ (1-30)")
        return

    if data == "owner_panel" and is_owner(uid):
        await event.edit("👑 پنل مالک", buttons=owner_panel_kb(lang))
        return
    if data.startswith("owner_"):
        return await owner_callback(event, data, uid, lang)
    if data.startswith("adm_"):
        return await adm_callback(event, data, uid, lang)
    if data.startswith("sub_"):
        return await sub_callback(event, data, uid, lang)

    await event.answer("؟")

async def owner_callback(event, data, uid, lang):
    if not is_owner(uid):
        await event.answer("فقط مالک", alert=True)
        return

    if data == "owner_stats":
        s = db_get_stats()
        txt = (f"📊 آمار کلی\n\n"
               f"👥 کاربران: {db_count_users()}\n"
               f"👑 مالکین: {len(OWNER_IDS)}\n"
               f"📋 ادمین‌ها: {len(db_list_admins())}\n"
               f"✅ ریپورت‌های موفق: {s.get('total_reports', 0)}\n"
               f"🚀 عملیات‌ها: {s.get('total_operations', 0)}\n"
               f"📸 اکانت IG: {len(db_get_insta_accounts())}")
        await event.edit(txt, buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
        return

    if data == "owner_users":
        users = db_get_users(50)
        if not users:
            await event.edit("📭", buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
            return
        txt = "👥 کاربران اخیر:\n\n" + "\n".join(f"• `{u}`" for u in users)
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
            if isinstance(exp, str):
                try:
                    exp = datetime.fromisoformat(exp.replace("Z", "+00:00"))
                except Exception:
                    exp = None
            if exp and exp.tzinfo is None:
                exp = TEHRAN.localize(exp)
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
    if data.startswith("ext_"):
        state = USER_STATE.get(uid, {})
        target = state.get("target_user")
        if not target:
            await event.answer("خطا", alert=True)
            return
        dur_map = {"ext_1h": timedelta(hours=1), "ext_1d": timedelta(days=1),
                   "ext_1w": timedelta(weeks=1), "ext_1m": timedelta(days=30),
                   "ext_3m": timedelta(days=90), "ext_6m": timedelta(days=180),
                   "ext_1y": timedelta(days=365)}
        delta = dur_map.get(data)
        if not delta:
            await event.answer("?", alert=True)
            return
        exp = datetime.now(TEHRAN) + delta
        db_add_admin(target, exp)
        await event.edit(f"✅ تا {exp.strftime('%Y-%m-%d %H:%M')}",
                         buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
        USER_STATE.pop(uid, None)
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
            txt += f"از `{t.get('user_id')}`:\n{t.get('msg','')[:100]}\n---\n"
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
            src = info.get("source", "?")
            txt += f"{exists} @{u} ({src})\n"
        await event.edit(txt[:4000], buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
        return
    if data == "owner_tg":
        txt = "📱 سشن‌های TG:\n\n"
        all_users = db_get_all_users()
        for u in all_users[:30]:
            accs = db_get_tg_accounts(u)
            for a in accs:
                phone = a.get("phone", "?")
                sf = a.get("session_file") or session_path(u, phone)
                alive = "🟢" if os.path.exists(sf) else "🔴"
                try:
                    r = supabase.table("tg_sessions_data").select("owner_id").eq("owner_id", u).eq("phone", phone).execute()
                    in_db = "☁️" if r.data else "❌"
                except Exception:
                    in_db = "?"
                txt += f"{alive}{in_db} `{u}` → {phone}\n"
        await event.edit(txt[:4000], buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
        return
    if data == "owner_reset":
        db_reset_stats()
        await event.answer("✅", alert=True)
        await event.edit("♻️ ریست", buttons=[[Button.inline("🔙", "owner_panel", style="primary")]])
        return

    # 💎 اشتراک‌ها
    if data == "owner_subs":
        subs = db_list_subscriptions()
        if not subs:
            await event.edit("📭 اشتراکی نیست", buttons=[[Button.inline("🎁 فعال‌سازی", "owner_sub_add", style="success")],
                                                         [Button.inline("🔙", "owner_panel", style="primary")]])
            return
        txt = "💎 اشتراک‌ها:\n\n"
        for s in subs:
            exp = s.get("expires")
            exp_s = "دائمی" if not exp else exp[:16]
            active = "🟢" if s.get("active") else "🔴"
            txt += f"{active} `{s.get('user_id')}` — {exp_s}\n"
        await event.edit(txt, buttons=[[Button.inline("🎁 فعال‌سازی جدید", "owner_sub_add", style="success")],
                                       [Button.inline("🔙", "owner_panel", style="primary")]])
        return
    if data == "owner_sub_add":
        USER_STATE[uid] = {"section": "owner", "step": "sub_id"}
        await event.edit("🆔 آیدی کاربر برای فعال‌سازی اشتراک:")
        return

    # ⚙️ تنظیمات سرعت
    if data == "owner_settings":
        s = get_settings(force=True)
        txt = (f"⚙️ تنظیمات فعلی:\n\n"
               f"⏱ report_delay_min: `{s.get('report_delay_min')}`\n"
               f"⏱ report_delay_max: `{s.get('report_delay_max')}`\n"
               f"⚡ concurrent: `{s.get('concurrent_accounts')}`\n"
               f"🔒 subscription_required: `{s.get('subscription_required')}`\n"
               f"🎧 support_username: `{s.get('support_username')}`")
        kb = [
            [Button.inline("⏱ تنظیم تاخیر", "owner_set_delay", style="primary")],
            [Button.inline("🔒 اشتراک اجباری: " + ("روشن" if s.get("subscription_required") == "true" else "خاموش"),
                           "owner_toggle_sub", style="danger" if s.get("subscription_required") == "true" else "success")],
            [Button.inline("🔙", "owner_panel", style="primary")]
        ]
        await event.edit(txt, buttons=kb)
        return
    if data == "owner_set_delay":
        USER_STATE[uid] = {"section": "owner", "step": "set_delay"}
        await event.edit("⏱ دو عدد بفرست با فاصله (min max)، مثلاً:\n`0.3 1.0`")
        return
    if data == "owner_toggle_sub":
        s = get_settings(force=True)
        cur = s.get("subscription_required", "true")
        new = "false" if cur == "true" else "true"
        update_setting("subscription_required", new)
        await event.answer(f"✅ اشتراک اجباری: {new}", alert=True)
        return await owner_callback(event, "owner_settings", uid, lang)

    if data == "owner_support":
        USER_STATE[uid] = {"section": "owner", "step": "set_support"}
        await event.edit("🎧 یوزرنیم پشتیبانی (مثلاً @ID_MAMAD_KURD):")
        return

    await event.answer("؟")

async def adm_callback(event, data, uid, lang):
    if not is_owner(uid):
        await event.answer("فقط مالک", alert=True)
        return
    state = USER_STATE.get(uid)
    if not state or state.get("step") != "add_admin_dur":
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

async def sub_callback(event, data, uid, lang):
    """مدت اشتراک."""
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
        await event.edit(f"✅ اشتراک دائمی برای `{target}` فعال شد",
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

# ============ نمایش لیست‌ها ============

async def _my_accounts(event, uid):
    accounts = db_get_tg_accounts(uid)
    if not accounts:
        await event.edit("📭 اکانتی نداری", buttons=[[Button.inline("➕", "add_account", style="primary")],
                                                     [Button.inline("🔙", "tg_menu", style="primary")]])
        return
    txt = "📱 اکانت‌های شما:\n\n"
    for i, a in enumerate(accounts, 1):
        phone = a.get("phone", "?")
        sf = a.get("session_file") or session_path(uid, phone)
        alive = "🟢" if os.path.exists(sf) else "🔴"
        try:
            r = supabase.table("tg_sessions_data").select("owner_id").eq("owner_id", uid).eq("phone", phone).execute()
            in_db = "☁️" if r.data else "❌"
        except Exception:
            in_db = "?"
        txt += f"{alive}{in_db} {i}. {a.get('name','?')} ({phone})\n"
        if a.get("username"):
            txt += f"   @{a['username']}\n"
    txt += "\n🟢=فایل هست ☁️=در Supabase هست 🔴=فایل نیست"
    await event.edit(txt, buttons=[[Button.inline("🔄 بازیابی از Supabase", "restore_tg", style="success")],
                                   [Button.inline("🔙", "tg_menu", style="primary")]])

async def _del_account_menu(event, uid):
    accounts = db_get_tg_accounts(uid)
    if not accounts:
        await event.answer("اکانتی نیست", alert=True)
        return
    kb = [[Button.inline(f"🗑 {a.get('name','?')} ({a.get('phone','?')})", f"del_acc_{a['phone']}", style="danger")] for a in accounts]
    kb.append([Button.inline("🔙", "tg_menu", style="primary")])
    await event.edit("حذف:", buttons=kb)

async def _my_stats(event, uid):
    s = db_get_stats()
    await event.edit(f"📊 آمار شما\n\n📱 TG: {len(db_get_tg_accounts(uid))}\n"
                     f"📸 IG: {len(db_get_insta_accounts())}\n"
                     f"✅ کل: {s.get('total_reports', 0)}\n"
                     f"🚀 عملیات: {s.get('total_operations', 0)}",
                     buttons=[[Button.inline("🔙", "back_main", style="primary")]])

async def _ig_list(event, uid):
    accs = db_get_insta_accounts()
    if not accs:
        await event.edit("📭", buttons=[[Button.inline("🔙", "ig_menu", style="primary")]])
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
    await event.edit(txt, buttons=[[Button.inline("🔄 بازیابی از Supabase", "restore_ig", style="success")],
                                   [Button.inline("🔙", "ig_menu", style="primary")]])

async def _ig_del_menu(event, uid):
    accs = db_get_insta_accounts()
    if not accs:
        await event.answer("اکانتی نیست", alert=True)
        return
    kb = [[Button.inline(f"🗑 @{u}", f"ig_delacc_{u}", style="danger")] for u in list(accs.keys())[:30]]
    kb.append([Button.inline("🔙", "ig_menu", style="primary")])
    await event.edit("حذف اکانت IG:", buttons=kb)

# ============ Message Handler ============

async def message_handler(event):
    uid = event.sender_id
    text = event.text.strip()
    lang = db_get_lang(uid)
    state = USER_STATE.get(uid)
    if not state:
        return
    section = state.get("section")
    step = state.get("step")

    if section == "add_account":
        if step == "api_id":
            if not text.isdigit():
                await event.reply("❌ عدد")
                return
            state["api_id"] = int(text)
            state["step"] = "api_hash"
            await event.reply("🔑 API HASH:")
            return
        if step == "api_hash":
            state["api_hash"] = text
            state["step"] = "phone"
            await event.reply("📱 شماره با + :")
            return
        if step == "phone":
            if not text.startswith("+"):
                await event.reply("❌ با +")
                return
            state["phone"] = text
            state["step"] = "code"
            try:
                client = TelegramClient(session_path(uid, text), state["api_id"], state["api_hash"])
                await client.connect()
                await client.send_code_request(text)
                state["client"] = client
                await event.reply("✅ کد:")
            except Exception as e:
                await event.reply(f"❌ {e}")
                USER_STATE.pop(uid, None)
            return
        if step == "code":
            state["code"] = text
            state["step"] = "password"
            await event.reply("🔐 2FA (یا skip):")
            return
        if step == "password":
            pw = None if text.lower() == "skip" else text
            client = state.get("client")
            try:
                await client.sign_in(state["phone"], state["code"], password=pw)
                me = await client.get_me()
                await client.disconnect()
                sf = session_path(uid, state["phone"])
                db_add_tg_account(uid, state["phone"], sf,
                                  state["api_id"], state["api_hash"],
                                  name=((me.first_name or "") + " " + (me.last_name or "")).strip(),
                                  username=me.username or "", tg_user_id=str(me.id))
                save_tg_session_to_supabase(uid, state["phone"], sf)
                await event.reply(f"✅ {me.first_name} | {me.id}\n☁️ سشن ذخیره شد")
            except errors.SessionPasswordNeededError:
                await event.reply("رمز:")
                return
            except Exception as e:
                await event.reply(f"❌ {e}")
            USER_STATE.pop(uid, None)
            return

    if section == "channel":
        if step == "target":
            state["target"] = text
            state["step"] = "reason"
            await event.reply("📝 دلیل:", buttons=channel_reason_kb(lang))
            return
        if step == "count":
            if not text.isdigit() or not (1 <= int(text) <= 100):
                await event.reply("❌ 1-100")
                return
            state["count"] = int(text)
            state["step"] = "join_option"
            await event.reply("جوین بشن؟", buttons=join_option_kb(lang))
            return
    if section == "account":
        if step == "target":
            state["target"] = text
            state["step"] = "reason"
            await event.reply("📝 دلیل:", buttons=account_reason_kb(lang))
            return
        if step == "count":
            if not text.isdigit() or not (1 <= int(text) <= 100):
                await event.reply("❌ 1-100")
                return
            state["count"] = int(text)
            state["step"] = "select_accounts"
            await event.reply("اکانت‌ها:", buttons=account_select_kb(uid, lang))
            return
    if section == "post":
        if step == "target":
            ch, mid = parse_post_link(text)
            if not ch or not mid:
                await event.reply("❌ لینک نامعتبر")
                return
            state["target"] = "@" + ch
            state["msg_id"] = mid
            state["step"] = "reason"
            await event.reply("📝 دلیل:", buttons=post_reason_kb(lang))
            return
        if step == "count":
            if not text.isdigit() or not (1 <= int(text) <= 100):
                await event.reply("❌ 1-100")
                return
            state["count"] = int(text)
            state["step"] = "select_accounts"
            await event.reply("اکانت‌ها:", buttons=account_select_kb(uid, lang))
            return

    if section == "ig_add":
        if step == "user":
            state["username"] = text.strip().lstrip("@")
            state["step"] = "pass"
            await event.reply("🔑 پسورد:")
            return
        if step == "pass":
            await event.reply("⏳ لوگین...")
            loop = asyncio.get_event_loop()
            cl, err = await loop.run_in_executor(None, insta_login_blocking, state["username"], text.strip())
            if err:
                await event.reply(f"❌ {err}")
            else:
                await event.reply(f"✅ @{state['username']} اضافه شد")
            USER_STATE.pop(uid, None)
            return

    if section == "ig_add_manual":
        if step == "user":
            u = text.strip().lstrip("@")
            if not u:
                await event.reply("❌ خالی")
                return
            state["username"] = u
            state["step"] = "session_data"
            await event.reply("📝 حالا سشن:")
            return
        if step == "session_data":
            if not text:
                await event.reply("❌ خالی")
                return
            ok, res = insta_add_manual_session(state["username"], text)
            if ok:
                await event.reply(f"✅ @{state['username']} اضافه شد")
            else:
                await event.reply(f"❌ {res}")
            USER_STATE.pop(uid, None)
            return

    if section == "ig_report":
        if step == "count":
            try:
                n = int(text)
            except Exception:
                await event.reply("❌ عدد")
                return
            accs = state["accounts"]
            if not (1 <= n <= len(accs)):
                await event.reply(f"❌ 1-{len(accs)}")
                return
            state["selected"] = accs[:n]
            state["step"] = "target"
            await event.reply("🎯 هدف:")
            return
        if step == "target":
            state["target"] = text.strip().lstrip("@")
            state["step"] = "reason"
            await event.reply("📝 دلیل:", buttons=insta_reason_kb())
            return
        if step == "count_per":
            try:
                n = int(text)
            except Exception:
                await event.reply("❌ عدد")
                return
            if not (1 <= n <= 30):
                await event.reply("❌ 1-30")
                return
            state["count_per"] = n
            await _run_insta_report(event, state, uid, lang)
            USER_STATE.pop(uid, None)
            return

    if section == "owner":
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
            state["step"] = "add_admin_dur"
            await event.reply("📅 مدت:", buttons=admin_duration_kb())
            return
        if step == "extend_id":
            if not text.isdigit():
                await event.reply("❌ عدد")
                return
            state["target_user"] = int(text)
            state["step"] = "waiting_duration"
            await event.reply("📅 مدت:", buttons=extend_duration_kb())
            return
        if step == "sub_id":
            if not text.isdigit():
                await event.reply("❌ عدد")
                return
            state["target_user"] = int(text)
            state["step"] = "sub_duration"
            await event.reply("📅 مدت اشتراک:", buttons=sub_duration_kb())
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

# ============ main ============

async def main():
    bot = TelegramClient("bot_session", API_ID, API_HASH)
    await bot.start(bot_token=BOT_TOKEN)
    logger.info("Bot started — fast parallel + subscriptions + support")

    # بازیابی خودکار سشن‌ها
    try:
        all_users = db_get_all_users()
        restored_tg = 0
        for u in all_users:
            for a in db_get_tg_accounts(u):
                phone = a.get("phone")
                sf = a.get("session_file") or session_path(u, phone)
                if not os.path.exists(sf) and restore_tg_session_from_supabase(u, phone, sf):
                    restored_tg += 1
        restored_ig = 0
        for u, info in db_get_insta_accounts().items():
            sf = info.get("session_file") or insta_session_file(u)
            if not os.path.exists(sf) and restore_insta_session_from_supabase(u, sf):
                restored_ig += 1
        logger.info(f"Auto-restore: TG={restored_tg}, IG={restored_ig}")
    except Exception as e:
        logger.error(f"auto restore err: {e}")

    bot.add_event_handler(start_handler, events.NewMessage(pattern=r"/start"))
    bot.add_event_handler(callback_handler, events.CallbackQuery())
    bot.add_event_handler(message_handler, events.NewMessage(func=lambda e: e.is_private and not e.text.startswith("/")))
    await bot.run_until_disconnected()

if __name__ == "__main__":
    asyncio.run(main())
