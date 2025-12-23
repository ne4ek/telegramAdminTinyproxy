# Telegram Bot для управления TinyProxy

Telegram бот на aiogram для управления конфигурацией TinyProxy через Telegram.

## Установка

1. Установите зависимости:
```bash
pip install -r requirements.txt
```

2. Создайте файл `.env` на основе `env.example`:
```bash
cp env.example .env
```

3. Отредактируйте `.env` и укажите:
   - `BOT_TOKEN` - токен вашего Telegram бота (получите у @BotFather)
   - `ALLOWED_USERS` - список ID пользователей с правами доступа (через запятую)

## Запуск

### Запуск без Docker

```bash
python bot.py
```

### Запуск с Docker

1. Соберите образ:
```bash
docker-compose build
```

2. Запустите контейнер:
```bash
docker-compose up -d
```

3. Просмотр логов:
```bash
docker-compose logs -f
```

4. Остановка:
```bash
docker-compose down
```

**Важно для Docker:**
- Контейнер запускается в привилегированном режиме (`privileged: true`) для доступа к systemctl
- Используется `pid: host` для доступа к systemd хоста
- Убедитесь, что файл `/etc/tinyproxy/tinyproxy.conf` существует на хосте

## Доступные команды

### Общедоступные команды:
- `/start` - Начать работу с ботом
- `/help` - Показать список доступных команд
- `/my_id` - Показать ваш Telegram ID
- `/info` - Информация о сервере

### Команды, требующие прав доступа:
- `/create_user <ip>` - Создать нового пользователя (добавить IP в конфигурацию)
- `/get_all_users` - Получить список всех IP адресов

## Требования

- Python 3.8+
- Права на чтение/запись файла `/etc/tinyproxy/tinyproxy.conf`
- Права на выполнение команды `systemctl restart tinyproxy`

## Примечания

- Бот должен запускаться от пользователя с правами root или с sudo правами для работы с конфигурационным файлом и перезапуска сервиса
- IP адреса добавляются в конфигурационный файл в формате `Allow <ip>`
- При добавлении или удалении IP автоматически выполняется перезапуск сервиса tinyproxy

