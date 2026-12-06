import os, random, sqlite3, logging
from dotenv import load_dotenv
load_dotenv()
from datetime import datetime, timezone, timedelta, time
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

TOKEN = os.getenv("BOT_TOKEN", "").strip()
DB_PATH = os.getenv("DB_PATH", "wingo.db")
ADMIN_IDS = {int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()}
DEFAULT_CHAT_ID = os.getenv("CHAT_ID", "-1001584546388").strip()
IST_TZ = timezone(timedelta(hours=5, minutes=30))
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("wingo-bot")

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE IF NOT EXISTS signals(id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, prediction TEXT NOT NULL, result TEXT, status TEXT NOT NULL DEFAULT 'PENDING')")
    con.execute("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    for k, v in [("auto", "off"), ("chat_id", DEFAULT_CHAT_ID), ("win_sticker", ""), ("loss_sticker", ""), ("awaiting_sticker", "")]:
        con.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))
    con.commit()
    return con

def setting(key):
    with db() as con:
        r = con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return r["value"] if r else ""

def set_setting(key, val):
    with db() as con:
        con.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(val)))
        con.commit()

def get_tally():
    with db() as con:
        tot = con.execute("SELECT COUNT(*) n FROM signals").fetchone()["n"]
        w = con.execute("SELECT COUNT(*) n FROM signals WHERE status='WIN'").fetchone()["n"]
        l = con.execute("SELECT COUNT(*) n FROM signals WHERE status='LOSS'").fetchone()["n"]
        p = con.execute("SELECT COUNT(*) n FROM signals WHERE status='PENDING'").fetchone()["n"]
    d = w + l
    return tot, w, l, p, (w / d * 100) if d else 0.0

def is_admin(u):
    return u.effective_user and u.effective_user.id in ADMIN_IDS

def make_pred():
    return f"{random.choice(['BIG', 'SMALL'])} | {random.choice(['RED', 'GREEN', 'VIOLET'])} | {random.randint(0, 9)}"

def save_sig(pred):
    with db() as con:
        cur = con.execute("INSERT INTO signals(created_at,prediction) VALUES(?,?)", (datetime.now(timezone.utc).isoformat(), pred))
        con.commit()
        return cur.lastrowid

async def send_sig(ctx, chat_id=None, rnd=None, tot=15):
    dest = str(chat_id or setting("chat_id") or DEFAULT_CHAT_ID).strip()
    if not dest: return False
    pred = make_pred()
    sid = save_sig(pred)
    t_ist = datetime.now(IST_TZ).strftime('%I:%M:%S %p IST')
    rl = f"🔄 Round: <b>{rnd}/{tot}</b>\n" if rnd else ""
    msg = f"🎯 <b>1-MINUTE WINGO SIGNAL</b>\n━━━━━━━━━━━━━━\n{rl}🆔 Signal: <code>#{sid}</code>\n📊 Pick: <b>{pred}</b>\n⏱️ Time: {t_ist}"
    await ctx.bot.send_message(chat_id=dest, text=msg, parse_mode="HTML")
    return True

def sched_sessions(jq):
    for n in ("w_start", "w_tick"):
        for j in jq.get_jobs_by_name(n): j.schedule_removal()
    for hr in (16, 18, 20, 22):
        jq.run_daily(start_sess, time=time(hour=hr, minute=0, tzinfo=IST_TZ), name="w_start")

async def start_sess(ctx: ContextTypes.DEFAULT_TYPE):
    if setting("auto") != "on": return
    dest = setting("chat_id") or DEFAULT_CHAT_ID
    if not dest: return
    for j in ctx.job_queue.get_jobs_by_name("w_tick"): j.schedule_removal()
    try:
        await ctx.bot.send_message(chat_id=dest, text="🚀 <b>15-MINUTE WINGO SESSION STARTED!</b>\n1 signal every 60 seconds (15 rounds total).", parse_mode="HTML")
    except Exception:
        log.exception("Start err")
    ctx.job_queue.run_repeating(tick_job, interval=60, first=1, data={"r": 0, "m": 15}, name="w_tick")

