import os, random, sqlite3, asyncio, logging
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
from telethon import TelegramClient, events
from telethon.sessions import StringSession

load_dotenv()
API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "").strip()
SESSION_STR = os.getenv("SESSION_STRING", "").strip()
CHAT_ID = int(os.getenv("CHAT_ID", "-1001584546388"))
DB_PATH = os.getenv("DB_PATH", "wingo_vip.db")
INVITE_URL = "https://dmplay20.com"
IST = timezone(timedelta(hours=5, minutes=30))
logging.basicConfig(level=logging.INFO)

client = TelegramClient(StringSession(SESSION_STR), API_ID, API_HASH)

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

def replace_keep_entities(text, entities, replacements):
    ents = [e for e in (entities or [])]
    for old, new in replacements.items():
        while old in text:
            idx = text.index(old)
            diff = len(new) - len(old)
            text = text[:idx] + new + text[idx + len(old):]
            for e in ents:
                if e.offset > idx:
                    e.offset += diff
                elif e.offset <= idx < e.offset + e.length:
                    e.length += diff
    return text, ents

async def send_vip_sig(rnd=None):
    sz = random.choice(["Big", "Small"])
    with db() as con:
        sid = con.execute("INSERT INTO signals(prediction) VALUES(?)", (sz.upper(),)).lastrowid
        con.commit()
    t_str = datetime.now(IST).strftime('%I:%M %p IST')
    tpl_id = get_s("tpl_big" if sz == "Big" else "tpl_small")
    sent = False
    if tpl_id and tpl_id.isdigit():
        saved = await client.get_messages("me", ids=int(tpl_id))
        if saved and saved.raw_text:
            msg, ents = replace_keep_entities(saved.raw_text, saved.entities, {"{period}": str(sid), "{round}": str(rnd or 1), "{time}": t_str})
            await client.send_message(CHAT_ID, msg, formatting_entities=ents, link_preview=False)
            sent = True
    if not sent:
        rl = f"🔄 **Round :** `{rnd}/15`\n" if rnd else ""
        badge = "🔴 **𝐁𝐈𝐆**" if sz == "Big" else "🟢 **𝐒𝐌𝐀𝐋𝐋**"
        msg = f"👑🏆 **𝐃 𝐌 𝐏 𝐋 𝐀 𝐘  𝐕𝐈𝐏** 🏆👑\n━━━━━━━━━━━━━━━━━━━━\n🟢 **LIVE PREDICTION** | 🚨 **ATTENTION** ⚡️\n🎮 **Game :** WINGO 1 Minute 💎\n━━━━━━━━━━━━━━━━━━━━\n{rl}🔥 **Period :** `#{sid}` ♨️\n🎯 **PLACE BET :** {badge} 🏆\n⏰ __{t_str}__\n━━━━━━━━━━━━━━━━━━━━"
        await client.send_message(CHAT_ID, msg, link_preview=False)
    stk = get_s("big_stk" if sz == "Big" else "small_stk")
    if stk:
        try:
            saved_s = await client.get_messages("me", ids=int(stk))
            if saved_s and saved_s.media: await client.send_file(CHAT_ID, saved_s.media)
        except Exception: pass

async def run_15min_session():
    await client.send_message(CHAT_ID, "🚀🔥 **𝐃 𝐌 𝐏 𝐋 𝐀 𝐘  𝐕𝐈𝐏  𝐒𝐄𝐒𝐒𝐈𝐎𝐍  𝐒𝐓𝐀𝐑𝐓𝐄𝐃!** 🔥🚀\n⚡ 15 Minutes • 1 Signal Every 60 Seconds")
    for r in range(1, 16):
        if get_s("auto") != "on": return
        await send_vip_sig(rnd=r)
        if r < 15: await asyncio.sleep(60)
    w, l, _, rt = tally()
    await client.send_message(CHAT_ID, f"🏁👑 **𝐃 𝐌 𝐏 𝐋 𝐀 𝐘  𝐒𝐄𝐒𝐒𝐈𝐎𝐍  𝐂𝐎𝐌𝐏𝐋𝐄𝐓𝐄𝐃!** 👑🏁\n📊 **Tally :** ✅ **{w}W** | ❌ **{l}L** (**{rt:.1f}%**)\n⏰ Next Live Hours: 4, 6, 8, 10 PM IST{promo()}", link_preview=False)

async def scheduler_loop():
    last_key = ""
    while True:
        if get_s("auto") == "on":
            now = datetime.now(IST)
            key = f"{now.date()}-{now.hour}"
            if now.hour in (16, 18, 20, 22) and now.minute == 0 and key != last_key:
                last_key = key
                asyncio.create_task(run_15min_session())
        await asyncio.sleep(15)

