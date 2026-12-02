from copy import deepcopy


DEMO_SOURCES = [
    {
        "title": "Подряпини",
        "heading": "Приклад",
        "citation": "[[Подряпини#Приклад]]",
        "path": "Дефекти/Подряпини.md",
        "uri": None,
    }
]


DEMO_CASES = [
    {
        "id": "DEMO-TC-001",
        "title": "Виявлення центральної подряпини",
        "preconditions": (
            "Підготовлено зображення оптичної лінзи "
            "з видимою подряпиною в центральній області."
        ),
        "input_data": (
            "Зображення лінзи на світлому фоні "
            "з центральною подряпиною."
        ),
        "steps": [
            "Завантажити зображення лінзи.",
            "Запустити аналіз поверхні.",
            "Перевірити позначення кандидатів дефектів.",
        ],
        "expected_result": (
            "Кандидат подряпини позначено "
            "у відповідній області зображення."
        ),
        "priority": "high",
    },
    {
        "id": "DEMO-TC-002",
        "title": "Подряпина поблизу контуру",
        "preconditions": (
            "Підготовлено зображення лінзи "
            "з периферійною подряпиною."
        ),
        "input_data": (
            "Зображення з подряпиною "
            "поблизу межі оптичної лінзи."
        ),
        "steps": [
            "Завантажити тестове зображення.",
            "Запустити визначення контуру та дефектів.",
            "Перевірити вплив внутрішньої маски.",
        ],
        "expected_result": (
            "Зафіксовано результат виявлення "
            "периферійної подряпини та можливий "
            "вплив обмежень внутрішньої маски."
        ),
        "priority": "high",
    },
    {
        "id": "DEMO-TC-003",
        "title": "Перевірка лінзи без дефектів",
        "preconditions": (
            "Підготовлено контрольне зображення "
            "лінзи без видимих дефектів."
        ),
        "input_data": (
            "Зображення чистої лінзи "
            "на світлому фоні."
        ),
        "steps": [
            "Завантажити контрольне зображення.",
            "Запустити аналіз поверхні.",
            "Перевірити кількість позначених дефектів.",
        ],
        "expected_result": (
            "Очікується відсутність хибних "
            "позначень подряпин. Фактичні "
            "спрацювання підлягають фіксації."
        ),
        "priority": "medium",
    },
    {
        "id": "DEMO-TC-004",
        "title": "Аналіз низькоконтрастного зображення",
        "preconditions": (
            "Підготовлено зображення "
            "зі зниженим контрастом."
        ),
        "input_data": (
            "Зображення лінзи з недостатньо "
            "вираженими деталями поверхні."
        ),
        "steps": [
            "Завантажити зображення.",
            "Запустити аналіз.",
            "Зафіксувати результат обробки.",
        ],
        "expected_result": (
            "Результат аналізу доступний "
            "для перевірки тестувальником. "
            "Допустимий рівень контрасту "
            "потребує уточнення."
        ),
        "priority": "low",
    },
]


DEMO_ASSUMPTIONS = [
    "Наведено фіксований демонстраційний набір.",
    "Фактичне виконання тест-кейсів не здійснюється.",
    "Числові критерії приймання потребують уточнення.",
    "Схвалення рецензентами є імітацією.",
]


DEMO_NODES = [
    ("intake", "Перевірка вхідного запиту"),
    ("retrieve_context", "Отримання контексту бази знань"),
    ("test_designer", "Формування тест-кейсів"),
    ("format_check", "Перевірка структури тест-кейсів"),
    ("edge_case_reviewer", "Перевірка граничних випадків"),
    ("requirements_reviewer", "Перевірка вимог"),
    ("reviews", "Об'єднання результатів рецензування"),
    ("gate", "Прийняття рішення"),
    ("publish", "Формування підсумкового звіту"),
]


def demo_ask(question):
    return {
        "question": question,
        "answer": (
            "**Демонстраційна відповідь.**\n\n"
            "У програмній системі контролю якості "
            "оптичних лінз для пошуку кандидатів "
            "подряпин використовуються алгоритми "
            "Canny та HoughLinesP.\n\n"
            "Внутрішня маска обмежує область "
            "аналізу, тому дефекти поблизу контуру "
            "можуть потребувати додаткової перевірки.\n\n"
            "Приклад джерела: "
            "[[Подряпини#Приклад]].\n\n"
            "Це заздалегідь підготовлена відповідь, "
            "а не результат виконання Gemini "
            "або пошуку в ChromaDB."
        ),
        "status": "success",
        "stop_reason": "demo",
        "sources": deepcopy(DEMO_SOURCES),
        "llm_calls": 0,
        "embedding_calls": 0,
        "tokens": None,
        "seconds": 0.0,
        "tool_calls": 0,
        "search_calls": 0,
        "read_calls": 0,
        "steps": 0,
        "trace": [],
        "error": "",
    }


def build_demo_report(request, cases):
    lines = [
        "# Демонстраційний набір тест-кейсів",
        "",
        "**Режим: імітація роботи агентів.**",
        "",
        f"Вхідний запит: {request}",
        "",
        "Наведений набір є фіксованим прикладом "
        "і не генерується відповідно до запиту.",
        "",
        "## Тест-кейси",
        "",
    ]

    for case in cases:
        lines.extend([
            f"### {case['id']} — {case['title']}",
            "",
            f"Початкові умови: {case['preconditions']}",
            "",
            f"Вхідні дані: {case['input_data']}",
            "",
            "Кроки виконання:",
        ])

        for index, step in enumerate(
            case["steps"], start=1
        ):
            lines.append(f"{index}. {step}")

        lines.extend([
            "",
            f"Очікуваний результат: "
            f"{case['expected_result']}",
            "",
            f"Пріоритет: {case['priority']}",
            "",
        ])

    lines.extend([
        "## Припущення та обмеження",
        "",
    ])

    lines.extend(
        f"- {item}"
        for item in DEMO_ASSUMPTIONS
    )

    lines.extend([
        "",
        "## Приклад джерела",
        "",
        "[[Подряпини#Приклад]]",
    ])

    return "\n".join(lines)


def demo_team(request, on_event=None):
    trace = []

    for node_name, label in DEMO_NODES:
        event = {
            "node_name": node_name,
            "label": label,
            "iteration": 1,
            "partial": False,
            "route": None,
            "t": 0.0,
        }

        trace.append(event)

        if on_event is not None:
            on_event(event)

    cases = deepcopy(DEMO_CASES)

    edge_review = {
        "approved": True,
        "issues": [],
        "summary": (
            "Демонстраційна рецензія: "
            "представлено позитивні, негативні "
            "та граничні сценарії."
        ),
    }

    requirements_review = {
        "approved": True,
        "issues": [],
        "summary": (
            "Демонстраційна рецензія: "
            "набір містить необхідні поля "
            "та явно зазначені обмеження."
        ),
    }

    return {
        "request": request,
        "status": "approved",
        "stop_reason": "demo",
        "drafts": 1,
        "test_cases": cases,
        "assumptions": deepcopy(DEMO_ASSUMPTIONS),
        "edge_review": edge_review,
        "requirements_review": requirements_review,
        "reviews": {
            "edge_review": edge_review,
            "requirements_review": requirements_review,
        },
        "sources": deepcopy(DEMO_SOURCES),
        "kb_status": "demo",
        "report": build_demo_report(request, cases),
        "llm_calls": 0,
        "embedding_calls": 0,
        "tokens": None,
        "seconds": 0.0,
        "trace": trace,
        "error": "",
    }
