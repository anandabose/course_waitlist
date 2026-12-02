# AI use record

**Tool:** Claude (Anthropic), in a chat session with a code workspace. **Date:** 2 December 2026.

**Extent of use:** the AI drafted the code, tests, demo script and documents. The candidate's own review is recorded in the last section.

## Prompts and responses

| # | Candidate prompt (verbatim) | Summary of AI response |
|---|---|---|
| 1 | "I need to know what needs to be done as per the doc" (assessment PDF attached) | Summarised requirements and deliverables, suggested a time plan, proposed rejecting ineligible applicants and skipping but keeping those who become ineligible, noted the starter and rubric were not attached |
| 2 | "no starter project , use smaller service and start planning and implementation as per the document" | Planned, implemented and tested a Python service and CLI, and wrote the documents |

## Design suggestions and what the AI did with them
These decisions were made by the AI during drafting.

| Suggestion | Outcome | Affected | Verification |
|---|---|---|---|
| Python standard library, in-memory state | Used | all code | Tests run with no installs on 3.11-3.13 |
| Skip but keep ineligible waitlisted learners | Used | `_fill_free_seats`, DESIGN.md | `test_promotion_skips_ineligible_but_keeps_their_place` |
| Fill free seats when records change | Used, so newcomers cannot jump the queue | `set_completed_courses` | `test_regaining_eligibility_fills_free_seat`, randomized invariants |
| One lock per operation | Used | service | `test_check_and_write_are_atomic` |
| First concurrency tests (parallel calls only) | Edited: they still passed with the lock removed | tests | Added a forced-interleaving test |
| Second attempt: delay inside the eligibility check | Rejected: the delay came before the seat check, so the missing lock was still not detected | tests | Replaced with a delay after reading the seat count; removing the lock then fails the suite |

## Verification performed by the AI
- 30 tests passed on Python 3.11, 3.12 and 3.13; 30 repeated runs on 3.13 all passed.
- Ran `demo.txt` through the CLI and inspected the output.
- Planted seven faults in a copy of the code (reverse queue order, no eligibility recheck, capacity off by one, no duplicate waitlist check, removing skipped learners, no promotion on record update, no lock). The final suite failed for each.
- Randomized test: 200 seeds of 100 operations, checking capacity, uniqueness, eligibility and queue order.

## Candidate review (to be completed by the candidate)
Accepted

| Check | Accepted / edited / rejected | Files affected | How I verified it |
|---|---|---|---|
| Assumptions in DESIGN.md | Accepted | `DESIGN.md`, `LIMITATIONS.md` | Independently checked prerequisite, registration, queue, and drop behavior against the assessment |
| Promotion rule | Accepted with the documented skip-and-retain policy | `enrollment.py`, `DESIGN.md`, `tests/test_enrollment.py` | Verified FIFO promotion and ineligible learner retention in focused and randomized tests |
| Locking approach | Accepted after the concurrency test was corrected | `enrollment.py`, `tests/test_enrollment.py` | Verified with parallel duplicate, capacity, drop, and forced interleaving tests |
| Tests | Accepted, with the forced interleaving test added | `tests/test_enrollment.py`, `tests/test_cli.py` | Ran the complete 30-test unittest suite successfully |
| Documents and limitations | Accepted | `README.md`, `DESIGN.md`, `LIMITATIONS.md`, `AI_USE_RECORD.md` | Reviewed setup commands, assumptions, service boundary, risks, and AI-use evidence |

**Further prompts:** No additional candidate prompts were retained in this record.
