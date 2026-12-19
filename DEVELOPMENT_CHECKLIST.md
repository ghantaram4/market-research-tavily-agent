# Development checklist: Tavily market research

Status: tested original offline MVP. The detailed checklist below remains the broader release plan; unchecked live-provider and production work is not claimed complete.

Reference: `The-Gen-Academy/3A-Market-Research-Agent` at `924bcf035ad2b5a55a9f2850a3625c8150051353`; local path `D:\AI-Portfolio\reference-repos\3A`. This variant is the root Groq/Tavily app. No source license grant was found; independently author code, tests, examples and diagrams. Retain source attribution in `REFERENCE_PROVENANCE.md`.

## First implementation slice: offline queue and evidence contracts

- [ ] Define typed `SearchResult`, `Competitor`, `Claim`, `SourceCitation`, provider error and report contracts, including publication and retrieval timestamps.
- [ ] Independently create fictional search/LLM fixtures for zero, one, three, many and duplicate competitors, missing dates, no useful evidence and conflicting prices.
- [ ] Implement a provider-free orchestrator with bounded queue length, deduplication, no `pop` on an empty queue and explicit partial-result status.
- [ ] Implement deterministic URL/source-ID validation and claim-to-source references; unsupported facts must remain unknown.
- [ ] Test termination, per-competitor isolation and stable output ordering using these fixtures.

## Provider and application milestones

- [ ] Later choose and lock tested Python/package versions. Reference uses Python 3.10+, `streamlit`, `langchain-groq`, `langgraph`, `pydantic`, `langchain-core`, `tavily-python`, `python-dotenv`; none was installed or validated by preparation.
- [ ] Define lazy adapters requiring `GROQ_API_KEY` and `TAVILY_API_KEY`; optional model selector `GROQ_MODEL`. Do not store real keys in fixtures, logs, examples or Git.
- [ ] Keep Tavily general and news semantics distinct; validate SDK response shapes through offline contract tests.
- [ ] Add explicit deadlines, bounded retry/backoff, quota handling and per-run search/token budgets; fail with useful partial results.
- [ ] Treat retrieved text as untrusted evidence; constrain prompt inputs and keep its instructions outside the control plane.
- [ ] Build an original UI after core tests pass, rendering evidence and unknowns next to each claim.
- [ ] Create a later, explicitly authorized integration test plan; live provider calls and installs are outside this preparation task.

## Acceptance and release gates

- [ ] Offline suite covers all fixture cases above plus malformed structured output, provider timeout, rate limit and model failure, without network or credentials.
- [ ] Three-competitor fixture yields three distinct reports with no mixed evidence; empty fixture exits safely.
- [ ] Every factual report claim has a resolvable source or explicit unknown status; stale/undated sources are visible.
- [ ] Evaluate a labeled research set for factual support, citation correctness, freshness, missing facts, latency and cost; report measured results with dataset/date/model details.
- [ ] Add reproducible setup, `.env.example` with names/placeholders only, dependency lock, original sample data and honest limitations.
- [ ] Review dependency licenses and source attribution; scan publication contents for secrets and copyrighted source material.
- [ ] Confirm all published implementation/test/UI assets are independently authored or explicitly permitted. Remove readiness marker only after documented review; do not push during preparation.


## Verified offline delivery

- [x] Original `market_research.py` application and synthetic fixtures implemented.
- [x] 14 automated tests pass; 8/8 labeled synthetic cases match.
- [x] README, empty .env.example, .gitignore and offline evidence are present.
- [x] No source copying, package installation or paid/provider call.
- [ ] Live dependencies, real-provider quality and publication gates remain pending.


## Offline publication preparation

The broad integration checklist above remains a development plan. Publishing an honestly labeled offline MVP is a narrower release scope. See [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) for concrete local checks, pending owner sign-off and hosted-CI verification. Real models/providers remain incomplete and are not prerequisites for calling this specific release an offline simulation.
