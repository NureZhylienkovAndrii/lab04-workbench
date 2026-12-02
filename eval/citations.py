import argparse
import json
import re

from html import unescape
from pathlib import Path


CITATION_PATTERN = re.compile(
    r"\[\[[^\]\n]+\]\]"
)

FRAGMENT_PATTERN = re.compile(
    r'<fragment path="[^"]+" distance="[^"]+">\n'
    r'Джерело: (\[\[[^\]\n]+\]\])\n'
)

NOTE_PATTERN = re.compile(
    r'\A<note path="[^"]+">\n'
    r'Назва: [^\n]+\n'
    r'Посилання: (\[\[[^\]\n]+\]\])\n'
)


def extract_citations(text: str) -> set[str]:
    return set(
        CITATION_PATTERN.findall(text or "")
    )


def extract_available_citations(
    observations: list[str]
) -> set[str]:
    citations = set()

    for observation in observations:
        if not isinstance(observation, str):
            continue

        citations.update(
            unescape(citation)
            for citation in FRAGMENT_PATTERN.findall(
                observation
            )
        )

        match = NOTE_PATTERN.search(observation)

        if match:
            citations.add(
                unescape(match.group(1))
            )

    return citations


def citation_title(citation: str) -> str:
    return citation[2:-2].split("#", 1)[0].strip()


def evaluate_citations(
    answer: str,
    observations: list[str],
    expected_notes: list[str] | None = None
) -> dict:
    cited = extract_citations(answer)

    available = extract_available_citations(
        observations
    )

    valid = cited & available
    invalid = cited - available

    groundedness = (
        len(valid) / len(cited)
        if cited else 0.0
    )

    cited_notes = {
        citation_title(citation)
        for citation in valid
    }

    expected = set(expected_notes or [])
    covered = expected & cited_notes

    coverage = (
        len(covered) / len(expected)
        if expected else None
    )

    return {
        "citation_count": len(cited),
        "valid_citation_count": len(valid),
        "invalid_citation_count": len(invalid),
        "groundedness": round(groundedness, 4),
        "valid_citations": sorted(valid),
        "invalid_citations": sorted(invalid),
        "available_citations": sorted(available),
        "cited_notes": sorted(cited_notes),
        "expected_notes": sorted(expected),
        "covered_notes": sorted(covered),
        "missing_notes": sorted(expected - covered),
        "note_coverage": (
            round(coverage, 4)
            if coverage is not None else None
        )
    }


def evaluate_trace(
    data: dict,
    expected_notes: list[str] | None = None
) -> dict:
    result = evaluate_citations(
        data.get("final_answer") or "",
        data.get("observations", []),
        expected_notes
    )

    if data.get("mode") == "oneshot":
        result["groundedness"] = 0.0

    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate answer citations"
    )

    parser.add_argument(
        "files",
        nargs="+",
        type=Path
    )

    args = parser.parse_args()

    for path in args.files:
        data = json.loads(
            path.read_text(encoding="utf-8")
        )

        result = evaluate_trace(
            data,
            data.get("expected_notes")
        )

        print("\n" + "=" * 65)
        print("FILE:", path.name)
        print("=" * 65)

        print(
            json.dumps(
                result,
                ensure_ascii=False,
                indent=2
            )
        )


if __name__ == "__main__":
    main()
