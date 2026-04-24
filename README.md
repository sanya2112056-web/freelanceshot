# 🎯 Freelance Hunter v2

Бот що **сам знаходить замовлення → сам виконує → дає тобі готовий файл**.
Тобі залишається: скопіювати відповідь клієнту + скинути файл + забрати гроші.

---

## Як це виглядає на практиці

```
[Бот знаходить замовлення]
━━━━━━━━━━━━━━━━━━━━
🎯 НОВЕ ЗАМОВЛЕННЯ
🔵 Upwork

📋 Build Telegram bot for restaurant

💡 Що потрібно: Telegram бот меню
🔧 Як зробимо: Python + Claude API

🟢 Складність: SIMPLE
⏱ Час: 45 хв
💰 Бюджет: $150
💵 Твоя ціна: $80

📦 ✅ Бот виконає САМ
━━━━━━━━━━━━━━━━━━━━
[✉️ Відповідь клієнту] [📋 Деталі]
[📁 Готовий файл]      [🔗 Відкрити]
```

**Ти натискаєш:**
1. `✉️ Відповідь клієнту` → копіюєш текст → вставляєш на Upwork (30 сек)
2. `📁 Готовий файл` → завантажуєш файл → скидаєш клієнту (30 сек)
3. Отримуєш гроші ✅

---

## Що сканує бот

| Платформа | Категорії |
|-----------|-----------|
| 🔵 Upwork | Боти, AI, Python, контент, скрапінг |
| 🟢 Freelancer | Боти, ChatGPT, Python, контент |
| 🟡 PeoplePerHour | AI автоматизація |
| 🟠 Guru | Боти, Python скрипти |

---

## Команди

```
/start   — головне меню
/scan    — скан прямо зараз
/status  — статистика
/pause   — зупинити авто-режим
/resume  — відновити
```

---

## Деплой на Railway — 5 кроків

### 1. Отримай ключі

**Telegram Token:**
- Пиши [@BotFather](https://t.me/BotFather) → `/newbot` → скопіюй токен

**Твій Telegram ID:**
- Пиши [@userinfobot](https://t.me/userinfobot) → скопіюй числовий ID

**Anthropic API Key:**
- [console.anthropic.com](https://console.anthropic.com) → API Keys → Create Key

### 2. Залий на GitHub

```bash
cd hunter-v2
git init
git add .
git commit -m "🎯 Freelance Hunter v2"
git remote add origin https://github.com/ТВІЙ_НІК/freelance-hunter-v2.git
git push -u origin main
```

### 3. Деплой на Railway

1. Зайди на [railway.app](https://railway.app)
2. **New Project** → **Deploy from GitHub repo**
3. Вибери `freelance-hunter-v2`

### 4. Додай змінні

Railway → твій проект → **Variables** → додай:

```
TELEGRAM_BOT_TOKEN   =  токен_від_BotFather
ANTHROPIC_API_KEY    =  sk-ant-xxxxx
ALLOWED_USER_ID      =  твій_числовий_id
```

### 5. Готово!

Railway запустить бот автоматично.
Відкрий свого бота → `/start` → чекай перші замовлення.

---

## Локальний запуск (для тестування)

```bash
pip install -r requirements.txt
python bot.py
```

*(встав ключі прямо в bot.py для локального тесту)*

---

## Вартість

| | |
|---|---|
| Railway Hobby | $5/міс |
| Anthropic API | ~$2-5/міс |
| **Разом** | **~$7-10/міс** |

---

## Структура

```
hunter-v2/
├── bot.py              ← точка входу + ключі
├── requirements.txt
├── Procfile
├── railway.toml
└── core/
    ├── scanner.py      ← сканує 15+ RSS фідів платформ
    ├── executor.py     ← Claude аналізує і виконує замовлення
    └── bot.py          ← Telegram інтерфейс + кнопки
```
