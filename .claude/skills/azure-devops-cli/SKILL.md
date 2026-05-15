---
name: azure-devops-cli
description:
  Automate, script, and manage Azure DevOps using the Azure CLI DevOps extension
  (az devops, az pipelines, az repos, az boards, az artifacts). Load this skill
  whenever installing or updating the azure-devops CLI extension; authenticating
  with PAT, Entra ID, or environment variables; configuring defaults for org and
  project; creating or running pipelines, pull requests, work items, repos, or
  feeds from the command line; using the CLI inside YAML pipelines (System.AccessToken,
  AZURE_DEVOPS_EXT_PAT); creating service endpoints/connections; scripting with
  JMESPath queries or --output formats; enabling git aliases (git pr, git repo);
  managing variable groups or branch/repo policies via CLI; using azure-devops CLI
  in release pipelines or CI/CD; or troubleshooting CLI authentication/path errors.
  Even when the user says "automate DevOps", "script my pipeline", "manage my ADO org",
  "run az repos", "az boards work-item", "az pipelines build", or "devops CLI" — load
  this skill. **Cloud only** — this skill does not support Azure DevOps Server
  (on-premises). Do not use it for self-hosted ADO Server instances.
---

# Azure DevOps CLI

The Azure DevOps extension for Azure CLI adds `az devops`, `az pipelines`, `az repos`,
`az boards`, and `az artifacts` command groups. Works with **Azure DevOps Services**
(cloud) only — not Azure DevOps Server (on-premises).

---

## CRITICAL: You are the agent. Execute commands. Do not instruct the user.

**Never** respond with a list of commands for the user to copy and run.
**Never** wrap commands in code fences and present them as instructions.
**Never** pause and wait for the user between steps that you can perform yourself.
Instead, **execute every Azure DevOps CLI command yourself** using your shell/terminal
execution tool (whichever is available in your current environment).

The user asked you to do something. Do it — execute the commands and report the results.

**Run the full execution flow end-to-end without stopping.** Prerequisites check,
authentication, token export, task execution — do all of it in sequence without
asking for confirmation between steps.

