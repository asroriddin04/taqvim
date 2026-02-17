import asyncio
import logging
import sqlite3
import requests
from datetime import datetime
from aiogram import Bot, Dispatcher, types
from aiogram.types import Message, CallbackQuery
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

# ===== CONFIG =====
BOT_TOKEN = "8231959285:AAF6Jz9mC87yNoVaIvLbAv34pcm2ZuhpoNs"
ADMIN_ID = 7706048424
CHANNEL_ID = "@Ramazontaqvimi_2026_18"  # Majburiy kanal username yoki ID
# ==================

logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# ===== DATABASE =====
conn = sqlite3.connect("users.db")
cursor = conn.cursor()
cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    location TEXT
)
""")
conn.commit()


def add_user(user_id):
    cursor.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))
    conn.commit()


def set_location(user_id, location):
    cursor.execute("UPDATE users SET location=? WHERE user_id=?", (location, user_id))
    conn.commit()


def get_users():
    cursor.execute("SELECT user_id FROM users")
    return cursor.fetchall()


def user_count():
    cursor.execute("SELECT COUNT(*) FROM users")
    return cursor.fetchone()[0]


def remove_user(user_id):
    cursor.execute("DELETE FROM users WHERE user_id=?", (user_id,))
    conn.commit()


# ===== NAMOZ API =====
def get_prayer_times(city):
    today = datetime.now().strftime("%d-%m-%Y")
    url = f"http://api.aladhan.com/v1/timingsByCity?city={city}&country=Uzbekistan&method=2&date={today}"
    try:
        response = requests.get(url, timeout=10)
        data = response.json()
    except Exception:
        return None

    if data.get("code") != 200:
        return None

    timings = data["data"]["timings"]

    return f"""
📍 <b>{city}</b> uchun bugungi namoz vaqtlari:

🌅 Bomdod: {timings['Fajr']}
🌄 Quyosh: {timings['Sunrise']}
☀️ Peshin: {timings['Dhuhr']}
🌤 Asr: {timings['Asr']}
🌇 Shom: {timings['Maghrib']}
🌙 Xufton: {timings['Isha']}

🌙 Saharlik tugashi: {timings['Fajr']}
🌆 Iftorlik vaqti: {timings['Maghrib']}
"""


# ===== HANDLERS =====

@dp.message(Command("start"))
async def start_handler(message: Message):
    add_user(message.from_user.id)
    await message.answer("Assalomu alaykum 🕌\nJoy nomini yozing (masalan: Andijon)")


@dp.message(Command("admin"))
async def admin_panel(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("❌ Siz admin emassiz!")
        return

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Foydalanuvchilar soni", callback_data="admin_users")],
        [InlineKeyboardButton(text="📢 Broadcast yuborish", callback_data="admin_broadcast")],
        [InlineKeyboardButton(text="❌ Foydalanuvchini o‘chirish", callback_data="admin_remove_user")]
    ])
    await message.answer("⚙️ Admin panel:", reply_markup=keyboard)


@dp.callback_query()
async def admin_callbacks(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        await call.answer("❌ Siz admin emassiz!", show_alert=True)
        return

    if call.data == "admin_users":
        await call.message.answer(f"📊 Foydalanuvchilar soni: {user_count()}")
    elif call.data == "admin_broadcast":
        await call.message.answer("📢 /broadcast <xabar> yuboring.\nRasm yoki video qo‘shishingiz mumkin.")
    elif call.data == "admin_remove_user":
        await call.message.answer("❌ /removeuser <user_id> shaklida foydalanuvchini o‘chiring.")
    await call.answer()


@dp.message(Command("broadcast"))
async def broadcast_handler(message: Message):
    if message.from_user.id != ADMIN_ID:
        return

    users = get_users()

    # Rasim bilan yuborish
    if message.photo:
        media = message.photo[-1].file_id
        for user in users:
            try:
                await bot.send_photo(user[0], media, caption=message.caption)
            except:
                pass
        await message.answer("✅ Rasimli broadcast yuborildi.")

    # Video bilan yuborish
    elif message.video:
        media = message.video.file_id
        for user in users:
            try:
                await bot.send_video(user[0], media, caption=message.caption)
            except:
                pass
        await message.answer("✅ Videoli broadcast yuborildi.")

    # Matn bilan yuborish
    else:
        text = message.text.replace("/broadcast", "").strip()
        if not text:
            await message.answer("❌ Xabar matni bo‘sh bo‘lmasligi kerak!")
            return
        for user in users:
            try:
                await bot.send_message(user[0], f"📢 Admin xabari:\n\n{text}")
            except:
                pass
        await message.answer("✅ Matnli broadcast yuborildi.")


@dp.message(Command("removeuser"))
async def remove_user_handler(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    try:
        user_id = int(message.text.split()[1])
        remove_user(user_id)
        await message.answer(f"✅ Foydalanuvchi {user_id} o‘chirildi.")
    except:
        await message.answer("❌ Foydalanuvchi ID noto‘g‘ri yoki kiritilmadi.")


@dp.message()
async def location_handler(message: Message):
    # Majburiy kanal tekshiruvi
    try:
        member = await bot.get_chat_member(CHANNEL_ID, message.from_user.id)
        if member.status == "left":
            await message.answer(f"❌ Botni ishlatish uchun {CHANNEL_ID} kanaliga obuna bo‘ling!")
            return
    except:
        await message.answer(f"❌ Kanal tekshiruvida xato. {CHANNEL_ID} mavjudligini tekshiring.")
        return

    if message.text.startswith("/"):
        return

    city = message.text.strip()
    add_user(message.from_user.id)
    set_location(message.from_user.id, city)

    times = get_prayer_times(city)
    if times:
        await message.answer(times, parse_mode=ParseMode.HTML)
    else:
        await message.answer("❌ Joy topilmadi. Qayta urinib ko‘ring.")


# ===== MAIN =====
async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
