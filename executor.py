"""
core/executor.py
Claude аналізує замовлення, виконує його і повертає готовий результат.
"""
import logging
import json
import re
import os
from dataclasses import dataclass
from typing import Optional
import anthropic
from core.scanner import RawJob

log = logging.getLogger("executor")


@dataclass
class JobAnalysis:
    uid: str
    title: str
    # Коротко
    what_in_2_words: str        # "Telegram бот для ресторану"
    how_in_2_words: str         # "Python + Claude API"
    # Деталі
    complexity: str             # SIMPLE / MEDIUM / COMPLEX
    estimated_minutes: int      # скільки хвилин займе
    suggested_price_usd: int    # рекомендована ціна
    can_auto_deliver: bool      # чи може бот скинути без тебе
    # Готові тексти
    client_reply_en: str        # відповідь клієнту на англ
    # Результат
    result_type: str            # "code" / "text" / "file"
    result_content: str         # готовий результат (код або текст)
    result_filename: str        # ім'я файлу для відправки
    # Оригінал
    job: RawJob = None


ANALYZER_PROMPT = """Ти AI фріланс виконавець. Проаналізуй замовлення і дай JSON відповідь.

ЗАМОВЛЕННЯ:
Назва: {title}
Опис: {description}
Бюджет: {budget}
Платформа: {source}

Відповідь ТІЛЬКИ JSON (без markdown, без пояснень):
{{
  "what_in_2_words": "Що потрібно (2-4 слова українською)",
  "how_in_2_words": "Як зробити (2-4 слова)",
  "complexity": "SIMPLE або MEDIUM або COMPLEX",
  "estimated_minutes": 30,
  "suggested_price_usd": 50,
  "can_auto_deliver": true,
  "client_reply_en": "Повний текст відповіді клієнту на англійській. Представся як досвідчений AI фахівець, скажи що можеш виконати, вкажи ціну та терміни. 3-4 речення. Звучи природньо.",
  "result_type": "code або text або file",
  "result_filename": "result.py або result.txt або result.md"
}}

can_auto_deliver = true якщо замовлення — текст, контент, простий скрипт, переклад, резюме, email.
can_auto_deliver = false якщо потрібен акаунт клієнта або специфічні дані яких у нас немає.
complexity = SIMPLE якщо < 1 год, MEDIUM 1-4 год, COMPLEX > 4 год."""

EXECUTOR_PROMPT = """Ти топовий AI фріланс виконавець. Виконай це замовлення повністю і якісно.

ЗАМОВЛЕННЯ:
Назва: {title}
Повний опис: {description}

ІНСТРУКЦІЇ:
- Виконай завдання повністю, не частково
- Якщо це код — напиши повний робочий код з коментарями
- Якщо це текст — напиши повний фінальний текст
- Якщо це резюме/документ — зроби повний документ
- Якщо це переклад — переклади повністю
- Якщо бракує деталей — зроби найкращий варіант самостійно
- НЕ питай уточнень — просто виконуй

Результат має бути готовим до відправки клієнту БЕЗ змін."""


class JobExecutor:
    def __init__(self, api_key: str):
        self.claude = anthropic.Anthropic(api_key=api_key)

    def _call(self, prompt: str, max_tokens: int = 2000) -> str:
        try:
            r = self.claude.messages.create(
                model="claude-opus-4-5",
                max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt}]
            )
            return r.content[0].text.strip()
        except Exception as e:
            log.error(f"Claude error: {e}")
            return ""

    def analyze(self, job: RawJob) -> Optional[JobAnalysis]:
        """Крок 1: аналізуємо замовлення"""
        raw = self._call(
            ANALYZER_PROMPT.format(
                title=job.title,
                description=job.description,
                budget=job.budget,
                source=job.source,
            ),
            max_tokens=800,
        )
        try:
            m = re.search(r'\{.*\}', raw, re.DOTALL)
            if not m:
                return None
            data = json.loads(m.group(0))
            return JobAnalysis(
                uid=job.uid,
                title=job.title,
                what_in_2_words=data.get("what_in_2_words", job.title[:40]),
                how_in_2_words=data.get("how_in_2_words", "Claude AI"),
                complexity=data.get("complexity", "MEDIUM"),
                estimated_minutes=int(data.get("estimated_minutes", 60)),
                suggested_price_usd=int(data.get("suggested_price_usd", 50)),
                can_auto_deliver=bool(data.get("can_auto_deliver", True)),
                client_reply_en=data.get("client_reply_en", "Hi! I can help with this."),
                result_type=data.get("result_type", "text"),
                result_content="",
                result_filename=data.get("result_filename", "result.txt"),
                job=job,
            )
        except Exception as e:
            log.error(f"Analyze parse: {e}\nRaw: {raw[:200]}")
            return None

    def execute(self, analysis: JobAnalysis) -> JobAnalysis:
        """Крок 2: виконуємо замовлення"""
        result = self._call(
            EXECUTOR_PROMPT.format(
                title=analysis.title,
                description=analysis.job.description if analysis.job else "",
            ),
            max_tokens=3000,
        )
        analysis.result_content = result

        # Зберігаємо файл локально
        safe_name = re.sub(r'[^\w\-.]', '_', analysis.result_filename)
        path = f"/tmp/{analysis.uid}_{safe_name}"
        with open(path, "w", encoding="utf-8") as f:
            f.write(result)
        analysis._file_path = path

        return analysis

    def run(self, job: RawJob) -> Optional[JobAnalysis]:
        """Повний пайплайн: аналіз → виконання"""
        analysis = self.analyze(job)
        if not analysis:
            return None
        if analysis.can_auto_deliver:
            analysis = self.execute(analysis)
        return analysis
