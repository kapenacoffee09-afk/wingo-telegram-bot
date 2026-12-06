# Telegram 1-Minute Wingo Bot

This starter project provides a Telegram bot with scheduled demo signals, admin controls, SQLite history, and manually recorded outcomes.

## Important limitation
The included signal generator is intentionally random. It does **not** predict Wingo outcomes, access a game's private result feed, or guarantee wins. Do not market its output as proven or guaranteed. Use only a legitimate, authorized results API if you later add automatic result verification.

## 1. Install
Python 3.10+ is recommended.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
```

## 2. Configure
Copy `.env.example` to `.env` and fill in:
- `BOT_TOKEN`: token from BotFather. Keep it secret.
- `ADMIN_IDS`: your numeric Telegram user ID (not your @username). Multiple IDs can be comma-separated.
- `CHAT_ID`: optional. You can leave it blank and configure the destination by running `/setchat` inside the target group.

The bot automatically loads the `.env` file.

## 3. Run
```bash
python bot.py
```
Open your bot in Telegram and send `/start`.

## 4. Configure group/channel posting
1. Add the bot to your group. In a channel, make it an administrator with permission to post.
2. In the target group/channel, run `/setchat` from an account listed in `ADMIN_IDS`.
3. Run `/autoon` in a private chat with the bot or in the group. It will post every 60 seconds.
4. Run `/autooff` to stop.

For a channel, Telegram may not deliver commands from regular members; configure `/setchat` in a group first or provide the channel ID via `CHAT_ID` in `.env`.

## Commands
- `/predict` — create one demo signal
- `/stats` — show recorded totals and manually recorded win rate
- `/history` — latest 10 signals
- `/setchat` — admin: set current chat as destination
- `/autoon` — admin: start 60-second posts
- `/autooff` — admin: stop posts
- `/result SIGNAL_ID WIN|LOSS|VOID` — admin: record an outcome
- `/announce message` — admin: post a message to the configured destination

## Security
Never share your BotFather token in a public group, screenshot, or chat. If it is exposed, revoke it with BotFather and use a new token. Do not commit `.env` or `wingo.db` to a public repository.
