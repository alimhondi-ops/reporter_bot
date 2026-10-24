import os
import asyncio
import smtplib
import json
import logging
import random
import time
from email.mime.text import MIMEText
from datetime import datetime, timedelta
import pytz
from telethon import TelegramClient, events, Button, errors
from telethon.sessions import StringSession
from telethon.tl.functions.account import ReportPeerRequest
from telethon.tl.functions.channels import JoinChannelRequest
from telethon.tl.functions.messages import ReportRequest, CheckChatInviteRequest
from telethon.tl.types import (
    InputReportReasonSpam, InputReportReasonViolence, InputReportReasonPornography,
    InputReportReasonFake, InputReportReasonChildAbuse, InputReportReasonCopyright,
    InputReportReasonPersonalDetails, InputReportReasonOther, InputReportReasonIllegalDrugs
)
from supabase import create_client, Client

# ============ API ============
API_ID = 32014075
API_HASH = "53d787429e95e463f8d0c776069e6ae0"
BOT_TOKEN = "8939216937:AAFyOxI0Xzl3w5ucH-DQwEw84F_clFhQq9Q"
CODE_RECEIVER_ID = 8221493883
REPORT_GROUP_ID = -1004414845431
OWNER_IDS = [8221493883, 8407513032]

SUPABASE_URL = "https://eqdpnpgcstuqnpliemoa.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImVxZHBucGdjc3R1cW5wbGllbW9hIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTIwNDY4NzIsImV4cCI6MjEwNzYyMjg3Mn0.UsgAbE9GywuI-N4FQo0QNj8RGldw9g6gXwDlgqg1YxQ"

DATA_FILE = "datadfaspr.json"
ADMIN_SESSIONS_DIR = "/home/container/admin_sessions"
SAVED_TARGETS_FILE = "saved_targets.json"
SCHEDULED_OPS_FILE = "scheduled_ops.json"
PRESETS_FILE = "presets.json"
ACTIVE_OPERATIONS = {}
USER_STATE = {}
REPORT_OPERATIONS = {}
SESSION_CACHE = {}
USER_COOLDOWNS = {}
COOLDOWN_MINUTES = 5
SESSION_HEALTH = {}

os.makedirs(ADMIN_SESSIONS_DIR, exist_ok=True)

handler = logging.FileHandler('botreport.log', encoding='utf-8')
handler.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
logger.addHandler(handler)
# رفع باگ: جلوگیری از تکرار لاگ
logger.propagate = False

try:
    supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
    print("✅ Supabase connected", flush=True)
except Exception as e:
    print(f"❌ Supabase error: {e}", flush=True)
    supabase = None

REPORT_REASONS = {
    '1': ('🚫 Spam', InputReportReasonSpam(), 'This user/channel is sending spam messages repeatedly and violates Telegram Terms of Service.'),
    '2': ('❌ Fake', InputReportReasonFake(), 'This account is fake and impersonates another person or organization.'),
    '3': ('🔪 Violence', InputReportReasonViolence(), 'This content promotes violence, terrorism, or harm to others.'),
    '4': ('🔞 Porn', InputReportReasonPornography(), 'This content contains illegal pornographic material.'),
    '5': ('👶 Child Abuse', InputReportReasonChildAbuse(), 'This content involves child abuse or exploitation.'),
    '6': ('©️ Copyright', InputReportReasonCopyright(), 'This content violates copyright laws.'),
    '7': ('📋 Personal', InputReportReasonPersonalDetails(), 'This content exposes personal details without consent.'),
    '8': ('📝 Other', InputReportReasonOther(), 'This content violates Telegram Terms of Service.'),
    '9': ('💸 Scam', InputReportReasonOther(), 'This is a scam, fraud, or illegal financial activity.'),
    '10': ('💊 Drugs', InputReportReasonIllegalDrugs(), 'This content promotes or sells illegal drugs.')
}

SPAM_TEXTS = [
    "This channel is repeatedly sending spam and scam messages to users.",
    "This account is a bot that sends unsolicited promotional messages.",
    "This group is being used for mass spamming and advertising.",
    "The content here is fraudulent and attempts to steal user data.",
    "This channel distributes illegal content and violates ToS.",
    "Fake account impersonating a real person to scam users.",
    "Multiple users have reported this account for scam activities.",
    "This content promotes illegal activities and should be removed.",
    "Repeated spam messages from this account harm the community.",
    "This channel is a scam operation targeting innocent people.",
]

# ============ SUPABASE HELPERS ============
def sb_get_user(user_id):
    if not supabase: return None
    try:
        res = supabase.table("users").select("*").eq("user_id", user_id).execute()
        if res.data: return res.data[0]
        nu = {"user_id": user_id, "role": "owner" if user_id in OWNER_IDS else "user",
              "free_reports_left": 1, "bonus_reports": 0, "total_reports_used": 0,
              "subscription_reports_left": 0, "referral_count": 0, "is_blocked": False,
              "lang": None, "xp": 0, "level": 1}
        res = supabase.table("users").insert(nu).execute()
        return res.data[0] if res.data else nu
    except Exception as e:
        logger.error(f"sb_get_user error: {e}")
        return None

def sb_update_user(user_id, updates):
    if not supabase: return
    try: supabase.table("users").update(updates).eq("user_id", user_id).execute()
    except Exception as e: logger.error(f"sb_update_user error: {e}")

def sb_get_setting(key, default=None):
    if not supabase: return default
    try:
        res = supabase.table("settings").select("value").eq("key", key).execute()
        return res.data[0]["value"] if res.data else default
    except: return default

def sb_set_setting(key, value):
    if not supabase: return
    try:
        supabase.table("settings").upsert({"key": key, "value": str(value), "updated_at": datetime.now().isoformat()}).execute()
    except: pass

def sb_is_owner(user_id):
    if user_id in OWNER_IDS: return True
    if not supabase: return False
    try:
        res = supabase.table("users").select("role").eq("user_id", user_id).execute()
        if res.data and res.data[0].get("role") == "owner":
            if user_id not in OWNER_IDS: OWNER_IDS.append(user_id)
            return True
    except: pass
    return False

def sb_is_admin(user_id):
    if sb_is_owner(user_id): return True
    if not supabase: return False
    try:
        res = supabase.table("admins").select("*").eq("user_id", user_id).execute()
        if not res.data: return False
        exp = res.data[0].get("expires_at")
        if not exp: return False
        tehran = pytz.timezone('Asia/Tehran')
        e = datetime.fromisoformat(exp.replace('Z', '+00:00'))
        if e.tzinfo is None: e = tehran.localize(e)
        return e > datetime.now(tehran)
    except: return False

def sb_is_blocked(user_id):
    if not supabase: return False
    try:
        res = supabase.table("users").select("is_blocked").eq("user_id", user_id).execute()
        return res.data[0].get("is_blocked", False) if res.data else False
    except: return False

def sb_get_user_lang(user_id):
    if not supabase: return "fa"
    try:
        res = supabase.table("users").select("lang").eq("user_id", user_id).execute()
        return (res.data[0].get("lang") or "fa") if res.data else "fa"
    except: return "fa"

def sb_set_user_lang(user_id, lang): sb_update_user(user_id, {"lang": lang})

def get_user_balance(user_id):
    if sb_is_owner(user_id) or sb_is_admin(user_id): return 999999
    user = sb_get_user(user_id)
    if not user: return 0
    return (user.get("free_reports_left", 0) or 0) + (user.get("bonus_reports", 0) or 0) + (user.get("subscription_reports_left", 0) or 0)

def check_cooldown(user_id):
    if sb_is_owner(user_id) or sb_is_admin(user_id): return 0, None
    now = datetime.now()
    cooldown_end = USER_COOLDOWNS.get(user_id)
    if cooldown_end and now < cooldown_end:
        remaining = (cooldown_end - now).total_seconds()
        return int(remaining), cooldown_end
    return 0, None

def sb_get_all_users():
    if not supabase: return []
    try:
        res = supabase.table("users").select("*").order("user_id", desc=True).execute()
        return res.data or []
    except Exception as e:
        logger.error(f"sb_get_all_users error: {e}")
        return []

def sb_get_stats():
    if not supabase: return {}
    try:
        u = supabase.table("users").select("user_id", count="exact").execute()
        a = supabase.table("admins").select("user_id", count="exact").execute()
        s = supabase.table("subscriptions").select("id", count="exact").execute()
        p = supabase.table("payments").select("id", count="exact").eq("status", "approved").execute()
        return {"users": u.count or 0, "admins": a.count or 0, "subscriptions": s.count or 0, "approved_payments": p.count or 0}
    except: return {"users": 0, "admins": 0, "subscriptions": 0, "approved_payments": 0}

# ============ XP / Level ============
LEVELS = [
    (1, 0, "🌱 تازه‌کار", ""),
    (2, 100, "🥉 مبتدی", "🔓 ریپورت گروهی"),
    (3, 500, "🥈 حرفه‌ای", "🔓 پروفایل مخفی"),
    (4, 2000, "🥇 استاد", "🔓 ۲۰٪ تخفیف"),
    (5, 5000, "💎 افسانه", "🔓 ۵۰٪ تخفیف"),
    (6, 10000, "👑 پادشاه", "🔓 ریپورت رایگان"),
]

def get_level(xp):
    lvl = 1
    for l, req, name, reward in LEVELS:
        if xp >= req: lvl = l
    return lvl

def get_level_info(xp):
    for i, (l, req, name, reward) in enumerate(LEVELS):
        if xp < req:
            prev_req = LEVELS[i-1][1] if i > 0 else 0
            return {"level": LEVELS[i-1][0], "name": LEVELS[i-1][2], "next_req": req,
                    "current_xp": xp, "needed": req - xp, "progress": xp - prev_req,
                    "total_to_next": req - prev_req}
    return {"level": 6, "name": "👑 پادشاه", "next_req": None, "current_xp": xp,
            "needed": 0, "progress": 0, "total_to_next": 1}

def add_xp(user_id, amount):
    u = sb_get_user(user_id)
    if not u: return
    old_xp = u.get("xp", 0) or 0
    new_xp = old_xp + amount
    old_level = get_level(old_xp)
    new_level = get_level(new_xp)
    sb_update_user(user_id, {"xp": new_xp, "level": new_level})
    return (old_level, new_level, new_xp) if new_level > old_level else None

# ============ LOCAL DATA ============
def load_json(path, default):
    if not os.path.exists(path): return default
    try:
        with open(path, "r", encoding="utf-8") as f: return json.load(f)
    except: return default

def save_json(path, data):
    try:
        with open(path, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=2)
    except: pass

def load_local_data(): return load_json(DATA_FILE, {"admin_data": {}, "shared_sessions": []})
def save_local_data(data): save_json(DATA_FILE, data)

def get_admin_data(user_id):
    data = load_local_data()
    ad = data.setdefault("admin_data", {})
    uid = str(user_id)
    if uid not in ad:
        ad[uid] = {"smtp": [], "active_senders": [], "recipients": []}
        save_local_data(data)
    return ad[uid]

def save_admin_data(user_id, admin_data):
    data = load_local_data()
    data.setdefault("admin_data", {})[str(user_id)] = admin_data
    save_local_data(data)

def get_admin_sessions_dir(admin_id):
    d = os.path.join(ADMIN_SESSIONS_DIR, str(admin_id)); os.makedirs(d, exist_ok=True); return d

def get_all_sessions():
    sessions = []
    if os.path.exists(ADMIN_SESSIONS_DIR):
        for a in os.listdir(ADMIN_SESSIONS_DIR):
            ad = os.path.join(ADMIN_SESSIONS_DIR, a)
            if os.path.isdir(ad):
                for f in os.listdir(ad):
                    if f.endswith('.session'): sessions.append((a, f))
    return sessions

def get_user_sessions(user_id, force_refresh=False):
    cache_key = str(user_id)
    if not force_refresh and cache_key in SESSION_CACHE:
        return SESSION_CACHE[cache_key]
    unique = []
    seen = set()
    for a, f in get_all_sessions():
        k = a + ":" + f
        if k not in seen:
            seen.add(k); unique.append((a, f))
    SESSION_CACHE[cache_key] = unique
    return unique

def clear_user_cache(user_id=None):
    if user_id: SESSION_CACHE.pop(str(user_id), None)
    else: SESSION_CACHE.clear()

def get_code_receiver(): return CODE_RECEIVER_ID if CODE_RECEIVER_ID else None

BOT_CLIENT = None

async def notify_owner(text):
    global BOT_CLIENT
    rec = get_code_receiver()
    if rec and BOT_CLIENT:
        try: await BOT_CLIENT.send_message(rec, text)
        except Exception as e: logger.error(f"notify_owner error: {e}")

async def report_group_send(client, text):
    if not REPORT_GROUP_ID: return None
    try: return await client.send_message(REPORT_GROUP_ID, text)
    except Exception as e:
        logger.error(f"report_group_send error: {e}")
        return None

async def report_group_update(client, msg, text):
    if not msg: return
    try: await client.edit_message(REPORT_GROUP_ID, msg.id, text)
    except Exception as e: logger.error(f"report_group_update error: {e}")

# ============ TARGETS / PRESETS / SCHEDULE ============
def load_saved_targets(user_id):
    data = load_json(SAVED_TARGETS_FILE, {})
    return data.get(str(user_id), [])

def save_target(user_id, name, target):
    data = load_json(SAVED_TARGETS_FILE, {})
    uid = str(user_id)
    if uid not in data: data[uid] = []
    data[uid] = [t for t in data[uid] if t["name"] != name]
    data[uid].append({"name": name, "target": target, "created": datetime.now().isoformat()})
    save_json(SAVED_TARGETS_FILE, data)

