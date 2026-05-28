"""
Модуль скрапинга. В реальной системе тут были бы реальные HTTP-запросы
к Яндекс.Картам / 2GIS / Google Maps / Ozon с ротацией User-Agent и обходом капчи.
Для демонстрации валидируем ссылку через Regex, извлекаем ID компании
и генерируем демо-набор отзывов (5–10 шт.), которые сохраняем в БД.
"""
import re
import random
from datetime import datetime, timedelta
from typing import Optional, List, Dict

PLATFORM_PATTERNS = {
    "yandex": [
        re.compile(r"yandex\.[a-z]+/maps/org/[^/]+/(\d+)", re.I),
        re.compile(r"yandex\.[a-z]+/maps/.+?(\d{6,})", re.I),
    ],
    "2gis": [
        re.compile(r"2gis\.[a-z]+/[a-z0-9_-]+/firm/(\d+)", re.I),
        re.compile(r"2gis\.[a-z]+/.+?firm/(\d+)", re.I),
    ],
    "google": [
        re.compile(r"google\.[a-z./]+/maps/place/[^/]+/.*?!1s([0-9a-zA-Z:]+)", re.I),
        re.compile(r"google\.[a-z./]+/maps/place/([^/?]+)", re.I),
    ],
    "ozon": [
        re.compile(r"ozon\.[a-z]+/seller/[^/]+-(\d+)", re.I),
        re.compile(r"ozon\.[a-z]+/.+?(\d{5,})", re.I),
    ],
}

DEMO_AUTHORS = ["Алексей", "Мария", "Игорь", "Елена", "Дмитрий", "Анна", "Сергей", "Ольга", "Павел", "Наталья"]
DEMO_POSITIVE = [
    "Очень понравилось обслуживание, рекомендую всем!",
    "Быстрая доставка, отличное качество. Спасибо!",
    "Приятная атмосфера и вежливый персонал.",
    "Всё на высшем уровне, обязательно вернусь снова.",
    "Удобный сервис, всё работает идеально.",
]
DEMO_NEUTRAL = [
    "В целом нормально, но есть что улучшить.",
    "Обычный сервис, ничего особенного.",
    "Можно сходить, если рядом находитесь.",
]
DEMO_NEGATIVE = [
    "Долго ждал доставку, очень разочарован.",
    "Курьер был грубым, ничего не объяснил.",
    "Качество товара не соответствует цене.",
    "Поддержка не отвечает уже третий день.",
    "Заказ пришёл повреждённым, обмен не предложили.",
]


def detect_platform_and_id(url: str) -> Optional[Dict[str, str]]:
    """Валидация ссылки + извлечение platform и external_id."""
    if not url or not isinstance(url, str):
        return None
    url = url.strip()
    if not re.match(r"^https?://", url, re.I):
        return None
    for platform, patterns in PLATFORM_PATTERNS.items():
        for pat in patterns:
            m = pat.search(url)
            if m:
                return {"platform": platform, "external_id": m.group(1)}
    # Если не подошло — пробуем угадать по домену
    low = url.lower()
    if "yandex" in low:
        return {"platform": "yandex", "external_id": "unknown"}
    if "2gis" in low:
        return {"platform": "2gis", "external_id": "unknown"}
    if "google" in low and "maps" in low:
        return {"platform": "google", "external_id": "unknown"}
    if "ozon" in low:
        return {"platform": "ozon", "external_id": "unknown"}
    return None


def fetch_initial_reviews(platform: str, external_id: str, count: int = 7) -> List[Dict]:
    """
    Возвращает 5-10 «демо» отзывов. В продакшене тут был бы реальный HTTP-парсинг
    с aiohttp + BeautifulSoup + ротацией прокси.
    """
    count = max(5, min(10, count))
    reviews = []
    now = datetime.utcnow()
    for i in range(count):
        rating = random.choices([1, 2, 3, 4, 5], weights=[1, 1, 2, 3, 4])[0]
        if rating >= 4:
            text = random.choice(DEMO_POSITIVE)
        elif rating == 3:
            text = random.choice(DEMO_NEUTRAL)
        else:
            text = random.choice(DEMO_NEGATIVE)
        reviews.append({
            "author_name": random.choice(DEMO_AUTHORS),
            "rating": rating,
            "review_text": text,
            "publish_date": now - timedelta(days=random.randint(0, 25), hours=random.randint(0, 23)),
        })
    return reviews


def fetch_new_reviews(platform: str, external_id: str) -> List[Dict]:
    """Имитация почасового опроса — 0..2 новых отзыва."""
    n = random.choices([0, 0, 0, 1, 2], weights=[5, 4, 3, 2, 1])[0]
    if n == 0:
        return []
    return fetch_initial_reviews(platform, external_id, count=n) if n >= 5 else [
        fetch_initial_reviews(platform, external_id, count=5)[0] for _ in range(n)
    ]
