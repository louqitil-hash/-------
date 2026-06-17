import os
import httpx
import asyncio
import binascii
import json
import time
import requests
import urllib3
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor
from flask import Flask, request, jsonify, send_file
from PIL import Image
import telebot
from datetime import datetime
import threading

# ─── 𝕍𝔼𝕏 𝕃𝕆ℝ𝔻 𝕊𝕐𝕊𝕋𝔼𝕄 𝕊𝔼𝕋𝕋𝕀ℕ𝔾𝕊 ───────────────────────────
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

app = Flask(__name__)
main_key = "JOT-TEAM"
executor = ThreadPoolExecutor(max_workers=20)

# 🤖 𝕋𝔼𝕃𝔼𝔾ℝ𝔸𝕄 𝔹𝕆𝕋 ℂ𝕆ℕ𝔽𝕀𝔾𝕌ℝ𝔸𝕋𝕀𝕆ℕ
BOT_TOKEN = "7927463179:AAFWBQAF6RMdO0xi3XWsoBw2GUr-1-q7fVQ"
bot = telebot.TeleBot(BOT_TOKEN)

DEVELOPER_TAG = "@Rexadmin23"
CHANNEL_LINK = "https://t.me/pixellogic2"
CHANNEL_ID = "@pixellogic2"

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Accept": "image/webp,image/apng,image/*,*/*;q=0.8",
}

IMAGE_CACHE = {}

# 📂 𝕃𝕀𝕂𝔼 𝔹𝕆𝕋 𝔽𝕀𝕃𝔼 𝕊𝕐𝕊𝕋𝔼𝕄
guests_file = "guests_manager/guests_converted.json"
usage_dir = "usage_history"
usage_file = os.path.join(usage_dir, "guest_usage_by_target.json")
endpoint_show = "/GetPlayerPersonalShow"

os.makedirs(usage_dir, exist_ok=True)

if os.path.exists(usage_file):
    with open(usage_file, "r") as f:
        usage_by_target = json.load(f)
else:
    usage_by_target = {}

# ─────────────────────────────────────────────────────────
# 🔥 ℂ𝕆ℝ𝔼 𝕀𝕄𝔸𝔾𝔼 𝔸ℕ𝔻 𝕌𝕋𝕀𝕃𝕀𝕋𝕐 𝔽𝕌ℕℂ𝕋𝕀𝕆ℕ𝕊 (ℂ𝕆ℝℝ𝔼ℂ𝕋𝔼𝔻 𝕆ℝ𝔻𝔼ℝ)
# ─────────────────────────────────────────────────────────

def fetch_and_process_image(url, size=None):
    try:
        key = f"{url}_{size}"
        if key in IMAGE_CACHE:
            return IMAGE_CACHE[key].copy()

        resp = requests.get(url, headers=DEFAULT_HEADERS, timeout=7, verify=False)
        if resp.status_code != 200:
            return None

        img = Image.open(BytesIO(resp.content)).convert("RGBA")
        if size:
            img = img.resize(size)

        IMAGE_CACHE[key] = img
        return img.copy()
    except Exception:
        return None

# تحميل الخلفية بعد تعريف الدالة مباشرة لتجنب خطأ التسمية
BACKGROUND = fetch_and_process_image("https://iili.io/Btk83Zb.jpg", size=(1024, 1024))

def ensure_target(target_uid: str):
    if target_uid not in usage_by_target:
        usage_by_target[target_uid] = {"used_guests": {}, "total_likes": 0}

def guest_used_for_target(target_uid: str, guest_uid: str) -> bool:
    ensure_target(target_uid)
    return guest_uid in usage_by_target[target_uid]["used_guests"]

def mark_used(target_uid: str, guest_uid: str, ts_ms: int):
    ensure_target(target_uid)
    usage_by_target[target_uid]["used_guests"][guest_uid] = ts_ms
    usage_by_target[target_uid]["total_likes"] = len(usage_by_target[target_uid]["used_guests"])

def save_usage():
    with open(usage_file, "w") as f:
        json.dump(usage_by_target, f, indent=2)

def get_base_url(server_name: str) -> str:
    if server_name in {"IND"}:
        return "https://client.ind.freefiremobile.com"
    elif server_name in {"BR", "US", "SAC", "NA"}:
        return "https://client.us.freefiremobile.com"
    else:
        return "https://clientbp.ggblueshark.com"

