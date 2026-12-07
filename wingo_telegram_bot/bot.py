import os, random, sqlite3, asyncio, logging
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
from telethon import TelegramClient, events
from telethon.sessions import StringSession

load_dotenv()
API_ID, API_HASH = int(os.getenv("API_ID", "0")), os.getenv("API_HASH", "").strip()
SESSION_STR, BOT_TOKEN = os.getenv("SESSION_STRING", "").strip(), os.getenv("BOT_TOKEN", "").strip()
CHAT_ID, DB_PATH = int(os.getenv("CHAT_ID", "-1001584546388")), os.getenv("DB_PATH", "wingo_vip.db")
ADMIN_IDS = {int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()} | {6061183714, 8603881865}
INVITE_URL = "https://www.dmplay20.com/#/register?invitationCode=78466101175"
IST = timezone(timedelta(hours=5, minutes=30))
logging.basicConfig(level=logging.INFO)

uc = TelegramClient(StringSession(SESSION_STR), API_ID, API_HASH)
bc = TelegramClient("bot_ctrl", API_ID, API_HASH) if BOT_TOKEN else None

def db():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE IF NOT EXISTS signals(id INTEGER PRIMARY KEY AUTOINCREMENT, prediction TEXT, status TEXT DEFAULT 'PENDING')")
    c.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)")
    for k in ("auto", "win_stk", "loss_stk", "big_stk", "small_stk", "start_stk", "end_stk", "wait_stk", "tpl_big", "tpl_small", "tpl_start", "tpl_end", "tpl_tally", "wait_tpl", "gif_start", "gif_end", "wait_gif"):
        c.execute("INSERT OR IGNORE INTO settings VALUES(?,?)", (k, "off" if k == "auto" else ""))
    c.commit()
    return c

def get_s(k):
    with db() as c:
        r = c.execute("SELECT value FROM settings WHERE key=?", (k,)).fetchone()
        return r["value"] if r else ""