@client.on(events.NewMessage(chats="me", pattern=r"^/"))
async def cmd_handler(event):
    parts = event.raw_text.strip().split()
    cmd = parts[0].lower()
    if cmd == "/predict":
        await send_vip_sig()
        await event.reply("✅ VIP signal posted to channel!")
    elif cmd == "/autoon":
        set_s("auto", "on")
        await event.reply("✅ Auto 15-min sessions enabled (4 PM, 6 PM, 8 PM, 10 PM IST).")
    elif cmd == "/autooff":
        set_s("auto", "off")
        await event.reply("🛑 Auto sessions stopped.")
    elif cmd == "/testsession":
        set_s("auto", "on")
        asyncio.create_task(run_15min_session())
        await event.reply("▶️ Started 15-min VIP session now!")
    elif cmd == "/result" and len(parts) == 3 and parts[2].upper() in {"WIN", "LOSS"}:
        sid, st = int(parts[1]), parts[2].upper()
        with db() as con:
            row = con.execute("SELECT prediction FROM signals WHERE id=?", (sid,)).fetchone()
            if not row:
                await event.reply("Period ID not found.")
                return
            pred = row["prediction"]
            con.execute("UPDATE signals SET status=? WHERE id=?", (st, sid))
            con.commit()
        w, l, _, rt = tally()
        if st == "WIN":
            bn = f"👑🏆 **𝐃 𝐌 𝐏 𝐋 𝐀 𝐘  𝐕𝐈𝐏  𝐑𝐄𝐒𝐔𝐋𝐓** 🏆👑\n🔥 **Period :** `#{sid}` ({pred})\n✅💰 **STATUS : WIN!!** 💰✅\n📊 **Tally :** ✅ **{w}W** | ❌ **{l}L** (**{rt:.1f}%**){promo()}"
            stk_k, fb = "win_stk", "🎉🏆💰"
        else:
            bn = f"👑💔 **𝐃 𝐌 𝐏 𝐋 𝐀 𝐘  𝐕𝐈𝐏  𝐑𝐄𝐒𝐔𝐋𝐓** 💔👑\n🔥 **Period :** `#{sid}` ({pred})\n❌🛡️ **STATUS : LOSS — Bounce Back!**\n📊 **Tally :** ✅ **{w}W** | ❌ **{l}L** (**{rt:.1f}%**){promo()}"
            stk_k, fb = "loss_stk", "😔💔"
        await client.send_message(CHAT_ID, bn, link_preview=False)
        stk = get_s(stk_k)
        if stk:
            saved = await client.get_messages("me", ids=int(stk))
            if saved and saved.media: await client.send_file(CHAT_ID, saved.media)
        else:
            await client.send_message(CHAT_ID, fb)
        await event.reply(f"Posted #{sid} {st} ({w}W - {l}L)")
    elif cmd == "/stats":
        w, l, p, rt = tally()
        await event.reply(f"📊 **Tally :** ✅ **{w}W** | ❌ **{l}L** | ⏳ {p} Pending | 📈 **{rt:.1f}%**")
    elif cmd == "/resetstats":
        with db() as con:
            con.execute("DELETE FROM signals")
            con.commit()
        await event.reply("🔄 Tally reset to 0.")
    elif cmd == "/setsticker" and len(parts) == 2 and parts[1].upper() in {"WIN", "LOSS", "BIG", "SMALL"}:
        set_s("wait_stk", parts[1].upper())
        await event.reply(f"Send your {parts[1].upper()} sticker here in Saved Messages now!")
    elif cmd == "/settemplate" and len(parts) == 2 and parts[1].upper() in {"BIG", "SMALL"}:
        set_s("wait_tpl", parts[1].upper())
        await event.reply(f"Send your {parts[1].upper()} message with animated Premium emojis now! Use `{{period}}`, `{{round}}`, and `{{time}}` as placeholders.")

@client.on(events.NewMessage(chats="me"))
async def media_handler(event):
    if event.raw_text and event.raw_text.startswith("/"): return
    w_stk = get_s("wait_stk")
    if w_stk and event.sticker:
        set_s({"WIN": "win_stk", "LOSS": "loss_stk", "BIG": "big_stk", "SMALL": "small_stk"}[w_stk], str(event.id))
        set_s("wait_stk", "")
        await event.reply(f"✅ Saved {w_stk} sticker!")
        return
    w_tpl = get_s("wait_tpl")
    if w_tpl and event.raw_text:
        set_s("tpl_big" if w_tpl == "BIG" else "tpl_small", str(event.id))
        set_s("wait_tpl", "")
        await event.reply(f"✅ Saved {w_tpl} animated Premium emoji template! Do not delete that message from Saved Messages.")

async def main():
    db().close()
    await client.start()
    asyncio.create_task(scheduler_loop())
    await client.run_until_disconnected()

if __name__ == "__main__":
    asyncio.run(main())
