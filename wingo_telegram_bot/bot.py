import os, random, sqlite3, logging
from dotenv import load_dotenv
load_dotenv()
from datetime import datetime, timezone, time
from zoneinfo import ZoneInfo
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

TOKEN = os.getenv("BOT_TOKEN", "").strip()
DB_PATH = os.getenv("DB_PATH", "wingo.db")
ADMIN_IDS = {int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()}
DEFAULT_CHAT_ID = os.getenv("CHAT_ID", "-1001584546388").strip()
IST_TZ = ZoneInfo("Asia/Kolkata")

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
    con.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('win_sticker','')")
    con.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('loss_sticker','')")
    con.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('awaiting_sticker','')")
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

def get_tally():
    with db() as con:
        total = con.execute("SELECT COUNT(*) n FROM signals").fetchone()["n"]
        wins = con.execute("SELECT COUNT(*) n FROM signals WHERE status='WIN'").fetchone()["n"]
        losses = con.execute("SELECT COUNT(*) n FROM signals WHERE status='LOSS'").fetchone()["n"]
        pending = con.execute("SELECT COUNT(*) n FROM signals WHERE status='PENDING'").fetchone()["n"]
    decided = wins + losses
    rate = (wins / decided * 100) if decided else 0.0
    return total, wins, losses, pending, rate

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

async def send_signal(context, chat_id=None, round_num=None, total_rounds=15):
    destination = str(chat_id or setting("chat_id") or DEFAULT_CHAT_ID).strip()
    if not destination:
        return False
    pred = make_prediction()
    sid = save_signal(pred)
    now_ist = datetime.now(IST_TZ).strftime('%I:%M:%S %p IST')
    round_line = f"🔄 Round: <b>{round_num}/{total_rounds}</b>\n" if round_num else ""
    msg = (f"🎯 <b>1-MINUTE WINGO SIGNAL</b>\n"
           f"━━━━━━━━━━━━━━\n"
           f"{round_line}"
           f"🆔 Signal: <code>#{sid}</code>\n"
           f"📊 Pick: <b>{pred}</b>\n"
           f"⏱️ Time: {now_ist}")
    await context.bot.send_message(chat_id=destination, text=msg, parse_mode="HTML")
    return True

def schedule_daily_sessions(job_queue):
    for name in ("wingo_session_start", "wingo_session_tick"):
        for job in job_queue.get_jobs_by_name(name):
            job.schedule_removal()

    session_hours = [16, 18, 20, 22]  # 4 PM, 6 PM, 8 PM, 10 PM IST
    for hr in session_hours:
        t = time(hour=hr, minute=0, tzinfo=IST_TZ)
        job_queue.run_daily(start_15min_session, time=t, name="wingo_session_start")

async def start_15min_session(context: ContextTypes.DEFAULT_TYPE):
    if setting("auto") != "on":
        return
    dest = setting("chat_id") or DEFAULT_CHAT_ID
    if not dest:
        return

    for job in context.job_queue.get_jobs_by_name("wingo_session_tick"):
        job.schedule_removal()

    try:
        await context.bot.send_message(
            chat_id=dest,
            text="🚀 <b>15-MINUTE WINGO SESSION STARTED!</b>\n1 signal every 60 seconds (15 rounds total).",
            parse_mode="HTML"
        )
    except Exception:
        log.exception("Failed to send session start banner")

    context.job_queue.run_repeating(
        session_tick_job,
        interval=60,
        first=1,
        data={"round": 0, "max_rounds": 15},
        name="wingo_session_tick"
    )

async def session_tick_job(context: ContextTypes.DEFAULT_TYPE):
    if setting("auto") != "on":
        context.job.schedule_removal()
        return

    job_data = context.job.data
    job_data["round"] += 1
    current_round = job_data["round"]
    max_rounds = job_data["max_rounds"]

    try:
        await send_signal(context, round_num=current_round, total_rounds=max_rounds)
    except Exception:
        log.exception("Scheduled signal failed")

    if current_round >= max_rounds:
        context.job.schedule_removal()
        dest = setting("chat_id") or DEFAULT_CHAT_ID
        if dest:
            _, wins, losses, _, rate = get_tally()
            try:
                await context.bot.send_message(
                    chat_id=dest,
                    text=(
                        "🏁 <b>15-MINUTE SESSION COMPLETED!</b>\n"
                        "━━━━━━━━━━━━━━\n"
                        f"📊 <b>Current Tally:</b>\n"
                        f"✅ Wins: <b>{wins}</b>  |  ❌ Losses: <b>{losses}</b>\n"
                        f"📈 Win Rate: <b>{rate:.1f}%</b>\n"
                        "━━━━━━━━━━━━━━\n"
                        "See you at the next scheduled hour (4 PM, 6 PM, 8 PM, 10 PM IST)."
                    ),
                    parse_mode="HTML"
                )
            except Exception:
                log.exception("Failed to send session end banner")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Welcome to the 1-Minute Wingo bot.\n\n"
        "Commands:\n"
        "/predict - generate 1 signal\n"
        "/stats - signal record summary\n"
        "/history - recent signals\n"
        "/help - command guide"
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = ("/predict — generate 1 signal\n"
            "/stats — show recorded signal tally\n"
            "/history — show latest 10 signals\n"
            "/setchat [CHAT_ID] — admin: set posting destination\n"
            "/autoon — admin: enable 15-min sessions at 4, 6, 8, 10 PM IST\n"
            "/autooff — admin: stop all scheduled sessions\n"
            "/testsession — admin: run a 15-min session right now\n"
            "/result SIGNAL_ID WIN|LOSS|VOID — admin: record outcome + post tally & sticker\n"
            "/setsticker WIN|LOSS — admin: customize win/loss stickers\n"
            "/resetstats — admin: reset win/loss tally to 0\n"
            "/announce TEXT — admin: send a message to channel")
    await update.message.reply_text(text)

async def predict(update: Update, context: ContextTypes.DEFAULT_TYPE):
    pred = make_prediction()
    sid = save_signal(pred)
    now_ist = datetime.now(IST_TZ).strftime('%I:%M:%S %p IST')
    msg = (f"🎯 <b>1-MINUTE WINGO SIGNAL</b>\n"
           f"━━━━━━━━━━━━━━\n"
           f"🆔 Signal: <code>#{sid}</code>\n"
           f"📊 Pick: <b>{pred}</b>\n"
           f"⏱️ Time: {now_ist}")
    await update.message.reply_text(msg, parse_mode="HTML")

async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    total, wins, losses, pending, rate = get_tally()
    await update.message.reply_text(
        f"📊 <b>WINGO SIGNAL TALLY</b>\n"
        f"━━━━━━━━━━━━━━\n"
        f"✅ Wins: <b>{wins}</b>\n"
        f"❌ Losses: <b>{losses}</b>\n"
        f"⏳ Pending: <b>{pending}</b>\n"
        f"🎯 Total Signals: <b>{total}</b>\n"
        f"📈 Win Rate: <b>{rate:.1f}%</b>",
        parse_mode="HTML"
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
    schedule_daily_sessions(context.job_queue)
    await update.message.reply_text(
        f"✅ Daily 15-minute sessions enabled for {chat_id}:\n"
        "• 4:00 PM – 4:15 PM IST\n"
        "• 6:00 PM – 6:15 PM IST\n"
        "• 8:00 PM – 8:15 PM IST\n"
