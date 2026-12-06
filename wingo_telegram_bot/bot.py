import os, random, sqlite3, asyncio, logging
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
from telethon import TelegramClient, events
from telethon.sessions import StringSession

load_dotenv()
API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "").strip()
SESSION_STR = os.getenv("SESSION_STRING", "").strip()
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
CHAT_ID = int(os.getenv("CHAT_ID", "-1001584546388"))
ADMIN_IDS = {int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()} | {6061183714, 8603881865}
DB_PATH = os.getenv("DB_PATH", "wingo_vip.db")
INVITE_URL = "https://dmplay20.com"
IST = timezone(timedelta(hours=5, minutes=30))
logging.basicConfig(level=logging.INFO)

user_client = TelegramClient(StringSession(SESSION_STR), API_ID, API_HASH)
bot_client = TelegramClient("bot_ctrl", API_ID, API_HASH) if BOT_TOKEN else None

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE IF NOT EXISTS signals(id INTEGER PRIMARY KEY AUTOINCREMENT, prediction TEXT, status TEXT DEFAULT 'PENDING')")
    con.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)")
    for k, v in [("auto", "off"), ("win_stk", ""), ("loss_stk", ""), ("big_stk", ""), ("small_stk", ""), ("wait_stk", ""), ("tpl_big", ""), ("tpl_small", ""), ("wait_tpl", "")]:
        con.execute("INSERT OR IGNORE INTO settings VALUES(?,?)", (k, v))
    con.commit()
    return con

def get_s(k):
    with db() as con:
        r = con.execute("SELECT value FROM settings WHERE key=?", (k,)).fetchone()
        return r["value"] if r else ""