# ─────────────────────────────────────────────────────────
# ❤️ 𝕃𝕀𝕂𝔼 𝔹𝕆𝕋 𝔸𝕊𝕐ℕℂ 𝕊𝕐𝕊𝕋𝔼𝕄
# ─────────────────────────────────────────────────────────

async def like_with_guest(guest: dict, target_uid: str, BASE_URL: str, semaphore: asyncio.Semaphore) -> bool:
    guest_uid = str(guest["uid"])
    guest_pass = guest["password"]
    now_ms = int(time.time() * 1000)

    if guest_used_for_target(target_uid, guest_uid):
        return False

    async with semaphore:
        try:
            from get_jwt import create_jwt
            from encrypt_like_body import create_like_payload
            
            jwt, region, _ = await create_jwt(guest_uid, guest_pass)
            payload = create_like_payload(target_uid, region)
            if isinstance(payload, str):
                payload = binascii.unhexlify(payload)

            headers = {
                "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 14; Pixel 8 Build/UP1A.231005.007)",
                "Connection": "Keep-Alive",
                "Accept-Encoding": "gzip",
                "Content-Type": "application/octet-stream",
                "Authorization": f"Bearer {jwt}",
                "X-Unity-Version": "2018.4.11f1",
                "ReleaseVersion": "OB50",
            }

            async with httpx.AsyncClient() as client:
                url = f"{BASE_URL}/LikeProfile"
                response = await client.post(url, data=payload, headers=headers, timeout=15)
                if response.status_code == 200:
                    mark_used(target_uid, guest_uid, now_ms)
                    return True
        except Exception:
            pass
    return False

async def run_like_task(target_uid, server_name, req_likes):
    BASE_URL = get_base_url(server_name)
    ensure_target(target_uid)
    
    if not os.path.exists(guests_file):
        return False, "⚠️ 𝔽𝕀𝕃𝔼 ℕ𝕆𝕋 𝔽𝕆𝕌ℕ𝔻: ملف حسابات الزوار غير موجود."

    with open(guests_file, "r") as f:
        guests = json.load(f)

    available_guests = [g for g in guests if not guest_used_for_target(target_uid, str(g["uid"]))]
    if not available_guests:
        return False, "❌ لا توجد حسابات زوار متاحة لهذا الحساب حالياً."

    likes_planned = min(max(0, req_likes), len(available_guests))
    semaphore = asyncio.Semaphore(20)

    tasks = []
    for g in available_guests[:likes_planned]:
        tasks.append(like_with_guest(g, target_uid, BASE_URL, semaphore))

    results = await asyncio.gather(*tasks)
    save_usage()
    
    success_count = sum(1 for r in results if r)
    return True, (
        f"👑 *𝕍𝔼𝕏 𝕃𝕆ℝ𝔻 𝕃𝕀𝕂𝔼ℝ 𝕊𝕐𝕊𝕋𝔼𝕄*\n\n"
        f"📊 *𝕊𝕋𝔸𝕋𝕌𝕊:* `𝕊𝕌ℂℂ𝔼𝕊𝕊𝔽𝕌𝕃`\n"
        f"❤️ *𝕃𝕀𝕂𝔼𝕊 𝕊𝔼ℕ𝕋:* `{success_count}/{likes_planned}`\n"
        f"🔥 *𝕋𝕆𝕋𝔸𝕃 𝕌𝕊𝔼𝔻:* `{usage_by_target[target_uid]['total_likes']}`"
    )

# ─────────────────────────────────────────────────────────
# 🎛️ 𝔼𝕏𝕋𝔼ℝℕ𝔸𝕃 𝔸ℙ𝕀 ℂ𝕆ℕℕ𝔼ℂ𝕋𝕆ℝ𝕊
# ─────────────────────────────────────────────────────────

def is_subscribed(user_id):
    try:
        member = bot.get_chat_member(CHANNEL_ID, user_id)
        if member.status in ['member', 'administrator', 'creator']:
            return True
        return False
    except Exception:
        return True

def fetch_ban_status(uid):
    try:
        resp = requests.get(f"https://www.freefireapi.me/ban?uid={uid}", timeout=8)
        if resp.status_code == 200: return resp.json()
        return None
    except Exception: return None

def fetch_spam_status(uid):
    try:
        resp = requests.get(f"https://www.freefireapi.me/spam?uid={uid}", timeout=8)
        if resp.status_code == 200: return resp.json()
        return None
    except Exception: return None

