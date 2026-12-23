---
name: wmm-free-ai-router
description: Safe evaluation of FreeLLMAPI and OmniRoute for WMM Windows tests, AI WORLD comparisons, and BUILD service planning.
version: 0.1.0-review
status: NOT_INSTALLED
---
# WMM FREE AI ROUTER — Single Operating Skill

## Activation
Use only for selecting, auditing, reviewing, or with explicit separate authorization testing a localhost free-tier LLM router. This is a workflow instruction, not an executable connection to the user's Windows PC. Existing Claude Code/Codex/BM3/GitHub Actions must remain unaffected.

## Source basis
- Uploaded 4-page PDF FreeLLMAPI-OmniRoute_Setup-Guide.pdf (2026-11-29), pp.1–4. Treat token estimates (~10.1B/~1.62B per month) and compression claims (15–95%) as developer estimates, not measured WMM savings.
- Official repos: https://github.com/tashfeenahmed/freellmapi and https://github.com/cheaper-inference/OmniRoute . Check LICENSE, recent releases, ToS, provider commercial allowances and known vulnerabilities before use.
- FreeLLMAPI README warns personal experimentation/non-production. A local router is not a free Anthropic Claude subscription.

## Inputs
Task objective; classification PUBLIC_TEST / NON_SENSITIVE / CUSTOMER_CONFIDENTIAL / PERSONAL / SECRET; OS and installed version evidence; upstream provider official free-tier and billing terms; explicit approved test scope; allowed paid spend = USD 0.

## PROCESS
1. READ_ONLY_INVENTORY: inspect actual host installed tools, version, existing Claude Code profiles and WMM scheduled jobs through authorized connections only. Never assume access.
2. SOURCE_AUDIT: identify upstream model, provider, free usage quota, business-use permissions, key retention/logging, routing/fallback behavior. No new account/provider key or installer execution until user authorizes it.
3. DATA_GATE: use only synthetic/public material. Forbid all private customer documents, Gmail, Drive, credentials, health/child data, secrets and sensitive government data. Localhost requests still leave the PC to external providers.
4. NETWORK_GATE: localhost only (127.0.0.1); never bind 0.0.0.0, expose WAN/LAN, open tunnel or give shared access. Deny all providers by default; only allow explicitly approved, ToS-compliant, genuinely no-charge ones. Never route to paid models on fallback.
5. INSTALL_GATE: do not execute curl|bash, npm global install, app installers or setup-claude scripts without consent and rollback plan. Preserve original Claude Code/Codex profile and API keys; never put credentials in docs, prompts, logs, or repo.
6. DRY_RUN: use 10 fabricated/public prompts after authorized setup; compare correctness, response time, model routed, fallback status, quota behavior, exact usage and zero charges. Keep compression OFF at baseline; test separately for source distortion.
7. GO_NO_GO: Only recommend isolated trial if installation evidence, endpoint authentication, privacy, ToS and cost pass. NO_GO for uncertain commercial rights, public SaaS, secret data, unsupported model access or uncontrolled billing.
8. REPORT: specify actual INSTALL_STATUS, TEST_PASS/FAIL/UNKNOWN, PROVIDER_TERMS, VERIFIED_COST, security blockers, rollback evidence, GitHub PR/QA. Do not claim live service or sales without separate proof.

## TOOLBOX: choose one, do not stack by default
- FreeLLMAPI: desktop-friendly local gateway, PDF default http://localhost:3001; official repo above. Personal testing only until upstream and package terms checked.
- OmniRoute: Node-based router, PDF default http://localhost:20128; optional compression, potentially changes output. Review current version and upstream commercial rights.
- Routing rule: the model identity is the actual external upstream provider/model, not necessarily Claude. The two implementations are alternatives within one WMM skill, not independent paid WMM memberships.

## Customer value paths
- AI WORLD: free factual comparison cards, instructions, warnings, safe setup checklists and official documentation links. Never advertise unlimited free Claude.
- BUILD: fixed-scope workstation audit, installation training, security check, test report and rollback guide as separate quotation service only after verified lawful delivery scope.
- WMM HQ: offline/synthetic code drafting and testing in isolated trial, not replacement of GOV RADAR official feeds or emergency/cyber advisories.

## PROOF + PATCH
Record skill_id=WMM-AIR-001; PDF page; repo release SHA; upstream ToS URL; test date/time; available host access; config_change=false by default; external_cost_usd=UNKNOWN until bill verified; key_leak=FAIL if found; 429/5xx/empty responses are not SUCCESS.
Regression: verify no customer data sent, no auto-payment, no inbound network exposure, original Claude profile intact, no WMM public website changed, no false unlimited quota claims. Preserve backups and fail closed.

## Claude handoff
Use existing WMM Drive 01_지시접수 → 02_작업중 → 03_교차QA → 05_완료·보고 and GitHub issue #378. Only claim installation, testing, or public page publication with actual logs/commit and live readback.
