# Course enrollment with a waitlist

A small in-memory Python service and command-line app for one course.

## Requirements
Python 3.11 or later (tested on 3.11, 3.12 and 3.13, Linux). No third-party packages.

## Run
From this folder:

    python3 cli.py --capacity 2 --prerequisite CS101

Type `help` for commands. To replay the sample scenario:

    python3 cli.py --capacity 2 --prerequisite CS101 < demo.txt

On Windows use `python` instead of `python3`, and run the replay from Command Prompt
(PowerShell does not support `<`). Windows was not tested.

## Test

    python3 -m unittest -v

## Use as a library

    from enrollment import CourseEnrollmentService

    service = CourseEnrollmentService(capacity=1, prerequisites=["CS101"])
    service.register_learner("asha", ["CS101"])
    print(service.enroll("asha").status)

## Files

| File | Contents |
|---|---|
| `enrollment.py` | Service: all rules and state |
| `cli.py` | Command parsing and output |
| `demo.txt` | Sample scenario |
| `tests/` | Behaviour, concurrency, invariant and CLI tests |
| `DESIGN.md` | Assumptions, design and tradeoffs |
| `AI_USE_RECORD.md` | How AI was used and checked |
| `LIMITATIONS.md` | Known limitations and risks |