def fetch_freefire_info(uid):
    try:
        resp = requests.get(f"https://www.freefireapi.me/info?uid={uid}", timeout=8)
        if resp.status_code == 200: return resp.json()
        return None
    except Exception: return None

def search_freefire_players(keyword, server):
    try:
        resp = requests.get(f"https://freefireinfo-zy9l.onrender.com/api/v1/search-players?keyword={keyword}&server={server}", timeout=10)
        if resp.status_code == 200: return resp.json()
        return None
    except Exception: return None

def fetch_player_info(uid):
    try:
        resp = requests.get(f"https://otman-info.vercel.app/player-info?uid={uid}", timeout=10)
        if resp.status_code == 200: return resp.json()
        return None
    except Exception: return None

# ─────────────────────────────────────────────────────────
# 🎨 𝕆𝕌𝕋𝔽𝕀𝕋 𝔾𝔼ℕ𝔼ℝ𝔸𝕋𝕆ℝ 𝔸ℕ𝔻 ℤ𝔸𝕂ℍℝ𝔸𝔽𝔸 𝔽𝕆ℝ𝕄𝔸𝕋𝕋𝔼ℝ
# ─────────────────────────────────────────────────────────

def generate_outfit_image(data):
    if not data or BACKGROUND is None: return None
    background_image = BACKGROUND.copy()
    profile_info = data.get("profileInfo", {})
    captain_basic_info = data.get("captainBasicInfo", {})
    equipped = profile_info.get("clothes", [])
    avatar_id = profile_info.get("avatarId", 102000012)
    weapon_ids = captain_basic_info.get("weaponSkinShows", [])
    weapon_id = weapon_ids[0] if weapon_ids else None

    required_starts = ["214", "211", "211", "203", "204", "205", "203"]
    fallback_ids = ["214000000", "211000000", "211000000", "203000000", "204000000", "205000000", "203000000"]
    used_ids = set()
    outfit_tasks = []

    def get_outfit(idx, code):
        match = None
        for oid in equipped:
            if str(oid).startswith(code) and oid not in used_ids:
                match = oid
                used_ids.add(oid)
                break
        if match is None: match = fallback_ids[idx]
        return fetch_and_process_image(f"https://iconapi.wasmer.app/{match}", size=(170, 170))

    for i, c in enumerate(required_starts):
        outfit_tasks.append(executor.submit(get_outfit, i, c))

    positions = [
        {'x': 130, 'y': 138, 'w': 170, 'h': 170},
        {'x': 727, 'y': 180, 'w': 170, 'h': 170},
        {'x': 820, 'y': 380, 'w': 170, 'h': 170},
        {'x': 45,  'y': 345, 'w': 170, 'h': 170},
        {'x': 55,  'y': 590, 'w': 170, 'h': 170},
        {'x': 180, 'y': 760, 'w': 170, 'h': 170},
        {'x': 714, 'y': 730, 'w': 170, 'h': 170},
    ]

    for i, t in enumerate(outfit_tasks):
        outfit = t.result()
        if outfit:
            p = positions[i]
            resized = outfit.resize((p["w"], p["h"]))
            background_image.paste(resized, (p["x"], p["y"]), resized)

    avatar = fetch_and_process_image(f"https://raw.githubusercontent.com/saarthak703/character-api-danger/main/pngs/{avatar_id}.png", size=(650, 780))
    if avatar:
        cx = (1024 - 650) // 2
        background_image.paste(avatar, (cx, 145), avatar)

    if weapon_id:
        weapon = fetch_and_process_image(f"https://iconapi.wasmer.app/{weapon_id}", size=(330, 200))
        if weapon: background_image.paste(weapon, (670, 564), weapon)

    img_io = BytesIO()
    background_image.save(img_io, "PNG")
    img_io.seek(0)
    return img_io

