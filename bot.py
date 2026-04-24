"""
core/bot.py
Telegram бот — головний інтерфейс.
Показує замовлення, надсилає готові результати, пояснює що копіювати.
"""
import asyncio
import logging
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes
)
from telegram.constants import ParseMode
from core.scanner import PlatformScanner
from core.executor import JobExecutor, JobAnalysis

log = logging.getLogger("bot")

# Зберігаємо всі аналізи в пам'яті
_analyses: dict[str, JobAnalysis] = {}


def complexity_emoji(c: str) -> str:
    return {"SIMPLE": "🟢", "MEDIUM": "🟡", "COMPLEX": "🔴"}.get(c, "🟡")


def build_job_card(a: JobAnalysis) -> str:
    job = a.job
    deliver_label = "✅ Бот виконає САМ" if a.can_auto_deliver else "👆 Потрібна твоя участь"
    mins = a.estimated_minutes
    time_str = f"{mins} хв" if mins < 60 else f"{mins//60}г {mins%60}хв"

    return (
        f"🎯 *НОВЕ ЗАМОВЛЕННЯ*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"{job.source_emoji} *{job.source}*\n\n"
        f"📋 *{job.title[:80]}*\n\n"
        f"💡 *Що потрібно:* {a.what_in_2_words}\n"
        f"🔧 *Як зробимо:* {a.how_in_2_words}\n\n"
        f"{complexity_emoji(a.complexity)} Складність: *{a.complexity}*\n"
        f"⏱ Час виконання: *{time_str}*\n"
        f"💰 Бюджет клієнта: *{job.budget}*\n"
        f"💵 Твоя ціна: *${a.suggested_price_usd}*\n\n"
        f"📦 Доставка: *{deliver_label}*\n"
        f"━━━━━━━━━━━━━━━━━━━━"
    )


def build_keyboard(a: JobAnalysis) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton("✉️ Відповідь клієнту", callback_data=f"reply:{a.uid}"),
            InlineKeyboardButton("📋 Деталі завдання",   callback_data=f"detail:{a.uid}"),
        ],
    ]
    if a.can_auto_deliver and a.result_content:
        rows.append([
            InlineKeyboardButton("📁 Отримати готовий файл", callback_data=f"file:{a.uid}"),
        ])
    else:
        rows.append([
            InlineKeyboardButton("🤖 Промпт для Claude", callback_data=f"prompt:{a.uid}"),
        ])
    rows.append([
        InlineKeyboardButton("🔗 Відкрити замовлення", url=a.job.url),
        InlineKeyboardButton("⏭ Пропустити",           callback_data=f"skip:{a.uid}"),
    ])
    return InlineKeyboardMarkup(rows)


