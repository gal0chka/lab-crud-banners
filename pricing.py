from typing import Optional


def calculate_final_price(
    price_kopecks: int, discount_percent: Optional[int] = None
) -> int:
    """Вернуть цену в копейках, округляя половину копейки вверх."""
    if discount_percent is None:
        return price_kopecks

    remaining_percent = 100 - discount_percent
    price_numerator = price_kopecks * remaining_percent
    return (price_numerator + 50) // 100


def format_price(price_kopecks: int) -> str:
    rubles, kopecks = divmod(price_kopecks, 100)
    rubles_text = f"{rubles:,}".replace(",", " ")
    if kopecks:
        return f"{rubles_text},{kopecks:02d} ₽"
    return f"{rubles_text} ₽"