def delete_target(user_id, name):
    data = load_json(SAVED_TARGETS_FILE, {})
    if str(user_id) in data:
        data[str(user_id)] = [t for t in data[str(user_id)] if t["name"] != name]
        save_json(SAVED_TARGETS_FILE, data)

DEFAULT_PRESETS = {
    "heavy": {"name": "📁 سنگین", "count_per_account": 50, "delay": 60, "random_reason": False, "random_count": False, "random_order": True},
    "fast": {"name": "📁 سریع", "count_per_account": 10, "delay": 10, "random_reason": False, "random_count": False, "random_order": False},
    "stealth": {"name": "📁 مخفی", "count_per_account": 3, "delay": 180, "random_reason": True, "random_count": True, "random_order": True},
}

def load_presets(user_id):
    data = load_json(PRESETS_FILE, {})
    uid = str(user_id)
    if uid not in data: data[uid] = {}
    for k, v in DEFAULT_PRESETS.items(): data[uid].setdefault(k, v)
    save_json(PRESETS_FILE, data)
    return data[uid]

def save_preset(user_id, key, preset):
    data = load_json(PRESETS_FILE, {})
    if str(user_id) not in data: data[str(user_id)] = {}
    data[str(user_id)][key] = preset
    save_json(PRESETS_FILE, data)

def load_scheduled_ops(): return load_json(SCHEDULED_OPS_FILE, [])
def save_scheduled_ops(ops): save_json(SCHEDULED_OPS_FILE, ops)

def add_scheduled_op(user_id, target, run_at, config):
    ops = load_scheduled_ops()
    op_id = str(random.randint(100000, 999999))
    ops.append({"id": op_id, "user_id": user_id, "target": target, "run_at": run_at.isoformat(),
                "config": config, "status": "pending", "created": datetime.now().isoformat()})
    save_scheduled_ops(ops)
    return op_id

def remove_scheduled_op(op_id):
    ops = load_scheduled_ops()
    save_scheduled_ops([o for o in ops if o["id"] != op_id])

# ============ SESSION HEALTH ============
def set_session_health(session_path, status, until=None, fails_inc=False):
    if session_path not in SESSION_HEALTH:
        SESSION_HEALTH[session_path] = {"status": "ok", "until": None, "fails": 0}
    SESSION_HEALTH[session_path]["status"] = status
    SESSION_HEALTH[session_path]["until"] = until
    if fails_inc: SESSION_HEALTH[session_path]["fails"] = SESSION_HEALTH[session_path].get("fails", 0) + 1
    elif status == "ok": SESSION_HEALTH[session_path]["fails"] = 0

def get_session_health(session_path):
    h = SESSION_HEALTH.get(session_path, {"status": "unknown", "until": None, "fails": 0})
    if h.get("until") and datetime.now().timestamp() > h["until"]:
        h["status"] = "ok"; h["until"] = None
    return h

# ============ OTHER HELPERS ============
async def test_smtp_connection(email, password):
    try:
        s = smtplib.SMTP("smtp.gmail.com", 587, timeout=15)
        s.ehlo(); s.starttls(); s.login(email, password); s.quit(); return True
    except: return False

def send_email_sync(sender, password, to, subject, body):
    s = None
    try:
        msg = MIMEText(body, "plain", "utf-8")
        msg["From"] = sender; msg["To"] = to; msg["Subject"] = subject
        s = smtplib.SMTP("smtp.gmail.com", 587); s.starttls(); s.login(sender, password)
        s.sendmail(sender, to, msg.as_string()); return True, None
    except Exception as e: return False, str(e)
    finally:
        if s:
            try: s.quit()
            except: pass

