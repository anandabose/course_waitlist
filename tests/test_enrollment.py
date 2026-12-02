import random
import threading
import time
import unittest

from enrollment import CourseEnrollmentService, Status

REQ = "CS101"


def make(capacity=1, eligible=(), ineligible=()):
    service = CourseEnrollmentService(capacity, [REQ])
    for name in eligible:
        service.register_learner(name, [REQ])
    for name in ineligible:
        service.register_learner(name)
    return service


class Base(unittest.TestCase):
    def assertState(self, service, enrolled=(), waitlist=()):
        state = service.snapshot()
        self.assertEqual(state.enrolled, tuple(enrolled))
        self.assertEqual(state.waitlist, tuple(waitlist))


class CapacityTests(Base):
    def test_enrolls_when_seat_available(self):
        s = make(2, ["a", "b"])
        self.assertEqual(s.enroll("a").status, Status.ENROLLED)
        self.assertEqual(s.enroll("b").status, Status.ENROLLED)
        self.assertState(s, ["a", "b"])
        self.assertEqual(s.snapshot().free_seats, 0)

    def test_waitlists_when_full(self):
        s = make(1, ["a", "b"])
        s.enroll("a")
        self.assertEqual(s.enroll("b").status, Status.WAITLISTED)
        self.assertState(s, ["a"], ["b"])


class DuplicateTests(Base):
    def test_repeat_enroll_of_enrolled_learner(self):
        s = make(2, ["a"])
        s.enroll("a")
        self.assertEqual(s.enroll("a").status, Status.ALREADY_ENROLLED)
        self.assertState(s, ["a"])

    def test_repeat_enroll_of_waitlisted_learner_keeps_position(self):
        s = make(1, ["a", "b", "c"])
        for name in "abc":
            s.enroll(name)
        self.assertEqual(s.enroll("b").status, Status.ALREADY_WAITLISTED)
        self.assertState(s, ["a"], ["b", "c"])

    def test_duplicate_registration_does_not_overwrite_records(self):
        s = make(1, ["a"])
        self.assertEqual(s.register_learner("a").status, Status.LEARNER_EXISTS)
        self.assertEqual(s.enroll("a").status, Status.ENROLLED)


class PromotionTests(Base):
    def test_promotes_in_fifo_order(self):
        s = make(1, ["a", "z", "m"])  # names out of alphabetical order on purpose
        for name in ["a", "z", "m"]:
            s.enroll(name)
        result = s.drop("a")
        self.assertEqual((result.status, result.promoted), (Status.DROPPED, ("z",)))
        self.assertState(s, ["z"], ["m"])
        self.assertEqual(s.drop("z").promoted, ("m",))
        self.assertState(s, ["m"])

    def test_drop_with_empty_waitlist_frees_seat(self):
        s = make(1, ["a"])
        s.enroll("a")
        self.assertEqual(s.drop("a").promoted, ())
        self.assertEqual(s.snapshot().free_seats, 1)

    def test_dropped_learner_rejoins_at_the_back(self):
        s = make(1, ["a", "b", "c"])
        for name in "abc":
            s.enroll(name)
        s.drop("a")
        self.assertEqual(s.enroll("a").status, Status.WAITLISTED)
        self.assertState(s, ["b"], ["c", "a"])


class PrerequisiteTests(Base):
    def test_ineligible_is_not_enrolled(self):
        s = make(1, ineligible=["x"])
        result = s.enroll("x")
        self.assertEqual(result.status, Status.NOT_ELIGIBLE)
        self.assertIn(REQ, result.message)
        self.assertState(s)

    def test_ineligible_is_not_waitlisted(self):
        s = make(1, ["a"], ["x"])
        s.enroll("a")
        self.assertEqual(s.enroll("x").status, Status.NOT_ELIGIBLE)
        self.assertState(s, ["a"])

    def test_all_prerequisites_are_required(self):
        s = CourseEnrollmentService(1, ["CS101", "MA101"])
        s.register_learner("a", ["CS101"])
        self.assertEqual(s.enroll("a").status, Status.NOT_ELIGIBLE)

    def test_no_prerequisites_means_everyone_is_eligible(self):
        s = CourseEnrollmentService(1)
        s.register_learner("a")
        self.assertEqual(s.enroll("a").status, Status.ENROLLED)

    def test_promotion_skips_ineligible_but_keeps_their_place(self):
        s = make(1, ["a", "b", "c"])
        for name in "abc":
            s.enroll(name)
        s.set_completed_courses("b", [])
        self.assertEqual(s.drop("a").promoted, ("c",))
        self.assertState(s, ["c"], ["b"])

    def test_seat_stays_free_if_nobody_waiting_is_eligible(self):
        s = make(1, ["a", "b"])
        s.enroll("a")
        s.enroll("b")
        s.set_completed_courses("b", [])
        self.assertEqual(s.drop("a").promoted, ())
        self.assertState(s, [], ["b"])

    def test_regaining_eligibility_fills_free_seat(self):
        s = make(1, ["a", "b", "c"])
        s.enroll("a")
        s.enroll("b")
        s.set_completed_courses("b", [])
        s.drop("a")
        self.assertEqual(s.set_completed_courses("b", [REQ]).promoted, ("b",))
        self.assertEqual(s.enroll("c").status, Status.WAITLISTED)
        self.assertState(s, ["b"], ["c"])

    def test_enrolled_learner_is_not_removed_if_records_change(self):
        s = make(1, ["a"])
        s.enroll("a")
        s.set_completed_courses("a", [])
        self.assertState(s, ["a"])


