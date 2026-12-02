# Limitations and risks

- **No persistence.** All state is lost when the process ends.
- **Single process only.** The lock does not coordinate multiple processes or servers.
- **No request ids.** A delayed retry of `enroll` arriving after a `drop` would enroll or waitlist the learner again.
- **No way to leave the waitlist.** This follows assumption 7, but real users would need it.
- **Skipped learners can linger.** There is no expiry or notification.
- **Free seat with a non-empty waitlist** is possible when everyone waiting is ineligible.
- **No authentication or authorization.** Anyone using the CLI can change learner records and so affect promotion.
- **No audit log or timestamps.** Queue order is not recorded outside memory.
- **Learners are not notified** of promotion; it is only reported in the result of the call that caused it.
- **CLI parsing is simple.** Ids and course codes cannot contain spaces.
- **Test limits.** Concurrency tests show particular races are prevented, not that none exist. One of them swaps in a private field to force a thread interleaving, so it depends on the internal design. Load, performance and Windows or macOS were not tested.
