# Agent instructions

- Keep the core deterministic, modular and dependency-light. No LLM inference in the plugin.
- Add a concise why-comment to each function. Test new behavior through real pytest subprocesses.
- Never fix the deliberately failing benchmark corpus. Keep it separate from normal tests.
- Preserve pytest exit status and ordinary behavior when the plugin is disabled.
- Keep JSONL events independent; version schema changes and do not silently discard failures.
- Treat source, output and local values as potentially sensitive. Document capture limitations.
- Record architectural changes in docs/adr/ and validation results in docs/checkpoints/.
- Prioritize functional implementation during early development; keep validation focused on new behavior. Do not make exhaustive test-only milestones a prerequisite to implementation.
- Follow commit-driven development (CDD): see [docs/cdd.md](docs/cdd.md) and the active commit plan.
- Use ubuntu-slim exclusively in GitHub Actions. Do not add fixer-agent integration or comparative token-efficiency benchmarks.
- Support pytest >=9.2,<10 only. Do not introduce pytest 8 compatibility shims or CI jobs; keep native pytest APIs.
