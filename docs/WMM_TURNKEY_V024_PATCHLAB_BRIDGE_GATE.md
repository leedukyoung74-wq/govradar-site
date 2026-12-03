# WMM TURNKEY v0.24 PATCH LAB × ChatGPT intake — source-locked bridge gate

Status: **INTEGRATION_DESIGN_ONLY / NATIVE_SOURCE_NOT_ACCESSIBLE / NO_EXECUTION**

## Evidence boundary (2026-12-03)

The related WMM control-room work reports a newer **v0.24 PATCH LAB** stage after v0.23 REPAIR EVALUATION. Its reported artifact names are:

- baseline.txt
- candidate.txt
- proposal.json
- changes.diff.txt
- review_request.json
- manifest.json

These names are from prior WMM design reporting, **not verified contents or an API schema**. The actual v0.24 ZIP and WMM_PATCH_LAB_CONTRACT.md were not accessible to this review branch or current working container. Do not infer method signatures, file locations, serialisation keys, or worker invocation semantics from names alone.

## One central queue, no second daemon

1. The genuine TURNKEY runtime owns lease/claim, retries, work ID, actor authorization, cancellation, dedupe, audit and final approvals.
2. GitHub issue #482 / tools/wmm_turnkey_intake.py can generate **non-executable receipts only**. The PR's receipt always sets native_queue_attached=false, execution_requested=false and code_commits=0.
3. After native code and manifest are verified, a future permissioned adapter may map validated WMM-GH-{issue_number} + revision_sha256 to a TURNKEY work order **through the existing native callback**; never append directly to guessed native database tables or files.
4. A native worker can stage baseline/candidate/diff/review inputs only after verifying manifest hashes, allowed source tree, approved task scope and source evidence. No execution of untrusted GitHub prose or model-generated shell commands.
5. Reviewer approval must be independent of the coder. Tests and GitHub CI readback must match the exact commit SHA. Unknown, HOLD, historical snapshots and failed attempts never count as finished code.

## Required real source inspection gates

- [ ] Locate and hash the actual v0.24 ZIP and PATCH LAB contract; confirm filenames, entrypoints, schema versions and exact queue callback from source.
- [ ] Confirm there is only one queue runner and that the new intake does not create a Windows Task or another scheduling loop.
- [ ] Define source-of-truth for work ID, revision, lease, retries, dead letters, cancellation, and replay.
- [ ] Verify baseline/candidate/diff/review/manifest files through genuine schema validation, path traversal and size limits.
- [ ] Run the actual coder and reviewer locally on an isolated Git repo; require nonempty code diff, independent review, focused tests and a local commit.
- [ ] Read full CI from the same SHA, then separately verify production data freshness and the public website; no merge or deployment until explicit approval.

## Prohibited implicit success claims

Never interpret source filenames as connected runtime; 21/21 intake QA or 766/766 offline CI as evidence of 24-hour unattended Windows Ollama; an issue comment as execution authorization; a dry run as data-branch publication; a live HTTP 200 as current source freshness.

No new cloud paid API, credential changes, DNS, payments, external messaging, Windows scheduled tasks, automatic merge or production deploy are authorized by this review package.
