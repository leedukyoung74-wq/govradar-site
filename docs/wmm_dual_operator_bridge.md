# WMM dual operator bridge — deployment plan (review only)

Both ChatGPT and Claude use one repository and one release pipeline. Neither AI
is an independent publisher of private records. Keep existing schedules until a
replacement is tested. No new paid AI API, credits, checkout activation, or key
transfer to chat. No plaintext research/member payload in public GitHub.

## Implemented here
- Offline private input audit using existing country QA.
- Explicit encrypted handoff command using existing vault-compatible key and
  authenticated Git account on a trusted host. No key creation or printing.
- Cross-producer queued country/date duplicate and conflict detection, existing
  vault authentication, a single staged ciphertext file and non-force push.
- Source evidence, translation, leader and release review remain mandatory.
- Tests exercise synthetic queue decisions and no-write audit behavior; they do
  not establish real key compatibility, network delivery or actual publication.

## Operation and remaining work
1. ChatGPT or Claude prepares an approved private input in the existing Drive 01
   format; independent verification produces the existing hash-bound review.
2. A restricted host with the existing key and Git auth uses
   tools/country_dual_enqueue.py with --producer chatgpt or claude. By default
   only audit runs. --enqueue plus --review and --key-file is explicit.
3. Existing country_overlay apply reads the compatible encrypted queue.
   It also checks the latest saved record date. A single authorized publisher
   must serialize releases across both AI producers. The current daily_setup,
   publish_owner and publish_cf scripts are tied to /home/claude and require
   separate portable-runner work, private-state isolation, and a rehearsal
   with full vault/publish rollback protection before Claude-independent release.
4. Verify staged and live country JSON + seven-language pages, then HTTP readback.
   QUEUE_PUSHED_NOT_PUBLISHED is not a published result.
5. All other sites use the same review/serialization principle. WMM and GCSME
   need their own authenticated editor/repository and deployment proof.
6. No assumption of automatic AI failover. A coordinator must observe genuine
   job outcomes, reserve a job, and trigger the other available operator. The
   bridge alone does not schedule or invoke an AI.
