from dotenv import load_dotenv
from aiogram.enums import ParseMode
from aiogram.types import Message, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.filters import Command
from aiogram import Bot, Dispatcher, F
import json
import requests
import string
import random
import logging
import asyncio
import os

load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID")
BOT_API_SECRET = os.getenv("BOT_API_SECRET")
ENV_MODE = os.getenv("ENV_MODE", "local")
SITE_URL = os.getenv("SITE_URL_LOCAL", "http://127.0.0.1:8000") if ENV_MODE == "local" else os.getenv(
    "SITE_URL_PROD", "https://boldaed.ru")

if not BOT_TOKEN:
    exit(1)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

pending_applications = {}
registered_users_file = "registered_users.json"


def load_registered_users():
    if os.path.exists(registered_users_file):
        with open(registered_users_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    return []


def save_registered_user(tg_id):
    users = load_registered_users()
    if tg_id not in users:
        users.append(tg_id)
        with open(registered_users_file, 'w', encoding='utf-8') as f:
            json.dump(users, f, ensure_ascii=False, indent=2)


def is_user_registered(tg_id):
    return tg_id in load_registered_users()


def get_main_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📝 Подать заявку на модератора")],
            [KeyboardButton(text="ℹ️ Помощь"),
             KeyboardButton(text="👤 Мой профиль")]
        ],
        resize_keyboard=True,
        one_time_keyboard=False
    )


def get_help_text():
    return (
        "🎸 **SOUNDHOLE — Помощь**\n\n"
        "📋 **Доступные команды:**\n"
        "/start - Главное меню\n"
        "/register - Подать заявку на модератора\n"
        "/cancel - Отменить текущее действие\n"
        "/help - Эта справка\n\n"
        f"🌐 Сайт: {SITE_URL}"
    )


class ModeratorRegistration(StatesGroup):
    name = State()
    email = State()
    login = State()
    reason = State()


@dp.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    if is_user_registered(message.from_user.id):
        await message.answer(
            "✅ **Вы уже зарегистрированы!**\n\n"
            f"🌐 Сайт: {SITE_URL}/login",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=get_main_menu()
        )
    else:
        await message.answer(
            "🎸 **SOUNDHOLE** — Honest Promotion\n\n"
            "Привет! Я бот для подачи заявок на роль модератора.\n\n"
            "Нажми кнопку ниже чтобы начать:",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=get_main_menu()
        )


@dp.message(F.text == "📝 Подать заявку на модератора")
@dp.message(Command("register"))
async def cmd_register(message: Message, state: FSMContext):
    user_id = message.from_user.id
    if is_user_registered(user_id):
        await message.answer(
            "⚠️ **Вы уже зарегистрированы!**\n\n"
            f"🌐 Сайт: {SITE_URL}/login",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=get_main_menu()
        )
        return
    if user_id in pending_applications:
        await message.answer(
            "⚠️ У вас уже есть незавершённая заявка.\n"
            "Используйте /cancel чтобы отменить.",
            reply_markup=get_main_menu()
        )
        return
    await state.set_state(ModeratorRegistration.name)
    await message.answer(
        "📝 **Шаг 1/4**\n\n"
        "Введите ваше имя (ФИО):\n\n"
        "⚠️ Для отмены напишите /cancel",
        parse_mode=ParseMode.MARKDOWN
    )


@dp.message(ModeratorRegistration.name)
async def process_name(message: Message, state: FSMContext):
    if message.text in ["📝 Подать заявку на модератора", "ℹ️ Помощь", "👤 Мой профиль"]:
        await message.answer("⚠️ Сначала завершите или отмените регистрацию командой /cancel")
        return
    if message.text and message.text.startswith('/'):
        await cmd_cancel(message, state)
        return
    user_id = message.from_user.id
    pending_applications[user_id] = {}
    pending_applications[user_id]['name'] = message.text
    pending_applications[user_id]['telegram_id'] = user_id
    await state.set_state(ModeratorRegistration.email)
    await message.answer(
        "📧 **Шаг 2/4**\n\n"
        "Введите ваш email:\n\n"
        "⚠️ Для отмены напишите /cancel",
        parse_mode=ParseMode.MARKDOWN
    )


@dp.message(ModeratorRegistration.email)
async def process_email(message: Message, state: FSMContext):
    if message.text in ["📝 Подать заявку на модератора", "ℹ️ Помощь", "👤 Мой профиль"]:
        await message.answer("⚠️ Сначала завершите или отмените регистрацию командой /cancel")
        return
    if message.text and message.text.startswith('/'):
        await cmd_cancel(message, state)
        return
    user_id = message.from_user.id
    email = message.text.strip()
    if "@" not in email or "." not in email:
        await message.answer(
            "❌ Неверный формат email.\n"
            "Попробуйте снова:\n\n"
            "⚠️ Для отмены напишите /cancel",
            parse_mode=ParseMode.MARKDOWN
        )
        return
    pending_applications[user_id]['email'] = email
    await state.set_state(ModeratorRegistration.login)
    await message.answer(
        "👤 **Шаг 3/4**\n\n"
        "Придумайте логин для входа на сайт:\n\n"
        "💡 _Минимум 3 символа, без пробелов_\n\n"
        "⚠️ Для отмены напишите /cancel",
        parse_mode=ParseMode.MARKDOWN
    )


