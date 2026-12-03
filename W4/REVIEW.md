- I noticed the tests log file included a test case `python student_marks.py empty_marks.csv` which returns error: `Error: empty CSV file` 
    - but there is no `empty_marks.csv` created in the first place .. how did it run?
    - when I ran it manually it returned as expected: `Error: file not found: empty_marks.csv`
    - So: Agent assumes it ran test cases and succeeded when they did not!

- For missing values: I noticed the script raised an error . though I want it to assume missing as 0.

- Edited SPEC.md and then prompted agent: `I updated SPEC.md and instructions file, update the script accordingly if needed`
