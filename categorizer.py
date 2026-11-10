from .seed_data import FALLBACK_CATEGORY


def normalize(text: str) -> str:
    """Приводит текст к нижнему регистру и заменяет «ё» на «е»."""
    return (text or "").lower().replace("ё", "е")


def match_category(description: str, rules: list[tuple[str, list[str]]]) -> str:
    """Возвращает название категории по ключевым словам в описании.

    rules — список пар (название категории, ключевые слова) в порядке приоритета.
    Если ни одно слово не найдено, возвращается «Прочее».
    """
    text = normalize(description)
    for name, keywords in rules:
        for word in keywords:
            word = normalize(word).strip()
            if word and word in text:
                return name
    return FALLBACK_CATEGORY
