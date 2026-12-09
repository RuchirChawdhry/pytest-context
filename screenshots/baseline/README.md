# Terminal comparison gallery

Real XTerm screenshots of the actual ANSI-colored stdout and stderr captured by the synthetic benchmark. Each reporter runs the same success and failure scenarios. The exact command and exit code are displayed; long output is paginated rather than cropped. These are terminal replays of recorded output, not mockups or screenshots of a live-running process. stdout and stderr are recorded separately; their interleaving is not reconstructed.

| Reporter | Captures |
| --- | --- |
| pytest | [Success and failure](pytest/) |
| pytest-compact | [Success and failure](pytest-compact/) |
| pytest-json-ctrf | [Success and failure](pytest-json-ctrf/) |
| pytest-json-report | [Success and failure](pytest-json-report/) |
| pytest-reportlog | [Success and failure](pytest-reportlog/) |
| pytest-receptor | [Success and failure](pytest-receptor/) |
| pytest-agent-digest | [Success and failure](pytest-agent-digest/) |
| pytest-instafail | [Success and failure](pytest-instafail/) |
| pytest-context | [Success and failure](pytest-context/) |

The [Terminal captures workflow](../../.github/workflows/terminal-captures.yml) generates and publishes the PNGs and retains original transcripts, package versions, and report files as artifacts. The regular baseline remains color-disabled for byte comparisons; this workflow enables color. The screenshot captures are not a measurement of first-failure latency.
