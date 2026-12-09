# Agent instructions

- Keep the core deterministic, modular and dependency-light. No LLM inference in the plugin.
- Add a concise why-comment to each function. Test new behavior through real pytest subprocesses.
- Never fix the deliberately failing benchmark corpus. Keep it separate from normal tests.
- Preserve pytest exit status and ordinary behavior when the plugin is disabled.
- Keep JSONL events independent; version schema changes and do not silently discard failures.
- Treat source, output and local values as potentially sensitive. Document capture limitations.
- Record architectural changes in docs/adr/ and validation results in docs/checkpoints/.
- Run tests before committing; use small descriptive commits.
