"""Verified information about optical lens defects.

Sources:
ISO 10110-7:2017, Surface imperfections.
ANSI/OEOSC OP1.002-2006, section 2.1.
Edmund Optics, Understanding Optical Specifications:
https://www.edmundoptics.com/knowledge-center/application-notes/optics/understanding-optical-specifications/
Newport, Optical Surfaces:
https://www.newport.com/n/optical-surfaces
"""

DEFECTS: dict[str, str] = {
    "scratch": (
        "Подряпина — видовжене пошкодження оптичної поверхні. "
        "Може збільшувати розсіювання світла."
    ),
    "dig": (
        "Вибоїна — локальне заглиблення на оптичній поверхні, "
        "яке може мати округлу або неправильну форму."
    ),
    "crack": (
        "Тріщина — порушення цілісності матеріалу оптичного елемента. "
        "Може бути вираженою або малопомітною."
    ),
    "chip": (
        "Скол — втрата частини матеріалу оптичного елемента "
        "внаслідок його руйнування, зокрема поблизу краю лінзи."
    ),
    "bubble": (
        "Бульбашка — внутрішня порожнина в оптичному склі. "
        "Може спричиняти розсіювання світла та зменшення контрастності."
    ),
    "inclusion": (
        "Включення — стороння неоднорідність усередині оптичного скла, "
        "наприклад тверда частинка або кристал."
    ),
    "contamination": (
        "Забруднення — наявність сторонніх частинок на оптичній "
        "поверхні, наприклад пилу."
    ),
    "coating_defect": (
        "Дефект оптичного покриття — локальна недосконалість "
        "нанесеного шару, наприклад подряпина, пора або пропуск покриття."
    ),
}

NOT_FOUND = "NOT_FOUND"


def normalize_name(name: str) -> str:
    """Normalize a defect identifier."""
    return "_".join(name.strip().lower().replace("-", " ").replace("_", " ").split())


def lookup_defect(name: str) -> str:
    """Return verified information about one optical lens defect.

    Use for scratch, dig, crack, chip, bubble, inclusion,
    contamination or coating_defect.

    Args:
        name: A lowercase English defect identifier.

    Returns:
        Verified description or a string starting with NOT_FOUND.
    """
    key = normalize_name(name)

    if key not in DEFECTS:
        return f"{NOT_FOUND}: no verified information about '{name}'."

    return f"{key}: {DEFECTS[key]}"


def list_defects() -> str:
    """Return identifiers of all known optical lens defects."""
    return ", ".join(sorted(DEFECTS))


DETECTION_METHODS: dict[str, str] = {
    "scratch": (
        "Візуальний контроль із темнопольним або косим "
        "освітленням та аналіз видовжених неоднорідностей "
        "на зображенні поверхні."
    ),
    "dig": ("Оптична мікроскопія та аналіз локальних неоднорідностей поверхні."),
    "crack": (
        "Оптичний контроль зі збільшенням та аналіз "
        "лінійних порушень цілісності матеріалу."
    ),
    "chip": (
        "Контроль контуру оптичного елемента за допомогою "
        "зображення з контрастним фоновим освітленням."
    ),
    "bubble": (
        "Контроль у прохідному світлі для виявлення "
        "внутрішніх порожнин оптичного матеріалу."
    ),
    "inclusion": ("Оптичний контроль у прохідному світлі з використанням збільшення."),
    "contamination": (
        "Візуальний контроль поверхні з контрастним "
        "освітленням та аналізом локальних частинок."
    ),
    "coating_defect": (
        "Контроль поверхні у відбитому світлі "
        "та аналіз неоднорідностей оптичного покриття."
    ),
}


def suggest_detection_method(name: str) -> str:
    """Return a suggested inspection method for a named optical defect."""
    key = normalize_name(name)

    if key not in DETECTION_METHODS:
        return f"{NOT_FOUND}: no detection method available for '{name}'."

    return f"{key}: {DETECTION_METHODS[key]}"
