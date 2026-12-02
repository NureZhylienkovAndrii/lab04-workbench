def append_knowledge_report(report: str, state: dict) -> str:
    if "kb_status" not in state:
        return report

    status = state.get("kb_status")
    sources = state.get("kb_sources", [])

    statuses = {
        "found": "Релевантний контекст отримано",
        "not_found": "Релевантні фрагменти не знайдено",
        "error": "Помилка отримання контексту",
    }

    lines = [
        report.rstrip(),
        "",
        "## Використання бази знань",
        "",
        f"- Стан пошуку: {statuses.get(status, status)}",
        f"- Кількість фрагментів: {len(sources)}",
        f"- Час пошуку: {state.get('kb_seconds', 0):.3f} с",
        f"- Виклики API ембедингів: {state.get('embedding_calls', 0)}",
        "",
    ]

    if status == "found":
        lines.extend([
            "### Отримані джерела",
            "",
        ])

        for source in sources:
            lines.append(
                f"- {source['citation']} — "
                f"відстань: {source['distance']:.6f}"
            )

        lines.extend([
            "",
            "Наявність джерела не гарантує правильності "
            "всіх сформованих тест-кейсів.",
        ])

    elif status == "not_found":
        lines.append(
            "Тест-кейси сформовано без підтвердження "
            "з бази знань."
        )

    elif status == "error":
        lines.extend([
            f"Тип помилки: {state.get('kb_error', 'Unknown')}",
            "",
            "Генерацію продовжено на основі запиту користувача.",
        ])

    return "\n".join(lines) + "\n"
