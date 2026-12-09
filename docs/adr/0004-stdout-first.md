# ADR: stdout-first reporting

Status: accepted

When context reporting is enabled, JSONL is streamed to stdout by default. No implicit report artifact is created. Other formats default to stdout but complete at session end. Explicit paths select files instead; repeatable output pairs allow simultaneous streams and files. `-` aliases stdout. Preserve opt-in activation and pytest exit status. Native terminal output is suppressed for stream destinations; human live output remains available with explicit file destinations. Existing capture restrictions and third-party stream interference still apply. This changes the old implicit report location deliberately.
