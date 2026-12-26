# Claude Code Prompt — Local Development Environment Inventory

## Objective
Prepare a safe, read-only inventory of this Windows 11 laptop for moving ATM prototype development from GitHub-only editing to a local working copy. Recommend a minimal local workflow. This is inspection and planning only.

## Hard safety boundary
- READ ONLY. Do not create, edit, rename, move, or delete any files or folders.
- Do not run the ATM prototype, its tests, scripts, or any repository code.
- Do not install, uninstall, update, or configure software or packages.
- Do not change Windows, WSL, PATH, registry, security, firewall, permissions, Git configuration, shell profiles, or environment variables.
- Do not clone, fetch, pull, checkout, switch branches, reset, clean, commit, push, or otherwise modify any Git repository.
- Do not access any project other than the ATM repository.
- Do not connect real Claude/Codex agents to ATM. Do not start Stage 0A or Step 2.
- Do not access credentials, tokens, browser profiles, private keys, or unrelated personal files.
- If a check would require a change, elevated privileges, network access, or opening unrelated files, skip it and report why.
- Do not assume the current folder is the ATM repository. Locate it only through the current working directory and obvious parent folders; do not perform a broad disk scan.

## Inspect
1. Confirm OS edition/version/build and whether this is Windows PowerShell, CMD, WSL, or another shell. Use read-only version queries only.
2. Check whether Git is installed and report its version.
3. Check installed Python interpreters using read-only commands (for example `py -0p`, `python --version`, and `where.exe python` where available). Do not invoke package managers.
4. If an ATM repository working copy is already present in the current directory or an obvious parent:
   - report its root, current branch, HEAD commit, and whether the working tree is clean;
   - report the configured remote host/repository, but redact any embedded credentials or tokens;
   - inspect only Git metadata and directory names needed to confirm whether `prototype/` exists.
   - Do not inspect unrelated files or expose private local paths; redact the Windows username in any path.
5. If no local ATM working copy is present, state that clearly. Do not clone it.
6. Report available free disk space only if it can be checked with a simple read-only command. No disk scans.

## Deliverable
Return a concise report in the terminal/chat only; do not save it to a file or commit/push anything. Include:
- environment summary;
- Git and Python availability/versions;
- local ATM repository status (or “not found”);
- any blockers or unknowns;
- a proposed minimal next-step workflow for local development with GitHub as remote version control and ChatGPT/Codex review checkpoints.

Clearly separate verified facts from assumptions. Do not recommend installing or changing anything yet. End with the exact statement: “No files, settings, repositories, or software were changed. No ATM code was executed.”