def set_s(k, v):
    with db() as c:
        c.execute("INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, str(v)))
        c.commit()

def tally():
    with db() as c:
        w = c.execute("SELECT COUNT(*) n FROM signals WHERE status='WIN'").fetchone()["n"]
        l = c.execute("SELECT COUNT(*) n FROM signals WHERE status='LOSS'").fetchone()["n"]
        p = c.execute("SELECT COUNT(*) n FROM signals WHERE status='PENDING'").fetchone()["n"]
        bw = c.execute("SELECT COUNT(*) n FROM signals WHERE prediction='BIG' AND status='WIN'").fetchone()["n"]
        bl = c.execute("SELECT COUNT(*) n FROM signals WHERE prediction='BIG' AND status='LOSS'").fetchone()["n"]
        sw = c.execute("SELECT COUNT(*) n FROM signals WHERE prediction='SMALL' AND status='WIN'").fetchone()["n"]
        sl = c.execute("SELECT COUNT(*) n FROM signals WHERE prediction='SMALL' AND status='LOSS'").fetchone()["n"]
    return w, l, p, (w / (w + l) * 100) if (w + l) else 0.0, bw, bl, sw, sl

def t_reps(extra=None):
    w, l, _, rt, bw, bl, sw, sl = tally()
    with db() as c:
        big_total = c.execute("SELECT COUNT(*) n FROM signals WHERE prediction='BIG'").fetchone()["n"]
        small_total = c.execute("SELECT COUNT(*) n FROM signals WHERE prediction='SMALL'").fetchone()["n"]
    d = {
        "{w}": str(w), "{l}": str(l), "{rate}": f"{rt:.1f}%",
        "{bw}": str(bw), "{bl}": str(bl), "{sw}": str(sw), "{sl}": str(sl),
        "{big}": str(big_total), "{small}": str(small_total),
        "{total_big}": str(big_total), "{total_small}": str(small_total),
        "{link}": INVITE_URL
    }
    if extra: d.update(extra)
    return d

def t_blk():
    w, l, _, rt, bw, bl, sw, sl = tally()
    return f"📊 **Overall Tally :** ✅ **{w}W** | ❌ **{l}L** (**{rt:.1f}%**)\n🔴 **BIG :** ✅ **{bw}W** - ❌ **{bl}L** | 🟢 **SMALL :** ✅ **{sw}W** - ❌ **{sl}L**"

def keep_ents(txt, ents, reps):
    es = list(ents or [])
    for old, new in reps.items():
        while old in txt:
            i, d = txt.index(old), len(new) - len(old)
            txt = txt[:i] + new + txt[i + len(old):]
            for e in es:
                if e.offset > i: e.offset += d
                elif e.offset <= i < e.offset + e.length: e.length += d
    return txt, es

async def send_tpl(key, reps, fb):
    tid = get_s(key)
    if tid and tid.isdigit():
        sv = await uc.get_messages("me", ids=int(tid))
        if sv and sv.raw_text:
            msg, es = keep_ents(sv.raw_text, sv.entities, reps)
            # Always attach the registration link to session-end posts,
            # even when a custom END template does not contain {link}.
            if key == "tpl_end" and INVITE_URL not in msg:
                msg += f"\\n\\n🔗 {INVITE_URL}"
            return await uc.send_message(CHAT_ID, msg, formatting_entities=es, link_preview=False)
    await uc.send_message(CHAT_ID, fb, link_preview=False)

async def send_media(k):
    m = get_s(k)
    if m and m.isdigit():
        try:
            sv = await uc.get_messages("me", ids=int(m))
            if sv and sv.media: await uc.send_file(CHAT_ID, sv.media)
        except Exception: pass

async def delay_stk(sid):
    if not sid: return
    await asyncio.sleep(random.randint(10, 40))
    await send_media(sid)
async def send_sig(rnd=None):
    sz = random.choice(["Big", "Small"])
    with db() as c:
        sid = c.execute("INSERT INTO signals(prediction) VALUES(?)", (sz.upper(),)).lastrowid
        c.commit()
    ts, rl, bd = datetime.now(IST).strftime('%I:%M %p IST'), f"🔄 **Round :** `{rnd}/15`\n" if rnd else "", "🔴 **𝐁𝐈𝐆**" if sz == "Big" else "🟢 **𝐒𝐌𝐀𝐋𝐋**"
    fb = f"👑🏆 **𝐃 𝐌 𝐏 𝐋 𝐀 𝐘  𝐕𝐈𝐏** 🏆👑\n━━━━━━━━━━━━━━━━━━━━\n🟢 **LIVE PREDICTION** | 🚨 **ATTENTION** ⚡️\n🎮 **Game :** WINGO 1 Minute 💎\n━━━━━━━━━━━━━━━━━━━━\n{rl}🔥 **Period :** `#{sid}` ♨️\n🎯 **PLACE BET :** {bd} 🏆\n⏰ __{ts}__\n━━━━━━━━━━━━━━━━━━━━"
    await send_tpl("tpl_big" if sz == "Big" else "tpl_small", {"{period}": str(sid), "{round}": str(rnd or 1), "{time}": ts}, fb)
    sk = "big_stk" if sz == "Big" else "small_stk"
    if get_s(sk): asyncio.create_task(delay_stk(sk))

async def wave(wn):
    await send_media("gif_start")
    await send_media("start_stk")
    await send_tpl("tpl_start", {"{wave}": f"{wn}/2"}, f"🚀🔥 **𝐃 𝐌 𝐏 𝐋 𝐀 𝐘  𝐕𝐈𝐏  𝐒𝐄𝐒𝐒𝐈𝐎𝐍 ({wn}/2)  𝐒𝐓𝐀𝐑𝐓𝐄𝐃!** 🔥🚀\n⚡ 15 Minutes • 1 Signal Every 60 Seconds")
    for r in range(1, 16):
        if get_s("auto") != "on": return False
        await send_sig(rnd=r)
        if r < 15: await asyncio.sleep(60)
    ex = "⏳ **Round 2 starts in 10 minutes!**" if wn == 1 else "⏰ **Next Live Hours: 4, 6, 8, 10 PM IST**"
    fb_end = f"🏁👑 **𝐒𝐄𝐒𝐒𝐈𝐎𝐍 ({wn}/2)  𝐂𝐎𝐌𝐏𝐋𝐄𝐓𝐄𝐃!** 👑🏁\n{t_blk()}\n{ex}\n\n💎🚀 **𝐆𝐄𝐓 𝐑𝐄𝐀𝐃𝐘 𝐅𝐎𝐑 𝐓𝐇𝐄 𝐍𝐄𝐗𝐓 𝐖𝐈𝐍!** 🚀💎\n💰 **Join Now & Earn More Using My Link:** 💰\n🔗 {INVITE_URL}"
    await send_tpl("tpl_end", t_reps({"{wave}": f"{wn}/2"}), fb_end)
    if get_s("tpl_tally"): await send_tpl("tpl_tally", t_reps({"{wave}": f"{wn}/2"}), t_blk())
    await send_media("end_stk")
    await send_media("gif_end")
    return True

async def dbl_sess():
    if not await wave(1): return
    for _ in range(60):
        if get_s("auto") != "on": return
        await asyncio.sleep(10)
    await wave(2)

async def sched():
    lk = ""
    while True:
        if get_s("auto") == "on":
            now = datetime.now(IST)
            k = f"{now.date()}-{now.hour}"
            if now.hour in (16, 18, 20, 22) and now.minute == 0 and k != lk:
                lk = k
                asyncio.create_task(dbl_sess())
        await asyncio.sleep(15)

async def on_cmd(e):
    p = e.raw_text.strip().split()
    c = p[0].lower()
    if c == "/predict":
        await send_sig()
        await e.reply("✅ VIP signal posted! (Sticker arrives in 10–40s)")
    elif c == "/autoon":
        set_s("auto", "on")
        await e.reply("✅ Double-wave sessions enabled (4, 6, 8, 10 PM IST).")
    elif c == "/autooff":
        set_s("auto", "off")
        await e.reply("🛑 Auto sessions stopped.")
    elif c == "/testsession":
        set_s("auto", "on")
        asyncio.create_task(dbl_sess())
        await e.reply("▶️ Started 2-wave VIP session now!")
    elif c == "/result" and len(p) == 3 and p[2].upper() in {"WIN", "LOSS"}:
        sid, st = int(p[1]), p[2].upper()
        with db() as c:
            row = c.execute("SELECT prediction FROM signals WHERE id=?", (sid,)).fetchone()
            if not row: return await e.reply("Period ID not found.")
            pred = row["prediction"]
            current = c.execute("SELECT status FROM signals WHERE id=?", (sid,)).fetchone()["status"]
            if current != "PENDING":
                return await e.reply(f"Period #{sid} already has a {current} result.")
            c.execute("UPDATE signals SET status=? WHERE id=?", (st, sid))
            c.commit()
        bn = f"👑{'🏆' if st=='WIN' else '💔'} **𝐃 𝐌 𝐏 𝐋 𝐀 𝐘  𝐕𝐈𝐏  𝐑𝐄𝐒𝐔𝐋𝐓** {'🏆' if st=='WIN' else '💔'}👑\n🔥 **Period :** `#{sid}` ({pred})\n{'✅💰 **STATUS : WIN!!** 💰✅' if st=='WIN' else '❌🛡️ **STATUS : LOSS — Bounce Back!**'}\n{t_blk()}\n\n🔗 {INVITE_URL}"
        await uc.send_message(CHAT_ID, bn, link_preview=False)
        if get_s("tpl_tally"): await send_tpl("tpl_tally", t_reps(), t_blk())
        sk = "win_stk" if st == "WIN" else "loss_stk"
        if get_s(sk): await send_media(sk)
        else: await uc.send_message(CHAT_ID, "🎉🏆💰" if st == "WIN" else "😔💔")
        w, l, _, _, bw, bl, sw, sl = tally()
        await e.reply(f"Posted #{sid} {st} | Overall: {w}W-{l}L | BIG: {bw}W-{bl}L | SMALL: {sw}W-{sl}L")
    elif c == "/stats": await e.reply(f"{t_blk()}\n⏳ **Pending :** {tally()[2]}")
    elif c == "/resetstats":
        with db() as c:
            c.execute("DELETE FROM signals")
            c.commit()
        await e.reply("🔄 Tally reset to 0.")
    elif c == "/setsticker" and len(p) == 2 and p[1].upper() in {"WIN", "LOSS", "BIG", "SMALL", "START", "END"}:
        set_s("wait_stk", p[1].upper())
        await e.reply(f"Send your {p[1].upper()} sticker now!")
    elif c == "/setgif" and len(p) == 2 and p[1].upper() in {"START", "END"}:
        set_s("wait_gif", p[1].upper())
        await e.reply(f"Send your {p[1].upper()} GIF now!")
    elif c == "/settemplate" and len(p) == 2 and p[1].upper() in {"BIG", "SMALL", "START", "END", "TALLY"}:
        set_s("wait_tpl", p[1].upper())
        await e.reply(f"Send your {p[1].upper()} template with animated Premium emojis now!")

async def on_med(e):
    if e.raw_text and e.raw_text.startswith("/"): return
    me = await uc.get_me()
    ws, wg, wt = get_s("wait_stk"), get_s("wait_gif"), get_s("wait_tpl")
    if ws and e.media:
        cp = await uc.send_file("me", e.media) if e.chat_id != me.id else e
        set_s({"WIN": "win_stk", "LOSS": "loss_stk", "BIG": "big_stk", "SMALL": "small_stk", "START": "start_stk", "END": "end_stk"}[ws], str(cp.id))
        set_s("wait_stk", "")
        return await e.reply(f"✅ Saved {ws} sticker!")
    if wg and e.media:
        cp = await uc.send_file("me", e.media) if e.chat_id != me.id else e
        set_s("gif_start" if wg == "START" else "gif_end", str(cp.id))
        set_s("wait_gif", "")
        return await e.reply(f"✅ Saved {wg} GIF!")
    if wt and e.raw_text:
        cp = await uc.send_message("me", e.raw_text, formatting_entities=e.entities) if e.chat_id != me.id else e
        set_s({"BIG": "tpl_big", "SMALL": "tpl_small", "START": "tpl_start", "END": "tpl_end", "TALLY": "tpl_tally"}[wt], str(cp.id))
        set_s("wait_tpl", "")
        await e.reply(f"✅ Saved {wt} animated Premium emoji template!")

@uc.on(events.NewMessage(chats="me", pattern=r"^/"))
async def u_cmd(e): await on_cmd(e)
@uc.on(events.NewMessage(chats="me"))
async def u_med(e): await on_med(e)

if bc:
    @bc.on(events.NewMessage(from_users=list(ADMIN_IDS), pattern=r"^/"))
    async def b_cmd(e): await on_cmd(e)
    @bc.on(events.NewMessage(from_users=list(ADMIN_IDS)))
    async def b_med(e): await on_med(e)

async def main():
    db().close()
    await uc.start()
    if bc: await bc.start(bot_token=BOT_TOKEN)
    asyncio.create_task(sched())
    await uc.run_until_disconnected()

if __name__ == "__main__":
    asyncio.run(main())

