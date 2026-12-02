import argparse
import csv
import json
from pathlib import Path
from statistics import mean, median, stdev


def calculate_sus(answers):
    if len(answers) != 10:
        raise ValueError("Expected exactly 10 answers")

    if any(type(value) is not int or not 1 <= value <= 5 for value in answers):
        raise ValueError("Answers must be integers from 1 to 5")

    adjusted = [
        value - 1 if index % 2 == 0 else 5 - value
        for index, value in enumerate(answers)
    ]

    return sum(adjusted) * 2.5


def evaluate(path):
    results = []
    respondents = set()

    with Path(path).open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            respondent = row["respondent"].strip()

            if not respondent or respondent in respondents:
                raise ValueError("Invalid or duplicate respondent")

            respondents.add(respondent)

            answers = [
                int(row[f"q{index}"])
                for index in range(1, 11)
            ]

            results.append({
                "respondent": respondent,
                "answers": answers,
                "score": calculate_sus(answers),
            })

    if len(results) < 3:
        raise ValueError("At least three respondents are required")

    scores = [item["score"] for item in results]

    return {
        "respondents": len(results),
        "individual_results": results,
        "mean": round(mean(scores), 2),
        "median": round(median(scores), 2),
        "minimum": min(scores),
        "maximum": max(scores),
        "sample_std": round(stdev(scores), 2),
        "benchmark": 68,
        "benchmark_difference": round(mean(scores) - 68, 2),
        "above_benchmark": sum(score > 68 for score in scores),
    }


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("input", type=Path)

    parser.add_argument(
        "--output",
        type=Path,
        default=Path("eval/sus_results.json"),
    )

    args = parser.parse_args()

    result = evaluate(args.input)

    output = json.dumps(
        result,
        ensure_ascii=False,
        indent=2,
    )

    args.output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    args.output.write_text(output + "\n", encoding="utf-8")

    print(output)


if __name__ == "__main__":
    main()