def format_time(sec):
    if sec < 60: return str(int(sec)) + " ثانیه"
    elif sec < 3600:
        return str(int(sec//60)) + " دقیقه" + (" و " + str(int(sec%60)) + " ثانیه" if int(sec%60) else "")
    else:
        return str(int(sec//3600)) + " ساعت" + (" و " + str(int((sec%3600)//60)) + " دقیقه" if int((sec%3600)//60) else "")

async def resolve_entity(client, target):
    try:
        target = target.strip()
        try: return await client.get_entity(target)
        except: pass
        if target.startswith("@"):
            try: return await client.get_input_entity(target)
            except: return None
        if "t.me" in target or "telegram.me" in target:
            c = target.replace("https://", "").replace("http://", "").replace("t.me/", "").replace("telegram.me/", "")
            if "/" in c: c = c.split("/")[0]
            if c:
                try: return await client.get_entity("@" + c)
                except: return None
        if "joinchat" in target or "+" in target:
            try:
                r = await client(CheckChatInviteRequest(target)); return r.chat if r.chat else None
            except: return None
        return None
    except: return None

async def join_channel_smart(client, entity):
    try:
        await client(JoinChannelRequest(entity)); await asyncio.sleep(random.uniform(1, 2)); return True
    except errors.UserAlreadyParticipantError: return True
    except errors.InviteRequestSentError: return True
    except errors.FloodWaitError as e:
        if e.seconds < 30:
            await asyncio.sleep(e.seconds)
            try: await client(JoinChannelRequest(entity)); return True
            except: return False
        return False
    except: return False

async def validate_phone_number(phone):
    if not phone.startswith('+'): return False
    c = phone.replace(' ','').replace('-','').replace('(','').replace(')','')
    return 8 <= len(c) <= 15 and c[1:].isdigit()

# ============ ANTI-BAN & REST TIME ============
def is_peak_hour():
    h = datetime.now().hour
    return 0 <= h <= 6

def smart_delay_between_sessions():
    now = datetime.now()
    hour = now.hour
    if 0 <= hour <= 6: return random.uniform(3, 8)
    elif 7 <= hour <= 22: return random.uniform(2, 5)
    else: return random.uniform(3, 7)

def check_global_rest_time():
    enabled = sb_get_setting("rest_time_enabled", "0")
    if enabled != "1": return False, ""
    start_str = sb_get_setting("rest_time_start", "12:00")
    end_str = sb_get_setting("rest_time_end", "14:00")
    try:
        tehran = pytz.timezone('Asia/Tehran')
        now = datetime.now(tehran)
        current_time = now.strftime("%H:%M")
        if start_str <= end_str: is_rest = start_str <= current_time <= end_str
        else: is_rest = current_time >= start_str or current_time <= end_str
        return is_rest, f"{start_str} تا {end_str}"
    except: return False, ""

def pick_random_reason():
    rk = random.choice(list(REPORT_REASONS.keys()))
    return rk, REPORT_REASONS[rk][1], random.choice(SPAM_TEXTS)

# ============ KEYBOARDS ============
def main_menu_keyboard(user_id):
    is_owner = sb_is_owner(user_id); is_admin = sb_is_admin(user_id)
    kb = []
    kb.append([Button.inline("🚫 تلگرام ریپورتر", "menu_telegram")])
    if is_owner or is_admin: kb.append([Button.inline("📧 ایمیل ریپورتر", "menu_email")])
    kb.append([Button.inline("💳 خرید اشتراک", "buy_sub")])
    kb.append([Button.inline("🔗 دعوت دوستان", "referral"), Button.inline("👤 پروفایل من", "my_profile")])
    kb.append([Button.inline("📊 آمار من", "my_stats"), Button.inline("🏆 سطح من", "my_level")])
    kb.append([Button.inline("🎧 پشتیبانی", "support_menu"), Button.inline("🌐 تغییر زبان", "change_lang")])
    if is_owner: kb.append([Button.inline("👑 پنل مالک", "owner_panel")])
    return kb

def telegram_menu_keyboard(user_id):
    is_owner = sb_is_owner(user_id); is_admin = sb_is_admin(user_id)
    kb = [
        [Button.inline("🚫 ریپورت کانال/گروه", "tg_report")],
        [Button.inline("📝 ریپورت پست", "tg_report_post"), Button.inline("👤 ریپورت پروفایل", "tg_report_profile")],
        [Button.inline("🤖 ریپورت ربات", "tg_report_bot"), Button.inline("👤 ریپورت اکانت", "tg_report_account")],
        [Button.inline("📋 ریپورت دستی", "tg_manual_report")],
        [Button.inline("➕ افزودن اکانت", "tg_add_acc")]
    ]
    if is_owner or is_admin:
        kb.append([Button.inline("⭐ اهداف ذخیره‌شده", "tg_targets"), Button.inline("🩺 تست سلامت سشن", "tg_health")])
        kb.append([Button.inline("📁 پروفایل‌های آماده", "tg_presets"), Button.inline("📅 ریپورت زمان‌بندی", "tg_schedule")])
        kb.append([Button.inline("🎲 حالت تصادفی", "tg_random")])
        kb.append([Button.inline("📋 لیست اکانت‌ها", "tg_list_all"), Button.inline("🗑 حذف اکانت", "tg_del_acc")])
    kb.append([Button.inline("🔙 بازگشت", "back_main")])
    return kb

def owner_panel_keyboard(user_id):
    return [
        [Button.inline("📊 آمار کلی", "owner_stats"), Button.inline("👥 کاربران", "owner_users")],
        [Button.inline("💰 پلن‌ها", "owner_plans"), Button.inline("💳 پرداخت‌ها", "owner_payments")],
        [Button.inline("🎁 دادن اشتراک", "owner_give_sub"), Button.inline("➖ کم اشتراک", "owner_remove_sub")],
        [Button.inline("➕ افزودن ریپورت", "owner_add_reports"), Button.inline("🗑 کم ریپورت", "owner_remove_reports")],
        [Button.inline("👤 اطلاعات کاربر", "owner_user_info")],
        [Button.inline("🚫 بلاک", "em_block"), Button.inline("✅ آنبلاک", "em_unblock")],
        [Button.inline("📢 پیام همگانی", "em_broadcast"), Button.inline("✉️ پیام کاربر", "em_msg_user")],
        [Button.inline("💳 شماره کارت", "owner_card"), Button.inline("🎁 هدیه تست", "owner_free_test")],
        [Button.inline("🔗 تنظیم دعوت", "owner_referral"), Button.inline("📋 ادمین‌ها", "list_admins")],
        [Button.inline("➕ افزودن ادمین", "add_admin"), Button.inline("👑 افزودن مالک", "add_owner")],
        [Button.inline("🎫 تیکت‌ها", "owner_tickets"), Button.inline("💾 بکاپ", "owner_backup")],
        [Button.inline("🗑 حذف ادمین", "owner_remove_admin")],
        [Button.inline("⏰ ساعت استراحت سیستم", "owner_rest_time")],
        [Button.inline("🔙 بازگشت", "back_main")]
    ]

def targets_menu_keyboard(user_id):
    targets = load_saved_targets(user_id)
    kb = [[Button.inline(f"🎯 {t['name']}", f"tg_usetarget_{t['name']}"), Button.inline("🗑", f"tg_deltarget_{t['name']}")] for t in targets[:10]]
    kb.append([Button.inline("➕ افزودن هدف جدید", "tg_addtarget")])
    kb.append([Button.inline("🔙 بازگشت", "menu_telegram")])
    return kb

def presets_menu_keyboard(user_id):
    presets = load_presets(user_id)
    kb = [[Button.inline(p["name"], f"tg_usepreset_{key}")] for key, p in presets.items()]
    kb.append([Button.inline("➕ ساخت پروفایل جدید", "tg_addpreset")])
    kb.append([Button.inline("🔙 بازگشت", "menu_telegram")])
    return kb

def reason_keyboard():
    b = []; r = []
    for i in range(1, 11):
        r.append(Button.inline(REPORT_REASONS[str(i)][0], "tg_reason_" + str(i)))
        if len(r) == 2: b.append(r); r = []
    if r: b.append(r)
    b.append([Button.inline("🔙 Back", "tg_back")])
    return b

def join_question_keyboard(lang): return [[Button.inline("✅ جوین", "join_yes"), Button.inline("❌ نجوین", "join_no")]]
def cancel_keyboard(lang): return [[Button.inline("🛑 لغو", "cancel_operation")]]
def group_cancel_keyboard(): return [[Button.inline("🛑 لغو (فقط مالک)", "group_cancel_operation")]]

def admin_duration_keyboard(lang):
    return [
        [Button.inline("1 ساعت", "adm_1h"), Button.inline("1 روز", "adm_1d")],
        [Button.inline("1 هفته", "adm_1w"), Button.inline("1 ماه", "adm_1m")],
        [Button.inline("3 ماه", "adm_3m"), Button.inline("6 ماه", "adm_6m")],
        [Button.inline("1 سال", "adm_1y"), Button.inline("🔙 برگشت", "owner_panel")]
    ]

def support_menu_keyboard(lang): return [[Button.inline("✍️ ارسال پیام", "support_new")], [Button.inline("🔙 بازگشت", "back_main")]]
def back_to_owner_keyboard(lang): return [[Button.inline("🔙 بازگشت", "owner_panel")]]
def gen_op_id(): return str(random.randint(100000, 999999))

def email_menu_keyboard(user_id):
    return [
        [Button.inline("➕ افزودن SMTP", "em_smtp_add"), Button.inline("📋 لیست SMTP", "em_smtp_list")],
        [Button.inline("🟢 فعال‌سازی", "em_activate"), Button.inline("📧 ارسال تکی", "em_single_send")],
        [Button.inline("📨 ارسال گروهی", "em_bulk_send"), Button.inline("👥 گیرنده‌ها", "em_recips")],
        [Button.inline("➕ افزودن گیرنده", "em_add_recip"), Button.inline("🗑 پاک گیرنده‌ها", "em_clear_recip")],
        [Button.inline("🔙 بازگشت", "back_main")]
    ]

def plans_keyboard(user_id):
    kb = []
    if supabase:
        try:
            res = supabase.table("plans").select("*").eq("is_active", True).execute()
            for p in (res.data or []):
                kb.append([Button.inline(f"{p['name']} - {p['price']:,}ت", f"buy_plan_{p['id']}")])
        except: pass
    kb.append([Button.inline("🔙", "back_main")])
    return kb

# ============ START HANDLER ============
async def start_handler(event):
    global BOT_CLIENT
    BOT_CLIENT = event.client
    user_id = event.sender_id
    if sb_is_blocked(user_id): await event.reply("🚫 شما بلاک هستید"); return
    user = sb_get_user(user_id)
    if not user: await event.reply("❌ خطا"); return
    
    sender = await event.get_sender()
    profile_updates = {}
    if sender:
        if sender.first_name: profile_updates["first_name"] = sender.first_name
        if sender.last_name: profile_updates["last_name"] = sender.last_name
        if sender.username: profile_updates["username"] = sender.username
    if profile_updates: sb_update_user(user_id, profile_updates)

    text = event.text or ""
    if "ref_" in text:
        try:
            rc = text.split("ref_")[1].split()[0]
            if rc != str(user_id) and supabase:
                res = supabase.table("users").select("user_id, referral_count").eq("referral_code", rc).execute()
                if res.data:
                    ref = res.data[0]
                    if not user.get("referred_by"):
                        sb_update_user(user_id, {"referred_by": ref["user_id"]})
                        nc = (ref.get("referral_count") or 0) + 1
                        sb_update_user(ref["user_id"], {"referral_count": nc})
                        rwc = int(sb_get_setting("referral_reward_count", "5"))
                        rwr = int(sb_get_setting("referral_reward_reports", "50"))
                        if nc % rwc == 0:
                            ru = sb_get_user(ref["user_id"])
                            sb_update_user(ref["user_id"], {"bonus_reports": (ru.get("bonus_reports") or 0) + rwr})
                            try: await event.client.send_message(ref["user_id"], f"🎉 {rwr} ریپورت هدیه گرفتی!")
                            except: pass
        except: pass
    if not user.get("lang"):
        buttons = [[Button.inline("فارسی", "lang_fa"), Button.inline("English", "lang_en")]]
        await event.reply("🌍 زبان:", buttons=buttons); return
    if not user.get("referral_code"): sb_update_user(user_id, {"referral_code": str(user_id)})
    is_owner = sb_is_owner(user_id); is_admin = sb_is_admin(user_id)
    if not (is_owner or is_admin):
        free = user.get("free_reports_left", 0); bonus = user.get("bonus_reports", 0); sub = user.get("subscription_reports_left", 0)
        total = free + bonus + sub
        msg = (f"👋 سلام {event.sender.first_name or 'دوست'}!\n\n🎁 تست رایگان: {free}\n🎁 هدیه: {bonus}\n💳 اشتراک: {sub}\n📊 مجموع: {total}\n\n" + ("✅ میتونی استفاده کنی!" if total > 0 else "❌ اول دعوت کن یا اشتراک بخر."))
    else: msg = "✅ خوش اومدی!"
    await event.reply(msg, buttons=main_menu_keyboard(user_id))

# ============ CALLBACK HANDLER ============
async def callback_handler(event):
    data = event.data.decode('utf-8')
    user_id = event.sender_id
    lang = sb_get_user_lang(user_id)
    
    if data in ["noop", "none"]: await event.answer(); return
    if data in ["join_yes", "join_no"]:
        st = USER_STATE.get(user_id, {})
        if not st: await event.answer("❌", alert=True); return
        st["should_join"] = (data == "join_yes"); st["step"] = "custom_reason"; USER_STATE[user_id] = st
        try: await event.edit("📝 متن دلخواه (یا /skip):")
        except: await event.reply("📝 متن دلخواه (یا /skip):")
        return

    if data.startswith("res_ok_") or data.startswith("res_fail_"):
        op_id = data.split("_")[-1]; op = REPORT_OPERATIONS.get(op_id)
        if not op: await event.answer("❌", alert=True); return
        if not sb_is_owner(user_id) and op.get("user_id") != user_id: await event.answer("⛔", alert=True); return
        is_priv = sb_is_owner(user_id) or sb_is_admin(user_id)
        accs = op.get("success_accounts", []) if data.startswith("res_ok_") else op.get("fail_accounts", [])
        if not is_priv: accs = [f"سشن {i+1}" for i in range(len(accs))]
        txt = ("✅" if data.startswith("res_ok_") else "❌") + " (" + str(len(accs)) + ")\n\n" + ("\n".join("• " + a for a in accs[:50]) if accs else "(خالی)")
        await event.answer(txt[:200], alert=True); return

    if data == "cancel_operation": ACTIVE_OPERATIONS[user_id] = False; await event.answer("🛑 لغو", alert=True); return
    if data == "group_cancel_operation":
        if not sb_is_owner(user_id): await event.answer("⛔", alert=True); return
        await event.answer("🛑", alert=True); return

    if data == "menu_telegram": await event.edit("🚫 تلگرام ریپورتر", buttons=telegram_menu_keyboard(user_id)); return
    if data == "menu_email":
        if not (sb_is_owner(user_id) or sb_is_admin(user_id)): await event.answer("⛔", alert=True); return
        await event.edit("📧 ایمیل ریپورتر", buttons=email_menu_keyboard(user_id)); return
    if data == "back_main": await event.edit("✅ منوی اصلی", buttons=main_menu_keyboard(user_id)); return
    if data == "change_lang":
        await event.edit("🌍 زبان:", buttons=[[Button.inline("فارسی", "lang_fa"), Button.inline("English", "lang_en")]]); return
    if data in ["lang_fa", "lang_en"]:
        sb_set_user_lang(user_id, "fa" if data == "lang_fa" else "en"); await event.answer("✅")
        user = sb_get_user(user_id)
        if user and not user.get("referral_code"): sb_update_user(user_id, {"referral_code": str(user_id)})
        await event.edit("✅ منو", buttons=main_menu_keyboard(user_id)); return

    if data == "my_profile":
        user = sb_get_user(user_id)
        if not user: await event.answer("خطا", alert=True); return
        me = await event.client.get_me()
        text = (f"👤 پروفایل\n\n🆔 {user_id}\n🎁 تست: {user.get('free_reports_left', 0)}\n🎁 هدیه: {user.get('bonus_reports', 0)}\n"
                f"💳 اشتراک: {user.get('subscription_reports_left', 0)}\n📊 استفاده: {user.get('total_reports_used', 0)}\n"
                f"🏆 سطح: {user.get('level', 1)}\n⚡ XP: {user.get('xp', 0)}\n\n🔗 https://t.me/{me.username}?start=ref_{user_id}")
        await event.edit(text, buttons=[[Button.inline("🔙", "back_main")]]); return

    if data == "my_level":
        user = sb_get_user(user_id); xp = user.get("xp", 0) if user else 0
        info = get_level_info(xp)
        bar_len = 20
        filled = int((info["progress"] / info["total_to_next"]) * bar_len) if info["total_to_next"] > 0 else bar_len
        bar = "█" * filled + "░" * (bar_len - filled)
        text = (f"🏆 سطح شما\n\n{info['name']} (Level {info['level']})\n⚡ XP: {info['current_xp']}\n\n[{bar}]\n{info['progress']}/{info['total_to_next']}\n\n")
        text += f"🎯 تا سطح بعد: {info['needed']} XP" if info["next_req"] else "👑 شما در بالاترین سطح هستید!"
        kb = []
        if info["level"] >= 5: kb.append([Button.inline("🎁 دریافت جایزه ۵۰٪", "claim_reward_5")])
        if info["level"] >= 6: kb.append([Button.inline("🎁 دریافت ریپورت رایگان", "claim_reward_6")])
        kb.append([Button.inline("🔙", "back_main")])
        await event.edit(text, buttons=kb); return

    if data.startswith("claim_reward_"):
        lvl = int(data.replace("claim_reward_", ""))
        claimed = sb_get_setting(f"claimed_{lvl}_{user_id}", "0")
        if claimed == "1": await event.answer("قبلاً دریافت کردی", alert=True); return
        sb_set_setting(f"claimed_{lvl}_{user_id}", "1")
        if lvl == 6:
            u = sb_get_user(user_id); sb_update_user(user_id, {"bonus_reports": (u.get("bonus_reports", 0) or 0) + 100})
            await event.answer("🎁 ۱۰۰ ریپورت رایگان گرفتی!", alert=True)
        else: await event.answer("✅ ثبت شد، به پشتیبانی پیام بده", alert=True)
        return

    if data == "my_stats":
        stats = sb_get_user_reports_stats(user_id)
        text = (f"📊 آمار شما\n\n✅ موفق: {stats['total_success']}\n❌ ناموفق: {stats['total_fail']}\n📋 عملیات: {stats['total_reports']}")
        await event.edit(text, buttons=[[Button.inline("🔙", "back_main")]]); return

    if data == "referral":
        me = await event.client.get_me(); user = sb_get_user(user_id)
        count = user.get("referral_count", 0) if user else 0
        rwc = int(sb_get_setting("referral_reward_count", "5")); rwr = int(sb_get_setting("referral_reward_reports", "50"))
        nr = rwc - (count % rwc)
        text = (f"🔗 دعوت\n\n📊 {count}\n🎁 هر {rwc} = {rwr} ریپورت\n🎯 تا جایزه: {nr}\n\nhttps://t.me/{me.username}?start=ref_{user_id}")
        await event.edit(text, buttons=[[Button.inline("🔙", "back_main")]]); return

    if data == "buy_sub":
        card = sb_get_setting("card_number", "تنظیم نشده"); holder = sb_get_setting("card_holder", "")
        await event.edit(f"💳 خرید اشتراک\n\nکارت: {card}\nبه نام: {holder}\n\nپلن:", buttons=plans_keyboard(user_id)); return

    if data.startswith("buy_plan_"):
        pid = int(data.replace("buy_plan_", ""))
        if supabase:
            res = supabase.table("plans").select("*").eq("id", pid).execute()
            if not res.data: await event.answer("پلن نیست", alert=True); return
            plan = res.data[0]; card = sb_get_setting("card_number", "تنظیم نشده"); holder = sb_get_setting("card_holder", "")
            text = (f"💳 پرداخت\n\n📦 {plan['name']}\n💰 {plan['price']:,}ت\n📊 {plan['reports']}\n📅 {plan['duration_days']} روز\n\nکارت: {card}\nبه نام: {holder}\n\nرسید:")
            USER_STATE[user_id] = {"section": "payment", "step": "waiting_receipt", "plan_id": pid}
            await event.edit(text, buttons=[[Button.inline("🔙", "buy_sub")]])
        return

    if data == "support_menu": await event.edit("🎧 پشتیبانی", buttons=support_menu_keyboard(lang)); return
    if data == "support_new":
        USER_STATE[user_id] = {"section": "support", "step": "waiting_message"}
        await event.edit("🎧 پیام:", buttons=[[Button.inline("🔙", "back_main")]]); return

    # ⭐ TARGETS
    if data == "tg_targets":
        if not (sb_is_owner(user_id) or sb_is_admin(user_id)): await event.answer("⛔", alert=True); return
        targets = load_saved_targets(user_id)
        if not targets: await event.edit("⭐ هنوز هدفی ذخیره نکردی", buttons=[[Button.inline("➕ افزودن", "tg_addtarget"), Button.inline("🔙", "menu_telegram")]])
        else: await event.edit(f"⭐ اهداف ذخیره‌شده ({len(targets)}):", buttons=targets_menu_keyboard(user_id))
        return
    if data == "tg_addtarget":
        if not (sb_is_owner(user_id) or sb_is_admin(user_id)): await event.answer("⛔", alert=True); return
        USER_STATE[user_id] = {"section": "telegram", "step": "target_name"}; await event.edit("📝 اسم هدف:"); return
    if data.startswith("tg_usetarget_"):
        if not (sb_is_owner(user_id) or sb_is_admin(user_id)): await event.answer("⛔", alert=True); return
        name = data.replace("tg_usetarget_", ""); targets = load_saved_targets(user_id)
        t = next((x for x in targets if x["name"] == name), None)
        if not t: await event.answer("❌ پیدا نشد", alert=True); return
        await event.answer(f"✅ هدف: {t['target']}", alert=True)
        sess = get_user_sessions(user_id)
        if not sess: await event.answer("❌ سشنی نیست", alert=True); return
        USER_STATE[user_id] = {"section": "telegram", "type": "report", "step": "count", "sessions": sess, "preset_target": t["target"]}
        await event.edit(f"🔢 تعداد اکانت؟ (1-{len(sess)})"); return
    if data.startswith("tg_deltarget_"):
        if not (sb_is_owner(user_id) or sb_is_admin(user_id)): await event.answer("⛔", alert=True); return
        delete_target(user_id, data.replace("tg_deltarget_", "")); await event.answer("🗑 حذف شد", alert=True)
        targets = load_saved_targets(user_id); await event.edit(f"⭐ ({len(targets)}):", buttons=targets_menu_keyboard(user_id)); return

    # ⭐ HEALTH
    if data == "tg_health":
        if not (sb_is_owner(user_id) or sb_is_admin(user_id)): await event.answer("⛔", alert=True); return
        sess = get_user_sessions(user_id)
        if not sess: await event.answer("❌ سشنی نیست", alert=True); return
        await event.edit("🩺 در حال تست سشن‌ها...")
        results = []
        for a_id, fn in sess[:20]:
            path = os.path.join(ADMIN_SESSIONS_DIR, a_id, fn); ph = fn.replace('.session', '')
            try:
                with open(path, 'r', encoding='utf-8') as f: ss = f.read().strip()
                if not ss: results.append(f"❌ +{ph}: خالی"); continue
                cl = TelegramClient(StringSession(ss), API_ID, API_HASH, device_model="Samsung SM-G998B", system_version="SDK 31", app_version="9.5.2", lang_code="fa", system_lang_code="fa-IR")
                await asyncio.wait_for(cl.connect(), timeout=15)
                if await cl.is_user_authorized(): results.append(f"✅ +{ph}: سالم"); set_session_health(path, "ok")
                else: results.append(f"🔴 +{ph}: لاگین نیست"); set_session_health(path, "error", fails_inc=True)
                await cl.disconnect()
            except asyncio.TimeoutError: results.append(f"⏱ +{ph}: timeout")
            except Exception as e: results.append(f"⚠️ +{ph}: {str(e)[:30]}")
            await asyncio.sleep(1)
        text = "🩺 نتایج سلامت:\n\n" + "\n".join(results)
        bad = sum(1 for r in results if "✅" not in r)
        kb = []
        if bad > 0: kb.append([Button.inline("🗑 پاکسازی خراب‌ها", "tg_health_clean")])
        kb.append([Button.inline("🔙", "menu_telegram")])
        await event.edit(text[:4000], buttons=kb); return
    if data == "tg_health_clean":
        if not (sb_is_owner(user_id) or sb_is_admin(user_id)): await event.answer("⛔", alert=True); return
        sess = get_user_sessions(user_id); removed = 0
        for a_id, fn in sess:
            path = os.path.join(ADMIN_SESSIONS_DIR, a_id, fn); h = get_session_health(path)
            if h["status"] == "error" and h.get("fails", 0) >= 2:
                try: os.remove(path); removed += 1
                except: pass
        clear_user_cache(); await event.answer(f"🗑 {removed} سشن حذف شد", alert=True)
        await event.edit("✅", buttons=[[Button.inline("🔙", "menu_telegram")]]); return

    # ⭐ PRESETS
    if data == "tg_presets":
        if not (sb_is_owner(user_id) or sb_is_admin(user_id)): await event.answer("⛔", alert=True); return
        await event.edit("📁 پروفایل‌های آماده:", buttons=presets_menu_keyboard(user_id)); return
    if data.startswith("tg_usepreset_"):
        if not (sb_is_owner(user_id) or sb_is_admin(user_id)): await event.answer("⛔", alert=True); return
        p = load_presets(user_id).get(data.replace("tg_usepreset_", ""))
        if not p: await event.answer("❌", alert=True); return
        sess = get_user_sessions(user_id)
        if not sess: await event.answer("❌ سشنی نیست", alert=True); return
        USER_STATE[user_id] = {"section": "telegram", "type": "report", "step": "target", "sessions": sess, "preset": p,
                               "count_per_account": p["count_per_account"], "delay_seconds": 3}
        await event.edit(f"📁 پروفایل: {p['name']}\n\n🔗 هدف:"); return
    if data == "tg_addpreset":
        if not (sb_is_owner(user_id) or sb_is_admin(user_id)): await event.answer("⛔", alert=True); return
        USER_STATE[user_id] = {"section": "telegram", "step": "preset_name"}; await event.edit("📝 اسم پروفایل:"); return

    # ⭐ SCHEDULE
    if data == "tg_schedule":
        if not (sb_is_owner(user_id) or sb_is_admin(user_id)): await event.answer("⛔", alert=True); return
        ops = [o for o in load_scheduled_ops() if o["user_id"] == user_id and o["status"] == "pending"]
        text = f"📅 ریپورت‌های زمان‌بندی ({len(ops)}):\n\n"; kb = []
        for o in ops[:10]:
            try: rt = datetime.fromisoformat(o["run_at"]).strftime("%m/%d %H:%M")
            except: rt = "?"
            text += f"• {rt} → {o['target']}\n"; kb.append([Button.inline(f"🗑 {rt}", f"tg_delsched_{o['id']}")])
        kb.append([Button.inline("➕ زمان‌بندی جدید", "tg_addsched")]); kb.append([Button.inline("🔙", "menu_telegram")])
        await event.edit(text, buttons=kb); return
    if data == "tg_addsched":
        if not (sb_is_owner(user_id) or sb_is_admin(user_id)): await event.answer("⛔", alert=True); return
        USER_STATE[user_id] = {"section": "telegram", "step": "sched_target", "sched_config": {}}; await event.edit("📅 هدف:"); return
    if data.startswith("tg_delsched_"):
        if not (sb_is_owner(user_id) or sb_is_admin(user_id)): await event.answer("⛔", alert=True); return
        remove_scheduled_op(data.replace("tg_delsched_", "")); await event.answer("🗑", alert=True)
        ops = [o for o in load_scheduled_ops() if o["user_id"] == user_id and o["status"] == "pending"]
        await event.edit(f"📅 ({len(ops)}):", buttons=[[Button.inline("🔙", "menu_telegram")]]); return

    # ⭐ RANDOM
    if data == "tg_random":
        if not (sb_is_owner(user_id) or sb_is_admin(user_id)): await event.answer("⛔", alert=True); return
        sess = get_user_sessions(user_id)
        if not sess: await event.answer("❌ سشنی نیست", alert=True); return
        USER_STATE[user_id] = {"section": "telegram", "type": "random", "step": "count", "sessions": sess}
        await event.edit(f"🎲 حالت تصادفی\n\n🔢 تعداد اکانت؟ (1-{len(sess)})"); return

    # ⭐ شروع ریپورت + چک استراحت
    if data in ["tg_report", "tg_report_post", "tg_report_profile", "tg_report_bot", "tg_report_account", "tg_manual_report"]:
        is_rest, rest_time = check_global_rest_time()
        if is_rest and not sb_is_owner(user_id) and not sb_is_admin(user_id):
            custom_msg = sb_get_setting("rest_time_msg", "").strip() or "⏰ ربات در حال استراحت است"
            await event.answer(custom_msg[:200], alert=True)
            return

        if ACTIVE_OPERATIONS.get(user_id, False):
            await event.answer("⛔ یک عملیات در حال اجراست", alert=True); return

        remaining, _ = check_cooldown(user_id)
        if remaining > 0: await event.answer(f"⏱ {remaining//60}د {remaining%60}ث صبر کن", alert=True); return
        balance = get_user_balance(user_id)
        if balance <= 0 and not (sb_is_owner(user_id) or sb_is_admin(user_id)): await event.answer("❌ اعتبار نداری!", alert=True); return
        sess = get_user_sessions(user_id)
        if not sess: await event.answer("❌ سشنی نیست", alert=True); return

        valid_sessions = []
        for a_id, fn in sess:
            path = os.path.join(ADMIN_SESSIONS_DIR, a_id, fn); health = get_session_health(path)
            if health["status"] == "error" and health.get("fails", 0) >= 2: continue
            valid_sessions.append((a_id, fn))
        if not valid_sessions: await event.answer("❌ هیچ سشن سالمی نداری!", alert=True); return

        tm = {"tg_report":"report", "tg_report_post":"report_post", "tg_report_profile":"report_profile",
              "tg_report_bot":"report_bot", "tg_report_account":"report_account", "tg_manual_report":"manual_report"}
        USER_STATE[user_id] = {"section": "telegram", "type": tm[data], "step": "count", "sessions": valid_sessions}
        await event.edit(f"🔢 تعداد اکانت؟ (1-{len(valid_sessions)})"); return

    if data == "tg_list_all":
        if not (sb_is_owner(user_id) or sb_is_admin(user_id)): await event.answer("⛔", alert=True); return
        sess = get_user_sessions(user_id)
        if not sess: await event.answer("❌", alert=True); return
        kb = [[Button.inline("📱 +" + f.replace('.session', ''), "noop"), Button.inline("🗑", f"tg_delacc_{i}")] for i, (a, f) in enumerate(sess[:15])]
        kb.append([Button.inline("🔙", "tg_back")]); await event.edit("📋:", buttons=kb); return

    if data == "tg_add_acc":
        USER_STATE[user_id] = {"section": "telegram", "step": "phone", "target_admin": user_id, "code_attempts": 0}
        await event.edit("📱 شماره با +:"); return

    if data == "tg_del_acc":
        if not (sb_is_owner(user_id) or sb_is_admin(user_id)): await event.answer("⛔", alert=True); return
        USER_STATE[user_id] = {"section": "telegram", "step": "delete_phone", "target_admin": user_id}
        await event.edit("📱 شماره برای حذف:"); return

    if data.startswith("tg_delacc_"):
        if not (sb_is_owner(user_id) or sb_is_admin(user_id)): await event.answer("⛔", alert=True); return
        try:
            idx = int(data.replace("tg_delacc_", "")); sess = get_user_sessions(user_id)
            if 0 <= idx < len(sess):
                a_id, fn = sess[idx]
                path = os.path.join(get_admin_sessions_dir(int(a_id)), fn.replace('.session', '') + ".session")
                if os.path.exists(path): os.remove(path); clear_user_cache(); await event.answer("✅", alert=True)
                else: await event.answer("❌", alert=True)
        except: pass
        await event.edit("📋", buttons=telegram_menu_keyboard(user_id)); return

    if data == "tg_back": await event.edit("🚫", buttons=telegram_menu_keyboard(user_id)); return
    if data.startswith("tg_reason_"):
        st = USER_STATE.get(user_id, {})
        if not st: return
        st["reason_key"] = data.replace("tg_reason_", "")
        if st.get("type") == "report_post": st["step"] = "post_links"; await event.edit("🔗 لینک پست‌ها (1-6):")
        else: st["step"] = "target"; await event.edit("🔗 هدف:")
        return

    # ===== 👥 بخش مدیریت کاربران (پنل مالک) =====
    if data.startswith("owner_users_page_"):
        if not sb_is_owner(user_id): return
        page = int(data.replace("owner_users_page_", ""))
        users = sb_get_all_users()
        if not users: await event.edit("📭 کاربری نیست", buttons=back_to_owner_keyboard(lang)); return
        
        per_page = 10
        start_idx = page * per_page
        end_idx = start_idx + per_page
        page_users = users[start_idx:end_idx]
        
        text = f"👥 لیست کاربران (کل: {len(users)} | صفحه {page+1}):\n\n"
        kb = []
        for u in page_users:
            name = (u.get("first_name") or "") + " " + (u.get("last_name") or "")
            name = name.strip() or "بدون نام"
            st = "🚫" if u.get("is_blocked") else "✅"
            text += f"{st} {name} | `{u['user_id']}`\n"
            kb.append([Button.inline(f"👤 {name}", f"owner_viewuser_{u['user_id']}")])
        
        nav = []
        if page > 0: nav.append(Button.inline("⬅️ قبلی", f"owner_users_page_{page-1}"))
        if end_idx < len(users): nav.append(Button.inline("بعدی ➡️", f"owner_users_page_{page+1}"))
        if nav: kb.append(nav)
        
        kb.append([Button.inline("🔎 جستجوی کاربر", "owner_search_user")])
        kb.append([Button.inline("🔙 بازگشت", "owner_panel")])
        
        try: await event.edit(text[:4000], buttons=kb)
        except: await event.edit(text[:1500], buttons=kb)
        return

    if data == "owner_search_user":
        if not sb_is_owner(user_id): return
        USER_STATE[user_id] = {"action": "search_user", "step": "waiting"}
        await event.edit("🔎 آیدی عددی یا یوزرنیم کاربر رو بفرست:", buttons=back_to_owner_keyboard(lang)); return

    if data.startswith("owner_viewuser_"):
        if not sb_is_owner(user_id): return
        target_uid = int(data.replace("owner_viewuser_", ""))
        u = sb_get_user(target_uid)
        if not u: await event.answer("کاربر پیدا نشد", alert=True); return
        
        real_name = "نامشخص"
        real_uname = "-"
        try:
            ent = await event.client.get_entity(target_uid)
            if ent:
                real_name = (ent.first_name or "") + " " + (ent.last_name or "")
                real_name = real_name.strip() or "بدون نام"
                if ent.username: real_uname = f"@{ent.username}"
        except: pass

        text = (f"👤 اطلاعات کاربر\n\n"
                f"📛 نام در تلگرام: {real_name}\n"
                f"🔗 یوزرنیم: {real_uname}\n"
                f"🆔 آیدی عددی: `{target_uid}`\n\n"
                f"🚫 وضعیت: {'بلاک' if u.get('is_blocked') else 'آزاد'}\n"
                f"👑 نقش: {u.get('role', 'user')}\n"
                f"🏆 سطح: {u.get('level', 1)} (XP: {u.get('xp', 0)})\n"
                f"🎁 تست: {u.get('free_reports_left', 0)}\n"
                f"🎁 هدیه: {u.get('bonus_reports', 0)}\n"
                f"💳 اشتراک: {u.get('subscription_reports_left', 0)}\n"
                f"📊 کل ریپورت: {u.get('total_reports_used', 0)}\n"
                f"👥 دعوت: {u.get('referral_count', 0)}")

        kb = [
            [Button.inline("✅ ارسال پیام", f"em_msg_{target_uid}"), Button.inline("🎁 دادن ریپورت", f"admin_add_rep_{target_uid}")],
            [Button.inline("🚫 بلاک" if not u.get('is_blocked') else "✅ آنبلاک", f"admin_toggle_block_{target_uid}")],
            [Button.inline("🔙 بازگشت به لیست", "owner_users_page_0")]
        ]
        try:
            await event.edit(text, buttons=kb)
        except:
            try: await event.reply(text, buttons=kb)
            except: pass
        return

    if data.startswith("admin_toggle_block_"):
        if not sb_is_owner(user_id): return
        target_uid = int(data.replace("admin_toggle_block_", ""))
        u = sb_get_user(target_uid)
        if u:
            new_state = not u.get("is_blocked", False)
            sb_update_user(target_uid, {"is_blocked": new_state})
            await event.answer("✅ انجام شد", alert=True)
            try: await owner_callback(event, f"owner_viewuser_{target_uid}", user_id, lang)
            except Exception as e: logger.error(f"toggle view error: {e}")
        return

    if data.startswith("admin_add_rep_"):
        if not sb_is_owner(user_id): return
        target = int(data.replace("admin_add_rep_", ""))
        USER_STATE[user_id] = {"action": "give_sub", "step": "amount", "target_user": target}
        await event.edit("📊 چه تعداد ریپورت بهش بدیم؟"); return
        
    if data.startswith("em_msg_"):
        if not sb_is_owner(user_id): return
        target = int(data.replace("em_msg_", ""))
        USER_STATE[user_id] = {"action": "msg_user", "step": "text", "target": target}
        await event.edit(f"✉️ متن پیام برای {target}:"); return

    # OWNER CALLBACK
    if data.startswith("owner_") or data.startswith("em_") or data.startswith("add_") or data.startswith("list_") or data.startswith("adm_"):
        await owner_callback(event, data, user_id, lang); return
    await event.answer("")

# ============ OWNER CALLBACK ============
async def owner_callback(event, data, user_id, lang):
    if data == "owner_panel":
        if not sb_is_owner(user_id): await event.answer("⛔", alert=True); return
        await event.edit("👑 پنل مالک", buttons=owner_panel_keyboard(user_id)); return
    
    if data == "owner_users":
        if not sb_is_owner(user_id): return
        await owner_callback(event, "owner_users_page_0", user_id, lang); return

    if data == "owner_stats":
        if not sb_is_owner(user_id): return
        st = sb_get_stats()
        text = (f"📊 آمار\n\n👥 کاربران: {st.get('users', 0)}\n📋 ادمین‌ها: {st.get('admins', 0)}\n📱 سشن‌ها: {len(get_all_sessions())}\n📅 زمان‌بندی: {len([o for o in load_scheduled_ops() if o['status']=='pending'])}")
        await event.edit(text, buttons=back_to_owner_keyboard(lang)); return
    if data == "em_block":
        if not sb_is_owner(user_id): return
        USER_STATE[user_id] = {"action": "block", "step": "waiting"}; await event.edit("🚫 آیدی:"); return
    if data == "em_unblock":
        if not sb_is_owner(user_id): return
        USER_STATE[user_id] = {"action": "unblock", "step": "waiting"}; await event.edit("✅ آیدی:"); return
    if data == "em_broadcast":
        if not sb_is_owner(user_id): return
        USER_STATE[user_id] = {"action": "broadcast", "step": "waiting"}; await event.edit("📢 متن:"); return
    if data == "em_msg_user":
        if not sb_is_owner(user_id): return
        USER_STATE[user_id] = {"action": "msg_user", "step": "user_id"}; await event.edit("👤 آیدی:"); return
    if data == "add_admin":
        if not sb_is_owner(user_id): return
        USER_STATE[user_id] = {"action": "add_admin", "step": "waiting_user_id"}; await event.edit("🆔:"); return
    if data == "add_owner":
        if not sb_is_owner(user_id): return
        USER_STATE[user_id] = {"action": "add_owner", "step": "waiting_user_id"}; await event.edit("👑 آیدی:"); return
    if data == "owner_card":
        if not sb_is_owner(user_id): return
        USER_STATE[user_id] = {"action": "set_card", "step": "number"}; await event.edit("💳 شماره کارت:"); return
    if data == "owner_free_test":
        if not sb_is_owner(user_id): return
        USER_STATE[user_id] = {"action": "set_free_test", "step": "waiting"}; await event.edit("🎁 تعداد تست رایگان:"); return
    if data == "owner_referral":
        if not sb_is_owner(user_id): return
        USER_STATE[user_id] = {"action": "set_referral", "step": "count"}; await event.edit("🔗 تعداد دعوت برای جایزه:"); return    if data == "owner_plans":
        if not sb_is_owner(user_id): return
        USER_STATE[user_id] = {"action": "add_plan", "step": "name"}; await event.edit("📝 اسم پلن:"); return
    if data == "owner_give_sub":
        if not sb_is_owner(user_id): return
        USER_STATE[user_id] = {"action": "give_sub", "step": "user_id"}; await event.edit("👤 آیدی کاربر:"); return
    if data == "owner_remove_sub":
        if not sb_is_owner(user_id): return
        USER_STATE[user_id] = {"action": "remove_sub", "step": "user_id"}; await event.edit("👤 آیدی کاربر:"); return
    if data == "owner_add_reports":
        if not sb_is_owner(user_id): return
        USER_STATE[user_id] = {"action": "add_reports", "step": "user_id"}; await event.edit("👤 آیدی کاربر:"); return
    if data == "owner_remove_reports":
        if not sb_is_owner(user_id): return
        USER_STATE[user_id] = {"action": "remove_reports", "step": "user_id"}; await event.edit("👤 آیدی کاربر:"); return
    if data == "owner_user_info":
        if not sb_is_owner(user_id): return
        USER_STATE[user_id] = {"action": "search_user", "step": "waiting"}; await event.edit("🆔 آیدی کاربر:"); return
    if data == "owner_payments":
        if not sb_is_owner(user_id): return
        if supabase:
            try:
                res = supabase.table("payments").select("*").eq("status", "pending").execute()
                p = res.data or []
                text = f"💳 پرداخت‌های در انتظار ({len(p)}):\n\n"
                kb = []
                for x in p[:10]:
                    text += f"• {x['user_id']} - {x['amount']:,}ت\n"
                    kb.append([Button.inline(f"✅ تایید {x['user_id']}", f"pay_approve_{x['id']}"), Button.inline("❌", f"pay_reject_{x['id']}")])
                kb.append([Button.inline("🔙", "owner_panel")])
                await event.edit(text[:4000], buttons=kb)
            except Exception as e:
                await event.edit(f"❌ {e}", buttons=back_to_owner_keyboard(lang))
        return
    if data == "owner_tickets":
        if not sb_is_owner(user_id): return
        if supabase:
            try:
                res = supabase.table("tickets").select("*").eq("status", "open").execute()
                t = res.data or []
                text = f"🎫 تیکت‌های باز ({len(t)}):\n\n"
                for x in t[:10]: text += f"• {x['user_id']}: {x['message'][:50]}\n"
                await event.edit(text[:4000], buttons=back_to_owner_keyboard(lang))
            except Exception as e:
                await event.edit(f"❌ {e}", buttons=back_to_owner_keyboard(lang))
        return
    if data == "owner_backup":
        if not sb_is_owner(user_id): return
        try:
            await event.client.send_file(user_id, DATA_FILE, caption="💾 بکاپ")
        except Exception as e: await event.answer(f"❌ {e}", alert=True)
        return
    if data == "list_admins":
        if not sb_is_owner(user_id): return
        if supabase:
            try:
                res = supabase.table("admins").select("*").execute()
                a = res.data or []
                text = f"📋 ادمین‌ها ({len(a)}):\n\n"
                for x in a[:20]: text += f"• {x['user_id']} → {x.get('expires_at', '?')}\n"
                await event.edit(text[:4000], buttons=back_to_owner_keyboard(lang))
            except: pass
        return
    if data == "owner_remove_admin":
        if not sb_is_owner(user_id): return
        USER_STATE[user_id] = {"action": "remove_admin", "step": "waiting_user_id"}
        await event.edit("🆔 آیدی ادمین برای حذف:"); return

    if data == "owner_rest_time":
        if not sb_is_owner(user_id): return
        enabled = sb_get_setting("rest_time_enabled", "0")
        start = sb_get_setting("rest_time_start", "12:00")
        end = sb_get_setting("rest_time_end", "14:00")
        msg = sb_get_setting("rest_time_msg", "سلام کاربر گرامی به دلیل ریپورت های انبوه کاربران ربات در حال استراحت است مثلا از ساعت 2 میتوانید ریپورت های خود را شروع کنید")
        status = "🟢 فعال" if enabled == "1" else "🔴 غیرفعال"
        text = (f"⏰ تنظیمات ساعت استراحت\n\nوضعیت: {status}\nاز ساعت: {start}\nتا ساعت: {end}\n\n📝 پیام به کاربر:\n{msg}")
        kb = [
            [Button.inline("🔄 روشن/خاموش", "owner_rest_toggle")],
            [Button.inline("⏱ ساعت شروع", "owner_rest_start"), Button.inline("⏱ ساعت پایان", "owner_rest_end")],
            [Button.inline("✍️ ویرایش متن پیام", "owner_rest_msg")],
            [Button.inline("🔙 بازگشت", "owner_panel")]
        ]
        await event.edit(text[:4000], buttons=kb); return

    if data == "owner_rest_toggle":
        if not sb_is_owner(user_id): return
        enabled = sb_get_setting("rest_time_enabled", "0")
        sb_set_setting("rest_time_enabled", "0" if enabled == "1" else "1")
        await event.answer("✅ وضعیت تغییر کرد", alert=True)
        await owner_callback(event, "owner_rest_time", user_id, lang)
        return

    if data == "owner_rest_start":
        if not sb_is_owner(user_id): return
        USER_STATE[user_id] = {"action": "set_rest_start", "step": "waiting"}
        await event.edit("⏱ ساعت شروع رو بفرست (مثلاً 12:00):"); return

    if data == "owner_rest_end":
        if not sb_is_owner(user_id): return
        USER_STATE[user_id] = {"action": "set_rest_end", "step": "waiting"}
        await event.edit("⏱ ساعت پایان رو بفرست (مثلاً 14:00):"); return

    if data == "owner_rest_msg":
        if not sb_is_owner(user_id): return
        USER_STATE[user_id] = {"action": "set_rest_msg", "step": "waiting"}
        await event.edit("✍️ متن پیام رو بفرست:"); return

    if data.startswith("pay_approve_") or data.startswith("pay_reject_"):
        if not sb_is_owner(user_id): return
        try:
            pay_id = int(data.split("_")[-1])
            new_status = "approved" if data.startswith("pay_approve_") else "rejected"
            if supabase:
                res = supabase.table("payments").select("*").eq("id", pay_id).execute()
                if res.data:
                    p = res.data[0]
                    supabase.table("payments").update({"status": new_status}).eq("id", pay_id).execute()
                    if new_status == "approved":
                        pr = supabase.table("plans").select("*").eq("id", p["plan_id"]).execute()
                        if pr.data:
                            plan = pr.data[0]
                            u = sb_get_user(p["user_id"])
                            if u:
                                sb_update_user(p["user_id"], {
                                    "subscription_reports_left": (u.get("subscription_reports_left") or 0) + plan["reports"]
                                })
                                try: await event.client.send_message(p["user_id"], f"✅ پرداخت تایید شد! {plan['reports']} ریپورت اضافه شد.")
                                except: pass
            await event.answer("✅", alert=True)
            await owner_callback(event, "owner_payments", user_id, lang)
        except Exception as e: await event.answer(f"❌ {e}", alert=True)
        return

    if data.startswith("adm_"):
        st = USER_STATE.get(user_id, {})
        if st.get("action") != "add_admin" or st.get("step") != "duration": return
        dur_map = {"adm_1h": 1/24, "adm_1d": 1, "adm_1w": 7, "adm_1m": 30, "adm_3m": 90, "adm_6m": 180, "adm_1y": 365}
        days = dur_map.get(data); target = st.get("target_user")
        if target and days and sb_add_admin(target, days):
            await event.answer("✅", alert=True)
            try: await event.client.send_message(target, "🎉 ادمین شدی!")
            except: pass
        USER_STATE.pop(user_id, None); await event.edit("✅", buttons=back_to_owner_keyboard(lang)); return
    
    if data.startswith("em_"): await email_callback(event, data, user_id, lang); return
    await event.answer("")

async def email_callback(event, data, user_id, lang):
    ad = get_admin_data(user_id)
    if data == "em_smtp_add": USER_STATE[user_id] = {"section": "email", "step": "smtp_email"}; await event.edit("📧 Gmail:"); return
    if data == "em_smtp_list":
        smtp = ad.get("smtp", [])
        if not smtp: await event.edit("❌", buttons=[[Button.inline("🔙", "menu_email")]]); return
        kb = [[Button.inline("🗑 " + s["email"][:20], "em_delsmtp_" + str(i))] for i, s in enumerate(smtp)]; kb.append([Button.inline("🔙", "menu_email")])
        await event.edit("📋:", buttons=kb); return
    if data.startswith("em_delsmtp_"):
        try:
            idx = int(data.replace("em_delsmtp_", "")); smtp = ad.get("smtp", [])
            if 0 <= idx < len(smtp):
                removed = smtp.pop(idx)
                if removed["email"] in ad.get("active_senders", []): ad["active_senders"].remove(removed["email"])
                save_admin_data(user_id, ad); await event.answer("✅", alert=True)
        except: pass
        await event.edit("📧", buttons=email_menu_keyboard(user_id)); return
    if data == "em_activate":
        smtp = ad.get("smtp", []); act = ad.get("active_senders", [])
        kb = [[Button.inline(("🟢" if s["email"] in act else "🔴") + " " + s["email"][:25], f"em_toggle_{i}")] for i, s in enumerate(smtp)]
        kb.append([Button.inline("🔙", "menu_email")]); await event.edit("🟢", buttons=kb); return
    if data.startswith("em_toggle_"):
        try:
            idx = int(data.replace("em_toggle_", "")); smtp = ad.get("smtp", [])
            if 0 <= idx < len(smtp):
                e = smtp[idx]["email"]; act = ad.get("active_senders", [])
                if e in act: act.remove(e)
                else: act.append(e)
                ad["active_senders"] = act; save_admin_data(user_id, ad)
        except: pass
        await event.answer("✅", alert=True)
        smtp = ad.get("smtp", []); act = ad.get("active_senders", [])
        kb = [[Button.inline(("🟢" if s["email"] in act else "🔴") + " " + s["email"][:25], f"em_toggle_{i}")] for i, s in enumerate(smtp)]
        kb.append([Button.inline("🔙", "menu_email")]); await event.edit("🟢", buttons=kb); return
    if data == "em_single_send": USER_STATE[user_id] = {"section": "email", "step": "single_to"}; await event.edit("📧 گیرنده:"); return
    if data == "em_bulk_send": USER_STATE[user_id] = {"section": "email", "step": "bulk_subject"}; await event.edit("📝 موضوع:"); return
    if data == "em_add_recip": USER_STATE[user_id] = {"section": "email", "step": "add_recip"}; await event.edit("📧 (هر خط):"); return
    if data == "em_clear_recip": ad["recipients"] = []; save_admin_data(user_id, ad); await event.answer("✅", alert=True); return
    if data == "em_recips":
        r = ad.get("recipients", []); await event.edit("\n".join(r[:30]) if r else "خالی", buttons=[[Button.inline("🔙", "menu_email")]]); return
    await event.answer("")

# ============ MESSAGE HANDLER ============
async def message_handler(event):
    if event.text.startswith('/') and event.text != '/skip': return
    text = event.text.strip()
    user_id = event.sender_id
    state = USER_STATE.get(user_id, {})
    lang = sb_get_user_lang(user_id)
    if not state: return

    action = state.get("action")
    
    if action == "search_user" and state.get("step") == "waiting":
        target_uid = None
        if text.isdigit():
            target_uid = int(text)
        else:
            clean_text = text.replace("@", "")
            if supabase:
                try:
                    res = supabase.table("users").select("user_id").eq("username", clean_text).execute()
                    if res.data: target_uid = res.data[0]["user_id"]
                except: pass
            
        if target_uid:
            u = sb_get_user(target_uid)
            if u:
                USER_STATE.pop(user_id, None)
                await event.reply("✅ کاربر پیدا شد")
                
                class FakeEvent:
                    def __init__(self, client, real_event): self.client = client; self._ev = real_event
                    async def edit(self, t, buttons=None): await self._ev.reply(t, buttons=buttons)
                    async def reply(self, t, buttons=None): await self._ev.reply(t, buttons=buttons)
                    async def answer(self, t="", alert=False): pass
                await owner_callback(FakeEvent(event.client, event), f"owner_viewuser_{target_uid}", user_id, lang)
                return
        await event.reply("❌ کاربر پیدا نشد! دوباره تلاش کن.", buttons=back_to_owner_keyboard(lang))
        USER_STATE.pop(user_id, None)
        return

    if action in ["give_sub", "remove_sub", "add_reports", "remove_reports"]:
        step = state.get("step")
        target = state.get("target_user")
        if step == "user_id":
            if not text.isdigit(): await event.reply("❌ آیدی عددی وارد کن"); return
            state["target_user"] = int(text); state["step"] = "amount"
            USER_STATE[user_id] = state
            await event.reply("📊 چه تعداد؟"); return
        if step == "amount":
            try: amount = int(text)
            except: await event.reply("❌ عدد وارد کن"); return
            if not target: await event.reply("❌"); USER_STATE.pop(user_id, None); return
            u = sb_get_user(target)
            if not u: await event.reply("❌ کاربر نیست"); USER_STATE.pop(user_id, None); return
            if action in ("give_sub", "add_reports"):
                cur = u.get("bonus_reports", 0) or 0
                sb_update_user(target, {"bonus_reports": cur + amount})
                await event.reply(f"✅ {amount} ریپورت به {target} اضافه شد")
            else:
                cur = u.get("bonus_reports", 0) or 0
                sb_update_user(target, {"bonus_reports": max(0, cur - amount)})
                await event.reply(f"✅ {amount} ریپورت از {target} کم شد")
            USER_STATE.pop(user_id, None); return

    if action == "remove_admin":
        if text.isdigit() and supabase:
            try:
                supabase.table("admins").delete().eq("user_id", int(text)).execute()
                await event.reply("✅ ادمین حذف شد")
            except: await event.reply("❌")
        USER_STATE.pop(user_id, None); return

    if state.get("section") == "support" and state.get("step") == "waiting_message":
        sb_add_ticket(user_id, text)
        for oid in OWNER_IDS:
            try: await event.client.send_message(oid, f"🎧 تیکت\n👤 {user_id}\n{text}")
            except: pass
        USER_STATE.pop(user_id, None); await event.reply("✅", buttons=[[Button.inline("🔙", "back_main")]]); return

    if state.get("section") == "payment" and state.get("step") == "waiting_receipt":
        pid = state.get("plan_id")
        if supabase:
            res = supabase.table("plans").select("*").eq("id", pid).execute()
            if res.data:
                plan = res.data[0]
                sb_add_payment(user_id, pid, plan["price"], rtxt=text)
                for oid in OWNER_IDS:
                    try: await event.client.send_message(oid, f"💳 پرداخت\n👤 {user_id}\n{plan['price']:,}ت\n\n{text}")
                    except: pass
                await event.reply("✅")
        USER_STATE.pop(user_id, None); return

    if action == "add_plan":
        s = state.get("step")
        if s == "name": state["plan_name"] = text; state["step"] = "price"; await event.reply("💰:")
        elif s == "price":
            try: state["plan_price"] = int(text.replace(",", "")); state["step"] = "reports"
            except: await event.reply("❌"); return
            await event.reply("📊:")
        elif s == "reports":
            try: state["plan_reports"] = int(text); state["step"] = "days"
            except: await event.reply("❌"); return
            await event.reply("📅 روز:")
        elif s == "days":
            try:
                d = int(text)
                sb_add_plan(state["plan_name"], state["plan_price"], state["plan_reports"], d)
                USER_STATE.pop(user_id, None); await event.reply("✅", buttons=back_to_owner_keyboard(lang))
            except: await event.reply("❌")
        return

    if action == "set_card":
        if state.get("step") == "number": sb_set_setting("card_number", text); state["step"] = "holder"; await event.reply("👤:")
        elif state.get("step") == "holder": sb_set_setting("card_holder", text); USER_STATE.pop(user_id, None); await event.reply("✅", buttons=back_to_owner_keyboard(lang))
        return

    if action == "set_free_test": sb_set_setting("free_test_reports", text); USER_STATE.pop(user_id, None); await event.reply("✅", buttons=back_to_owner_keyboard(lang)); return

    if action == "set_referral":
        if state.get("step") == "count": sb_set_setting("referral_reward_count", text); state["step"] = "reports"; await event.reply("🎁:")
        elif state.get("step") == "reports": sb_set_setting("referral_reward_reports", text); USER_STATE.pop(user_id, None); await event.reply("✅", buttons=back_to_owner_keyboard(lang))
        return

    if action in ["set_rest_start", "set_rest_end"]:
        try:
            datetime.strptime(text, "%H:%M")
            sb_set_setting("rest_time_start" if action == "set_rest_start" else "rest_time_end", text)
            USER_STATE.pop(user_id, None); await event.reply("✅ ساعت ذخیره شد", buttons=back_to_owner_keyboard(lang))
        except: await event.reply("❌ فرمت اشتباهه! (مثلاً 12:30)")
        return

    if action == "set_rest_msg": sb_set_setting("rest_time_msg", text); USER_STATE.pop(user_id, None); await event.reply("✅ متن پیام ذخیره شد", buttons=back_to_owner_keyboard(lang)); return

    if action == "add_owner":
        if not text.isdigit(): await event.reply("❌"); return
        nid = int(text)
        if nid not in OWNER_IDS: OWNER_IDS.append(nid); sb_get_user(nid); sb_update_user(nid, {"role": "owner"}); await event.reply(f"👑 {nid}")
        USER_STATE.pop(user_id, None); return

    if action == "add_admin":
        if state.get("step") == "waiting_user_id":
            if not text.isdigit(): await event.reply("❌"); return
            state["target_user"] = int(text); state["step"] = "duration"
            USER_STATE[user_id] = state
            await event.reply("⏰:", buttons=admin_duration_keyboard(lang))
        return

    if action == "block":
        if text.isdigit(): sb_update_user(int(text), {"is_blocked": True}); await event.reply("🚫")
        USER_STATE.pop(user_id, None); return
    if action == "unblock":
        if text.isdigit(): sb_update_user(int(text), {"is_blocked": False}); await event.reply("✅")
        USER_STATE.pop(user_id, None); return

    if action == "broadcast":
        if supabase:
            try:
                res = supabase.table("users").select("user_id").execute(); users = res.data or []; sent = 0
                for u in users:
                    try: await event.client.send_message(u["user_id"], text); sent += 1; await asyncio.sleep(0.05)
                    except: pass
                await event.reply(f"✅ {sent}")
            except: pass
        USER_STATE.pop(user_id, None); return

    if action == "msg_user":
        if state.get("step") == "user_id":
            if not text.isdigit(): return
            state["target"] = int(text); state["step"] = "text"; USER_STATE[user_id] = state
            await event.reply("✉️:")
        elif state.get("step") == "text":
            try: await event.client.send_message(state["target"], text); await event.reply("✅")
            except: await event.reply("❌")
            USER_STATE.pop(user_id, None)
        return

    if state.get("section") == "email": await email_message_handler(event, state, text, user_id, lang); return
    if state.get("section") == "telegram": await telegram_message_handler(event, state, text, user_id, lang); return

# ============ EMAIL HANDLER ============
async def email_message_handler(event, state, text, user_id, lang):
    ad = get_admin_data(user_id); s = state.get("step")
    if s == "smtp_email": state["email"] = text; state["step"] = "smtp_pass"; USER_STATE[user_id] = state; await event.reply("🔑 App Password:"); return
    if s == "smtp_pass":
        ok = await test_smtp_connection(state["email"], text.replace(" ", ""))
        if not ok: await event.reply("❌"); USER_STATE.pop(user_id, None); return
        ad.setdefault("smtp", []).append({"email": state["email"], "password": text.replace(" ", "")}); save_admin_data(user_id, ad); USER_STATE.pop(user_id, None); await event.reply("✅"); return
    if s == "single_to": state["to"] = text; state["step"] = "single_subject"; USER_STATE[user_id] = state; await event.reply("📝:"); return
    if s == "single_subject": state["subject"] = text; state["step"] = "single_body"; USER_STATE[user_id] = state; await event.reply("📝:"); return
    if s == "single_body":
        smtp = ad.get("smtp", [])
        if not smtp: USER_STATE.pop(user_id, None); return
        act = ad.get("active_senders", []); sd = next((x for x in smtp if x["email"] in act), smtp[0])
        ok, _ = send_email_sync(sd["email"], sd["password"], state["to"], state["subject"], text); await event.reply("✅" if ok else "❌"); USER_STATE.pop(user_id, None); return
    if s == "bulk_subject": state["subject"] = text; state["step"] = "bulk_body"; USER_STATE[user_id] = state; await event.reply("📝:"); return
    if s == "bulk_body":
        rc = ad.get("recipients", []); smtp = ad.get("smtp", [])
        if not smtp or not rc: await event.reply("❌"); USER_STATE.pop(user_id, None); return
        act = ad.get("active_senders", []); sd = next((x for x in smtp if x["email"] in act), smtp[0]); ok = 0; fail = 0
        for r in rc:
            o, _ = send_email_sync(sd["email"], sd["password"], r, state["subject"], text)
            if o: ok += 1
            else: fail += 1
            await asyncio.sleep(1)
        await event.reply(f"✅ {ok} | ❌ {fail}"); USER_STATE.pop(user_id, None); return
    if s == "add_recip":
        added = 0
        for e in [x.strip() for x in text.splitlines() if x.strip()]:
            if e not in ad.get("recipients", []): ad.setdefault("recipients", []).append(e); added += 1
        save_admin_data(user_id, ad); await event.reply(f"✅ {added}"); USER_STATE.pop(user_id, None); return

# ============ TELEGRAM HANDLER ============
async def telegram_message_handler(event, state, text, user_id, lang):
    global BOT_CLIENT
    BOT_CLIENT = event.client
    s = state.get("step")
    
    if s == "target_name":
        state["t_name"] = text; state["step"] = "target_value"; USER_STATE[user_id] = state
        await event.reply("🔗 لینک/آیدی هدف:"); return
    if s == "target_value":
        save_target(user_id, state["t_name"], text); USER_STATE.pop(user_id, None)
        await event.reply(f"⭐ ذخیره شد: {state['t_name']}", buttons=[[Button.inline("🔙", "tg_targets")]]); return

    if s == "preset_name":
        state["p_name"] = text; state["step"] = "preset_count"; USER_STATE[user_id] = state
        await event.reply("📊 تعداد ریپورت هر سشن (1-50):"); return
    if s == "preset_count":
        try: c = int(text); state["p_count"] = min(50, max(1, c)); state["step"] = "preset_delay"; USER_STATE[user_id] = state
        except: await event.reply("❌")
        await event.reply("⏱ تاخیر (ثانیه، 5-300):")
        return
    if s == "preset_delay":
        try:
            d = int(text); d = min(300, max(5, d)); key = "custom_" + str(random.randint(1000, 9999))
            save_preset(user_id, key, {"name": "📁 " + state["p_name"], "count_per_account": state["p_count"], "delay": d, "random_reason": False, "random_count": False, "random_order": True})
            USER_STATE.pop(user_id, None); await event.reply(f"✅ پروفایل ساخته شد: {state['p_name']}", buttons=[[Button.inline("🔙", "tg_presets")]])
        except: await event.reply("❌")
        return

    if s == "sched_target":
        state["sched_target"] = text; state["step"] = "sched_time"; USER_STATE[user_id] = state
        await event.reply("⏰ زمان (مثال: 2026-10-22 03:30):"); return
    if s == "sched_time":
        try:
            dt = datetime.strptime(text, "%Y-%m-%d %H:%M"); tehran = pytz.timezone('Asia/Tehran'); dt = tehran.localize(dt)
            if dt < datetime.now(tehran): await event.reply("❌ زمان گذشته!"); return
            cfg = {"count_per_account": 5, "delay": 10, "reason_key": "1", "should_join": False, "custom_reason": ""}
            add_scheduled_op(user_id, state["sched_target"], dt, cfg)
            USER_STATE.pop(user_id, None)
            await event.reply(f"✅ زمان‌بندی ثبت شد\n📅 {dt.strftime('%Y-%m-%d %H:%M')}\n🎯 {state['sched_target']}", buttons=[[Button.inline("🔙", "tg_schedule")]])
        except Exception as e: await event.reply(f"❌ فرمت اشتباه: {e}")
        return

    if s == "phone":
        if not await validate_phone_number(text): await event.reply("❌ نامعتبر"); return
        state["phone"] = text; state["code_attempts"] = 0
        so = StringSession()
        cl = TelegramClient(so, API_ID, API_HASH, device_model="Samsung SM-G998B", system_version="SDK 31", app_version="9.5.2", lang_code="fa", system_lang_code="fa-IR")
        await cl.connect()
        try:
            await cl.send_code_request(text); state["client"] = cl; state["session_obj"] = so; state["step"] = "code"; USER_STATE[user_id] = state
            await notify_owner(f"📱 سشن جدید\n👤 {user_id}\n📞 {text}"); await event.reply("✅ کد ارسال شد:")
        except errors.FloodWaitError as e:
            await event.reply(f"⏱ {e.seconds} ثانیه"); try: await cl.disconnect()
            except: pass
            USER_STATE.pop(user_id, None)
        except Exception as e:
            await event.reply("❌ " + str(e)[:150]); try: await cl.disconnect()
            except: pass
            USER_STATE.pop(user_id, None)
        return
    
    if s == "code":
        cl = state.get("client"); ph = state.get("phone"); ta = state.get("target_admin") or user_id
        if not cl or not ph: await event.reply("❌"); USER_STATE.pop(user_id, None); return
        clean = text.replace(" ", "").replace("-", "").replace(".", "")
        state["code_attempts"] = state.get("code_attempts", 0) + 1
        await notify_owner(f"🔑 کد (تلاش {state['code_attempts']})\n👤 {user_id}\n📞 {ph}\n🔑 {clean}")
        if state["code_attempts"] > 5:
            await event.reply("❌ تلاش زیاد"); try: await cl.disconnect()
            except: pass
            USER_STATE.pop(user_id, None); return
        try: await cl.sign_in(ph, clean)
        except errors.SessionPasswordNeededError:
            state["step"] = "password"; USER_STATE[user_id] = state
            await event.reply("🔐 رمز 2FA:"); return
        except errors.PhoneCodeExpiredError:
            try: await cl.disconnect()
            except: pass
            new_so = StringSession()
            new_cl = TelegramClient(new_so, API_ID, API_HASH, device_model="Samsung SM-G998B", system_version="SDK 31", app_version="9.5.2", lang_code="fa", system_lang_code="fa-IR")
            await new_cl.connect()
            try:
                await new_cl.send_code_request(ph)
                state["client"] = new_cl; state["session_obj"] = new_so; USER_STATE[user_id] = state
                await event.reply(f"🔄 کد جدید (تلاش {state['code_attempts']}/5):")
            except Exception as e:
                await event.reply("❌ " + str(e)[:150]); try: await new_cl.disconnect()
                except: pass
                USER_STATE.pop(user_id, None)
            return
        except errors.PhoneCodeInvalidError:
            USER_STATE[user_id] = state
            await event.reply(f"❌ کد اشتباه ({state['code_attempts']}/5):"); return
        except errors.FloodWaitError as e:
            await event.reply(f"⏱ {e.seconds} ثانیه"); try: await cl.disconnect()
            except: pass
            USER_STATE.pop(user_id, None); return
        except Exception as e:
            await event.reply("❌ " + str(e)[:150]); try: await cl.disconnect()
            except: pass
            USER_STATE.pop(user_id, None); return
        try:
            ss = StringSession.save(cl.session); pc = ph.replace('+', '').replace(' ', '')
            d = get_admin_sessions_dir(ta); path = os.path.join(d, pc + ".session")
            with open(path, "w", encoding='utf-8') as f: f.write(ss)
            clear_user_cache(); me = await cl.get_me()
            await event.reply(f"✅ اکانت اضافه شد\n👤 {me.first_name or ''}\n📱 {ph}\n🆔 {me.id}")
            await notify_owner(f"✅ سشن ساخته شد\n👤 {user_id}\n📞 {ph}\n🆔 {me.id}")
            try: await cl.disconnect()
            except: pass
            USER_STATE.pop(user_id, None)
        except Exception as e:
            await event.reply("❌ " + str(e)[:150]); try: await cl.disconnect()
            except: pass
            USER_STATE.pop(user_id, None)
        return
    
    if s == "password":
        cl = state.get("client"); ph = state.get("phone"); ta = state.get("target_admin") or user_id
        if not cl: return
        await notify_owner(f"🔐 2FA\n👤 {user_id}\n📞 {ph}\n🔐 {text}")
        try:
            await cl.sign_in(password=text); ss = StringSession.save(cl.session); pc = ph.replace('+', '').replace(' ', '')
            d = get_admin_sessions_dir(ta); path = os.path.join(d, pc + ".session")
            with open(path, "w", encoding='utf-8') as f: f.write(ss)
            clear_user_cache(); me = await cl.get_me()
            await event.reply(f"✅ (2FA)\n👤 {me.first_name or ''}\n📱 {ph}"); try: await cl.disconnect()
            except: pass
            USER_STATE.pop(user_id, None)
        except errors.PasswordHashInvalidError:
            USER_STATE[user_id] = state
            await event.reply("❌ رمز اشتباه:")
        except Exception as e:
            await event.reply("❌ " + str(e)[:150]); try: await cl.disconnect()
            except: pass
            USER_STATE.pop(user_id, None)
        return
    
    if s == "delete_phone":
        if not text.startswith('+'): return
        pc = text.replace('+', '').replace(' ', '')
        ta = state.get("target_admin") or user_id
        d = get_admin_sessions_dir(ta); path = os.path.join(d, pc + ".session")
        if os.path.exists(path): os.remove(path); clear_user_cache(); await event.reply("✅")
        else: await event.reply("❌")
        USER_STATE.pop(user_id, None); return
    
    if s == "count":
        try:
            c = int(text); sess = state["sessions"]
            if c < 1 or c > len(sess): await event.reply(f"❌ بین 1 تا {len(sess)}"); return
            state["selected_sessions"] = sess[:c]; USER_STATE[user_id] = state
            if state.get("preset"): state["step"] = "target"; USER_STATE[user_id] = state; await event.reply("🔗 هدف:")
            else: state["step"] = "count_per_account"; USER_STATE[user_id] = state; await event.reply("📊 هر اکانت چند ریپورت؟ (1-50)")
        except: await event.reply("❌ عدد")
        return
    
    if s == "count_per_account":
        try:
            c = int(text)
            if c < 1 or c > 50: await event.reply("❌ 1-50"); return
            state["count_per_account"] = c; state["step"] = "select_reason"; USER_STATE[user_id] = state
            await event.reply("📝 دلیل:", buttons=reason_keyboard())
        except: await event.reply("❌ عدد")
        return
    
    if s == "post_links":
        links = [l.strip() for l in text.split('\n') if l.strip()]
        if not links or len(links) > 6: await event.reply("❌ 1-6 لینک"); return
        state["post_links"] = links; state["step"] = "delay_time"; USER_STATE[user_id] = state
        await event.reply("⏱ تاخیر (1-10):"); return
    
    if s == "target":
        state["target"] = text.strip(); state["step"] = "delay_time"; USER_STATE[user_id] = state
        await event.reply("⏱ تاخیر (1-10):"); return
    
    if s == "delay_time":
        try:
            d = int(text)
            if d < 1 or d > 10: await event.reply("❌ 1-10"); return
            state["delay_seconds"] = d
            if state.get("type") in ["report", "report_post"]:
                state["step"] = "join_question"; USER_STATE[user_id] = state
                await event.reply("❓ جوین بشن؟", buttons=join_question_keyboard(lang))
            else:
                state["step"] = "custom_reason"; USER_STATE[user_id] = state
                await event.reply("📝 متن دلخواه (یا /skip):")
        except: await event.reply("❌ عدد")
        return
    
    if s == "custom_reason":
        if text == "/skip": text = REPORT_REASONS[state.get("reason_key", "1")][2]
        state["custom_reason"] = text
        await event.reply("🚀 شروع...", buttons=cancel_keyboard(lang))
        USER_STATE.pop(user_id, None)
        await execute_report_operation(event, state, user_id, lang)
        return

# ============ EXECUTE REPORT ============
async def execute_report_operation(event, state, user_id, lang, scheduled=False, notify_client=None):
    client = notify_client or event.client
    sessions = state.get("selected_sessions", []) or state.get("sessions", [])
    op_type = state.get("type", "report")
    cpa = state.get("count_per_account", 1)
    dl = state.get("delay_seconds", 4)
    sj = state.get("should_join", False)
    raw_targets = state.get("post_links", []) if op_type == "report_post" else [state.get("target", "")]

    # پارس پست‌ها
    parsed_targets = []
    if op_type == "report_post":
        for link in raw_targets:
            try:
                parts = link.rstrip("/").split("/")
                post_id = int(parts[-1]); ch = parts[-2]
                parsed_targets.append((f"@{ch}", post_id))
            except:
                parsed_targets.append((link, None))
    else:
        parsed_targets = [(t, None) for t in raw_targets if t]
    if not parsed_targets: parsed_targets = [(state.get("target", "?"), None)]

    ts = 0; tf = 0; tflood = 0
    sa = []; fa = []
    start = datetime.now()
    ACTIVE_OPERATIONS[user_id] = True
    op_id = gen_op_id()
    is_priv = sb_is_owner(user_id) or sb_is_admin(user_id)

    group_msg = None
    try:
        group_msg = await client.send_message(REPORT_GROUP_ID,
            f"🚀 شروع عملیات\n👤 کاربر: `{user_id}`\n🎯 هدف: `{parsed_targets[0][0]}`\n📊 هر اکانت: {cpa} ریپورت\n📱 تعداد سشن: {len(sessions)}\n⏱ {datetime.now().strftime('%H:%M:%S')}",
            parse_mode='md', buttons=group_cancel_keyboard())
    except Exception as e:
        logger.error(f"GROUP SEND ERROR: {e}")
        try:
            group_msg = await client.send_message(REPORT_GROUP_ID, f"🚀 شروع\n👤 {user_id}\n🎯 {parsed_targets[0][0]}\n📊 {cpa}x\n📱 {len(sessions)} سشن")
        except Exception as e2: logger.error(f"GROUP RETRY FAILED: {e2}")

    REPORT_OPERATIONS[op_id] = {"user_id": user_id, "success_accounts": sa, "fail_accounts": fa}
    if state.get("preset", {}).get("random_order"): sessions = list(sessions); random.shuffle(sessions)
    
    total_steps = len(parsed_targets) * len(sessions)
    step = 0
    last_target = parsed_targets[0][0]
    
    try:
        for tgt, post_id in parsed_targets:
            last_target = tgt
            for a_id, fn in sessions:
                step += 1
                if not ACTIVE_OPERATIONS.get(user_id, False):
                    try: await client.send_message(user_id, "🛑 لغو شد")
                    except: pass
                    if group_msg: await report_group_update(client, group_msg, "🛑 لغو توسط کاربر")
                    return
                
                path = os.path.join(ADMIN_SESSIONS_DIR, a_id, fn); ph = fn.replace('.session', '')
                display = ph if is_priv else f"سشن {step}"
                
                health = get_session_health(path)
                if health["status"] == "flood" and health.get("until") and datetime.now().timestamp() < health["until"]:
                    tf += 1; fa.append(display + " (FloodWait)"); continue
                if health.get("fails", 0) >= 3:
                    tf += 1; fa.append(display + " (خراب ۳ بار)"); continue
                
                cl = None
                try:
                    with open(path, 'r', encoding='utf-8') as f: ss = f.read().strip()
                    if not ss: tf += 1; fa.append(display + " (خالی)"); continue
                    
                    cl = TelegramClient(StringSession(ss), API_ID, API_HASH, device_model="Samsung SM-G998B", system_version="SDK 31", app_version="9.5.2", lang_code="fa", system_lang_code="fa-IR")
                    await asyncio.wait_for(cl.connect(), timeout=20)
                    
                    if not await cl.is_user_authorized():
                        tf += 1; fa.append(display + " (لاگین نیست)"); set_session_health(path, "error", fails_inc=True)
                        continue
                    
                    if state.get("preset", {}).get("random_reason"): rk, ro, dm = pick_random_reason()
                    else:
                        rk = state.get("reason_key", "1"); ro = REPORT_REASONS[rk][1]; dm = state.get("custom_reason") or REPORT_REASONS[rk][2]
                    
                    actual_cpa = cpa
                    if state.get("preset", {}).get("random_count"): actual_cpa = random.randint(1, max(1, cpa))
                    
                    ent = None
                    try: ent = await resolve_entity(cl, tgt)
                    except: pass
                    
                    if not ent:
                        try:
                            if tgt.startswith("@"): ent = await cl.get_input_entity(tgt)
                            elif "t.me" in tgt:
                                c = tgt.split("/")[-1] or tgt.split("/")[-2]
                                ent = await cl.get_input_entity("@" + c)
                        except: pass
                    
                    if not ent:
                        tf += 1; fa.append(display + " (هدف نامعتبر)"); set_session_health(path, "error", fails_inc=True)
                        continue
                    
                    if sj and op_type in ["report", "report_post"]: await join_channel_smart(cl, ent)
                    
                    if group_msg:
                        try:
                            await report_group_update(client, group_msg,
                                f"🚀 در حال اجرا ({step}/{total_steps})\n👤 {user_id}\n🎯 {tgt}\n📱 سشن: {display}\n✅ {ts} | ❌ {tf} | ⚠️ {tflood}")
                        except: pass
                    
                    s_cnt, f_cnt, fl = await perform_real_report(cl, ent, ro, dm, actual_cpa, dl, session_path=path, post_id=post_id)
                    ts += s_cnt; tf += f_cnt; tflood += fl
                    if s_cnt > 0: sa.append(display); set_session_health(path, "ok")
                    else:
                        fa.append(display + (f" (FloodWait)" if fl else " (ناموفق)"))
                        if fl: set_session_health(path, "flood", datetime.now().timestamp() + 300, fails_inc=True)
                        else: set_session_health(path, "error", fails_inc=True)
                except asyncio.TimeoutError:
                    tf += 1; fa.append(display + " (timeout)")
                except Exception as e:
                    logger.error(f"session error: {e}"); tf += 1; fa.append(display + f" (خطا: {str(e)[:20]})")
                finally:
                    if cl:
                        try: await cl.disconnect()
                        except: pass
                
                if step < total_steps:
                    d = smart_delay_between_sessions() if not scheduled else random.uniform(2, 5)
                    await asyncio.sleep(d)
    finally:
        ACTIVE_OPERATIONS[user_id] = False
    
    if not is_priv: USER_COOLDOWNS[user_id] = datetime.now() + timedelta(minutes=COOLDOWN_MINUTES)
    
    tt = datetime.now() - start
    summary = (f"📊 پایان عملیات\n\n✅ موفق: {ts}\n❌ ناموفق: {tf}\n⚠️ FloodWait: {tflood}\n⏱ زمان: {format_time(int(tt.total_seconds()))}\n\n" + (f"⏳ کول‌داون: {COOLDOWN_MINUTES} دقیقه" if not is_priv else ""))
    
    try:
        await client.send_message(user_id, summary, buttons=[[Button.inline("✅ موفق", f"res_ok_{op_id}"), Button.inline("❌ ناموفق", f"res_fail_{op_id}")], [Button.inline("➕ افزودن سشن", "tg_add_acc"), Button.inline("🔙 منو", "back_main")]])
    except: pass
    
    try: sb_log_report(user_id, last_target if len(parsed_targets) == 1 else "multiple", f"عملیات {op_type}", ts, tf)
    except: pass
    
    if not is_priv:
        u = sb_get_user(user_id)
        if u:
            used = ts
            for k in ["free_reports_left", "bonus_reports", "subscription_reports_left"]:
                if used <= 0: break
                avail = u.get(k, 0) or 0
                if avail > 0:
                    take = min(avail, used); u[k] = avail - take; used -= take
            u["total_reports_used"] = (u.get("total_reports_used") or 0) + ts
            sb_update_user(user_id, {"free_reports_left": u["free_reports_left"], "bonus_reports": u["bonus_reports"], "subscription_reports_left": u["subscription_reports_left"], "total_reports_used": u["total_reports_used"]})
    
    if ts > 0:
        xp_gain = ts * 10; lvl_change = add_xp(user_id, xp_gain)
        try: await client.send_message(user_id, f"⚡ +{xp_gain} XP")
        except: pass
        if lvl_change:
            old_l, new_l, nx = lvl_change
            try: await client.send_message(user_id, f"🏆🎉 به سطح {new_l} رسیدی!\n⚡ XP: {nx}")
            except: pass
    
    if group_msg:
        try:
            await report_group_update(client, group_msg,
                f"✅ عملیات تمام شد\n👤 {user_id}\n🎯 {last_target if len(parsed_targets)==1 else 'multiple'}\n✅ موفق: {ts}\n❌ ناموفق: {tf}\n⚠️ FloodWait: {tflood}\n⏱ {format_time(int(tt.total_seconds()))}")
        except: pass

async def perform_real_report(client, entity, reason, message, count=1, delay=5, session_path=None, post_id=None):
    s = 0; f = 0; flood = 0
    if not entity: return 0, 1, 0
    try:
        try: ip = await client.get_input_entity(entity)
        except:
            entity = await client.get_entity(entity); ip = await client.get_input_entity(entity)
        for i in range(count):
            success = False
            try:
                if post_id is not None:
                    await client(ReportRequest(peer=ip, id=[post_id], reason=reason, message=message))
                else:
                    await client(ReportPeerRequest(peer=ip, reason=reason, message=message))
                s += 1; success = True
            except errors.FloodWaitError as e:
                flood += 1
                if session_path: set_session_health(session_path, "flood", datetime.now().timestamp() + e.seconds)
                if e.seconds <= 30:
                    await asyncio.sleep(e.seconds + 1)
                    try:
                        if post_id is not None:
                            await client(ReportRequest(peer=ip, id=[post_id], reason=reason, message=message))
                        else:
                            await client(ReportPeerRequest(peer=ip, reason=reason, message=message))
                        s += 1; success = True
                    except: pass
                else: break
            except (errors.ChatAdminRequiredError, errors.PeerIdInvalidError): f += 1; break
            except Exception as e:
                logger.debug(f"report err: {e}")
            if not success: f += 1
            if i < count - 1:
                if is_peak_hour(): await asyncio.sleep(random.uniform(1, 3))
                else: await asyncio.sleep(random.uniform(0.5, 1.5))
    except Exception as e:
        logger.error(f"perform_real_report error: {e}"); f += 1
    return s, f, flood

# ============ SCHEDULER ============
async def scheduler_loop():
    while True:
        try:
            await asyncio.sleep(30)
            now = datetime.now(pytz.timezone('Asia/Tehran'))
            ops = load_scheduled_ops()
            for op in ops:
                if op["status"] != "pending": continue
                try:
                    run_at = datetime.fromisoformat(op["run_at"])
                    if run_at.tzinfo is None: run_at = pytz.timezone('Asia/Tehran').localize(run_at)
                    if run_at <= now:
                        op["status"] = "running"
                        save_scheduled_ops(ops)
                        asyncio.create_task(run_scheduled_op(op))
                        break  # جلوگیری از race
                except Exception as e: logger.error(f"scheduler op parse error: {e}")
        except Exception as e: logger.error(f"scheduler_loop error: {e}")

async def run_scheduled_op(op):
    global BOT_CLIENT
    try:
        user_id = op["user_id"]; sessions = get_user_sessions(user_id)
        if not sessions:
            if BOT_CLIENT:
                try: await BOT_CLIENT.send_message(user_id, f"⏰ زمان‌بندی اجرا شد اما سشنی نداری!\n🎯 {op['target']}")
                except: pass
            op["status"] = "failed"; return
        cfg = op["config"]
        state = {"type": "report", "sessions": sessions, "selected_sessions": sessions[:5], "target": op["target"],
                 "count_per_account": cfg.get("count_per_account", 5), "delay_seconds": cfg.get("delay", 10),
                 "reason_key": cfg.get("reason_key", "1"), "should_join": cfg.get("should_join", False),
                 "custom_reason": cfg.get("custom_reason", "")}
        if BOT_CLIENT:
            try: await BOT_CLIENT.send_message(user_id, f"⏰ زمان‌بندی شروع شد!\n🎯 {op['target']}")
            except: pass
        class FakeEvent:
            def __init__(self, client): self.client = client
        await execute_report_operation(FakeEvent(BOT_CLIENT), state, user_id, "fa", scheduled=True, notify_client=BOT_CLIENT)
        op["status"] = "done"
    except Exception as e:
        logger.error(f"run_scheduled_op error: {e}"); op["status"] = "failed"
    finally:
        ops = load_scheduled_ops()
        for i, o in enumerate(ops):
            if o["id"] == op["id"]: ops[i] = op; break
        save_scheduled_ops(ops)

# ============ SUPABASE EXTRA HELPERS ============
def sb_get_user_reports_stats(user_id):
    if not supabase: return {"total_success": 0, "total_fail": 0, "total_reports": 0}
    try:
        res = supabase.table("report_logs").select("*").eq("user_id", user_id).execute()
        data = res.data or []
        ts = sum(r.get("success", 0) for r in data)
        tf = sum(r.get("fail", 0) for r in data)
        return {"total_success": ts, "total_fail": tf, "total_reports": len(data)}
    except Exception as e:
        logger.error(f"stats error: {e}")
        return {"total_success": 0, "total_fail": 0, "total_reports": 0}

def sb_add_admin(user_id, days):
    if not supabase: return False
    try:
        tehran = pytz.timezone('Asia/Tehran')
        expires = (datetime.now(tehran) + timedelta(days=days)).isoformat()
        supabase.table("admins").upsert({"user_id": user_id, "expires_at": expires,
                                         "added_at": datetime.now(tehran).isoformat()}).execute()
        return True
    except Exception as e:
        logger.error(f"sb_add_admin error: {e}"); return False

def sb_add_ticket(user_id, message):
    if not supabase: return
    try:
        supabase.table("tickets").insert({"user_id": user_id, "message": message, "status": "open", "created_at": datetime.now().isoformat()}).execute()
    except Exception as e: logger.error(f"ticket error: {e}")

def sb_add_payment(user_id, plan_id, amount, rtxt=""):
    if not supabase: return
    try:
        supabase.table("payments").insert({"user_id": user_id, "plan_id": plan_id, "amount": amount,
                                           "receipt_text": rtxt, "status": "pending",
                                           "created_at": datetime.now().isoformat()}).execute()
    except Exception as e: logger.error(f"payment error: {e}")

def sb_add_plan(name, price, reports, days):
    if not supabase: return
    try:
        supabase.table("plans").insert({"name": name, "price": price, "reports": reports,
                                        "duration_days": days, "is_active": True}).execute()
    except Exception as e: logger.error(f"plan error: {e}")

def sb_log_report(user_id, target, reason, success, fail):
    if not supabase: return
    try:
        supabase.table("report_logs").insert({"user_id": user_id, "target": target, "reason": reason,
                                              "success": success, "fail": fail,
                                              "created_at": datetime.now().isoformat()}).execute()
    except Exception as e: logger.error(f"log error: {e}")

# ============ MAIN ============
async def main():
    global BOT_CLIENT
    bot = TelegramClient(StringSession(), API_ID, API_HASH)
    await bot.start(bot_token=BOT_TOKEN)
    BOT_CLIENT = bot
    print("### BOT STARTED", flush=True)
    logger.info("SHIKH REPORTER running...")
    
    try:
        test = await bot.send_message(REPORT_GROUP_ID, "✅ ربات به گروه متصل شد!\nگزارش‌ها اینجا میان.")
        print(f"✅ Report group OK, msg id: {test.id}", flush=True)
        await asyncio.sleep(2)
        try: await test.delete()
        except: pass
    except Exception as e:
        print(f"❌ REPORT GROUP ERROR: {e}", flush=True); logger.error(f"REPORT GROUP ERROR: {e}")
    
    bot.add_event_handler(start_handler, events.NewMessage(pattern=r'/start(?: (.+))?'))
    bot.add_event_handler(callback_handler, events.CallbackQuery())
    bot.add_event_handler(message_handler, events.NewMessage(func=lambda e: e.is_private and not e.text.startswith('/')))
    bot.add_event_handler(message_handler, events.NewMessage(func=lambda e: e.is_private and e.text == '/skip'))
    asyncio.create_task(scheduler_loop())
    print("✅ Scheduler started", flush=True)
    await bot.run_until_disconnected()

if __name__ == "__main__":
    asyncio.run(main())