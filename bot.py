import asyncio
import random
import string
import os
import aiohttp
from datetime import datetime, date
from aiohttp import web

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext

import db

TOKEN = os.getenv("BOT_TOKEN", "8618104175:AAFsPQtKC8L95OiipEnKYaNFc6mOZ3z5IeA")
ADMIN_ID = int(os.getenv("ADMIN_ID", "8477073871"))

bot = Bot(token=TOKEN)
dp = Dispatcher()

users = db.load()

class AdminState(StatesGroup):
    broadcast = State()
    give_premium = State()

class UserState(StatesGroup):
    enter_keyword = State()

# --- Логика генерации и проверки ---

async def check_username_free(username):
    """Проверка занятости ника через t.me"""
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(f"https://t.me/{username}", timeout=5) as resp:
                text = await resp.text()
                # Если на странице нет блока 'tgme_page_extra' (описание профиля), ник свободен
                return "tgme_page_extra" not in text
        except:
            return False

def generate_custom_name(config):
    length = config['len']
    style = config['style']
    sym_type = config['sym']
    keyword = config.get('keyword', "") # Работаем с ключом из БД

    if keyword:
        base = keyword.lower()
        # Добиваем до нужной длины случайными символами, если слово короче
        needed = max(0, length - len(base))
        extra = "".join(random.choice(string.ascii_lowercase + string.digits) for _ in range(needed))
        return base + extra

    vowels = "aeiouy"
    consonants = "bcdfghjklmnpqrstvwxz"
    digits = string.digits

    if sym_type == "letters":
        all_chars = string.ascii_lowercase
    elif sym_type == "digits":
        return "".join(random.choice(digits) for _ in range(length))
    else:
        all_chars = string.ascii_lowercase + digits

    res = ""
    for i in range(length):
        if style == "cvcv":
            res += random.choice(consonants) if i % 2 == 0 else random.choice(vowels)
        elif style == "vcvc":
            res += random.choice(vowels) if i % 2 == 0 else random.choice(consonants)
        else:
            res += random.choice(all_chars)
    return res

# --- Клавиатуры ---

def get_main_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⚡ Сгенерировать", callback_data="menu_gen")],
        [InlineKeyboardButton(text="👤 Профиль", callback_data="menu_profile"),
         InlineKeyboardButton(text="⚙️ Настройки", callback_data="menu_settings")],
        [InlineKeyboardButton(text="🔗 Рефералка", callback_data="menu_invite")]
    ])

def get_settings_kb(conf):
    l5 = "✅ 5" if conf['len'] == 5 else "5"
    l6 = "✅ 6" if conf['len'] == 6 else "6"
    l7 = "✅ 7" if conf['len'] == 7 else "7"

    s_abc = "✅ abc" if conf['sym'] == "letters" else "abc"
    s_123 = "✅ 123" if conf['sym'] == "digits" else "123"
    s_all = "✅ Mix" if conf['sym'] == "both" else "Mix"

    st_rnd = "✅ Рандом" if conf['style'] == "random" else "Рандом"
    st_cv = "✅ CVCV" if conf['style'] == "cvcv" else "CVCV"
    st_vc = "✅ VCVC" if conf['style'] == "vcvc" else "VCVC"
    
    kw = conf.get('keyword', "")
    kw_btn = f"🔑 Ключ: {kw}" if kw else "🔑 Добавить ключ"

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📏 Длина:", callback_data="none"),
         InlineKeyboardButton(text=l5, callback_data="set_len_5"),
         InlineKeyboardButton(text=l6, callback_data="set_len_6"),
         InlineKeyboardButton(text=l7, callback_data="set_len_7")],
        [InlineKeyboardButton(text="🔠 Тип:", callback_data="none"),
         InlineKeyboardButton(text=s_abc, callback_data="set_sym_letters"),
         InlineKeyboardButton(text=s_123, callback_data="set_sym_digits"),
         InlineKeyboardButton(text=s_all, callback_data="set_sym_both")],
        [InlineKeyboardButton(text="🎭 Стиль:", callback_data="none"),
         InlineKeyboardButton(text=st_rnd, callback_data="set_st_random"),
         InlineKeyboardButton(text=st_cv, callback_data="set_st_cvcv"),
         InlineKeyboardButton(text=st_vc, callback_data="set_st_vcvc")],
        [InlineKeyboardButton(text=kw_btn, callback_data="set_kw_input"),
         InlineKeyboardButton(text="🗑", callback_data="set_kw_clear")],
        [InlineKeyboardButton(text="⬅️ Назад в меню", callback_data="menu_profile")]
    ])

# --- Обработчики ---

@dp.message(CommandStart())
async def start(msg: types.Message):
    user_id = msg.from_user.id
    if user_id not in users:
        users[user_id] = db.default_user()
        
        args = msg.text.split()
        if len(args) > 1 and args[1].isdigit():
            ref_id = int(args[1])
            if ref_id in users and ref_id != user_id:
                # Увеличиваем счетчик рефералов
                users[ref_id]["invited"] = users[ref_id].get("invited", 0) + 1
                
                # БОНУС: если пригласил 5 человек — даем Премиум
                if users[ref_id]["invited"] >= 5:
                    users[ref_id]["premium"] = True
                    try:
                        await bot.send_message(ref_id, "💎 Поздравляем! Вы пригласили 5 друзей и получили Premium статус!")
                    except: pass
        
        db.save(users) # Сохраняем в users.json

    await msg.answer("🤖 <b>Бот готов к работе</b>", reply_markup=get_main_kb(), parse_mode="HTML")

