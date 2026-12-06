import os, random, sqlite3, logging
from dotenv import load_dotenv
load_dotenv()
from datetime import datetime, timezone, timedelta, time
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

TOKEN = os.getenv("BOT_TOKEN", "").strip()
DB_PATH = os.getenv("DB_PATH", "wingo.db")
ADMIN_IDS = {int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()} | {6061183714}
CHAT_ID = os.getenv("CHAT_ID", "-1001584546388").strip()
INVITE_URL = "https://dmplay20.com"
IST = timezone(timedelta(hours=5, minutes=30))
logging.basicConfig(level=logging.INFO)

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE IF NOT EXISTS signals(id INTEGER PRIMARY KEY AUTOINCREMENT, prediction TEXT, status TEXT DEFAULT 'PENDING')")
    con.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)")
    for k, v in [("auto", "off"), ("chat_id", CHAT_ID), ("win_stk", ""), ("loss_stk", ""), ("big_stk", ""), ("small_stk", ""), ("wait_stk", "")]:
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

def is_adm(u):
    return u.effective_user and u.effective_user.id in ADMIN_IDS

def promo():
    return (
        f"\n\n💎✨ <b>𝐏𝐋𝐀𝐘 𝐒𝐌𝐀𝐑𝐓 &amp; 𝐖𝐈𝐍 𝐌𝐎𝐑𝐄 𝐓𝐎𝐆𝐄𝐓𝐇𝐄𝐑!</b> ✨💎\n"
        f"🚀 <b>Join Through My Direct Invitation Link:</b>\n"
        f"🎁 <b>Invitation Code :</b> <code>78466101175</code>\n"
        f"🔗 {INVITE_URL}"
    )

async def post_sig(ctx, dest=None, rnd=None):
    cid = str(dest or get_s("chat_id") or CHAT_ID).strip()
    sz = random.choice(["Big", "Small"])
    badge = "🔴 𝐁𝐈𝐆" if sz == "Big" else "🟢 𝐒𝐌𝐀𝐋𝐋"
    with db() as con:
        sid = con.execute("INSERT INTO signals(prediction) VALUES(?)", (sz.upper(),)).lastrowid
        con.commit()
    rl = f"🔄 <b>Round :</b> <code>{rnd}/15</code>\n" if rnd else ""
    msg = (
        f"👑🏆 <b>𝐃 𝐌 𝐏 𝐋 𝐀 𝐘  𝐕𝐈𝐏</b> 🏆👑\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"🟢 <b>LIVE PREDICTION</b>  |  🚨 <b>ATTENTION</b> ⚡️\n"
        f"🎮 <b>Game :</b> WINGO 1 Minute 💎\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"{rl}"
        f"🔥 <b>Period :</b> <code>#{sid}</code> ♨️\n"
        f"🎯 <b>PLACE BET :</b> <b>{badge}</b> 🏆\n"
        f"⏰ <i>{datetime.now(IST).strftime('%I:%M %p IST')}</i>\n"
        f"━━━━━━━━━━━━━━━━━━━━"
    )
    await ctx.bot.send_message(chat_id=cid, text=msg, parse_mode="HTML")
    stk = get_s("big_stk" if sz == "Big" else "small_stk")
    if stk: await ctx.bot.send_sticker(chat_id=cid, sticker=stk)

def sched(jq):
    for n in ("ws", "wt"):
        for j in jq.get_jobs_by_name(n): j.schedule_removal()
    for hr in (16, 18, 20, 22):
        jq.run_daily(start_sess, time=time(hour=hr, minute=0, tzinfo=IST), name="ws")

async def start_sess(ctx: ContextTypes.DEFAULT_TYPE):
    if get_s("auto") != "on": return
    cid = get_s("chat_id") or CHAT_ID
    for j in ctx.job_queue.get_jobs_by_name("wt"): j.schedule_removal()
    await ctx.bot.send_message(chat_id=cid, text="🚀🔥 <b>𝐃 𝐌 𝐏 𝐋 𝐀 𝐘  𝐕𝐈𝐏  𝐒𝐄𝐒𝐒𝐈𝐎𝐍  𝐒𝐓𝐀𝐑𝐓𝐄𝐃!</b> 🔥🚀\n⚡ 15 Minutes • 1 Signal Every 60 Seconds", parse_mode="HTML")
    ctx.job_queue.run_repeating(tick, interval=60, first=1, data={"r": 0}, name="wt")

