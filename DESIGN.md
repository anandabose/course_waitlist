# Design specification

## Assumptions
No starter project was provided, so these are design choices.

1. A prerequisite is a set of course codes. A learner is eligible if their completed courses include all of them. An empty set means everyone is eligible.
2. Learners must be registered before they can enroll or drop. The registry stands in for a real student-records system.
3. An ineligible learner is rejected on request and never waitlisted.
4. Eligibility can change while someone waits. Promotion rechecks it; an ineligible learner is **skipped but keeps their position**.
5. Updating a learner's records immediately fills any free seat that has become fillable.
6. Losing eligibility does not remove an existing enrollment.
7. Only enrolled learners can drop. A drop by a waitlisted learner returns `NOT_ENROLLED` and changes nothing.
8. A learner who drops and enrolls again is a new request and joins the back of the queue.
9. Ids are case-sensitive, non-empty strings without surrounding spaces.

## Service boundary

    cli.py  ->  CourseEnrollmentService (enrollment.py)  ->  in-memory state
    parse/print      validation, rules, locking

The service does no input or output. The CLI holds no rules.

## Data model

| Field | Type | Meaning |
|---|---|---|
| capacity | int >= 1 | Fixed at creation |
| prerequisites | frozenset of codes | Fixed at creation |
| completed | learner id -> frozenset of codes | Learner records |
| enrolled | dict used as ordered set | Current seats |
| waitlist | dict used as ordered set | Order of insertion is queue order |

## API

| Operation | Possible statuses |
|---|---|
| `register_learner(id, completed)` | LEARNER_REGISTERED, LEARNER_EXISTS, INVALID_REQUEST |
| `set_completed_courses(id, completed)` | RECORDS_UPDATED, UNKNOWN_LEARNER, INVALID_REQUEST |
| `enroll(id)` | ENROLLED, WAITLISTED, ALREADY_ENROLLED, ALREADY_WAITLISTED, NOT_ELIGIBLE, UNKNOWN_LEARNER, INVALID_REQUEST |
| `drop(id)` | DROPPED, NOT_ENROLLED, UNKNOWN_LEARNER, INVALID_REQUEST |
| `snapshot()` | Returns capacity, enrolled and waitlist as immutable values |

Each operation except `snapshot` returns `Result(status, message, promoted)`. Expected failures are results, not exceptions. Invalid constructor arguments raise `ValueError`.

## Rules

**Enroll**, in order: validate id; known learner; already enrolled or waitlisted; eligible; take a free seat, otherwise append to the waitlist.

**Drop:** validate; remove the enrollment; fill free seats.

**Promotion:** scan the waitlist from the front and enroll each eligible learner until no seat is free.

**Invariants:** enrolled never exceeds capacity; no learner appears twice across both lists; a free seat implies nobody waiting is eligible. The third is why a new request cannot jump ahead of an eligible waiting learner.

## Concurrency and persistence
One `threading.Lock` covers each whole operation, so the check, the write and any promotion happen atomically. It protects threads within one process only. Nothing is persisted.

## Idempotency
Repeating `enroll` or `drop` is safe because the current state is checked first. Repeats get a distinct status and change nothing.

## Complexity
Membership checks, enroll and waitlist append are O(1) apart from the prerequisite check. Promotion is O(waitlist length) in the worst case.

## Tradeoffs

| Choice | Benefit | Cost |
|---|---|---|
| In-memory state | Small, no setup | Lost on exit |
| One lock | Easy to reason about | Operations run one at a time |
| Skip but keep ineligible | A temporary records problem does not lose a place | Stale entries can stay and are rescanned |
| Reject ineligible on request | Queue starts clean | Learner must ask again once eligible |
| Records held by the service | Promotion can run as soon as records change | A real system would need a change notification from the records system |
| Dict as queue | Ordered, unique, simple removal | Position lookup is not O(1) |

## If this became a real service
Store enrollments in a database with a unique key on (course, learner), do each operation in one transaction with a lock on the course row, order the waitlist by a database sequence, and add request ids.