@dp.callback_query(F.data.startswith("menu_"))
async def menu_handler(call: types.CallbackQuery):
    user_id = call.from_user.id
    action = call.data.split("_")[1]
    user = users.get(user_id)

    if action == "gen":
        if not (user_id == ADMIN_ID or user["premium"] or user["uses"] < 2):
            await call.answer("❌ Лимит исчерпан! Пригласите 5 друзей для безлимита.", show_alert=True)
            return

        res = generate_custom_name(user["settings"])
        is_free = await check_username_free(res)
        status = "✅ Свободен" if is_free else "❌ Занят"
        
        user["uses"] += 1
        db.save(users)
        await call.message.answer(f"📦 Ник: <code>@{res}</code>\n📊 Статус: <b>{status}</b>", parse_mode="HTML")

    elif action == "settings":
        await call.message.edit_text("⚙️ <b>Настройки</b>", reply_markup=get_settings_kb(user["settings"]), parse_mode="HTML")

    elif action == "profile":
        status = "👑 Admin" if user_id == ADMIN_ID else ("💎 Premium" if user["premium"] else "🆓 Free")
        inv = user.get("invited", 0)
        text = f"👤 <b>Профиль</b>\n🆔 <code>{user_id}</code>\n⭐ Статус: {status}\n👥 Приглашено друзей: <b>{inv}</b>"
        await call.message.edit_text(text, reply_markup=get_main_kb(), parse_mode="HTML")

    elif action == "invite":
        bot_info = await bot.get_me()
        link = f"https://t.me/{bot_info.username}?start={user_id}"
        inv = user.get("invited", 0)
        await call.message.edit_text(
            f"🔗 Ссылка: <code>{link}</code>\n\nПриглашено: <b>{inv}</b>\nПригласите 5 друзей для 💎 Premium!",
            reply_markup=get_main_kb(), parse_mode="HTML"
        )
    await call.answer()

@dp.callback_query(F.data.startswith("set_"))
async def settings_update(call: types.CallbackQuery, state: FSMContext):
    user_id = call.from_user.id
    data = call.data.split("_")
    category = data[1]

    if category == "len":
        users[user_id]["settings"]["len"] = int(data[2])
    elif category == "sym":
        users[user_id]["settings"]["sym"] = data[2]
    elif category == "st":
        users[user_id]["settings"]["style"] = data[2]
    elif category == "kw":
        if data[2] == "input":
            await call.message.answer("Введите ключевое слово (начало ника):")
            await state.set_state(UserState.enter_keyword)
            await call.answer()
            return
        else:
            users[user_id]["settings"]["keyword"] = ""

    db.save(users)
    await call.message.edit_reply_markup(reply_markup=get_settings_kb(users[user_id]["settings"]))
    await call.answer("Параметр обновлен")

@dp.message(UserState.enter_keyword)
async def kw_input(msg: types.Message, state: FSMContext):
    kw = msg.text.strip().replace("@", "")
    if len(kw) > 15:
        await msg.answer("❌ Слишком длинное слово.")
    else:
        users[msg.from_user.id]["settings"]["keyword"] = kw
        db.save(users)
        await msg.answer(f"✅ Ключевое слово <b>{kw}</b> установлено!", parse_mode="HTML", reply_markup=get_main_kb())
    await state.clear()

# --- Админка и запуск (без изменений) ---

@dp.message(Command("admin"))
async def admin(msg: types.Message):
    if msg.from_user.id == ADMIN_ID:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📢 Рассылка", callback_data="adm_brd")],
            [InlineKeyboardButton(text="💎 Дать Premium", callback_data="adm_give")],
            [InlineKeyboardButton(text="📋 Список", callback_data="adm_users")]
        ])
        await msg.answer("🛠 Админка", reply_markup=kb)

@dp.callback_query(F.data == "adm_users")
async def adm_users(call: types.CallbackQuery):
    if call.from_user.id != ADMIN_ID: return
    text = "📋 <b>Пользователи:</b>\n\n"
    for uid, data in users.items():
        st = "💎" if data["premium"] else "🆓"
        text += f"🆔 <code>{uid}</code> | {st} | 👥 {data.get('invited', 0)}\n"
    await call.message.answer(text[:4000], parse_mode="HTML")
    await call.answer()

@dp.callback_query(F.data == "adm_brd")
async def adm_brd(call: types.CallbackQuery, state: FSMContext):
    await call.message.answer("Текст рассылки:")
    await state.set_state(AdminState.broadcast)
    await call.answer()

@dp.message(AdminState.broadcast)
async def brd_send(msg: types.Message, state: FSMContext):
    count = 0
    for uid in users:
        try:
            await msg.copy_to(int(uid))
            count += 1
        except: pass
    await msg.answer(f"✅ Рассылка завершена. Получили: {count}")
    await state.clear()

async def health(request): return web.Response(text="OK")

async def main():
    app = web.Application()
    app.router.add_get("/", health)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", 8080).start()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
