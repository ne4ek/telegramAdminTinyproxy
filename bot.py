import os
import re
import subprocess
from functools import wraps
from typing import List

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv

# Загружаем переменные окружения
load_dotenv()

# Константы
BOT_TOKEN = os.getenv("BOT_TOKEN")
ALLOWED_USERS = [int(uid.strip()) for uid in os.getenv("ALLOWED_USERS", "").split(",") if uid.strip()]
TINYPROXY_CONF = "/etc/tinyproxy/tinyproxy.conf"

# Инициализация бота и диспетчера
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())


# Декоратор для проверки прав доступа
def admin_required(func):
    @wraps(func)
    async def wrapper(message: types.Message, *args, **kwargs):
        user_id = message.from_user.id
        if user_id not in ALLOWED_USERS:
            await message.answer("❌ У вас нет прав доступа к этой команде.")
            return
        return await func(message, *args, **kwargs)
    return wrapper


# Декоратор для callback handlers
def admin_callback_required(func):
    @wraps(func)
    async def wrapper(callback: CallbackQuery, *args, **kwargs):
        user_id = callback.from_user.id
        if user_id not in ALLOWED_USERS:
            await callback.answer("❌ У вас нет прав доступа.", show_alert=True)
            return
        return await func(callback, *args, **kwargs)
    return wrapper


# Функции для работы с конфигурационным файлом
def read_tinyproxy_conf() -> List[str]:
    """Читает конфигурационный файл tinyproxy"""
    try:
        with open(TINYPROXY_CONF, 'r', encoding='utf-8') as f:
            return f.readlines()
    except FileNotFoundError:
        return []
    except PermissionError:
        return None


def write_tinyproxy_conf(lines: List[str]) -> bool:
    """Записывает конфигурационный файл tinyproxy"""
    try:
        with open(TINYPROXY_CONF, 'w', encoding='utf-8') as f:
            f.writelines(lines)
        return True
    except PermissionError:
        return False


def get_all_ips() -> List[str]:
    """Получает список всех IP из конфигурационного файла"""
    lines = read_tinyproxy_conf()
    if lines is None:
        return []
    
    ips = []
    for line in lines:
        line = line.strip()
        if line.startswith('Allow '):
            ip = line.replace('Allow ', '').strip()
            if ip:
                ips.append(ip)
    return ips


def add_ip_to_conf(ip: str) -> bool:
    """Добавляет IP в конфигурационный файл"""
    lines = read_tinyproxy_conf()
    if lines is None:
        return False
    
    # Проверяем, не существует ли уже этот IP
    ip_line = f"Allow {ip}\n"
    for line in lines:
        if line.strip() == ip_line.strip():
            return False  # IP уже существует
    
    # Находим последнюю строку Allow и добавляем после неё
    last_allow_index = -1
    for i, line in enumerate(lines):
        if line.strip().startswith('Allow '):
            last_allow_index = i
    
    if last_allow_index >= 0:
        lines.insert(last_allow_index + 1, ip_line)
    else:
        # Если нет ни одного Allow, добавляем в конец
        lines.append(ip_line)
    
    return write_tinyproxy_conf(lines)


def remove_ip_from_conf(ip: str) -> bool:
    """Удаляет IP из конфигурационного файла"""
    lines = read_tinyproxy_conf()
    if lines is None:
        return False
    
    ip_to_remove = f"Allow {ip}"
    new_lines = []
    removed = False
    
    for line in lines:
        if line.strip() == ip_to_remove:
            removed = True
            continue
        new_lines.append(line)
    
    if not removed:
        return False
    
    return write_tinyproxy_conf(new_lines)


def restart_tinyproxy() -> bool:
    """Перезапускает сервис tinyproxy"""
    try:
        result = subprocess.run(
            ['systemctl', 'restart', 'tinyproxy'],
            capture_output=True,
            text=True,
            timeout=10
        )
        return result.returncode == 0
    except Exception:
        return False


def validate_ip(ip: str) -> bool:
    """Проверяет валидность IP адреса"""
    # Простая проверка IPv4
    ipv4_pattern = r'^(\d{1,3}\.){3}\d{1,3}$'
    if re.match(ipv4_pattern, ip):
        parts = ip.split('.')
        return all(0 <= int(part) <= 255 for part in parts)
    
    # Проверка IPv6 (упрощенная)
    if '::' in ip or ':' in ip:
        return True  # Принимаем IPv6
    
    return False


# Обработчики команд
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    """Обработчик команды /start"""
    await message.answer(
        "👋 Привет! Я бот для управления TinyProxy.\n\n"
        "Используйте /help для просмотра доступных команд."
    )


@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    """Обработчик команды /help"""
    help_text = (
        "📋 Доступные команды:\n\n"
        "/start - Начать работу с ботом\n"
        "/help - Показать это сообщение\n"
        "/my_id - Показать ваш Telegram ID\n"
        "/info - Информация о сервере\n"
        "/create_user <ip> - Создать нового пользователя (требует прав доступа)\n"
        "/get_all_users - Получить список всех IP (требует прав доступа)"
    )
    await message.answer(help_text)


@dp.message(Command("my_id"))
async def cmd_my_id(message: types.Message):
    """Обработчик команды /my_id"""
    user_id = message.from_user.id
    await message.answer(f"🆔 Ваш Telegram ID: `{user_id}`", parse_mode="Markdown")


