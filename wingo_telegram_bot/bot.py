import os, random, sqlite3, logging
from dotenv import load_dotenv
load_dotenv()
from datetime import datetime, timezone, time
from zoneinfo import ZoneInfo
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

TOKEN = os.getenv("BOT_TOKEN", "").strip()
DB_PATH = os.getenv("DB_PATH", "wingo.db")
ADMIN_IDS = {int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()}
DEFAULT_CHAT_ID = os.getenv("CHAT_ID", "-1001584546388").strip()
PH_TZ = ZoneInfo("Asia/Manila")

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("wingo-bot")

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("""CREATE TABLE IF NOT EXISTS signals(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL,
        prediction TEXT NOT NULL,
        result TEXT,
        status TEXT NOT NULL DEFAULT 'PENDING'
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS settings(
        key TEXT PRIMARY KEY, value TEXT NOT NULL
    )""")
    con.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('auto','off')")
    con.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('chat_id',?)", (DEFAULT_CHAT_ID,))
    con.commit()
    return con

def setting(key):
    with db() as con:
        row = con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else ""

def set_setting(key, value):
    with db() as con:
        con.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))
        con.commit()

def is_admin(update):
    return update.effective_user and update.effective_user.id in ADMIN_IDS

def make_prediction():
    size = random.choice(["BIG", "SMALL"])
    color = random.choice(["RED", "GREEN", "VIOLET"])
    number = random.randint(0, 9)
    return f"{size} | {color} | {number}"

def save_signal(pred):
    with db() as con:
        cur = con.execute("INSERT INTO signals(created_at,prediction) VALUES(?,?)",
                          (datetime.now(timezone.utc).isoformat(), pred))
        con.commit()
        return cur.lastrowid

async def send_signal(context, chat_id=None):
    destination = str(chat_id or setting("chat_id") or DEFAULT_CHAT_ID).strip()
    if not destination:
        return False
    pred = make_prediction()
    sid = save_signal(pred)
    now_ph = datetime.now(PH_TZ).strftime('%H:%M:%S')
    msg = (f"🎯 <b>1-MINUTE WINGO SIGNAL</b>\n"
           f"━━━━━━━━━━━━━━\n"
           f"🆔 Signal: <code>#{sid}</code>\n"
           f"📊 Pick: <b>{pred}</b>\n"
           f"⏱️ Generated: {now_ph}")
    await context.bot.send_message(chat_id=destination, text=msg, parse_mode="HTML")
    return True

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Welcome to the 1-Minute Wingo bot.\n\n"
        "Commands:\n/predict - generate a signal\n/stats - signal record summary\n/history - recent signals\n/help - command guide"
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = ("/predict — generate a signal\n"
            "/stats — show recorded signal counts\n"
            "/history — show latest 10 signals\n"
            "/setchat [CHAT_ID] — admin: set posting destination\n"
            "/autoon — admin: schedule daily posts (4 PM, 6 PM, 8 PM)\n"
            "/autooff — admin: stop scheduled posts\n"
            "/result SIGNAL_ID WIN|LOSS|VOID — admin: record outcome\n"
            "/announce TEXT — admin: send a message to configured destination")
    await update.message.reply_text(text)

async def predict(update: Update, context: ContextTypes.DEFAULT_TYPE):
    pred = make_prediction()
    sid = save_signal(pred)
    await update.message.reply_text(f"🎯 Signal #{sid}: {pred}")

async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    with db() as con:
        total = con.execute("SELECT COUNT(*) n FROM signals").fetchone()["n"]
        wins = con.execute("SELECT COUNT(*) n FROM signals WHERE status='WIN'").fetchone()["n"]
        losses = con.execute("SELECT COUNT(*) n FROM signals WHERE status='LOSS'").fetchone()["n"]
        pending = con.execute("SELECT COUNT(*) n FROM signals WHERE status='PENDING'").fetchone()["n"]
    decided = wins + losses
    rate = (wins / decided * 100) if decided else 0
    await update.message.reply_text(
        f"📈 Signal records\nTotal: {total}\nWins: {wins}\nLosses: {losses}\nPending: {pending}\n"
        f"Recorded win rate: {rate:.1f}%\n(Only manually recorded outcomes are counted.)"
    )

