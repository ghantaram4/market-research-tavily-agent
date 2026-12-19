# Market Research Tavily Agent

**Original offline MVP. Not yet published. Real model/provider integrations remain incomplete.**

A bounded three-competitor research application with Tavily-shaped offline search fixtures, dated evidence and citation-checked structured reports. Every sample company and claim is fictional.

## Run locally

Requires Python 3.11+ (verified 3.11.9); the offline application and tests use only the Python standard library. No installation, model download, API key or account is needed. From this project directory:

```powershell
python -B market_research.py run
python -B market_research.py evaluate
python -B -m unittest discover -s tests -v
```

The CLI locates bundled data relative to its own file. Input is bounded local JSON; invalid input returns a sanitized failure and a nonzero exit code. Evaluation returns nonzero if an expected fixture result fails. Nothing sends messages, submits tickets, modifies remote data or installs packages.

## Architecture and features

1. Validate a unique queue of one to three named competitors.
2. Reserve bounded web/news-intent search operations; retry a simulated timeout once with a shared twelve-call ceiling.
3. Normalize Tavily-specific result shapes, validate provenance URLs and publication dates, and deduplicate stable source IDs.
4. Isolate evidence per competitor. Stale, future, undated and instruction-like evidence cannot support a current claim.
5. Extract exact source quotations or verify scripted analyst outputs against the current competitor's sources; unknown facts remain unknown.
6. Return complete/partial/unknown reports and bounded, sanitized operation traces. No source URL is fetched by this offline app.

Data flow: validated input -> bounded deterministic workflow -> evidence/decision checks -> structured JSON. Source text is data and has no execution or tool authority. Synthetic examples are fictional and reproducible; no Academy documents or datasets are bundled. `data/` contains original fixtures and independently specified expected outcomes. No live model is used to produce the saved measurements.

## Demonstrated results

- Implementation-baseline automated tests: **14 run, 0 failures, 0 errors, 0 skips**.
- Evaluation: **8/8 original synthetic cases matched expected outcomes**.
- Guarded run: source files unchanged; zero network, child-process, outside-write or secret-file events.
- Interpreter: `3.11.9`. Exact corpus/dataset hashes, outcomes and backend labels are in [validation/results.json](validation/results.json); individual test names are in [validation/tests.log](validation/tests.log).

These are mechanical and fixture-level results for the named offline backend, not measured live AI accuracy, a security guarantee or a production reliability estimate. Test-case facts/versions/citations or decision outcomes are asserted; a nonempty answer alone is not a passing evaluation.

## Dependencies, safety and limitations

This is a stdlib bounded-queue/extractive MVP, not a LangGraph/Streamlit deployment or a live search/LLM integration. The two research editions vendor copies of the same independently authored control engine; provider-specific parsers, fixtures and configuration remain isolated. The Tavily contract consumes results/content/published_date records; the Keenable edition consumes object-like snippet/published_at records and treats news as query intent, not a separate guaranteed news index. Fixture parsing does not certify compatibility with any currently installed vendor SDK. Timeout tests simulate explicit completed errors, not a network deadline. No actual competitor discovery, current market facts, Groq/Gemini generation, model-quality score or freshness guarantee is claimed. Real adapters, dependency locks, timeouts and paid usage limits remain outstanding. The literal live command refuses before reading credentials. Published source dates may be incorrect in real search results; independent verification would be needed.

`.env.example` lists empty future configuration names. The offline app does not load `.env` or read credentials. `.gitignore` excludes private configuration, caches and generated local databases. The `NOT_READY_FOR_PUBLICATION` file is retained as an owner publication hold. An honestly labeled offline MVP can be published after [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) review; this does not complete the broader real-model integration plan. There is no supported live mode that silently falls back to fixtures.

## Attribution

See [PROJECT_BRIEF.md](PROJECT_BRIEF.md) and [REFERENCE_PROVENANCE.md](REFERENCE_PROVENANCE.md) for The Gen Academy reference and exact inspected revision. The reference was studied read-only for architectural context. Application code, tests and synthetic data here were independently developed; no Academy source, datasets, diagrams or saved outputs were copied. Public reference access is not a reuse license.

## Release verification and demonstration

Run the same application checks configured in GitHub Actions:

```powershell
python -I -S -B tools/release_scan.py
python -I -S -B tools/offline_check.py
```

The first command scans current publishable files and every reachable Git blob for credential patterns, private/generated paths and unsafe file modes. Findings expose paths/rule names, never secret values. It is a bounded custom scan, not gitleaks or a guarantee of secret absence.

The second command runs the implementation tests plus release-safety tests, the labeled fixture evaluation, and the README demo under Python process guards. It denies network/child execution and limits test writes to disposable storage. Its generated `artifacts/` output is ignored. Fresh local evidence is in [validation/release_results.json](validation/release_results.json); the actual synthetic demo output is in [examples/demo-output.json](examples/demo-output.json). Historical implementation evidence remains unchanged in `validation/results.json`.

GitHub Actions is configured for Python 3.11 on Ubuntu and Windows, with read-only repository permissions, no application secrets, full history scanning and immutable action SHAs. Actions checkout/Python provisioning uses GitHub infrastructure; the guarded application tests themselves need no provider/network access. Hosted jobs have **not run** and no passing CI badge is claimed. Windows/Python 3.11 is the locally verified environment; Linux compatibility awaits the first hosted run.

## License, data and authorship

[LICENSE](LICENSE) prepares an MIT license for the independently developed code, tests, synthetic fixtures and documentation. Review this choice before first publication. It grants no rights over external Academy repositories or future third-party models/data. [AUTHORS.md](AUTHORS.md) records AI-assisted development and shared original portfolio code; [DATA_PROVENANCE.md](DATA_PROVENANCE.md) identifies the synthetic inputs and their hashes. No third-party package/model code or real customer dataset is bundled. Future dependencies/models need their own license review.
