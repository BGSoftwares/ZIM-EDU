# ZIM EDU Progress and Handoff

## Current focus

Strengthen the AI learning tutor with repeatable quality checks and harness-style development discipline.

## Completed in this work slice

- Added repository-wide agent instructions in `AGENTS.md`.
- Added an AI tutor evaluation protocol with deterministic and manual/model-backed scenarios.
- Improved tutor instructions for step-by-step teaching, age/grade uncertainty, misconception correction and formative checks.
- Changed source-card persistence so only valid source indexes explicitly cited by the assistant are attached to its answer.
- Added deterministic regression tests for citation parsing, teaching instructions, practice-mode sequencing and untrusted source handling.
- Updated `docs/AI_TUTOR.md` to describe the new behaviour.

## Verification status

- GitHub branch: `feature/ai-tutor-harness-quality`
- Automated test/build status: pending GitHub Actions for the pull request.
- Live-provider evaluation: not yet run; requires an approved server-side provider configuration and synthetic test resources.
- Production readiness: not certified by this change.

## Next steps

1. Run focused tutor tests and the full backend CI suite.
2. Review frontend build and all required GitHub checks.
3. Run the manual evaluation set against the configured provider before promoting prompt/model changes.
4. Continue the next bounded tutor improvement only after this slice is verified.
