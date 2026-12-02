# WMM shared data and app integration contract — proposal, not active integration

## Canonical geographic scope
- 193 sovereign registry records + 23 registered special/autonomous territories as of 2026-12-02.
- Derive route/field denominators at build time from countries_meta.json and regions.json.
- Onboarding: discover candidate, confirm status with competent authority and independent corroboration, check duplicate and parent scope, record evidence, register, generate 40 sectors / 25 dimensions / 7-language industry links; report missing evidence. Do not infer sovereign status or copy parent data.
- Industry ledger supports dynamically registered territories; remaining full-site hardcoded route tests and news API region list require separate migration. No candidate discovery job or automatic admission is enabled here.

## Shared app data
| Consumer | Read model | Write boundary |
|---|---|---|
| GOV RADAR | source catalogue, public verified notices and data | acquisition adapters only through review/release gate |
| WMM public website | approved opportunity summaries | no direct source or customer database edits |
| BM3 / TOTAL MASTER | audit counts, source health, task status, usage | authorized private task/finance records only |
| AI WORLD | sector knowledge, source evidence | private QA jobs and drafts |
| BUILD | approved market/industry context | private customer project artifacts |
| GCSME Korea | approved regional projects and public summaries | partner-approved content only |
| Tender/grant/buyer/trade apps | shared typed verified facts, sector and country identifiers | customer-specific analysis in private storage |

## Required common services (not implemented by this document)
1. Canonical entity/sector/geography/source IDs and versioned schema; source provenance, data timestamp, freshness, scope and content hash.
2. API gateway with read-only public release endpoints and role-scoped private endpoints; no private payloads in public feeds.
3. Durable task queue with idempotency keys, per-task leases, dependency graph, timeout and bounded retries; dead-letter queue and separate problem hold.
4. Verified free model roster by capability/language/licence, three independent reviews, ChatGPT final review, exceptional high-performance ChatGPT or Claude only within approved paid budget; no credit auto-purchase.
5. Fact-level evidence gate with original-source lineage, contradiction resolution, stale/unknown/missing labels; source availability is not factual accuracy.
6. Budget guard, explicit rate limits, daily run limits, audit and cost ledger; free AI is not unlimited.
7. Release controller: exact version checks, synthetic & real-data tests, fixture rejection, backup, rollback and readback.
8. Identity, RBAC, tenant isolation, secrets outside public repo, encryption, data retention, privacy and licensing.
9. Observability and status dashboard with coverage denominators, freshness, queue and error counts; no unverified completion claims.
10. App-specific product UI, customer workflow, billing/settlement separately controlled (payments remain OFF until explicit authorization).

No deployment, external credentials, payments or paid API changes performed.
