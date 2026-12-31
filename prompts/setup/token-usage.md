# Token Usage Baseline

Use this prompt to measure the current token footprint of this Smiddy project before making token-efficiency, compression, context-loading, or prompt optimization changes.

## Objective

Generate a baseline report showing estimated token usage across Smiddy-controlled artifacts.

## Instructions

1. Run the token report utility from the project root:

```bash
python .smiddy/tools/tokens/token_report.py
```

   Use `--top <n>` to change how many of the largest files are listed, `--no-write` to print the report without saving it, and `--root <path>` to measure another project.

2. Read `.smiddy/reports/token-usage.md` and summarise the total, the largest categories and the largest files.
3. State clearly that the numbers are estimates, not provider billing.
4. Do not change any file as part of this step.
