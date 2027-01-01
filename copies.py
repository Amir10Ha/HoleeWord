"""ارسال از اکانت شخصی به گروه‌ها: تک‌تک، با فاصله‌ی رندوم، و بعد از حداقل N پیام تازه در گروه."""
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
import html

COPY_CHAT = os.getenv("COPY_CHAT", "")      # گروه‌ها با ویرگول: -100111,-100222,@mygroup
TG_API_ID = os.getenv("TG_API_ID", "")
TG_API_HASH = os.getenv("TG_API_HASH", "")
TG_SESSION = os.getenv("TG_SESSION", "")
SECOND_ACCOUNT = False      # اکانت دوم فعلاً خاموشه؛ برای روشن کردن True کن
TG_SESSION2 = os.getenv("TG_SESSION2", "") if SECOND_ACCOUNT else ""
OLD_REPLY = "ریسک در بازار معنی مرگ داره"      # فقط برای تحلیل‌هایی که از قبل توی صف بودن

MIN_MINUTES = float(os.getenv("COPY_MIN_MINUTES") or 3)      # فاصله‌ی رندوم بین دو ارسال
MAX_MINUTES = float(os.getenv("COPY_MAX_MINUTES") or 8)
MIN_MESSAGES = int(os.getenv("COPY_MIN_MESSAGES") or 100)    # پیام تازه بین دو تحلیل در هر گروه
# مهلت ارسال هر تحلیل (دقیقه) بر اساس تایم‌فریم
MAX_AGE = {"5m": 20, "15m": 60, "30m": 120, "1h": 240, "4h": 720, "1d": 1440}

FOLDER = os.path.join("out", "copies")      # عکس‌ها؛ با cache بین ورکفلوها می‌مونن
STATE = {}          # همون state ربات؛ صف توی auto_state.json ذخیره می‌شه
BLOCKED = {}        # گروهی که ارور داده، تا چه زمانی رد بشه
CLIENT = None
CLIENT2 = None


def bind(state):
    global STATE
    STATE = state
    STATE.setdefault("my_queue", {})    # تحلیل‌ها
    STATE.setdefault("my_cards", [])    # کارت‌های سود
    STATE.setdefault("my_replies", [])  # ریپلای‌های منتظرِ اکانت دوم
    if not TG_SESSION2:
        STATE["my_replies"] = []        # که بعداً ریپلای‌های کهنه نرن


def enabled():
    return bool(COPY_CHAT and TG_API_ID and TG_API_HASH and TG_SESSION)


def keep(photo):
    """عکس‌های ربات بازنویسی یا پاک می‌شن، پس یه نسخه نگه می‌داریم"""
    if not photo or not os.path.exists(photo):
        return None
    os.makedirs(FOLDER, exist_ok=True)
    path = os.path.join(FOLDER, uuid.uuid4().hex + ".png")
    shutil.copy(photo, path)
    return path


def add_analysis(key, text, photo, tf, reply="", cmd=None):
    if enabled():
        STATE["my_queue"][str(key)] = dict(text=text, photo=keep(photo), tf=tf,
                                           created=time.time(), done=[], tracked=False, reply=reply, cmd=cmd)


def add_card(key, text, photo, replies):
    """کارت فقط برای گروه‌هایی که خود تحلیل رو گرفتن"""
    STATE["my_queue"].pop(str(key), None)   # هدف خورده؛ تحلیلش دیگه برای بقیه فرستاده نمی‌شه
    if enabled() and replies:
        path = keep(photo)
        for target, reply_to in replies.items():
            STATE["my_cards"].append(dict(key=key, target=target, reply_to=reply_to,
                                          text=text, photo=path, tries=0))