@dp.message(ModeratorRegistration.login)
async def process_login(message: Message, state: FSMContext):
    if message.text in ["📝 Подать заявку на модератора", "ℹ️ Помощь", "👤 Мой профиль"]:
        await message.answer("⚠️ Сначала завершите или отмените регистрацию командой /cancel")
        return
    if message.text and message.text.startswith('/'):
        await cmd_cancel(message, state)
        return
    user_id = message.from_user.id
    login = message.text.strip()
    if len(login) < 3:
        await message.answer(
            "❌ Логин слишком короткий (минимум 3 символа).\n"
            "Попробуйте снова:\n\n"
            "⚠️ Для отмены напишите /cancel",
            parse_mode=ParseMode.MARKDOWN
        )
        return
    if " " in login:
        await message.answer(
            "❌ В логине не должно быть пробелов.\n"
            "Попробуйте снова:\n\n"
            "⚠️ Для отмены напишите /cancel",
            parse_mode=ParseMode.MARKDOWN
        )
        return
    pending_applications[user_id]['login'] = login
    await state.set_state(ModeratorRegistration.reason)
    await message.answer(
        "📝 **Шаг 4/4**\n\n"
        "Почему вы хотите стать модератором?\n"
        "Расскажите кратко о себе:\n\n"
        "⚠️ Для отмены напишите /cancel",
        parse_mode=ParseMode.MARKDOWN
    )


@dp.message(ModeratorRegistration.reason)
async def process_reason(message: Message, state: FSMContext):
    if message.text in ["📝 Подать заявку на модератора", "ℹ️ Помощь", "👤 Мой профиль"]:
        await message.answer("⚠️ Сначала завершите или отмените регистрацию командой /cancel")
        return
    if message.text and message.text.startswith('/'):
        await cmd_cancel(message, state)
        return
    user_id = message.from_user.id
    pending_applications[user_id]['reason'] = message.text
    pending_applications[user_id]['telegram_username'] = message.from_user.username or "No username"
    pending_applications[user_id]['telegram_id'] = user_id
    await message.answer(
        "⏳ Отправляю заявку администраторам...",
        reply_markup=get_main_menu()
    )
    if ADMIN_CHAT_ID:
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="✅ Подтвердить", callback_data=f"approve_{user_id}"),
                    InlineKeyboardButton(
                        text="❌ Отклонить", callback_data=f"reject_{user_id}")
                ]
            ]
        )
        username_display = f"@{pending_applications[user_id]['telegram_username']}" if pending_applications[
            user_id]['telegram_username'] != "No username" else pending_applications[user_id]['name']
        admin_text = (
            "🔔 **НОВАЯ ЗАЯВКА НА МОДЕРАТОРА**\n\n"
            f"👤 Имя: {pending_applications[user_id]['name']}\n"
            f"📧 Email: {pending_applications[user_id]['email']}\n"
            f"🆔 Логин: {pending_applications[user_id]['login']}\n"
            f"📱 Telegram: {username_display}\n"
            f"📝 Причина: {pending_applications[user_id]['reason']}"
        )
        try:
            await bot.send_message(
                chat_id=ADMIN_CHAT_ID,
                text=admin_text,
                reply_markup=keyboard,
                parse_mode=ParseMode.MARKDOWN
            )
            await message.answer(
                "✅ **Заявка отправлена!**\n\n"
                "Ожидайте решения в этом чате.\n"
                "⏳ Статус: **На проверке**",
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=get_main_menu()
            )
        except Exception as e:
            await message.answer(
                "❌ Ошибка отправки заявки.\n"
                "Попробуйте позже или напишите администратору напрямую.",
                reply_markup=get_main_menu()
            )
    else:
        await message.answer(
            "⚠️ ADMIN_CHAT_ID не настроен!",
            reply_markup=get_main_menu()
        )
    await state.clear()


@dp.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    user_id = message.from_user.id
    current_state = await state.get_state()
    if current_state:
        if user_id in pending_applications:
            del pending_applications[user_id]
        await state.clear()
        await message.answer(
            "❌ **Регистрация отменена.**\n\n"
            "Вы можете начать заново с /register",
            reply_markup=get_main_menu()
        )
    else:
        await message.answer(
            "ℹ️ У вас нет активной регистрации.\n\n"
            "Нажмите /register чтобы начать.",
            reply_markup=get_main_menu()
        )


@dp.message(F.text == "ℹ️ Помощь")
@dp.message(Command("help"))
async def cmd_help(message: Message, state: FSMContext):
    await message.answer(
        get_help_text(),
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=get_main_menu()
    )