async def tick_job(ctx: ContextTypes.DEFAULT_TYPE):
    if setting("auto") != "on":
        ctx.job.schedule_removal()
        return
    ctx.job.data["r"] += 1
    r, m = ctx.job.data["r"], ctx.job.data["m"]
    try:
        await send_sig(ctx, rnd=r, tot=m)
    except Exception:
        log.exception("Tick err")
    if r >= m:
        ctx.job.schedule_removal()
        dest = setting("chat_id") or DEFAULT_CHAT_ID
        if dest:
            _, w, l, _, rt = get_tally()
            try:
                await ctx.bot.send_message(chat_id=dest, text=f"🏁 <b>15-MINUTE SESSION COMPLETED!</b>\n━━━━━━━━━━━━━━\n📊 <b>Tally:</b> ✅ <b>{w}W</b> | ❌ <b>{l}L</b> ({rt:.1f}%)\nSee you next hour (4, 6, 8, 10 PM IST).", parse_mode="HTML")
            except Exception:
                log.exception("End err")

async def start(u: Update, c: ContextTypes.DEFAULT_TYPE):
    await u.message.reply_text("Welcome to 1-Minute Wingo Bot.\n\n/predict - post 1 signal to channel\n/stats - win/loss tally\n/history - recent signals\n/help - admin commands")

async def help_cmd(u: Update, c: ContextTypes.DEFAULT_TYPE):
    await u.message.reply_text("/predict — post 1 signal to channel\n/stats — win/loss tally\n/history — last 10 signals\n/setchat [ID] — set channel\n/autoon — start 4, 6, 8, 10 PM IST sessions\n/autooff — stop sessions\n/testsession — run 15-min session now\n/result ID WIN|LOSS|VOID — post result + tally + sticker\n/setsticker WIN|LOSS — set custom sticker\n/resetstats — reset tally to 0\n/announce TEXT — post message to channel")

async def predict(u: Update, c: ContextTypes.DEFAULT_TYPE):
    dest = setting("chat_id") or DEFAULT_CHAT_ID
    if dest and is_admin(u):
        await send_sig(c, chat_id=dest)
        await u.message.reply_text(f"✅ Single signal posted to channel ({dest})!")
    else:
        pred = make_pred()
        sid = save_sig(pred)
        await u.message.reply_text(f"🎯 <b>1-MINUTE WINGO SIGNAL</b>\n━━━━━━━━━━━━━━\n🆔 Signal: <code>#{sid}</code>\n📊 Pick: <b>{pred}</b>\n⏱️ Time: {datetime.now(IST_TZ).strftime('%I:%M:%S %p IST')}", parse_mode="HTML")

async def stats(u: Update, c: ContextTypes.DEFAULT_TYPE):
    tot, w, l, p, rt = get_tally()
    await u.message.reply_text(f"📊 <b>WINGO TALLY</b>\n━━━━━━━━━━━━━━\n✅ Wins: <b>{w}</b>\n❌ Losses: <b>{l}</b>\n⏳ Pending: <b>{p}</b>\n🎯 Total: <b>{tot}</b>\n📈 Win Rate: <b>{rt:.1f}%</b>", parse_mode="HTML")

async def history(u: Update, c: ContextTypes.DEFAULT_TYPE):
    with db() as con:
        rows = con.execute("SELECT id,prediction,status FROM signals ORDER BY id DESC LIMIT 10").fetchall()
    await u.message.reply_text("Recent signals:\n" + "\n".join(f"#{r['id']} | {r['prediction']} | {r['status']}" for r in rows) if rows else "No signals yet.")

async def setchat(u: Update, c: ContextTypes.DEFAULT_TYPE):
    if not is_admin(u): return
    t = c.args[0].strip() if c.args else str(u.effective_chat.id)
    set_setting("chat_id", t)
    await u.message.reply_text(f"Posting destination set to: {t}")

async def auto_on(u: Update, c: ContextTypes.DEFAULT_TYPE):
    if not is_admin(u): return
    cid = setting("chat_id") or DEFAULT_CHAT_ID
    set_setting("auto", "on")
    sched_sessions(c.job_queue)
    await u.message.reply_text(f"✅ Daily 15-min sessions enabled for {cid} at 4 PM, 6 PM, 8 PM, and 10 PM IST.")

async def auto_off(u: Update, c: ContextTypes.DEFAULT_TYPE):
    if not is_admin(u): return
    set_setting("auto", "off")
    for n in ("w_start", "w_tick"):
        for j in c.job_queue.get_jobs_by_name(n): j.schedule_removal()
    await u.message.reply_text("🛑 All sessions stopped.")

async def test_session(u: Update, c: ContextTypes.DEFAULT_TYPE):
    if not is_admin(u): return
    set_setting("auto", "on")
    sched_sessions(c.job_queue)
    await start_sess(c)
    await u.message.reply_text("▶️ Started a 15-min session in your channel now!")

