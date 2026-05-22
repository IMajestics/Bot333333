from flask import Flask, render_template, request, jsonify
import sqlite3
import re
import os
import threading
import discord
from discord.ext import commands

# ─────────────────────────────────────────────
# FLASK
# ─────────────────────────────────────────────

app = Flask(__name__)

DB_PATH = "users.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            username TEXT,
            added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()


def user_exists(user_id: int) -> bool:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("SELECT 1 FROM users WHERE id = ?", (user_id,))
    result = c.fetchone()

    conn.close()

    return result is not None


def add_user(user_id: int, username: str = None):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute(
        "INSERT OR IGNORE INTO users (id, username) VALUES (?, ?)",
        (user_id, username)
    )

    conn.commit()
    conn.close()


def get_user_count() -> int:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("SELECT COUNT(*) FROM users")
    count = c.fetchone()[0]

    conn.close()

    return count


def extract_ids(text: str):
    return [int(m) for m in re.findall(r"\b\d{17,19}\b", text)]


@app.route("/", methods=["GET", "POST"])
def index():
    result = None

    if request.method == "POST":
        text = request.form.get("ids")

        ids_found = extract_ids(text)

        if not ids_found:
            result = {
                "status": "error",
                "message": "ID не найдены"
            }
        else:
            new_ids = []
            existing_ids = []

            for uid in ids_found:
                if user_exists(uid):
                    existing_ids.append(uid)
                else:
                    add_user(uid)
                    new_ids.append(uid)

            result = {
                "status": "success",
                "new_ids": new_ids,
                "existing_ids": existing_ids
            }

    return render_template(
        "index.html",
        result=result,
        total_users=get_user_count()
    )


@app.route("/api/stats")
def stats():
    return jsonify({
        "total_users": get_user_count()
    })


# ─────────────────────────────────────────────
# DISCORD BOT
# ─────────────────────────────────────────────

TOKEN = os.environ.get("DISCORD_TOKEN")

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
    print(f"Bot started: {bot.user}")


@bot.event
async def on_message(message):
    if message.author.bot:
        return

    ids_found = extract_ids(message.content)

    if ids_found:
        new_ids = []
        existing_ids = []

        for uid in ids_found:
            if user_exists(uid):
                existing_ids.append(uid)
            else:
                add_user(uid)
                new_ids.append(uid)

        if new_ids:
            await message.add_reaction("✅")

        if existing_ids:
            await message.add_reaction("❌")

    await bot.process_commands(message)


@bot.command()
async def stats(ctx):
    await ctx.send(f"Всего ID в базе: {get_user_count()}")


def run_bot():
    if TOKEN:
        bot.run(TOKEN)
    else:
        print("DISCORD_TOKEN not found")


# ─────────────────────────────────────────────
# START
# ─────────────────────────────────────────────

init_db()

threading.Thread(target=run_bot).start()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
