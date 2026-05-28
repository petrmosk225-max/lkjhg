import json
import httpx
from typing import Optional
from app.config import GROQ_API_KEY, GROQ_BASE_URL, GROQ_MODEL

# Жесткий лимит токенов и запросов (защита кошелька)
MAX_TOKENS = 400
TIMEOUT = 25.0


class GroqService:
    def __init__(self):
        self.api_key = GROQ_API_KEY
        self.base_url = GROQ_BASE_URL.rstrip("/")
        self.model = GROQ_MODEL

    async def _chat(self, system: str, user: str, max_tokens: int = MAX_TOKENS) -> Optional[str]:
        if not self.api_key:
            return None
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": max_tokens,
            "temperature": 0.6,
        }
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                r = await client.post(url, headers=headers, json=payload)
                r.raise_for_status()
                data = r.json()
                return data["choices"][0]["message"]["content"].strip()
        except Exception as e:
            print(f"[Groq] error: {e}")
            return None

    async def generate_reply(self, author: str, rating: int, text: str, email: str = "support@omnivox.app") -> str:
        system = (
            "Ты — профессиональный и вежливый менеджер поддержки нашего сайта. "
            "Твоя задача — генерировать автоматические ответы на отзывы клиентов. "
            "Ответ должен быть на русском языке, кратким (до 3 предложений), живым и без штампов. "
            f"Если отзыв положительный (4-5 звезд) — искренне поблагодари. "
            f"Если отзыв негативный (1-3 звезды) — извинись за неудобства, скажи, что мы уже передали информацию руководству, и предложи написать на почту {email}. "
            "Верни ответ строго в JSON формате: {\"reply\": \"текст ответа\"}."
        )
        user = f"Автор: {author}\nОценка: {rating}/5\nТекст: {text}"
        raw = await self._chat(system, user, max_tokens=300)
        if not raw:
            return self._fallback_reply(rating, author)
        try:
            # извлекаем JSON даже если есть лишний текст
            start = raw.find("{")
            end = raw.rfind("}")
            if start >= 0 and end > start:
                obj = json.loads(raw[start:end + 1])
                return obj.get("reply", "").strip() or self._fallback_reply(rating, author)
        except Exception:
            pass
        return raw

    async def analyze_sentiment(self, text: str) -> str:
        system = (
            "Проанализируй тональность отзыва. Верни только одно слово в нижнем регистре внутри JSON "
            "{\"sentiment\": \"значение\"}: positive (если отзыв хороший), negative (если есть жалобы "
            "или недовольство) или neutral (если отзыв информационный или нейтральный). "
            "Никакого другого текста, кроме этого слова, возвращать нельзя."
        )
        raw = await self._chat(system, text, max_tokens=20)
        if not raw:
            return self._fallback_sentiment(text)
        try:
            start = raw.find("{")
            end = raw.rfind("}")
            if start >= 0 and end > start:
                obj = json.loads(raw[start:end + 1])
                val = str(obj.get("sentiment", "")).lower().strip()
                if val in ("positive", "negative", "neutral"):
                    return val
        except Exception:
            pass
        low = raw.lower()
        for k in ("positive", "negative", "neutral"):
            if k in low:
                return k
        return self._fallback_sentiment(text)

    async def summarize_complaints(self, texts: list[str]) -> str:
        if not texts:
            return "За последний месяц негативных отзывов не зафиксировано."
        system = (
            "Перед тобой список негативных отзывов от клиентов за месяц. "
            "Твоя задача — сгруппировать их по ключевым проблемам, подсчитать примерное процентное "
            "соотношение и выдать владельцу бизнеса краткую емкую выжимку. "
            "Формат вывода строго в JSON: {\"report\": \"70% жалоб связаны с долгой доставкой, 20% — с грубостью курьера, 10% — с качеством товара\"}. "
            "Пиши строго по делу, без приветствий и вступлений."
        )
        joined = "\n---\n".join(texts[:80])
        raw = await self._chat(system, joined, max_tokens=400)
        if not raw:
            return "Сервис аналитики временно недоступен. Попробуйте позже."
        try:
            start = raw.find("{")
            end = raw.rfind("}")
            if start >= 0 and end > start:
                obj = json.loads(raw[start:end + 1])
                return obj.get("report", "").strip() or raw
        except Exception:
            pass
        return raw

    @staticmethod
    def _fallback_reply(rating: int, author: str) -> str:
        if rating >= 4:
            return f"{author}, спасибо большое за тёплый отзыв! Нам очень приятно, ждём вас снова."
        return (
            f"{author}, приносим извинения за неудобства. Мы передали информацию руководству "
            "и обязательно разберёмся. Напишите нам на support@omnivox.app — компенсируем."
        )

    @staticmethod
    def _fallback_sentiment(text: str) -> str:
        low = text.lower()
        neg_words = ["плох", "ужас", "груб", "медлен", "не работ", "долго", "обман", "не понрав", "разочаров"]
        pos_words = ["отлич", "супер", "класс", "понрав", "рекоменд", "хорош", "быстро", "вкус"]
        if any(w in low for w in neg_words):
            return "negative"
        if any(w in low for w in pos_words):
            return "positive"
        return "neutral"


groq_service = GroqService()