def cleanup(now):
    """فقط چیزایی که دیگه لازم نیستن پاک می‌شن؛ True یعنی چیزی عوض شد"""
    queue, cards, groups, changed = STATE["my_queue"], STATE["my_cards"], targets(), False
    open_trades = {str(t.get("message_id")) for t in STATE.get("trades", []) if "closed" not in t}
    for key, item in list(queue.items()):
        if key in open_trades and not item["tracked"]:
            item["tracked"] = changed = True
        if (now - item["created"] > MAX_AGE.get(item["tf"], 60) * 60     # مهلتش گذشته
                or (item["tracked"] and key not in open_trades)          # حد ضرر یا هدف خورده
                or all(g in item["done"] for g in groups)):              # به همه رفته
            del queue[key]
            changed = True
    wanted = [c for c in cards if c["target"] in groups]
    if len(wanted) != len(cards):
        cards[:] = wanted
        changed = True
    used = {i["photo"] for i in list(queue.values()) + cards if i["photo"]}
    if os.path.isdir(FOLDER):
        for name in os.listdir(FOLDER):
            path = os.path.join(FOLDER, name)
            if path not in used:
                os.remove(path)
    return changed


def connect():
    global CLIENT
    if CLIENT:
        return CLIENT
    from telethon.sync import TelegramClient
    from telethon.sessions import StringSession
    client = TelegramClient(StringSession(TG_SESSION), int(TG_API_ID), TG_API_HASH)
    client.connect()
    if not client.is_user_authorized():
        client.disconnect()
        raise RuntimeError("TG_SESSION باطل شده؛ دوباره با login.py بساز")
    client.get_dialogs()            # تا آیدی عددی گروه‌ها شناخته بشه
    CLIENT = client
    return CLIENT


def connect2():
    global CLIENT2
    if CLIENT2:
        return CLIENT2
    from telethon.sync import TelegramClient
    from telethon.sessions import StringSession
    client = TelegramClient(StringSession(TG_SESSION2), int(TG_API_ID), TG_API_HASH)
    client.connect()
    if not client.is_user_authorized():
        client.disconnect()
        raise RuntimeError("TG_SESSION2 باطل شده؛ دوباره با login.py بساز")
    client.get_dialogs()
    CLIENT2 = client
    return CLIENT2


def build_reply(cmd, folder, report):
    """کد کاربر رو اجرا می‌کنه؛ (متن، عکس) یا (None, None) اگه خراب شد"""
    out = os.path.join(folder, "reply.png")
    args = [sys.executable] + [a.replace("{out}", out) for a in cmd]
    try:
        done = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", timeout=60,
                              env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        if done.returncode:
            raise RuntimeError((done.stderr.strip().splitlines() or ["بدون پیام خطا"])[-1])
        if not os.path.exists(out) or not done.stdout.strip():
            raise RuntimeError("عکس یا متن ساخته نشد")
        return done.stdout.strip()[:1024], out         # سقف کپشن
    except Exception as error:
        report("warning", f"کد ساخت ریپلای ارور داد: {type(error).__name__}: {error}")
        return None, None


def reply_pump(report, now):
    """حداکثر یک ریپلای از اکانت دوم. True یعنی state عوض شده"""
    replies = STATE["my_replies"]
    job = next((r for r in replies if now >= r["due"]), None)
    if not TG_SESSION2 or not job:
        return False
    replies.remove(job)         # حتی اگه ارور بده دوباره تلاش نمی‌شه، که تکراری نره
    try:
        client = connect2()
        chat = int(job["chat"]) if job["chat"].lstrip("-").isdigit() else job["chat"]
        with tempfile.TemporaryDirectory() as folder:
            text, photo = build_reply(job["cmd"], folder, report) if job.get("cmd") else (None, None)
            if photo:
                client.send_file(chat, photo, caption=text, reply_to=job["reply_to"], parse_mode=None)
            else:                   # بدون دستور یا با ارور: همون متن ثابت
                client.send_message(chat, job.get("text") or OLD_REPLY, reply_to=job["reply_to"])
        print("↩️ ریپلای اکانت دوم در", job["chat"], flush=True)
    except Exception as error:
        report("warning", f"ریپلای اکانت دوم در {job['chat']} ارور داد: {type(error).__name__}: {error}")
    return True


def targets():
    return list(dict.fromkeys(c.strip() for c in re.split(r"[,،\n]+", COPY_CHAT) if c.strip()))


def peer(client, target):
    if not target.lstrip("-").isdigit():
        return target
    return "me" if int(target) == client.get_me().id else int(target)