def set_s(k, v):
    with db() as con:
        con.execute("INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, str(v)))
        con.commit()

def tally():
    with db() as con:
        w = con.execute("SELECT COUNT(*) n FROM signals WHERE status='WIN'").fetchone()["n"]
        l = con.execute("SELECT COUNT(*) n FROM signals WHERE status='LOSS'").fetchone()["n"]
        p = con.execute("SELECT COUNT(*) n FROM signals WHERE status='PENDING'").fetchone()["n"]
    return w, l, p, (w / (w + l) * 100) if (w + l) else 0.0

def promo():
    return f"\n\n💎🚀 **𝐆𝐄𝐓 𝐑𝐄𝐀𝐃𝐘 𝐅𝐎𝐑 𝐓𝐇𝐄 𝐍𝐄𝐗𝐓 𝐖𝐈𝐍!** 🚀💎\n💰 **Join Now & Earn More With My Invitation Link!** 💰\n👇 **Register Here (Code: `78466101175`):**\n🔗 {INVITE_URL}"

def keep_ents(txt, ents, reps):
    es = list(ents or [])
    for old, new in reps.items():
        while old in txt:
            i = txt.index(old)
            d = len(new) - len(old)
            txt = txt[:i] + new + txt[i + len(old):]
            for e in es:
                if e.offset > i: e.offset += d
                elif e.offset <= i < e.offset + e.length: e.length += d
    return txt, es

async def delayed_sticker(stk_id):
    if not stk_id: return
    await asyncio.sleep(random.randint(10, 40))
    try:
        ss = await user_client.get_messages("me", ids=int(stk_id))
        if ss and ss.media:
            await user_client.send_file(CHAT_ID, ss.media)
    except Exception:
        pass

async def send_sig(rnd=None):
    sz = random.choice(["Big", "Small"])
    with db() as con:
        sid = con.execute("INSERT INTO signals(prediction) VALUES(?)", (sz.upper(),)).lastrowid
        con.commit()
    ts = datetime.now(IST).strftime('%I:%M %p IST')
    tid = get_s("tpl_big" if sz == "Big" else "tpl_small")
    sent = False
    if tid and tid.isdigit():
        sv = await user_client.get_messages("me", ids=int(tid))
        if sv and sv.raw_text:
            msg, es = keep_ents(sv.raw_text, sv.entities, {"{period}": str(sid), "{round}": str(rnd or 1), "{time}": ts})
            await user_client.send_message(CHAT_ID, msg, formatting_entities=es, link_preview=False)
            sent = True
    if not sent:
        rl = f"🔄 **Round :** `{rnd}/15`\n" if rnd else ""
        bd = "🔴 **𝐁𝐈𝐆**" if sz == "Big" else "🟢 **𝐒𝐌𝐀𝐋𝐋**"
        await user_client.send_message(CHAT_ID, f"👑🏆 **𝐃 𝐌 𝐏 𝐋 𝐀 𝐘  𝐕𝐈𝐏** 🏆👑\n━━━━━━━━━━━━━━━━━━━━\n🟢 **LIVE PREDICTION** | 🚨 **ATTENTION** ⚡️\n🎮 **Game :** WINGO 1 Minute 💎\n━━━━━━━━━━━━━━━━━━━━\n{rl}🔥 **Period :** `#{sid}` ♨️\n🎯 **PLACE BET :** {bd} 🏆\n⏰ __{ts}__\n━━━━━━━━━━━━━━━━━━━━", link_preview=False)
    stk = get_s("big_stk" if sz == "Big" else "small_stk")
    if stk:
        asyncio.create_task(delayed_sticker(stk))

async def run_wave(wave_num):
    await user_client.send_message(CHAT_ID, f"🚀🔥 **𝐃 𝐌 𝐏 𝐋 𝐀 𝐘  𝐕𝐈𝐏  𝐒𝐄𝐒𝐒𝐈𝐎𝐍 ({wave_num}/2)  𝐒𝐓𝐀𝐑𝐓𝐄𝐃!** 🔥🚀\n⚡ 15 Minutes • 1 Signal Every 60 Seconds")
    for r in range(1, 16):
        if get_s("auto") != "on": return False
        await send_sig(rnd=r)
        if r < 15: await asyncio.sleep(60)
    w, l, _, rt = tally()
    extra = "⏳ **Round 2 of this hour starts in 10 minutes!**" if wave_num == 1 else "⏰ **Next Live Hours: 4, 6, 8, 10 PM IST**"
    await user_client.send_message(CHAT_ID, f"🏁👑 **𝐒𝐄𝐒𝐒𝐈𝐎𝐍 ({wave_num}/2)  𝐂𝐎𝐌𝐏𝐋𝐄𝐓𝐄𝐃!** 👑🏁\n📊 **Tally :** ✅ **{w}W** | ❌ **{l}L** (**{rt:.1f}%**)\n{extra}{promo()}", link_preview=False)
    return True

async def run_double_session():
    if not await run_wave(1): return
    for _ in range(60):
        if get_s("auto") != "on": return
        await asyncio.sleep(10)
    await run_wave(2)

async def sched():
    lk = ""
    while True:
        if get_s("auto") == "on":
            now = datetime.now(IST)
            k = f"{now.date()}-{now.hour}"
            if now.hour in (16, 18, 20, 22) and now.minute == 0 and k != lk:
                lk = k
                asyncio.create_task(run_double_session())
        await asyncio.sleep(15)

async def on_cmd(e):
    p = e.raw_text.strip().split()
    c = p[0].lower()
    if c == "/predict":
        await send_sig()
        await e.reply("✅ VIP signal posted! (Sticker arrives in 10–40s)")
    elif c == "/autoon":
        set_s("auto", "on")
        await e.reply("✅ Double-wave sessions enabled (4, 6, 8, 10 PM IST — 15 mins + 10-min break + 15 mins).")
    elif c == "/autooff":
        set_s("auto", "off")
        await e.reply("🛑 Auto sessions stopped.")
    elif c == "/testsession":
        set_s("auto", "on")
        asyncio.create_task(run_double_session())
        await e.reply("▶️ Started 2-wave VIP session now!")
    elif c == "/result" and len(p) == 3 and p[2].upper() in {"WIN", "LOSS"}:
        sid, st = int(p[1]), p[2].upper()
        with db() as con:
            row = con.execute("SELECT prediction FROM signals WHERE id=?", (sid,)).fetchone()
            if not row: return await e.reply("Period ID not found.")
            pred = row["prediction"]
            con.execute("UPDATE signals SET status=? WHERE id=?", (st, sid))
            con.commit()
        w, l, _, rt = tally()
        bn = f"👑{'🏆' if st=='WIN' else '💔'} **𝐃 𝐌 𝐏 𝐋 𝐀 𝐘  𝐕𝐈𝐏  𝐑𝐄𝐒𝐔𝐋𝐓** {'🏆' if st=='WIN' else '💔'}👑\n🔥 **Period :** `#{sid}` ({pred})\n{'✅💰 **STATUS : WIN!!** 💰✅' if st=='WIN' else '❌🛡️ **STATUS : LOSS — Bounce Back!**'}\n📊 **Tally :** ✅ **{w}W** | ❌ **{l}L** (**{rt:.1f}%**){promo()}"
        await user_client.send_message(CHAT_ID, bn, link_preview=False)
        stk = get_s("win_stk" if st == "WIN" else "loss_stk")
        if stk:
            sv = await user_client.get_messages("me", ids=int(stk))
            if sv and sv.media: await user_client.send_file(CHAT_ID, sv.media)
        else:
            await user_client.send_message(CHAT_ID, "🎉🏆💰" if st == "WIN" else "😔💔")
        await e.reply(f"Posted #{sid} {st} ({w}W - {l}L)")
    elif c == "/stats":
        w, l, pn, rt = tally()
        await e.reply(f"📊 **Tally :** ✅ **{w}W** | ❌ **{l}L** | ⏳ {pn} Pending | 📈 **{rt:.1f}%**")
    elif c == "/resetstats":
        with db() as con:
            con.execute("DELETE FROM signals")
            con.commit()
        await e.reply("🔄 Tally reset to 0.")
    elif c == "/setsticker" and len(p) == 2 and p[1].upper() in {"WIN", "LOSS", "BIG", "SMALL"}:
        set_s("wait_stk", p[1].upper())
        await e.reply(f"Send your {p[1].upper()} sticker now!")
    elif c == "/settemplate" and len(p) == 2 and p[1].upper() in {"BIG", "SMALL"}:
        set_s("wait_tpl", p[1].upper())
        await e.reply(f"Send your {p[1].upper()} message with animated Premium emojis now! Keep `{{period}}` and `{{time}}` as placeholders.")

async def on_med(e):
    if e.raw_text and e.raw_text.startswith("/"): return
    ws = get_s("wait_stk")
    if ws and e.sticker:
        cp = await user_client.send_file("me", e.media) if e.chat_id != (await user_client.get_me()).id else e
        set_s({"WIN": "win_stk", "LOSS": "loss_stk", "BIG": "big_stk", "SMALL": "small_stk"}[ws], str(cp.id))
        set_s("wait_stk", "")
        return await e.reply(f"✅ Saved {ws} sticker!")
    wt = get_s("wait_tpl")
    if wt and e.raw_text:
        cp = await user_client.send_message("me", e.raw_text, formatting_entities=e.entities) if e.chat_id != (await user_client.get_me()).id else e
        set_s("tpl_big" if wt == "BIG" else "tpl_small", str(cp.id))
        set_s("wait_tpl", "")
        await e.reply(f"✅ Saved {wt} animated Premium emoji template!")

@user_client.on(events.NewMessage(chats="me", pattern=r"^/"))
async def u_cmd(e): await on_cmd(e)
@user_client.on(events.NewMessage(chats="me"))
async def u_med(e): await on_med(e)

if bot_client:
    @bot_client.on(events.NewMessage(from_users=list(ADMIN_IDS), pattern=r"^/"))
    async def b_cmd(e): await on_cmd(e)
    @bot_client.on(events.NewMessage(from_users=list(ADMIN_IDS)))
    async def b_med(e): await on_med(e)

async def main():
    db().close()
    await user_client.start()
    if bot_client: await bot_client.start(bot_token=BOT_TOKEN)
    asyncio.create_task(sched())
    await user_client.run_until_disconnected()

if __name__ == "__main__":
    asyncio.run(main())