@dp.message(F.text == "👤 Мой профиль")
@dp.message(Command("profile"))
async def cmd_profile(message: Message, state: FSMContext):
    user_id = message.from_user.id
    if is_user_registered(user_id):
        await message.answer(
            "✅ **Ваш статус: Модератор**\n\n"
            f"🌐 Сайт: {SITE_URL}/login",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=get_main_menu()
        )
    elif user_id in pending_applications:
        await message.answer(
            "⏳ **Ваш статус: На проверке**\n\n"
            "Ваша заявка ещё не рассмотрена.\n"
            "Ожидайте уведомления в этом чате.",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=get_main_menu()
        )
    else:
        await message.answer(
            "❌ **Вы ещё не подавали заявку**\n\n"
            "Нажмите /register чтобы начать.",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=get_main_menu()
        )


@dp.callback_query(F.data.startswith("approve_"))
async def approve_moderator(callback):
    await callback.answer()
    tg_user_id = int(callback.data.split("_")[1])
    if tg_user_id not in pending_applications:
        await callback.message.edit_text(
            callback.message.text + "\n\n⚠️ **ЗАЯВКА НЕ НАЙДЕНА**",
            parse_mode=ParseMode.MARKDOWN
        )
        return
    data = pending_applications[tg_user_id]
    try:
        temp_password = ''.join(random.choices(
            string.ascii_letters + string.digits, k=12))
        response = requests.post(
            f"{SITE_URL}/api/bot/create_moderator",
            json={**data, 'password': temp_password},
            headers={"X-Bot-Secret": BOT_API_SECRET},
            timeout=15
        )
        if response.status_code == 200:
            save_registered_user(tg_user_id)
            try:
                await bot.send_message(
                    chat_id=tg_user_id,
                    text=(
                        "✅ **Ваша заявка подтверждена!**\n\n"
                        f"🌐 Сайт: {SITE_URL}/login\n"
                        f"🆔 Логин: `{data['login']}`\n"
                        f"🔑 Пароль: `{temp_password}`\n\n"
                        "⚠️ **Смените пароль после первого входа!**"
                    ),
                    parse_mode=ParseMode.MARKDOWN
                )
            except Exception as e:
                logger.error(f"Не удалось отправить ЛС: {e}")
            await callback.message.edit_text(
                callback.message.text + "\n\n✅ **ЗАЯВКА ПОДТВЕРЖДЕНА**\nПароль отправлен в ЛС",
                parse_mode=ParseMode.MARKDOWN
            )
            del pending_applications[tg_user_id]
        else:
            await callback.message.edit_text(
                callback.message.text +
                f"\n\n❌ **ОШИБКА API**\nКод: {response.status_code}\n{response.text}",
                parse_mode=ParseMode.MARKDOWN
            )
    except requests.exceptions.Timeout:
        await callback.message.edit_text(
            callback.message.text + "\n\n⏳ **ТАЙМАУТ**\nСайт не отвечает. Проверь, запущен ли Flask.",
            parse_mode=ParseMode.MARKDOWN
        )
    except requests.exceptions.ConnectionError:
        await callback.message.edit_text(
            callback.message.text + "\n\n🌐 **НЕТ СВЯЗИ**\nБот не может подключиться к сайту.",
            parse_mode=ParseMode.MARKDOWN
        )
    except Exception as e:
        await callback.message.edit_text(
            callback.message.text + f"\n\n⚠️ **ОШИБКА**\n{str(e)}",
            parse_mode=ParseMode.MARKDOWN
        )


@dp.callback_query(F.data.startswith("reject_"))
async def reject_moderator(callback):
    await callback.answer()
    tg_user_id = int(callback.data.split("_")[1])
    if tg_user_id in pending_applications:
        try:
            await bot.send_message(
                chat_id=tg_user_id,
                text=(
                    "❌ **Ваша заявка отклонена**\n\n"
                    "Вы можете подать новую заявку через /register"
                ),
                parse_mode=ParseMode.MARKDOWN
            )
        except Exception as e:
            logger.error(
                f"Не удалось отправить уведомление об отклонении: {e}")
        del pending_applications[tg_user_id]
    await callback.message.edit_text(
        callback.message.text + "\n\n❌ **ЗАЯВКА ОТКЛОНЕНА**",
        parse_mode=ParseMode.MARKDOWN
    )


async def set_commands(bot: Bot):
    from aiogram.types import BotCommand
    commands = [
        BotCommand(command="start", description="Главное меню"),
        BotCommand(command="register",
                   description="Подать заявку на модератора"),
        BotCommand(command="cancel", description="Отменить регистрацию"),
        BotCommand(command="help", description="Помощь"),
        BotCommand(command="profile", description="Мой профиль")
    ]
    await bot.set_my_commands(commands)


async def main():
    try:
        bot_info = await bot.get_me()
        await set_commands(bot)
        await dp.start_polling(bot)
    except Exception as e:
        logger.error(f"Ошибка запуска: {e}")
    finally:
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())
