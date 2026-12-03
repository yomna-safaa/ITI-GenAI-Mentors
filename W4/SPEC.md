# Specification: Student Marks Analyzer

## Goal
Create a Python script named `student_marks.py` that reads a CSV of student marks and prints each student's average and letter grade.

## Input
- CSV file path: `marks.csv`
- Required columns:
  - `student_id`
  - `name`
  - `quiz`
  - `midterm`
  - `assigment`
  - `final`
- The script should accept the CSV path as a command-line argument.

## Expected Output Format

Print one line per student. Example:

```
Student: Ahmed | Average: 85.50 | Grade: B
Student: Sara | Average: 92.00 | Grade: A
```

## Letter Grades
- A: 90–100
- B: 80–89.99
- C: 70–79.99
- D: 60–69.99
- F: below 60

## Requirements

- Handle those edge cases:
    - empty file
    - missing mark -> assume 0
    - mark above 100 or below 0

## Validation

Create sample csv files with 3 to 5 students

- Test with `marks.csv`.
- Test with a missing file.
- Make up a `marks_missing.csv` file with some missing values and test with it.
- Test with an empty file
- Test with some values above 100 or below 0