def format_player_details(data, uid, username):
    basic_info = data.get("basicInfo", {})
    profile_info = data.get("profileInfo", {})
    clan_info = data.get("clanBasicInfo", {})
    social_info = data.get("socialInfo", {})
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    return (
        f"🌟 *𝕍𝔼𝕏 𝕃𝕆ℝ𝔻 𝔸ℂℂ𝕆𝕌ℕ𝕋 𝕊ℂ𝔸ℕℕ𝔼ℝ*\n\n"
        f"📋 *𝔸ℂℂ𝕆𝕌ℕ𝕋 𝕀ℕ𝔽𝕆*\n"
        f" ├ • *ℕ𝔸𝕄𝔼:* `{basic_info.get('nickname', 'Unknown')}`\n"
        f" ├ • *𝕌𝕀𝔻:* `{uid}`\n"
        f" ├ • *ℝ𝔼𝔾𝕀𝕆ℕ:* `{basic_info.get('region', 'Unknown')}`\n"
        f" ├ • *𝕃𝔼𝕍𝔼𝕃:* `{basic_info.get('level', 0)}` | *𝔼𝕏ℙ:* `{basic_info.get('exp', 0)}`\n"
        f" └ • *𝕃𝕀𝕂𝔼𝕊:* `{basic_info.get('liked', 0)}` ❤️\n\n"
        f"🎖 *ℝ𝔸ℕ𝕂 𝕀ℕ𝔽𝕆*\n"
        f" ├ • *𝔹ℝ ℝ𝔸ℕ𝕂:* `{profile_info.get('rank', 'N/A')}` ({profile_info.get('score', 0)} pts)\n"
        f" └ • *ℂ𝕊 ℝ𝔸ℕ𝕂:* `{profile_info.get('csRank', 'N/A')}` ({profile_info.get('csScore', 0)} pts)\n\n"
        f"🏰 *ℂ𝕃𝔸ℕ 𝕀ℕ𝔽𝕆*\n"
        f" ├ • *ℕ𝔸𝕄𝔼:* `{clan_info.get('clanName', 'No Clan')}`\n"
        f" └ • *𝕀𝔻:* `{clan_info.get('clanId', 'N/A')}`\n\n"
        f"👤 *ℝ𝕖𝕢𝕦𝕖𝕤𝕥𝕖𝕕 𝕓𝕪:* @{username}\n"
        f"⏰ *𝕋𝕚𝕞𝕖:* `{current_time}`\n\n"
        f"👑 *𝔻𝕖𝕧:* `{DEVELOPER_TAG}`\n"
        f"📢 *ℂ𝕙𝕒𝕟𝕟𝕖𝕝:* [ℙ𝕚𝕩𝕖𝕝𝕃𝕠𝕘𝕚𝕔]({CHANNEL_LINK})"
    )

# ─────────────────────────────────────────────────────────
# 🤖 𝕋𝔼𝕃𝔼𝔾ℝ𝔸𝕄 𝔹𝕆𝕋 ℍ𝔸ℕ𝔻𝕃𝔼ℝ𝕊
# ─────────────────────────────────────────────────────────

@bot.message_handler(commands=['start', 'help'])
def send_welcome(message):
    welcome_text = (
        "👋 *𝕎𝕖𝕝𝕔𝕠𝕞𝕖 𝕥𝕠 𝙍𝙀𝙓 𝘽𝙊𝙏 𝕌𝕝𝕥𝕚𝕞𝕒𝕥𝕖 𝔹𝕠𝕥!*\n\n"
        "🔍 *𝔸𝕧𝕒𝕚𝕝𝕒𝕓𝕝𝕖 ℂ𝕠𝕞𝕞𝕒𝕟𝕕𝕤:*\n"
        " ├ • `/outfit <UID>` - Generate Profile Outfit & Stats 🎨\n"
        " ├ • `/like <UID> <Server> <Count>` - Send Likes To Profile ❤️\n"
        " ├ • `/search <Name> <Server>` - Search Player By Keyword 🔎\n"
        " ├ • `/ban <UID>` - Check Player Ban & Region Status 🛡\n"
        " ├ • `/spam <UID>` - Check Advanced Spam Detection ⚠️\n"
        " └ • `/info <UID>` - Fetch Comprehensive Statistics 📊\n\n"
        f"👑 *𝔻𝕖𝕧𝕖𝕝𝕠𝕡𝕖𝕣:* `{DEVELOPER_TAG}`\n"
        f"📢 *𝕆𝕦𝕣 ℂ𝕙𝕒𝕟𝕟𝕖𝕝:* [𝙍𝙀𝙓 𝘽𝙊𝙏]({CHANNEL_LINK})"
    )
    bot.reply_to(message, welcome_text, parse_mode="Markdown", disable_web_page_preview=True)

