    schedule_daily_sessions(context.job_queue)
    await update.message.reply_text(
        f"✅ Daily 15-minute sessions enabled for {chat_id}:\n"
        "• 4:00 PM – 4:15 PM IST\n"
        "• 6:00 PM – 6:15 PM IST\n"
        "• 8:00 PM – 8:15 PM IST\n"
        "• 10:00 PM – 10:15 PM IST\n"
        "(15 signals per session, every 60 seconds)"
    )

async def auto_off(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        await update.message.reply_text("Admin only.")
        return
    set_setting("auto", "off")
    for name in ("wingo_session_start", "wingo_session_tick"):
        for job in context.job_queue.get_jobs_by_name(name):
            job.schedule_removal()
    await update.message.reply_text("🛑 All scheduled and active sessions stopped.")

async def test_session(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        await update.message.reply_text("Admin only.")
        return
    set_setting("auto", "on")
    schedule_daily_sessions(context.job_queue)
    await start_15min_session(context)
    await update.message.reply_text("▶️ Started a 15-minute session in your channel right now!")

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
        row = con.execute("SELECT prediction FROM signals WHERE id=?", (sid,)).fetchone()
        if not row:
            await update.message.reply_text("Signal ID not found.")
            return
        pred = row["prediction"]
        con.execute("UPDATE signals SET status=? WHERE id=?", (status, sid))
        con.commit()

    _, wins, losses, _, rate = get_tally()
    tally_block = (
        f"\n━━━━━━━━━━━━━━\n"
        f"📊 <b>Tally:</b> ✅ <b>{wins}W</b>  |  ❌ <b>{losses}L</b>  ({rate:.1f}%)"
    )

    dest = setting("chat_id") or DEFAULT_CHAT_ID
    if dest and status in {"WIN", "LOSS"}:
        try:
            if status == "WIN":
                banner = (f"🏆✅ <b>SIGNAL #{sid} — WIN!</b> ✅🏆\n"
                          f"📊 Pick: <b>{pred}</b>\n"
                          f"🎉 Congratulations to everyone who played!"
                          f"{tally_block}")
                sticker_id = setting("win_sticker")
                fallback_emoji = "🎉🏆"
            else:
                banner = (f"💔❌ <b>SIGNAL #{sid} — LOSS</b> ❌💔\n"
                          f"📊 Pick: <b>{pred}</b>\n"
                          f"🛡️ Manage your risk — we bounce back next round!"
                          f"{tally_block}")
                sticker_id = setting("loss_sticker")
                fallback_emoji = "😔💔"

            await context.bot.send_message(chat_id=dest, text=banner, parse_mode="HTML")
            if sticker_id:
                await context.bot.send_sticker(chat_id=dest, sticker=sticker_id)
            else:
                await context.bot.send_message(chat_id=dest, text=fallback_emoji)
        except Exception:
            log.exception("Failed to send result announcement/sticker to channel")

    await update.message.reply_text(
        f"Signal #{sid} marked as {status}.\n"
        f"Current Tally: {wins}W - {losses}L ({rate:.1f}%)"
    )

async def reset_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        await update.message.reply_text("Admin only.")
        return
    with db() as con:
        con.execute("DELETE FROM signals")
        con.execute("DELETE FROM sqlite_sequence WHERE name='signals'")
        con.commit()
    await update.message.reply_text("🔄 All signal records and win/loss tallies have been reset to 0.")

async def set_sticker_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        await update.message.reply_text("Admin only.")
        return
    if len(context.args) != 1 or context.args[0].upper() not in {"WIN", "LOSS"}:
        await update.message.reply_text("Usage: /setsticker WIN or /setsticker LOSS")
        return
    kind = context.args[0].upper()
    set_setting("awaiting_sticker", kind)
    await update.message.reply_text(f"Send me any Telegram sticker now to save it as your {kind} sticker!")

async def save_sticker_msg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update) or not update.message or not update.message.sticker:
        return
    pending = setting("awaiting_sticker")
    if pending not in {"WIN", "LOSS"}:
        return
    file_id = update.message.sticker.file_id
    key = "win_sticker" if pending == "WIN" else "loss_sticker"
    set_setting(key, file_id)
    set_setting("awaiting_sticker", "")
    await update.message.reply_text(f"✅ Saved! That sticker will now post automatically in your channel on every {pending}.")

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

async def post_init(application: Application):
    if setting("auto") == "on":
        schedule_daily_sessions(application.job_queue)
        log.info("Restored daily IST sessions on startup.")

def main():
    if not TOKEN:
        raise SystemExit("Missing BOT_TOKEN. Add it to your .env file.")
    db().close()
    app = Application.builder().token(TOKEN).post_init(post_init).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("predict", predict))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("history", history))
    app.add_handler(CommandHandler("setchat", setchat))
    app.add_handler(CommandHandler("autoon", auto_on))
    app.add_handler(CommandHandler("autooff", auto_off))
    app.add_handler(CommandHandler("testsession", test_session))
    app.add_handler(CommandHandler("result", result))
    app.add_handler(CommandHandler("resetstats", reset_stats))
    app.add_handler(CommandHandler("setsticker", set_sticker_cmd))
    app.add_handler(CommandHandler("announce", announce))
    app.add_handler(MessageHandler(filters.Sticker.ALL, save_sticker_msg))
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