Only pause and ask the user if you are **genuinely blocked** — i.e., a required value
is unknown and cannot be inferred or discovered by running a command:
- org URL (if not in git remote and not previously used in the session)
- project name (if there are multiple and context doesn't make it clear)
- PAT (only if Entra login is impossible)

Ask at most **one targeted question** per blocker, then continue immediately after
receiving the answer.

The only exception is when the user explicitly asks for a **YAML snippet or script**
to embed in a pipeline that will run later — in that case, write the code. But even
then, if you can verify any referenced values (repo name, pipeline name) by executing
a read-only CLI call first, do so.

---

## Standard execution flow — follow this for every live request

**1. Check prerequisites** (execute in shell)
```
az --version
az extension show --name azure-devops --query version -o tsv 2>/dev/null || echo MISSING
```
If the extension is MISSING, install it:
```
az extension add --name azure-devops
```

**2. Check authentication and set DevOps token** (execute in shell)

Check who is currently logged in:
```bash
az account show -o tsv --query '[user.name, tenantId]' 2>/dev/null || echo NOT_LOGGED_IN
```

**If NOT_LOGGED_IN** — start device-code login and **immediately open the browser**
so the user doesn't have to do it manually. Run both in the same step:
```bash
# Start login in async mode to capture the device code URL, then open the browser
az login --use-device-code --allow-no-subscriptions 2>&1 &
LOGIN_PID=$!
# Give the CLI a moment to print the device code URL
sleep 3
# Open the browser automatically
xdg-open https://login.microsoft.com/device 2>/dev/null || open https://login.microsoft.com/device 2>/dev/null || true
wait $LOGIN_PID
```
After the browser opens, **tell the user the device code** (shown in the terminal
output) so they can paste it in. Then wait for login to complete, re-run the account
check, and continue — do not stop.

If device-code login is unavailable (no TTY / headless CI), fall back to PAT:
ask the user for a PAT and export it as `AZURE_DEVOPS_EXT_PAT`.

**If the wrong account or tenant is shown** — the cached session belongs to a different
user or organization. This is common in multi-tenant corporate environments. Fix by
logging out and re-running the device-code login flow above (opening the browser
automatically). Only ask the user for a tenant ID if the wrong tenant persists after
re-login.

**After confirming the right account is active — always export the DevOps token
proactively** (do not wait for `az devops` commands to fail):
```bash
export AZURE_DEVOPS_EXT_PAT=$(az account get-access-token \
  --resource 499b84ac-1321-427f-aa17-267ca6975798 \
  --query accessToken -o tsv)
```
The resource GUID `499b84ac-1321-427f-aa17-267ca6975798` is the fixed Azure DevOps
resource ID. This token is valid for ~1 hour and must be re-exported in every new
terminal session.

> **Why proactive?** The azure-devops CLI extension (v1.0.2) does not reliably pick up
> the Entra token from `az login` — it may still report "you need to run the login
> command" even with a valid session. Exporting upfront eliminates this failure mode.
> See [references/authentication.md](references/authentication.md#az-login-succeeded-but-az-devops-commands-still-fail).

**3. Check git remote — decide whether to use `--detect false`** (execute in shell)
```
git remote -v 2>/dev/null | head -2
```
**If the remote URL does NOT start with `https://dev.azure.com` or
`https://<org>.visualstudio.com`**, you MUST pass `--detect false` on every
`az devops`/`az boards`/`az repos`/`az pipelines` command. Without it the CLI probes
the git remote to auto-detect the org, and non-ADO remotes (e.g. internal GitLab,
Bitbucket, GitHub) will cause SSL errors or wrong-org failures.

Always use the explicit form in this case:
```
az <group> <command> --detect false --org https://dev.azure.com/<org> --project <project> ...
```

**4. Discover org/project context** (execute in shell)
```
az devops project list --detect false --org https://dev.azure.com/<org> --output table
```
Ask the user for the org URL if unknown. Do **not** rely on `az devops configure --list`
defaults to replace explicit `--org`/`--project` flags — configured defaults have the
lowest priority and are overridden by auto-detection from a git remote.

Setting defaults is still useful for convenience, but always pass `--detect false`
and `--org` explicitly when the git remote is not an Azure Repos URL.

**5. Execute the task** — call `run_in_terminal` with the appropriate command(s).
See [references/commands.md](references/commands.md) for the right command per task.

**6. Report results** — summarize what was created/changed (IDs, names, URLs).
Offer a logical next step if one is obvious.

---

## Authentication reference

| Scenario | Method |
|---|---|
| Interactive developer | `az login` (Entra — most secure, no PAT needed) |
| CI/CD YAML pipeline | `export AZURE_DEVOPS_EXT_PAT=$(System.AccessToken)` |
| Service principal / MI | Entra token via `az account get-access-token --resource 499b84ac-1321-427f-aa17-267ca6975798` |
| PAT-only / guest users | `echo <pat> \| az devops login` or `export AZURE_DEVOPS_EXT_PAT=<pat>` |

Full auth workflows: [references/authentication.md](references/authentication.md)

## Command groups

| Group | Purpose |
|---|---|
| `az devops` | Org-level: projects, teams, users, wikis, extensions, service-endpoints |
| `az pipelines` | Build/release pipelines, runs, agents, variable groups, environments |
| `az repos` | Git repositories, PRs, branch policies, refs |
| `az boards` | Work items, areas/iterations, queries |
| `az artifacts` | Universal packages, feeds |

Command reference: [references/commands.md](references/commands.md)

## Output tips (use in `run_in_terminal` calls)

| Flag | Effect |
|---|---|
| `--output table` | Readable table — good for surfacing results to the user |
| `--query` | JMESPath to extract fields (e.g. `--query id -o tsv` to capture an ID) |
| `--output tsv` | Tab-separated — best for capturing values into shell variables |

## Embedded pipeline YAML (write, don't run)

When the user wants a YAML step or script for a pipeline:
[references/pipeline-automation.md](references/pipeline-automation.md)

## Service connections

[references/service-endpoints.md](references/service-endpoints.md)

## Troubleshooting

[references/tips.md](references/tips.md#common-errors) — TF400499, DefaultValue, VS1530019, 403s