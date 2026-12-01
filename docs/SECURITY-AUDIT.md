# Pre-publication security audit

Run 2026-12-01 before the repository was pushed anywhere. Scope: every tracked file.

## Result: no credentials, no customer data, one hostname redacted

| Check | Method | Result |
|---|---|---|
| Credentials in any form | `git grep` for password/secret/api-key/bearer/PRIVATE KEY/`ghp_`/`sk-`/`AKIA` patterns over all tracked files | **0 hits** |
| Absolute home paths | same, `/home/(austinsr\|user)/` | 0 hits in tracked files; hits only in untracked `paper/*.log`, which `.gitignore` excludes |
| Private IP addresses | regex over all tracked files | 0 hits |
| Hostnames | regex for fleet names | **`melchior` present in data/*.jsonl model fields and bin/summarize_e8.py — redacted to `local-a`** |
| Session transcripts | tracked-file list review | no raw agent sessions are tracked; `data/` holds per-episode metadata records only |
| Raw log text | review of `data/` | none; signatures are template-normalised (`<n>`, `<path>`), `data/residual-hits.json` holds label/template pairs only |

## What the data files contain after redaction

Per-episode records: task name, arm, pair, step count, recovered, wall seconds, injected bytes,
stop reason, model as `local-a/Qwen3.6-27B`, thinking flag, budget, timeout, sandbox spec string,
leak-scan flags, decoy flags, corpus size. Session file paths are `[host]/projects/...`.

Nothing in the published data identifies the operator's network, and no remediation text from
the fixtures is included except through `injected_bytes` counts.

## Deliberately published

The voided-run audit trail, the sandbox specification, and the corrections log are published in
full. That is the point of the report: the failure analysis is part of the result.

## Re-run

    git grep -nIiE "(password|secret|api[_-]?key|PRIVATE KEY|ghp_|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})" -- .
    grep -rIoE "([0-9]{1,3}\.){3}[0-9]{1,3}|/home/(austinsr|user)/" --exclude-dir=.git .