class InvalidRequestTests(Base):
    def setUp(self):
        self.s = make(1, ["a", "b", "c"])
        self.s.enroll("a")
        self.s.enroll("b")
        self.before = self.s.snapshot()

    def check(self, result, status):
        self.assertEqual(result.status, status)
        self.assertEqual(result.promoted, ())
        self.assertTrue(result.message)
        self.assertEqual(self.s.snapshot(), self.before)

    def test_malformed_ids(self):
        for bad in ["", "   ", " a", None, 7, ["a"]]:
            with self.subTest(bad=bad):
                self.check(self.s.enroll(bad), Status.INVALID_REQUEST)
                self.check(self.s.drop(bad), Status.INVALID_REQUEST)
                self.check(self.s.register_learner(bad), Status.INVALID_REQUEST)

    def test_malformed_course_records(self):
        for bad in ["CS101", None, 5, [""], [3]]:
            with self.subTest(bad=bad):
                self.check(self.s.set_completed_courses("a", bad), Status.INVALID_REQUEST)

    def test_unknown_learner(self):
        self.check(self.s.enroll("nobody"), Status.UNKNOWN_LEARNER)
        self.check(self.s.drop("nobody"), Status.UNKNOWN_LEARNER)
        self.check(self.s.set_completed_courses("nobody", []), Status.UNKNOWN_LEARNER)

    def test_drop_without_enrollment(self):
        self.check(self.s.drop("c"), Status.NOT_ENROLLED)

    def test_drop_of_waitlisted_learner_changes_nothing(self):
        self.check(self.s.drop("b"), Status.NOT_ENROLLED)

    def test_repeated_drop_promotes_only_once(self):
        self.s.enroll("c")
        self.s.drop("a")
        self.before = self.s.snapshot()
        self.check(self.s.drop("a"), Status.NOT_ENROLLED)
        self.assertState(self.s, ["b"], ["c"])

    def test_bad_configuration(self):
        for capacity in [0, -1, 1.5, "2", True]:
            with self.subTest(capacity=capacity), self.assertRaises(ValueError):
                CourseEnrollmentService(capacity)
        with self.assertRaises(ValueError):
            CourseEnrollmentService(1, "CS101")


def run_together(calls):
    """Start one thread per call, release them at once, return the results."""
    barrier = threading.Barrier(len(calls))
    results = [None] * len(calls)

    def worker(index, call):
        barrier.wait()
        results[index] = call()

    threads = [threading.Thread(target=worker, args=pair) for pair in enumerate(calls)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
    return results


class SlowSeatCount(dict):
    """Pauses after the seat count is read, so that a missing lock shows up reliably."""

    def __len__(self):
        count = super().__len__()
        time.sleep(0.002)
        return count


class ConcurrencyTests(Base):
    def test_check_and_write_are_atomic(self):
        names = [f"u{i}" for i in range(20)]
        s = CourseEnrollmentService(2)
        s._enrolled = SlowSeatCount()
        for name in names:
            s.register_learner(name)
        run_together([lambda n=n: s.enroll(n) for n in names])
        state = s.snapshot()
        self.assertEqual((len(state.enrolled), len(state.waitlist)), (2, 18))

    def test_parallel_enrolls_never_exceed_capacity(self):
        names = [f"u{i}" for i in range(50)]
        for _ in range(20):
            s = make(5, names)
            results = run_together([lambda n=n: s.enroll(n) for n in names])
            statuses = [r.status for r in results]
            self.assertEqual(statuses.count(Status.ENROLLED), 5)
            self.assertEqual(statuses.count(Status.WAITLISTED), 45)
            state = s.snapshot()
            self.assertEqual(set(state.enrolled) | set(state.waitlist), set(names))

    def test_parallel_duplicate_enrolls_create_one_record(self):
        s = make(1, ["a", "b"])
        s.enroll("a")
        results = run_together([lambda: s.enroll("b")] * 30)
        self.assertEqual([r.status for r in results].count(Status.WAITLISTED), 1)
        self.assertState(s, ["a"], ["b"])

    def test_parallel_duplicate_drops_promote_once(self):
        s = make(1, ["a", "b", "c"])
        for name in "abc":
            s.enroll(name)
        results = run_together([lambda: s.drop("a")] * 30)
        self.assertEqual([r.status for r in results].count(Status.DROPPED), 1)
        self.assertState(s, ["b"], ["c"])


class RandomizedInvariantTests(Base):
    def test_invariants_hold_under_random_operations(self):
        names = [f"u{i}" for i in range(8)]
        for seed in range(200):
            rng = random.Random(seed)
            s = make(3, names)
            records = {n: True for n in names}
            for _ in range(100):
                name = rng.choice(names)
                before = s.snapshot()
                action = rng.choice(["enroll", "drop", "records"])
                if action == "records":
                    records[name] = rng.random() < 0.6
                    result = s.set_completed_courses(name, [REQ] if records[name] else [])
                else:
                    result = getattr(s, action)(name)
                after = s.snapshot()
                with self.subTest(seed=seed):
                    self.assertLessEqual(len(after.enrolled), 3)
                    everyone = after.enrolled + after.waitlist
                    self.assertEqual(len(everyone), len(set(everyone)))
                    if after.free_seats:
                        self.assertFalse(any(records[n] for n in after.waitlist))
                    for n in set(after.enrolled) - set(before.enrolled):
                        self.assertTrue(records[n])
                    for n in result.promoted:
                        self.assertIn(n, before.waitlist)
                        ahead = before.waitlist[:before.waitlist.index(n)]
                        self.assertTrue(all(p in result.promoted or not records[p] for p in ahead))


if __name__ == "__main__":
    unittest.main()
