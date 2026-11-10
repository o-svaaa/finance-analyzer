from app.categorizer import match_category
from app.seed_data import DEFAULT_CATEGORIES, FALLBACK_CATEGORY

RULES = [(name, words) for name, words in DEFAULT_CATEGORIES]


def test_known_word_gives_category():
    assert match_category("Такси домой", RULES) == "Транспорт"
    assert match_category("Магнит у дома", RULES) == "Продукты"
    assert match_category("Стипендия за октябрь", RULES) == "Стипендия"


def test_case_and_yo_are_ignored():
    assert match_category("ПЯТЁРОЧКА", [("Продукты", ["пятерочка"])]) == "Продукты"


def test_unknown_gives_fallback():
    assert match_category("что-то непонятное", RULES) == FALLBACK_CATEGORY
    assert match_category("", RULES) == FALLBACK_CATEGORY


def test_priority_is_order_of_rules():
    rules = [("А", ["кофе"]), ("Б", ["кофе"])]
    assert match_category("кофе", rules) == "А"


def test_at_least_ten_default_categories():
    assert len(DEFAULT_CATEGORIES) >= 10
    assert DEFAULT_CATEGORIES[-1][0] == FALLBACK_CATEGORY
