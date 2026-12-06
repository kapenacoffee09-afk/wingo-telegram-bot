async def run_15min_session():
    await user_client.send_message(CHAT_ID, "🚀🔥 **𝐃 𝐌 𝐏 𝐋 𝐀 𝐘  𝐕𝐈𝐏  𝐒𝐄𝐒𝐒𝐈𝐎𝐍  𝐒𝐓𝐀𝐑𝐓𝐄𝐃!** 🔥🚀\n⚡ 15 Minutes • 1 Signal Every 60 Seconds")
    for r in range(1, 16):
        if get_s("auto") != "on": return
        await send_vip_sig(rnd=r)
        if r < 15: await asyncio.sleep(60)
    w, l, _, rt = tally()
    await user_client.send_message(CHAT_ID, f"🏁👑 **𝐃 𝐌 𝐏 𝐋 𝐀 𝐘  𝐒𝐄𝐒𝐒𝐈𝐎𝐍  𝐂𝐎𝐌𝐏𝐋𝐄𝐓𝐄𝐃!** 👑🏁\n📊 **Tally :** ✅ **{w}W** | ❌ **{l}L** (**{rt:.1f}%**)\n⏰ Next Live Hours: 4, 6, 8, 10 PM IST{promo()}", link_preview=False)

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

async def process_command(event):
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
        await user_client.send_message(CHAT_ID, bn, link_preview=False)
        stk = get_s(stk_k)
        if stk:
            saved = await user_client.get_messages("me", ids=int(stk))
            if saved and saved.media: await user_client.send_file(CHAT_ID, saved.media)
        else:
            await user_client.send_message(CHAT_ID, fb)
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
        await event.reply(f"Send your {parts[1].upper()} sticker now!")
    elif cmd == "/settemplate" and len(parts) == 2 and parts[1].upper() in {"BIG", "SMALL"}:
        set_s("wait_tpl", parts[1].upper())
        await event.reply(f"Send your {parts[1].upper()} message with animated Premium emojis now! Keep `{{period}}` and `{{time}}` as placeholders.")

async def process_media(event):
    if event.raw_text and event.raw_text.startswith("/"): return
    w_stk = get_s("wait_stk")
    if w_stk and event.sticker:
        copied = await user_client.send_file("me", event.media) if event.chat_id != (await user_client.get_me()).id else event
        set_s({"WIN": "win_stk", "LOSS": "loss_stk", "BIG": "big_stk", "SMALL": "small_stk"}[w_stk], str(copied.id))
        set_s("wait_stk", "")
        await event.reply(f"✅ Saved {w_stk} sticker!")
        return
    w_tpl = get_s("wait_tpl")
    if w_tpl and event.raw_text:
        copied = await user_client.send_message("me", event.raw_text, formatting_entities=event.entities) if event.chat_id != (await user_client.get_me()).id else event
        set_s("tpl_big" if w_tpl == "BIG" else "tpl_small", str(copied.id))
        set_s("wait_tpl", "")
        await event.reply(f"✅ Saved {w_tpl} animated Premium emoji template!")

@user_client.on(events.NewMessage(chats="me", pattern=r"^/"))
async def u_cmd(e): await process_command(e)

@user_client.on(events.NewMessage(chats="me"))
async def u_med(e): await process_media(e)

if bot_client:
    @bot_client.on(events.NewMessage(from_users=list(ADMIN_IDS), pattern=r"^/"))
    async def b_cmd(e): await process_command(e)

    @bot_client.on(events.NewMessage(from_users=list(ADMIN_IDS)))
    async def b_med(e): await process_media(e)

async def main():
    db().close()
    await user_client.start()
    if bot_client: await bot_client.start(bot_token=BOT_TOKEN)
    asyncio.create_task(scheduler_loop())
    await user_client.run_until_disconnected()

if __name__ == "__main__":
    asyncio.run(main())
