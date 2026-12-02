import pathlib
import subprocess
import sys
import unittest

from cli import execute
from enrollment import CourseEnrollmentService

ROOT = pathlib.Path(__file__).resolve().parent.parent


class CliTests(unittest.TestCase):
    def test_bad_commands_are_reported_and_change_nothing(self):
        s = CourseEnrollmentService(1)
        execute(s, "register a")
        execute(s, "enroll a")
        before = s.snapshot()
        for line in ["fly a", "enroll", "drop a b", "status now", "register"]:
            with self.subTest(line=line):
                self.assertTrue(execute(s, line).startswith("INVALID_REQUEST"))
                self.assertEqual(s.snapshot(), before)

    def test_demo_script_end_to_end(self):
        done = subprocess.run(
            [sys.executable, "cli.py", "--capacity", "2", "--prerequisite", "CS101"],
            input=(ROOT / "demo.txt").read_text(), capture_output=True, text=True,
            cwd=ROOT, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("DROPPED: asha dropped | promoted: chen", done.stdout)
        self.assertIn("enrolled: bina, chen\nwaitlist: esha", done.stdout)


if __name__ == "__main__":
    unittest.main()
