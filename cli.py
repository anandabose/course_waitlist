"""Command-line front end. State lives only as long as the process."""
from __future__ import annotations

import argparse
import sys

from enrollment import CourseEnrollmentService, Result

HELP = """commands:
  register ID [COURSE ...]   add a learner with completed courses
  records ID [COURSE ...]    replace a learner's completed courses
  enroll ID                  request enrollment
  drop ID                    drop an enrolled learner
  status                     show seats and waitlist
  help                       show this text
  quit                       exit"""


def format_result(result: Result) -> str:
    text = f"{result.status.value}: {result.message}"
    if result.promoted:
        text += f" | promoted: {', '.join(result.promoted)}"
    return text


def execute(service: CourseEnrollmentService, line: str) -> str:
    parts = line.split()
    if not parts:
        return ""
    command, args = parts[0].lower(), parts[1:]
    if command == "register" and args:
        return format_result(service.register_learner(args[0], args[1:]))
    if command == "records" and args:
        return format_result(service.set_completed_courses(args[0], args[1:]))
    if command == "enroll" and len(args) == 1:
        return format_result(service.enroll(args[0]))
    if command == "drop" and len(args) == 1:
        return format_result(service.drop(args[0]))
    if command == "status" and not args:
        state = service.snapshot()
        return (f"capacity={state.capacity} free={state.free_seats}\n"
                f"enrolled: {', '.join(state.enrolled) or '-'}\n"
                f"waitlist: {', '.join(state.waitlist) or '-'}")
    if command == "help" and not args:
        return HELP
    return "INVALID_REQUEST: unknown command or wrong arguments (type 'help')"


def positive_int(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Single-course enrollment with a waitlist")
    parser.add_argument("--capacity", type=positive_int, default=2)
    parser.add_argument("--prerequisite", action="append", default=[],
                        help="required course code; repeat for several")
    options = parser.parse_args(argv)
    try:
        service = CourseEnrollmentService(options.capacity, options.prerequisite)
    except ValueError as error:
        parser.error(str(error))
    interactive = sys.stdin.isatty()
    if interactive:
        print(HELP)
    while True:
        if interactive:
            print("> ", end="", flush=True)
        line = sys.stdin.readline()
        if not line or line.strip().lower() == "quit":
            return 0
        if line.lstrip().startswith("#"):
            continue
        output = execute(service, line)
        if output:
            if not interactive:
                print(f"> {line.strip()}")
            print(output)


if __name__ == "__main__":
    sys.exit(main())