async def result(u: Update, c: ContextTypes.DEFAULT_TYPE):
    if not is_admin(u): return
    if len(c.args) != 2 or c.args[1].upper() not in {"WIN", "LOSS", "VOID"}:
        await u.message.reply_text("Usage: /result SIGNAL_ID WIN|LOSS|VOID")
        return
    try: sid = int(c.args[0])
    except ValueError:
        await u.message.reply_text("Signal ID must be a number.")
        return
    st = c.args[1].upper()
    with db() as con:
        row = con.execute("SELECT prediction FROM signals WHERE id=?", (sid,)).fetchone()
        if not row:
            await u.message.reply_text("Signal ID not found.")
            return
        pred = row["prediction"]
        con.execute("UPDATE signals SET status=? WHERE id=?", (st, sid))
        con.commit()
    _, w, l, _, rt = get_tally()
    tl = f"\n━━━━━━━━━━━━━━\n📊 <b>Tally:</b> ✅ <b>{w}W</b>  |  ❌ <b>{l}L</b>  ({rt:.1f}%)"
    dest = setting("chat_id") or DEFAULT_CHAT_ID
    if dest and st in {"WIN", "LOSS"}:
        try:
            if st == "WIN":
                bn = f"🏆✅ <b>SIGNAL #{sid} — WIN!</b> ✅🏆\n📊 Pick: <b>{pred}</b>\n🎉 Congratulations!{tl}"
                stk, fb = setting("win_sticker"), "🎉🏆"
            else:
                bn = f"💔❌ <b>SIGNAL #{sid} — LOSS</b> ❌💔\n📊 Pick: <b>{pred}</b>\n🛡️ Bounce back next round!{tl}"
                stk, fb = setting("loss_sticker"), "😔💔"
            await c.bot.send_message(chat_id=dest, text=bn, parse_mode="HTML")
            await (c.bot.send_sticker(chat_id=dest, sticker=stk) if stk else c.bot.send_message(chat_id=dest, text=fb))
        except Exception:
            log.exception("Result err")
    await u.message.reply_text(f"Signal #{sid} marked {st}. Tally: {w}W - {l}L ({rt:.1f}%)")

async def reset_stats(u: Update, c: ContextTypes.DEFAULT_TYPE):
    if not is_admin(u): return
    with db() as con:
        con.execute("DELETE FROM signals")
        con.execute("DELETE FROM sqlite_sequence WHERE name='signals'")
        con.commit()
    await u.message.reply_text("🔄 Tally reset to 0.")

async def set_sticker_cmd(u: Update, c: ContextTypes.DEFAULT_TYPE):    if len(c.args) != 1 or c.args[0].upper() not in {"WIN", "LOSS"}:
        await u.message.reply_text("Usage: /setsticker WIN or /setsticker LOSS")
        return
    k = c.args[0].upper()
    set_setting("awaiting_sticker", k)
    await u.message.reply_text(f"Send any Telegram sticker now to save as your {k} sticker!")

async def save_sticker_msg(u: Update, c: ContextTypes.DEFAULT_TYPE):
    if not is_admin(u) or not u.message or not u.message.sticker: return
    p = setting("awaiting_sticker")
    if p not in {"WIN", "LOSS"}: return
    set_setting("win_sticker" if p == "WIN" else "loss_sticker", u.message.sticker.file_id)
    set_setting("awaiting_sticker", "")
    await u.message.reply_text(f"✅ Saved {p} sticker!")

async def announce(u: Update, c: ContextTypes.DEFAULT_TYPE):
    if not is_admin(u): return
    msg = " ".join(c.args).strip()
    if not msg: return
    dest = setting("chat_id") or DEFAULT_CHAT_ID
    if dest:
        await c.bot.send_message(chat_id=dest, text=msg)
        await u.message.reply_text("Message sent.")

async def post_init(app: Application):
    if setting("auto") == "on": sched_sessions(app.job_queue)

def main():
    if not TOKEN: raise SystemExit("Missing BOT_TOKEN")
    db().close()
    app = Application.builder().token(TOKEN).post_init(post_init).build()
    for cmd, fn in [("start", start), ("help", help_cmd), ("predict", predict), ("stats", stats), ("history", history), ("setchat", setchat), ("autoon", auto_on), ("autooff", auto_off), ("testsession", test_session), ("result", result), ("resetstats", reset_stats), ("setsticker", set_sticker_cmd), ("announce", announce)]:
        app.add_handler(CommandHandler(cmd, fn))
    app.add_handler(MessageHandler(filters.Sticker.ALL, save_sticker_msg))
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()

    if not is_admin(u): return
