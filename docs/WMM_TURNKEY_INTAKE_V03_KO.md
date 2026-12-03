# WMM TURNKEY automatic intake v0.3 (2026-12-03)

**Status: STAGING / NO NATIVE QUEUE / NO AUTONOMOUS CODING.** This PR adds a receipt validator only.

## Operation contract

ChatGPT requests are recorded in issue #482 and future, explicitly scoped GitHub issues. The existing WMM daily 07:00 ChatGPT automation was instructed to inspect the issue and do independently safe GitHub work. This does not imply 24/7 ChatGPT execution or that Windows Ollama is callable from GitHub.

TURNKEY v0.23 native worker source and claim/ack/lease/retry queue contract are not connected. Creating a second database or a second seven-minute scheduler is prohibited.

## Implemented code

- tools/wmm_turnkey_intake.py: reads GitHub-shaped issues / issue_comment JSON as **untrusted text**, validates source repository, issue URL, number, action and state, and emits a non-executable intake receipt.
- tests/test_wmm_turnkey_intake.py: 21 offline tests for idempotency, revision identifiers, hostile input, duplicate events, comment authors, stale/closed issues, and CI-evidence honesty.
- The same issue keeps one work ID; changing issue text yields another SHA256 revision. No shell, model execution, push, merge, payments or deploy are possible.
- Issue bodies are not converted into executable shell commands or allowed paths. The receipt always has native_queue_attached=false and execution_requested=false.
- A caller's full_ci_pass=true is NEVER accepted as independent CI validation; the receipt remains HOLD until a trusted external readback is connected.

## No-network test

    python -m unittest discover -s tests -p test_wmm_turnkey_intake.py -v

Optional sample usage against a *real* authorized issue-event JSON already obtained from GitHub:

    python tools/wmm_turnkey_intake.py --event issue-event.json --output intake-receipt.json

## Actual completion gates

1. Obtain actual TURNKEY v0.23 worker source, SHA256 and queue contract; validate static interface.
2. Build adapter to the existing native queue, with scoped authority; DO NOT create a competing work queue.
3. Verify real Windows local coder and reviewer calls, nonempty source diff, test logs and Git commit.
4. Independently read back same-SHA GitHub CI from trusted connector.
5. Test overlapping new instructions, idempotent retries and failure recovery.
6. Keep production deployment, paid API, DNS, payments, account and security changes under explicit authorization.

This PR is DRAFT and must not deploy GOV RADAR production.