@dp.message(Command("info"))
async def cmd_info(message: types.Message):
    """Обработчик команды /info"""
    try:
        # Получаем информацию о системе
        hostname = subprocess.run(
            ['hostname'],
            capture_output=True,
            text=True
        ).stdout.strip()
        
        uptime = subprocess.run(
            ['uptime', '-p'],
            capture_output=True,
            text=True
        ).stdout.strip()
        
        info_text = (
            f"🖥️ Информация о сервере:\n\n"
            f"Hostname: {hostname}\n"
            f"Uptime: {uptime}\n"
            f"TinyProxy config: {TINYPROXY_CONF}"
        )
        await message.answer(info_text)
    except Exception as e:
        await message.answer(f"❌ Ошибка при получении информации: {str(e)}")


@dp.message(Command("create_user"))
@admin_required
async def cmd_create_user(message: types.Message):
    """Обработчик команды /create_user"""
    command_parts = message.text.split()
    
    if len(command_parts) < 2:
        await message.answer(
            "❌ Неверный формат команды.\n\n"
            "Использование: /create_user <ip>\n"
            "Пример: /create_user 192.168.1.100"
        )
        return
    
    ip = command_parts[1]
    
    # Валидация IP
    if not validate_ip(ip):
        await message.answer("❌ Неверный формат IP адреса.")
        return
    
    # Проверяем, не существует ли уже этот IP
    existing_ips = get_all_ips()
    if ip in existing_ips:
        await message.answer(f"❌ IP адрес {ip} уже существует в конфигурации.")
        return
    
    # Добавляем IP в конфигурацию
    if not add_ip_to_conf(ip):
        await message.answer("❌ Ошибка при добавлении IP в конфигурационный файл. Проверьте права доступа.")
        return
    
    # Перезапускаем сервис
    if not restart_tinyproxy():
        await message.answer(
            f"⚠️ IP адрес {ip} добавлен в конфигурацию, но не удалось перезапустить сервис tinyproxy.\n"
            "Проверьте права доступа или перезапустите вручную."
        )
        return
    
    await message.answer(f"✅ IP адрес {ip} успешно добавлен и сервис перезапущен.")


@dp.message(Command("get_all_users"))
@admin_required
async def cmd_get_all_users(message: types.Message):
    """Обработчик команды /get_all_users"""
    ips = get_all_ips()
    
    if not ips:
        await message.answer("📭 Список IP адресов пуст.")
        return
    
    # Создаем клавиатуру с кнопками для каждого IP
    keyboard = []
    for ip in ips:
        keyboard.append([InlineKeyboardButton(text=f"📍 {ip}", callback_data=f"ip_{ip}")])
    
    reply_markup = InlineKeyboardMarkup(inline_keyboard=keyboard)
    
    await message.answer(
        f"📋 Список всех IP адресов ({len(ips)}):",
        reply_markup=reply_markup
    )


# Callback handlers
@dp.callback_query(F.data.startswith("ip_"))
@admin_callback_required
async def handle_ip_callback(callback: CallbackQuery):
    """Обработчик нажатия на IP адрес"""
    ip = callback.data.replace("ip_", "")
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🗑️ Удалить IP", callback_data=f"delete_{ip}")],
        [InlineKeyboardButton(text="◀️ Назад к списку", callback_data="back_to_list")]
    ])
    
    await callback.message.edit_text(
        f"📍 Управление IP адресом: `{ip}`",
        reply_markup=keyboard,
        parse_mode="Markdown"
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("delete_"))
@admin_callback_required
async def handle_delete_ip(callback: CallbackQuery):
    """Обработчик удаления IP адреса"""
    ip = callback.data.replace("delete_", "")
    
    # Удаляем IP из конфигурации
    if not remove_ip_from_conf(ip):
        await callback.answer("❌ Ошибка при удалении IP из конфигурационного файла.", show_alert=True)
        return
    
    # Перезапускаем сервис
    if not restart_tinyproxy():
        await callback.answer(
            "⚠️ IP удален из конфигурации, но не удалось перезапустить сервис.",
            show_alert=True
        )
        return
    
    await callback.answer(f"✅ IP адрес {ip} успешно удален.", show_alert=True)
    
    # Обновляем список IP
    ips = get_all_ips()
    
    if not ips:
        await callback.message.edit_text("📭 Список IP адресов пуст.")
        return
    
    # Создаем новую клавиатуру
    keyboard = []
    for ip_addr in ips:
        keyboard.append([InlineKeyboardButton(text=f"📍 {ip_addr}", callback_data=f"ip_{ip_addr}")])
    
    reply_markup = InlineKeyboardMarkup(inline_keyboard=keyboard)
    
    await callback.message.edit_text(
        f"📋 Список всех IP адресов ({len(ips)}):",
        reply_markup=reply_markup
    )


@dp.callback_query(F.data == "back_to_list")
@admin_callback_required
async def handle_back_to_list(callback: CallbackQuery):
    """Обработчик возврата к списку IP"""
    ips = get_all_ips()
    
    if not ips:
        await callback.message.edit_text("📭 Список IP адресов пуст.")
        await callback.answer()
        return
    
    # Создаем клавиатуру
    keyboard = []
    for ip in ips:
        keyboard.append([InlineKeyboardButton(text=f"📍 {ip}", callback_data=f"ip_{ip}")])
    
    reply_markup = InlineKeyboardMarkup(inline_keyboard=keyboard)
    
    await callback.message.edit_text(
        f"📋 Список всех IP адресов ({len(ips)}):",
        reply_markup=reply_markup
    )
    await callback.answer()


async def main():
    """Главная функция для запуска бота"""
    print("Бот запущен...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())