class HunterBot:
    def __init__(self, token: str, api_key: str, user_id: int):
        self.token = token
        self.user_id = user_id
        self.scanner = PlatformScanner()
        self.executor = JobExecutor(api_key=api_key)
        self.paused = False
        self.scan_count = 0
        self.sent_count = 0

    # ── Надсилаємо одне замовлення ────────────────────────────
    async def _send_job(self, app: Application, analysis: JobAnalysis):
        _analyses[analysis.uid] = analysis
        text = build_job_card(analysis)
        kb   = build_keyboard(analysis)
        try:
            await app.bot.send_message(
                chat_id=self.user_id,
                text=text,
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=kb,
                disable_web_page_preview=True,
            )
            self.sent_count += 1
        except Exception as e:
            log.error(f"send_job: {e}")

    # ── Фоновий цикл ─────────────────────────────────────────
    async def background_loop(self, app: Application):
        await asyncio.sleep(8)
        while True:
            if not self.paused and self.user_id:
                try:
                    jobs = await self.scanner.scan_all()
                    self.scan_count += 1
                    for job in jobs[:6]:          # максимум 6 за скан
                        analysis = self.executor.run(job)
                        if analysis:
                            await self._send_job(app, analysis)
                            await asyncio.sleep(4)
                except Exception as e:
                    log.error(f"loop: {e}")
            await asyncio.sleep(900)             # кожні 15 хв

    # ════════════════════════════════════════════════════════
    #  КОМАНДИ
    # ════════════════════════════════════════════════════════

    def _ok(self, update: Update) -> bool:
        return self.user_id == 0 or update.effective_user.id == self.user_id

    async def _md(self, update: Update, text: str, kb=None):
        kw = {"parse_mode": ParseMode.MARKDOWN, "disable_web_page_preview": True}
        if kb:
            kw["reply_markup"] = kb
        msg = update.effective_message
        for chunk in [text[i:i+4000] for i in range(0, len(text), 4000)]:
            await msg.reply_text(chunk, **kw)

    async def cmd_start(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        if not self._ok(update):
            return
        await self._md(update, (
            "🎯 *FREELANCE HUNTER — максимальна автоматизація*\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "*Що робить бот:*\n"
            "1️⃣ Кожні 15 хв сканує Upwork, Freelancer, Guru та інші\n"
            "2️⃣ Фільтрує тільки те що може виконати Claude AI\n"
            "3️⃣ Аналізує і ВИКОНУЄ замовлення одразу\n"
            "4️⃣ Надсилає тобі:\n"
            "   • Що потрібно *(2 слова)*\n"
            "   • Як зробимо *(2 слова)*\n"
            "   • Готову відповідь клієнту *(копіюєш)*\n"
            "   • Готовий файл із результатом *(скидаєш клієнту)*\n\n"
            "*Твоя участь:*\n"
            "✅ Скопіював відповідь → відправив клієнту\n"
            "✅ Отримав файл від бота → скинув клієнту\n"
            "✅ Забрав гроші\n\n"
            "*Команди:*\n"
            "/scan — скан прямо зараз\n"
            "/status — статистика\n"
            "/pause — зупинити авто-режим\n"
            "/resume — відновити\n"
        ))

    async def cmd_scan(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        if not self._ok(update):
            return
        msg = await update.effective_message.reply_text(
            "🔍 Сканую платформи та виконую замовлення...\n"
            "_Зачекай 1-2 хвилини_",
            parse_mode=ParseMode.MARKDOWN,
        )
        jobs = await self.scanner.scan_all()
        self.scan_count += 1

        if not jobs:
            await msg.edit_text("😴 Нових підходящих замовлень не знайдено. Спробую через 15 хв.")
            return

        await msg.edit_text(f"⚙️ Знайдено {len(jobs)} замовлень. Виконую через Claude...")

        done = 0
        for job in jobs[:5]:
            analysis = self.executor.run(job)
            if analysis:
                await self._send_job(update._application, analysis)
                done += 1
                await asyncio.sleep(2)

        await update.effective_message.reply_text(
            f"✅ Готово! Відправлено {done} замовлень з результатами."
        )

    async def cmd_status(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        if not self._ok(update):
            return
        state = "⏸ ПАУЗА" if self.paused else "🟢 АКТИВНИЙ"
        await self._md(update, (
            f"📊 *Статус*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"Стан: *{state}*\n"
            f"🔍 Сканів: *{self.scan_count}*\n"
            f"📨 Надіслано замовлень: *{self.sent_count}*\n"
            f"💾 В пам'яті: *{len(_analyses)}*\n"
            f"_Наступний скан: ~15 хв_"
        ))

    async def cmd_pause(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        if not self._ok(update):
            return
        self.paused = True
        await update.effective_message.reply_text("⏸ Зупинено. /resume щоб відновити.")

    async def cmd_resume(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        if not self._ok(update):
            return
        self.paused = False
        await update.effective_message.reply_text("▶️ Відновлено! Сканую кожні 15 хв.")

    # ════════════════════════════════════════════════════════
    #  CALLBACK КНОПКИ
    # ════════════════════════════════════════════════════════

    async def handle_callback(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        q = update.callback_query
        await q.answer()
        action, uid = q.data.split(":", 1)
        a = _analyses.get(uid)

        if action == "skip":
            await q.message.reply_text("⏭ Пропущено.")
            return

        if not a:
            await q.message.reply_text("❌ Не знайдено. Запусти /scan знову.")
            return

        # ── Відповідь клієнту ─────────────────────────────
        if action == "reply":
            text = (
                f"✉️ *ВІДПОВІДЬ КЛІЄНТУ — КОПІЮЙ І ВІДПРАВ:*\n"
                f"━━━━━━━━━━━━━━━━━━━━\n\n"
                f"{a.client_reply_en}\n\n"
                f"━━━━━━━━━━━━━━━━━━━━\n"
                f"👆 Скопіюй текст вище і відправ клієнту на платформі\n\n"
                f"🔗 [Відкрити замовлення]({a.job.url})\n\n"
                f"_Після відповіді клієнт напише — тоді отримаєш готовий файл від бота_"
            )
            await q.message.reply_text(text, parse_mode=ParseMode.MARKDOWN,
                                        disable_web_page_preview=True)

        # ── Деталі замовлення ─────────────────────────────
        elif action == "detail":
            desc = a.job.description[:800] if a.job else "Немає опису"
            text = (
                f"📋 *ДЕТАЛІ ЗАМОВЛЕННЯ*\n"
                f"━━━━━━━━━━━━━━━━━━━━\n"
                f"*{a.title}*\n\n"
                f"{desc}\n\n"
                f"━━━━━━━━━━━━━━━━━━━━\n"
                f"💰 Бюджет: *{a.job.budget}*\n"
                f"💵 Пропонуй: *${a.suggested_price_usd}*\n"
                f"⏱ Час: *{a.estimated_minutes} хв*\n"
                f"🔗 [Відкрити]({a.job.url})"
            )
            await q.message.reply_text(text, parse_mode=ParseMode.MARKDOWN,
                                        disable_web_page_preview=True)

        # ── Готовий файл ──────────────────────────────────
        elif action == "file":
            if not a.result_content:
                await q.message.reply_text("⏳ Виконую завдання, зачекай...")
                a = self.executor.execute(a)
                _analyses[uid] = a

            # Надсилаємо файл
            path = getattr(a, '_file_path', None)
            if path and os.path.exists(path):
                await q.message.reply_text(
                    f"📁 *ГОТОВИЙ РЕЗУЛЬТАТ — СКИНЬ КЛІЄНТУ:*\n\n"
                    f"⬇️ Завантажуй файл нижче та відправ клієнту на платформі\n"
                    f"🔗 [Відкрити замовлення]({a.job.url})",
                    parse_mode=ParseMode.MARKDOWN,
                    disable_web_page_preview=True,
                )
                with open(path, "rb") as f:
                    await q.message.reply_document(
                        document=InputFile(f, filename=a.result_filename),
                        caption=f"✅ {a.what_in_2_words} — готово до відправки клієнту",
                    )
            else:
                # Якщо файл не знайдено — надсилаємо текстом
                content = a.result_content[:3800]
                await q.message.reply_text(
                    f"📄 *ГОТОВИЙ РЕЗУЛЬТАТ:*\n\n```\n{content}\n```\n\n"
                    f"👆 Скопіюй і відправ клієнту\n"
                    f"🔗 [Відкрити замовлення]({a.job.url})",
                    parse_mode=ParseMode.MARKDOWN,
                    disable_web_page_preview=True,
                )

        # ── Промпт для складних замовлень ─────────────────
        elif action == "prompt":
            prompt = (
                f"Виконай це фріланс замовлення повністю і якісно.\n\n"
                f"Назва: {a.title}\n\n"
                f"Опис: {a.job.description if a.job else ''}\n\n"
                f"Зроби повний фінальний результат готовий до відправки клієнту."
            )
            await q.message.reply_text(
                f"🤖 *ПРОМПТ ДЛЯ CLAUDE — СКОПІЮЙ:*\n\n"
                f"```\n{prompt}\n```\n\n"
                f"👆 Вставте в claude.ai → отримаєш результат → скинь клієнту\n"
                f"🔗 [Відкрити замовлення]({a.job.url})",
                parse_mode=ParseMode.MARKDOWN,
                disable_web_page_preview=True,
            )

    # ── Вільний текст ─────────────────────────────────────────
    async def handle_text(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        if not self._ok(update):
            return
        await update.effective_message.reply_text(
            "Використовуй /scan або /status. "
            "Або просто чекай — бот сам надсилає замовлення кожні 15 хв 🤖"
        )

    # ── Запуск ────────────────────────────────────────────────
    def run(self):
        app = Application.builder().token(self.token).build()

        app.add_handler(CommandHandler("start",  self.cmd_start))
        app.add_handler(CommandHandler("help",   self.cmd_start))
        app.add_handler(CommandHandler("scan",   self.cmd_scan))
        app.add_handler(CommandHandler("status", self.cmd_status))
        app.add_handler(CommandHandler("pause",  self.cmd_pause))
        app.add_handler(CommandHandler("resume", self.cmd_resume))
        app.add_handler(CallbackQueryHandler(self.handle_callback))
        app.add_handler(MessageHandler(
            filters.TEXT & ~filters.COMMAND, self.handle_text
        ))

        async def on_start(a):
            asyncio.create_task(self.background_loop(a))
            log.info("✅ Бот запущено, фоновий скан активний")

        app.post_init = on_start
        log.info("🚀 Запуск...")
        app.run_polling(drop_pending_updates=True)