def post(client, chat, text, photo, reply_to):
    if not photo or not os.path.exists(photo):      # اگه cache عکس رو نداشت، متن می‌ره
        return client.send_message(chat, text, reply_to=reply_to, parse_mode="html").id
    visible = html.unescape(re.sub(r"<[^>]+>", "", text))
    short = len(visible.encode("utf-16-le")) // 2 <= 1024      # سقف کپشن
    first = client.send_file(chat, photo, caption=text if short else "",
                             reply_to=reply_to, parse_mode="html")
    if not short:
        try:
            client.send_message(chat, text, reply_to=first.id, parse_mode="html")
        except Exception:
            pass                    # عکس رفته؛ دوباره نمی‌فرستیم
    return first.id


def enough_messages(client, chat, last_id):
    if not last_id or chat == "me":
        return True
    return len(client.get_messages(chat, min_id=last_id, limit=MIN_MESSAGES)) >= MIN_MESSAGES


def pump(report):
    """هر بار حداکثر «یک» پیام می‌فرسته. True یعنی state عوض شده و باید ذخیره بشه"""
    if not enabled():
        return False
    now = time.time()
    changed = cleanup(now)
    changed = reply_pump(report, now) or changed
    queue, cards = STATE["my_queue"], STATE["my_cards"]
    if now < STATE.get("my_next", 0) or not (queue or cards):
        return changed
    STATE["my_next"] = now + 60     # اگه هیچ گروهی آماده نبود، یک دقیقه بعد
    try:
        client = connect()
    except Exception as error:
        STATE["my_next"] = now + 600
        report("warning", f"اتصال اکانت خودت ارور داد: {type(error).__name__}: {error}")
        return True

    last = STATE.setdefault("my_last", {})      # آخرین تحلیلِ هر گروه
    groups = [g for g in targets() if now >= BLOCKED.get(g, 0)]
    random.shuffle(groups)
    card = next((c for c in cards if c["target"] in groups), None)  # کارت اول؛ شرط ۱۰۰ پیام نداره
    job, key = card, None
    for target in ([] if card else groups):
        choices = [k for k, a in queue.items() if target not in a["done"]]
        if not choices:
            continue
        try:
            if enough_messages(client, peer(client, target), last.get(target)):
                key = random.choice(choices)
                job = dict(queue[key], target=target, reply_to=None)
                break
        except Exception as error:
            BLOCKED[target] = now + 1800
            report("warning", f"گروه {target} باز نشد: {type(error).__name__}: {error}")
    if not job:
        return changed

    target = job["target"]
    STATE["my_next"] = now + random.uniform(MIN_MINUTES, MAX_MINUTES) * 60
    try:
        sent = post(client, peer(client, target), job["text"], job["photo"], job["reply_to"])
    except Exception as error:
        BLOCKED[target] = now + 1800
        wait = getattr(error, "seconds", 0)     # FloodWait: تلگرام گفته صبر کن
        STATE["my_next"] = max(STATE["my_next"], now + wait)
        if card:
            card["tries"] += 1
            if card["tries"] >= 3:
                cards.remove(card)
        report("warning", f"ارسال از اکانت خودت به {target} ارور داد: {type(error).__name__}: {error}")
        return True
    if card:
        cards.remove(card)
        field, message_id = "my_card_id", card["key"]
    else:
        last[target] = sent
        queue[key]["done"].append(target)
        if TG_SESSION2 and peer(client, target) != "me":     # پیام‌های ذخیره‌شده رو اکانت دوم نمی‌بینه
            STATE["my_replies"].append(dict(chat=target, reply_to=sent, text=queue[key].get("reply"), cmd=queue[key].get("cmd"),
                                            due=now + random.uniform(60, 180)))
        field, message_id = "my_id", key
    for trade in STATE.get("trades", []):
        if str(trade.get("message_id")) == str(message_id):
            ids = trade.get(field)
            trade[field] = {**(ids if isinstance(ids, dict) else {}), target: sent}
    print("📨 ارسال از اکانت خودت به", target, flush=True)
    return True