async def history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    with db() as con:
        rows = con.execute("SELECT id,created_at,prediction,status FROM signals ORDER BY id DESC LIMIT 10").fetchall()
    if not rows:
        await update.message.reply_text("No signals recorded yet.")
        return
    lines = [f"#{r['id']} | {r['prediction']} | {r['status']}" for r in rows]
    await update.message.reply_text("Recent signals:\n" + "\n".join(lines))

async def setchat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        await update.message.reply_text("Admin only.")
        return
    target = context.args[0].strip() if context.args else str(update.effective_chat.id)
    set_setting("chat_id", target)
    await update.message.reply_text(f"Posting destination set to: {target}")

async def auto_on(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        await update.message.reply_text("Admin only.")
        return
    chat_id = setting("chat_id") or DEFAULT_CHAT_ID
    if not chat_id:
        await update.message.reply_text("First set your channel ID with /setchat -100xxxxxxxxxx")
        return
    set_setting("auto", "on")
    for job in context.job_queue.get_jobs_by_name("wingo_scheduled"):
        job.schedule_removal()

    target_times = [
        time(hour=16, minute=0, tzinfo=PH_TZ),  # 4:00 PM PH
        time(hour=18, minute=0, tzinfo=PH_TZ),  # 6:00 PM PH
        time(hour=20, minute=0, tzinfo=PH_TZ),  # 8:00 PM PH
    ]
    for t in target_times:
        context.job_queue.run_daily(auto_job, time=t, name="wingo_scheduled")

    await update.message.reply_text(
        f"Daily scheduled signals enabled for {chat_id}:\n"
        "• 4:00 PM\n• 6:00 PM\n• 8:00 PM (PH Time)"
    )

async def auto_off(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        await update.message.reply_text("Admin only.")
        return
    set_setting("auto", "off")
    for job in context.job_queue.get_jobs_by_name("wingo_scheduled"):
        job.schedule_removal()
    await update.message.reply_text("Scheduled posting stopped.")

async def auto_job(context: ContextTypes.DEFAULT_TYPE):
    if setting("auto") != "on":
        return
    try:
        await send_signal(context)
    except Exception:
        log.exception("Scheduled post failed")

async def result(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        await update.message.reply_text("Admin only.")
        return
    if len(context.args) != 2 or context.args[1].upper() not in {"WIN", "LOSS", "VOID"}:
        await update.message.reply_text("Usage: /result SIGNAL_ID WIN|LOSS|VOID")
        return
    try:
        sid = int(context.args[0])
    except ValueError:
        await update.message.reply_text("Signal ID must be a number.")
        return
    status = context.args[1].upper()
    with db() as con:
        cur = con.execute("UPDATE signals SET status=? WHERE id=?", (status, sid))
        con.commit()
    await update.message.reply_text("Outcome updated." if cur.rowcount else "Signal ID not found.")

async def announce(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        await update.message.reply_text("Admin only.")
        return
    msg = " ".join(context.args).strip()
    if not msg:
        await update.message.reply_text("Usage: /announce your message")
        return
    dest = setting("chat_id") or DEFAULT_CHAT_ID
    if not dest:
        await update.message.reply_text("No destination configured. Run /setchat -100xxxxxxxxxx")
        return
    await context.bot.send_message(chat_id=dest, text=msg)
    await update.message.reply_text("Message sent.")

def main():
    if not TOKEN:
        raise SystemExit("Missing BOT_TOKEN. Add it to your .env file.")
    db().close()
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("predict", predict))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("history", history))
    app.add_handler(CommandHandler("setchat", setchat))
    app.add_handler(CommandHandler("autoon", auto_on))
    app.add_handler(CommandHandler("autooff", auto_off))
    app.add_handler(CommandHandler("result", result))
    app.add_handler(CommandHandler("announce", announce))
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