async def tick(ctx: ContextTypes.DEFAULT_TYPE):
    if get_s("auto") != "on":
        ctx.job.schedule_removal()
        return
    ctx.job.data["r"] += 1
    r = ctx.job.data["r"]
    await post_sig(ctx, rnd=r)
    if r >= 15:
        ctx.job.schedule_removal()
        w, l, _, rt = tally()
        await ctx.bot.send_message(chat_id=get_s("chat_id") or CHAT_ID, text=f"🏁👑 <b>𝐃 𝐌 𝐏 𝐋 𝐀 𝐘  𝐒𝐄𝐒𝐒𝐈𝐎𝐍  𝐂𝐎𝐌𝐏𝐋𝐄𝐓𝐄𝐃!</b> 👑🏁\n━━━━━━━━━━━━━━━━━━━━\n📊 <b>Session Tally :</b> ✅ <b>{w}W</b>  |  ❌ <b>{l}L</b>  (<b>{rt:.1f}%</b>)\n⏰ Next Live Hours: 4, 6, 8, 10 PM IST{promo()}", parse_mode="HTML", disable_web_page_preview=True)

async def start(u: Update, c: ContextTypes.DEFAULT_TYPE):
    await u.message.reply_text("👑 DMPLAY VIP Wingo Bot\n/predict - post 1 VIP signal\n/autoon - start 4, 6, 8, 10 PM IST sessions\n/autooff - stop sessions\n/testsession - run 15-min session now\n/result ID WIN|LOSS - post result + tally + sticker\n/setsticker WIN|LOSS|BIG|SMALL - save stickers\n/stats - view tally\n/resetstats - reset tally")

async def predict(u: Update, c: ContextTypes.DEFAULT_TYPE):
    if not is_adm(u): return
    cid = get_s("chat_id") or CHAT_ID
    await post_sig(c, dest=cid)
    await u.message.reply_text(f"✅ VIP signal posted to {cid}")

async def autoon(u: Update, c: ContextTypes.DEFAULT_TYPE):
    if not is_adm(u): return
    set_s("auto", "on")
    sched(c.job_queue)
    await u.message.reply_text("✅ Scheduled 15-min sessions at 4 PM, 6 PM, 8 PM, and 10 PM IST.")

async def autooff(u: Update, c: ContextTypes.DEFAULT_TYPE):
    if not is_adm(u): return
    set_s("auto", "off")
    for n in ("ws", "wt"):
        for j in c.job_queue.get_jobs_by_name(n): j.schedule_removal()
    await u.message.reply_text("🛑 Sessions stopped.")

async def testsession(u: Update, c: ContextTypes.DEFAULT_TYPE):
    if not is_adm(u): return
    set_s("auto", "on")
    sched(c.job_queue)
    await start_sess(c)
    await u.message.reply_text("▶️ 15-min session started now!")

