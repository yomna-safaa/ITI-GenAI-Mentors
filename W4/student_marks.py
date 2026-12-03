import argparse
import csv
import sys
from pathlib import Path


REQUIRED_COLUMNS = (
    "student_id",
    "name",
    "quiz",
    "midterm",
    "assigment",
    "final",
)
MARK_COLUMNS = ("quiz", "midterm", "assigment", "final")


def letter_grade(average: float) -> str:
    if average >= 90:
        return "A"
    if average >= 80:
        return "B"
    if average >= 70:
        return "C"
    if average >= 60:
        return "D"
    return "F"


def parse_mark(row: dict[str, str], column: str) -> float:
    raw_value = (row.get(column) or "").strip()
    if not raw_value:
        raise ValueError(f"missing mark for {column}")

    try:
        mark = float(raw_value)
    except ValueError as error:
        raise ValueError(f"invalid mark for {column}: {raw_value}") from error

    if mark > 100:
        raise ValueError(f"mark above 100 for {column}: {mark}")
    if mark < 0:
        raise ValueError(f"mark below 0 for {column}: {mark}")
    return mark


def analyze_csv(csv_path: str) -> int:
    path = Path(csv_path)

    if not path.is_file():
        print(f"Error: file not found: {path}", file=sys.stderr)
        return 1

    try:
        with path.open("r", newline="", encoding="utf-8-sig") as csv_file:
            reader = csv.DictReader(csv_file)

            if (
                reader.fieldnames is None
                or not any(field and field.strip() for field in reader.fieldnames)
            ):
                print("Error: empty CSV file")
                return 1

            missing_columns = [
                column for column in REQUIRED_COLUMNS if column not in reader.fieldnames
            ]
            if missing_columns:
                print(
                    "Error: missing required columns: "
                    + ", ".join(missing_columns),
                    file=sys.stderr,
                )
                return 1

            student_count = 0
            invalid_count = 0

            for line_number, row in enumerate(reader, start=2):
                name = (row.get("name") or "").strip()
                if not name:
                    print(
                        f"Error: line {line_number}: missing student name",
                        file=sys.stderr,
                    )
                    invalid_count += 1
                    continue

                try:
                    marks = [parse_mark(row, column) for column in MARK_COLUMNS]
                except ValueError as error:
                    print(
                        f"Error: line {line_number}: {name}: {error}",
                        file=sys.stderr,
                    )
                    invalid_count += 1
                    continue

                average = sum(marks) / len(marks)
                print(
                    f"Student: {name} | Average: {average:.2f} "
                    f"| Grade: {letter_grade(average)}"
                )
                student_count += 1

            if student_count == 0:
                if invalid_count == 0:
                    print("Error: empty CSV file (no student records)")
                    return 1
                return 1

            return 0
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        print(f"Error: could not read CSV file: {error}", file=sys.stderr)
        return 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Read student marks from a CSV file and print averages and grades."
    )
    parser.add_argument("csv_path", help="Path to the marks CSV file")
    args = parser.parse_args()
    return analyze_csv(args.csv_path)


if __name__ == "__main__":
    raise SystemExit(main())