@bot.message_handler(commands=['outfit', 'ban', 'spam', 'info', 'search', 'like'])
def handle_commands(message):
    try:
        user_id = message.from_user.id
        username = message.from_user.username if message.from_user.username else message.from_user.first_name
        
        if not is_subscribed(user_id):
            markup = telebot.types.InlineKeyboardMarkup()
            markup.add(telebot.types.InlineKeyboardButton(text="📢 𝕁𝕠𝕚𝕟 ℂ𝕙𝕒𝕟𝕟𝕖𝕝", url=CHANNEL_LINK))
            bot.reply_to(message, "❌ *𝔸ℂℂ𝔼𝕊𝕊 𝔻𝔼ℕ𝕀𝔼𝔻!*\n\nيجب عليك الاشتراك في قناتنا أولاً لتتمكن من استخدام البوت الاستثنائي.", parse_mode="Markdown", reply_markup=markup)
            return

        command_parts = message.text.split()
        cmd = command_parts[0].replace('/', '')

        if cmd == 'like':
            if len(command_parts) < 4:
                bot.reply_to(message, "❌ *𝕌𝕤𝕒𝕘𝕖:* `/like <UID> <Server> <Count>`\nExample: `/like 12345678 IND 100`", parse_mode="Markdown")
                return
            uid = command_parts[1]
            server = command_parts[2].upper()
            try:
                count_likes = int(command_parts[3])
            except ValueError:
                bot.reply_to(message, "❌ عدد اللايكات يجب أن يكون رقماً صحيحاً ومجرداً.")
                return

            msg_processing = bot.reply_to(message, f"⏳ *𝕍𝔼𝕏 𝕃𝕆ℝ𝔻 𝕊𝕐𝕊𝕋𝔼𝕄:* جاري جدولة إرسال {count_likes} لايك إلى الحساب `{uid}`... يرجى عدم تكرار الأمر.")
            
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            success, res_msg = loop.run_until_complete(run_like_task(uid, server, count_likes))
            loop.close()

            bot.delete_message(message.chat.id, msg_processing.message_id)
            bot.reply_to(message, res_msg, parse_mode="Markdown")
            return

        if cmd == 'search':
            if len(command_parts) < 3:
                bot.reply_to(message, "❌ *𝕌𝕤𝕒𝕘𝕖:* `/search <Keyword> <Server>`", parse_mode="Markdown")
                return
            keyword = command_parts[1]
            server = command_parts[2].upper()
            processing_msg = bot.reply_to(message, "⏳ *𝕊𝕖𝕒𝕣𝕔𝕙𝕚𝕟𝕘 𝕡𝕝𝕒𝕪𝕖𝕣𝕤... ℙ𝕝𝕖𝕒𝕤𝕖 𝕨𝕒𝕚𝕥.*", parse_mode="Markdown")
            search_res = search_freefire_players(keyword, server)
            bot.delete_message(message.chat.id, processing_msg.message_id)
            
            if search_res and "infos" in search_res and search_res["infos"]:
                players_list = search_res["infos"][:7]
                response_text = f"🔎 *𝕊𝔼𝔸ℝℂℍ ℝ𝔼𝕊𝕌𝕃𝕋𝕊 𝔽𝕆ℝ '{keyword}' ({server})*\n\n"
                for p in players_list:
                    response_text += f"👤 *ℕ𝔸𝕄𝔼:* `{p.get('nickname', 'Unknown').strip()}`\n ├ • *𝕌𝕀𝔻:* `{p.get('accountid', 'N/A')}`\n └ • *ℝ𝔼𝔾𝕀𝕆ℕ:* `{p.get('region', 'N/A')}`\n───────────────────\n"
                bot.reply_to(message, response_text, parse_mode="Markdown")
            else:
                bot.reply_to(message, "❌ *No players found matching your criteria.*")
            return

        if len(command_parts) < 2:
            bot.reply_to(message, f"❌ *Please provide a valid UID.*", parse_mode="Markdown")
            return

        uid = command_parts[1]
        processing_msg = bot.reply_to(message, "⏳ *𝕍𝔼𝕏 𝕃𝕆ℝ𝔻 𝕊𝕐𝕊𝕋𝔼𝕄:* جاري فحص الحزم وتجميع البيانات...", parse_mode="Markdown")

        if cmd == 'outfit':
            player_data = fetch_player_info(uid)
            if not player_data:
                bot.edit_message_text("❌ *Failed to fetch player info.*", message.chat.id, processing_msg.message_id, parse_mode="Markdown")
                return
            img_data = generate_outfit_image(player_data)
            decorated_text = format_player_details(player_data, uid, username)
            bot.delete_message(message.chat.id, processing_msg.message_id)
            if img_data:
                bot.send_photo(message.chat.id, img_data, caption=decorated_text, parse_mode="Markdown")
            else:
                bot.send_message(message.chat.id, decorated_text, parse_mode="Markdown")

        elif cmd == 'ban':
            ban_res = fetch_ban_status(uid)
            bot.delete_message(message.chat.id, processing_msg.message_id)
            if ban_res:
                status_text = (
                    f"🛡 * 𝔹𝔸𝙍𝙀𝙓 𝘽𝙊𝙏ℕ ℝ𝔼ℙ𝕆ℝ𝕋*\n\n"
                    f"🆔 *𝕌𝕀𝔻:* `{uid}`\n"
                    f"🚫 *𝔹𝔸ℕℕ𝔼𝔻:* `{ban_res.get('banned', 'Unknown')}`\n"
                    f"🌐 *ℝ𝔼𝔾𝕀𝕆ℕ:* `{ban_res.get('region', 'Unknown')}`"
                )
                bot.reply_to(message, status_text, parse_mode="Markdown")
            else:
                bot.reply_to(message, "❌ *Error contacting API or invalid UID.*")

        elif cmd == 'spam':
            spam_res = fetch_spam_status(uid)
            bot.delete_message(message.chat.id, processing_msg.message_id)
            if spam_res:
                spam_text = (
                    f"⚠️ *𝕊ℙ𝙍𝙀𝙓 𝘽𝙊𝙏𝔸𝕄 ℝ𝔼ℙ𝕆ℝ𝕋*\n\n"
                    f"🆔 *𝕌𝕀𝔻:* `{uid}`\n"
                    f"📈 *𝕊ℙ𝔸𝕄 𝕊ℂ𝕆ℝ𝔼:* `{spam_res.get('spam_rate', 'N/A')}`"
                )
                bot.reply_to(message, spam_text, parse_mode="Markdown")
            else:
                bot.reply_to(message, "❌ *Error contacting Spam API.*")

        elif cmd == 'info':
            info_res = fetch_freefire_info(uid)
            bot.delete_message(message.chat.id, processing_msg.message_id)
            if info_res:
                info_text = (
                    f"📊 *𝙍𝙀𝙓 𝘽𝙊𝙏*\n\n"
                    f"🆔 *𝕌𝕀𝔻:* `{uid}`\n"
                    f"👤 *ℕ𝕀ℂ𝕂ℕ𝔸𝕄𝔼:* `{info_res.get('name', 'N/A')}`\n"
                    f"🌍 *ℝ𝔼𝔾𝕀𝕆ℕ:* `{info_res.get('region', 'N/A')}`"
                )
                bot.reply_to(message, info_text, parse_mode="Markdown")
            else:
                bot.reply_to(message, "❌ *Error fetching comprehensive info.*")

    except Exception as e:
        bot.reply_to(message, f"⚠️ An error occurred: {str(e)}")

def run_bot():
    bot.infinity_polling()

threading.Thread(target=run_bot, daemon=True).start()

# ─────────────────────────────────────────────────────────
# 🌐 𝔽𝕃𝔸𝕊𝕂 𝔸ℙ𝕀 ℝ𝕆𝕌𝕋𝔼𝕊
# ─────────────────────────────────────────────────────────

@app.route('/outfit-image', methods=['GET'])
def outfit_image():
    uid = request.args.get("uid")
    key = request.args.get("key")
    if not uid: return jsonify({"error": "Missing UID"}), 400
    if key != main_key: return jsonify({"error": "Invalid API key"}), 403

    player_data = fetch_player_info(uid)
    img_io = generate_outfit_image(player_data)
    if not img_io: return jsonify({"error": "Failed to generate image"}), 500
    return send_file(img_io, mimetype="image/png")

@app.route('/player-info', methods=['GET'])
def get_player_info():
    uid = request.args.get("uid")
    key = request.args.get("key")
    if not uid: return jsonify({"error": "Missing UID"}), 400
    if key != main_key: return jsonify({"error": "Invalid API key"}), 403
    
    data = fetch_player_info(uid)
    if not data: return jsonify({"error": "Failed to fetch player info"}), 500
    return jsonify(data)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)