async def result(u: Update, c: ContextTypes.DEFAULT_TYPE):
    if not is_adm(u) or len(c.args) != 2 or c.args[1].upper() not in {"WIN", "LOSS"}: return
    sid, st = int(c.args[0]), c.args[1].upper()
    with db() as con:
        row = con.execute("SELECT prediction FROM signals WHERE id=?", (sid,)).fetchone()
        if not row:
            await u.message.reply_text("Period ID not found.")
            return
        pred = row["prediction"]
        con.execute("UPDATE signals SET status=? WHERE id=?", (st, sid))
        con.commit()
    w, l, _, rt = tally()
    cid = get_s("chat_id") or CHAT_ID
    if st == "WIN":
        bn = f"👑🏆 <b>𝐃 𝐌 𝐏 𝐋 𝐀 𝐘  𝐕𝐈𝐏  𝐑𝐄𝐒𝐔𝐋𝐓</b> 🏆👑\n━━━━━━━━━━━━━━━━━━━━\n🔥 <b>Period :</b> <code>#{sid}</code> ({pred})\n✅💰 <b>STATUS : WIN!!</b> 💰✅\n📊 <b>Tally :</b> ✅ <b>{w}W</b>  |  ❌ <b>{l}L</b>  (<b>{rt:.1f}%</b>){promo()}"
        stk, fb = get_s("win_stk"), "🎉🏆💰"
    else:
        bn = f"👑💔 <b>𝐃 𝐌 𝐏 𝐋 𝐀 𝐘  𝐕𝐈𝐏  𝐑𝐄𝐒𝐔𝐋𝐓</b> 💔👑\n━━━━━━━━━━━━━━━━━━━━\n🔥 <b>Period :</b> <code>#{sid}</code> ({pred})\n❌🛡️ <b>STATUS : LOSS — Bounce Back!</b>\n📊 <b>Tally :</b> ✅ <b>{w}W</b>  |  ❌ <b>{l}L</b>  (<b>{rt:.1f}%</b>){promo()}"
        stk, fb = get_s("loss_stk"), "😔💔"
    await c.bot.send_message(chat_id=cid, text=bn, parse_mode="HTML", disable_web_page_preview=True)
    await (c.bot.send_sticker(chat_id=cid, sticker=stk) if stk else c.bot.send_message(chat_id=cid, text=fb))
    await u.message.reply_text(f"Posted #{sid} {st} ({w}W - {l}L)")

async def stats(u: Update, c: ContextTypes.DEFAULT_TYPE):
    w, l, p, rt = tally()
    await u.message.reply_text(f"📊 <b>Tally :</b> ✅ <b>{w}W</b> | ❌ <b>{l}L</b> | ⏳ {p} Pending | 📈 <b>{rt:.1f}%</b>", parse_mode="HTML")

async def resetstats(u: Update, c: ContextTypes.DEFAULT_TYPE):
    if not is_adm(u): return
    with db() as con:
        con.execute("DELETE FROM signals")
        con.commit()
    await u.message.reply_text("🔄 Tally reset to 0.")

async def setsticker(u: Update, c: ContextTypes.DEFAULT_TYPE):
    if not is_adm(u) or len(c.args) != 1 or c.args[0].upper() not in {"WIN", "LOSS", "BIG", "SMALL"}: return
    set_s("wait_stk", c.args[0].upper())
    await u.message.reply_text(f"Send your {c.args[0].upper()} sticker now!")

async def savesticker(u: Update, c: ContextTypes.DEFAULT_TYPE):
    if not is_adm(u) or not u.message or not u.message.sticker: return
    p = get_s("wait_stk")
    if p in {"WIN", "LOSS", "BIG", "SMALL"}:
        set_s({"WIN": "win_stk", "LOSS": "loss_stk", "BIG": "big_stk", "SMALL": "small_stk"}[p], u.message.sticker.file_id)
        set_s("wait_stk", "")
        await u.message.reply_text(f"✅ Saved {p} sticker!")

async def setchat(u: Update, c: ContextTypes.DEFAULT_TYPE):
    if not is_adm(u) or not c.args: return
    set_s("chat_id", c.args[0].strip())
    await u.message.reply_text(f"Channel set to {c.args[0].strip()}")

async def init(app: Application):
    if get_s("auto") == "on": sched(app.job_queue)

def main():
    db().close()
    app = Application.builder().token(TOKEN).post_init(init).build()
    for cmd, fn in [("start", start), ("help", start), ("predict", predict), ("autoon", autoon), ("autooff", autooff), ("testsession", testsession), ("result", result), ("stats", stats), ("resetstats", resetstats), ("setsticker", setsticker), ("setchat", setchat)]:
        app.add_handler(CommandHandler(cmd, fn))
    app.add_handler(MessageHandler(filters.Sticker.ALL, savesticker))
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
