# Terminal comparison gallery

> Historical gallery: the original pytest-context row uses native pytest + live/file mode. The updated capture workflow assembles and publishes a new index with all seven native stdout formats and a separate live-mode row. Until that run succeeds, these are the older verified captures.

Actual terminal captures comparing nine pytest reporting configurations on the same synthetic tests. The gallery contains **30 PNGs: nine success captures and 21 failure pages**.

## Screenshot index

| Reporter | Success | Failure | Failure pages |
| --- | --- | --- | ---: |
| pytest | [Success](pytest/success.png) | [Page 1](pytest/failure-01.png) · [Page 2](pytest/failure-02.png) · [Page 3](pytest/failure-03.png) | 3 |
| pytest-compact | [Success](pytest-compact/success.png) | [Page 1](pytest-compact/failure-01.png) · [Page 2](pytest-compact/failure-02.png) | 2 |
| pytest-json-ctrf | [Success](pytest-json-ctrf/success.png) | [Page 1](pytest-json-ctrf/failure-01.png) · [Page 2](pytest-json-ctrf/failure-02.png) · [Page 3](pytest-json-ctrf/failure-03.png) | 3 |
| pytest-json-report | [Success](pytest-json-report/success.png) | [Page 1](pytest-json-report/failure-01.png) · [Page 2](pytest-json-report/failure-02.png) · [Page 3](pytest-json-report/failure-03.png) | 3 |
| pytest-reportlog | [Success](pytest-reportlog/success.png) | [Page 1](pytest-reportlog/failure-01.png) · [Page 2](pytest-reportlog/failure-02.png) · [Page 3](pytest-reportlog/failure-03.png) | 3 |
| pytest-receptor | [Success](pytest-receptor/success.png) | [Failure](pytest-receptor/failure.png) | 1 |
| pytest-agent-digest | [Success](pytest-agent-digest/success.png) | [Page 1](pytest-agent-digest/failure-01.png) · [Page 2](pytest-agent-digest/failure-02.png) | 2 |
| pytest-instafail | [Success](pytest-instafail/success.png) | [Page 1](pytest-instafail/failure-01.png) · [Page 2](pytest-instafail/failure-02.png) · [Page 3](pytest-instafail/failure-03.png) | 3 |
| pytest-context | [Success](pytest-context/success.png) | [Failure](pytest-context/failure.png) | 1 |

## Visual comparison

### pytest

**Success**

![pytest successful run](pytest/success.png)

**Failure — page 1**

![pytest failing run](pytest/failure-01.png)

Remaining pages: [Page 2](pytest/failure-02.png) · [Page 3](pytest/failure-03.png)

### pytest-compact

**Success**

![pytest-compact successful run](pytest-compact/success.png)

**Failure — page 1**

![pytest-compact failing run](pytest-compact/failure-01.png)

Remaining pages: [Page 2](pytest-compact/failure-02.png)

### pytest-json-ctrf

**Success**

![pytest-json-ctrf successful run](pytest-json-ctrf/success.png)

**Failure — page 1**

![pytest-json-ctrf failing run](pytest-json-ctrf/failure-01.png)

Remaining pages: [Page 2](pytest-json-ctrf/failure-02.png) · [Page 3](pytest-json-ctrf/failure-03.png)

### pytest-json-report

**Success**

![pytest-json-report successful run](pytest-json-report/success.png)

**Failure — page 1**

![pytest-json-report failing run](pytest-json-report/failure-01.png)

Remaining pages: [Page 2](pytest-json-report/failure-02.png) · [Page 3](pytest-json-report/failure-03.png)

### pytest-reportlog

**Success**

![pytest-reportlog successful run](pytest-reportlog/success.png)

**Failure — page 1**

![pytest-reportlog failing run](pytest-reportlog/failure-01.png)

Remaining pages: [Page 2](pytest-reportlog/failure-02.png) · [Page 3](pytest-reportlog/failure-03.png)

### pytest-receptor

**Success**

![pytest-receptor successful run](pytest-receptor/success.png)

**Failure**

![pytest-receptor failing run](pytest-receptor/failure.png)

### pytest-agent-digest

**Success**

![pytest-agent-digest successful run](pytest-agent-digest/success.png)

**Failure — page 1**

![pytest-agent-digest failing run](pytest-agent-digest/failure-01.png)

Remaining pages: [Page 2](pytest-agent-digest/failure-02.png)

### pytest-instafail

**Success**

![pytest-instafail successful run](pytest-instafail/success.png)

**Failure — page 1**

![pytest-instafail failing run](pytest-instafail/failure-01.png)

Remaining pages: [Page 2](pytest-instafail/failure-02.png) · [Page 3](pytest-instafail/failure-03.png)

### pytest-context

**Success**

![pytest-context successful run](pytest-context/success.png)

**Failure**

![pytest-context failing run](pytest-context/failure.png)

## Methodology

- The [synthetic corpus](../../benchmarks/synthetic/) contains four passing tests and a failure scenario with seven call failures, one setup error and one teardown error.
- Each reporter uses an isolated Python environment and the same synthetic inputs; the exact command and exit code are shown in the captures.
- Captures use XTerm under Xvfb, a dark theme, DejaVu Sans Mono and a 120-column terminal. Pytest color is enabled.
- Long transcripts are paginated. These are screenshots of real recorded output replayed in a terminal, not mockups or a recording of live execution. stdout and stderr are collected separately, so their original interleaving is not reconstructed.
- The original [CI run](https://github.com/RuchirChawdhry/pytest-context/actions/runs/48393828904) completed all nine capture jobs and the publication job successfully. Its artifacts contain the raw transcripts, package versions and generated report files.

## Reproduce

On Linux with XTerm, Xvfb, xauth, xdotool, ImageMagick and DejaVu fonts installed, run from the repository root:

```bash
python benchmarks/run.py --scenario success --scenario failure --color yes
xvfb-run -a -s '-screen 0 1920x2400x24' python benchmarks/capture_terminal.py --results benchmarks/results --out screenshots/baseline
```

See [benchmark documentation](../../benchmarks/README.md), the [capture script](../../benchmarks/capture_terminal.py) and the [capture workflow](../../.github/workflows/terminal-captures.yml).

## Interpretation

The screenshots show the visual presentation of terminal output, not the contents of separate JSON, CTRF, JSONL or Markdown artifacts. A smaller number of pages does not establish diagnostic completeness, token efficiency, or time to first failure. The regular baseline uses color-disabled output for machine comparison. Package versions are recorded in CI artifacts; the gallery is a snapshot, not a guarantee of current plugin behavior.
