# Exact publication commands

These instructions have **not been executed**. They create a PUBLIC repository and push only after the owner reviews scope/license/security and explicitly removes the release hold. GitHub CLI is currently absent from the preparation environment; its installation needs separate approval. Do not initialize a competing remote README or use force/mirror pushes. A failed create/name/account check means stop and investigate.

```powershell
# FUTURE OWNER ACTION ONLY: public offline-MVP publication.
# GitHub CLI is a separately approved prerequisite; preparation installs nothing.
Set-Location -LiteralPath 'D:\AI-Portfolio\original-workspaces\market-research-tavily-agent'
if (-not (Get-Command gh -ErrorAction SilentlyContinue)) { throw 'GitHub CLI is not installed.' }
python -I -S -B tools/release_scan.py
if ($LASTEXITCODE -ne 0) { throw 'Release scan failed.' }
python -I -S -B tools/offline_check.py
if ($LASTEXITCODE -ne 0) { throw 'Offline tests/evaluation/demo failed.' }

# After reviewing RELEASE_CHECKLIST.md, MIT license, offline scope and PUBLIC visibility:
git rm -- NOT_READY_FOR_PUBLICATION
if ($LASTEXITCODE -ne 0) { throw 'Release hold was not removed.' }
git commit -m 'docs: record owner approval for offline MVP publication'
if ($LASTEXITCODE -ne 0) { throw 'Owner approval commit failed.' }
if ((git status --porcelain)) { throw 'Working tree must be clean.' }
if ((git branch --show-current) -ne 'main') { throw 'Expected main branch.' }
if ((git remote)) { throw 'A remote already exists; inspect it before proceeding.' }

gh auth login --hostname github.com --web --git-protocol https
if ($LASTEXITCODE -ne 0) { throw 'GitHub login failed.' }
gh auth setup-git --hostname github.com
if ($LASTEXITCODE -ne 0) { throw 'Git credential setup failed.' }
$releaseLogin = gh api user --jq .login
if ($LASTEXITCODE -ne 0 -or $releaseLogin -ne 'ghantaram4') { throw 'Use the ghantaram4 account.' }

# Create an EMPTY remote: no --add-readme, --license, --gitignore or --push.
# If the name exists or access is denied, STOP. Do not force, overwrite or mirror.
gh repo create ghantaram4/market-research-tavily-agent --public --source . --remote origin --description 'Offline competitor-research simulator using Tavily-shaped fixtures, bounded queues, publication dates and source-checked quotes. No live search.'
if ($LASTEXITCODE -ne 0) { throw 'Repository creation failed; inspect account/name/access.' }
gh repo edit ghantaram4/market-research-tavily-agent --add-topic 'python,offline,market-research,citations,data-validation,synthetic-data'
if ($LASTEXITCODE -ne 0) { throw 'Repository topic setup failed.' }
git push --set-upstream origin main
if ($LASTEXITCODE -ne 0) { throw 'Push failed; do not force.' }
gh repo edit ghantaram4/market-research-tavily-agent --default-branch main
if ($LASTEXITCODE -ne 0) { throw 'Default-branch setup failed.' }
gh run list --repo ghantaram4/market-research-tavily-agent --workflow offline-tests.yml
# Inspect both OS jobs before claiming hosted CI passed.
```

Official command references: [create](https://cli.github.com/manual/gh_repo_create), [edit/topics](https://cli.github.com/manual/gh_repo_edit).
