# Git and collaboration guidelines
Version 0.1 | 2026-12-16

## Agreed restrictions
- Work on the existing branch; the user currently intends to work on main. Verify actual branch before changes. Never create or switch branches without explicit approval.
- Never push automatically. Local commits only after review; user/team controls any remote synchronization.
- Do not overwrite unrelated uncommitted work, use destructive reset, force-push, or rewrite shared history.
- Preserve existing routes and architecture; coordinate changes to schemas, dependencies and shared files before modifying them.

## Before each phase
```bash
git branch --show-current
git status --short
git log -5 --oneline
```
Check ownership in ARCHITECTURE.md. If another member's files have changes, leave them untouched and coordinate. Do not assume everyone's local main is identical.

## After each phase
Run relevant tests and review changes. Stage only the files belonging to the phase (including explicitly reviewed new files). Replace example paths below with actual audited paths.
```bash
git diff
git add path/to/reviewed-file
git diff --cached
git commit -m "feat(resume): implement PDF and DOCX extraction"
git status
```
Do not run `git add .` blindly. Do not push. A coding assistant should provide the commit command/message and not commit unless the member explicitly approves.

## Commit conventions
Use concise `type(scope): summary` messages. Examples:
- `feat(auth): implement validated signup and login`
- `feat(market): add job provider and demand aggregation`
- `feat(gap): implement skill matching and coverage score`
- `test(workflow): validate agent handoff fixtures`
- `docs(contracts): record approved profile schema`
- `fix(ui): handle expired session redirect`

## Shared ownership
M1 coordinates API, schemas, dependency manifests and integration. M2 owns resume and market modules and associated tests. M3 owns matching, scoring, mentor and workflow modules and associated tests. For shared files, agree edits first and serialize them. Each member reports local commit hash and tests in DEVELOPMENT_STATUS.md.

## Remote collaboration (manual, after approval)
Local commits are not visible to teammates until shared. Agree a synchronization window, review remote changes and integrate intentionally; do not blindly pull/rebase over uncommitted changes. Direct main collaboration risks conflicts; feature branches may be considered later only with approval. If a conflict occurs, stop, inspect and coordinate rather than discard teammates' changes.

## Secrets and data
Never commit `.env`, API keys, tokens, real resumes, personal data, database dumps or generated caches. Use `.env.example` with placeholders; verify `.gitignore`. Rotate accidentally exposed credentials. Use synthetic fixtures in tests and redact sensitive logs.
