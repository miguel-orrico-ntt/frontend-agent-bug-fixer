# Tips & Troubleshooting

---

## Non-Azure Repos git remote — SSL errors and wrong-org failures

**Symptom:** `az devops`/`az boards`/`az repos` commands fail with an SSL error like:
```
SSLError: HTTPSConnectionPool(host='git.mycompany.com', port=443): ...
SSLCertVerificationError: certificate verify failed
```
or silently query the wrong organization.

**Cause:** The CLI defaults to `--detect true`, which probes the git remote URL to
auto-detect the organization. If your repo's remote is NOT an Azure Repos URL
(e.g. it's an internal GitLab, Bitbucket, GitHub, or corporate Git server), the probe
hits that server instead of Azure DevOps, causing SSL errors or empty results.

**Fix — always pass `--detect false` and explicit `--org`:**
```bash
# ✗ Fails when remote is not an ADO URL
az boards query --wiql "..." --project myproject

# ✓ Always works regardless of git remote
az boards query --wiql "..." \
  --detect false \
  --org https://dev.azure.com/<org> \
  --project <project>
```

Check your git remote before running commands:
```bash
git remote -v | head -2
# If URL does NOT start with https://dev.azure.com or https://<org>.visualstudio.com
# → always add --detect false to every command
```

> Note: `az devops configure --defaults organization=...` sets a *fallback* default
> (lowest priority). It does NOT prevent auto-detection from the git remote. Use
> `--detect false` to fully disable probing.

---

## Auto-detect & git aliases

### Auto-detect

When you're inside a local **Azure Repos** git checkout, the CLI automatically detects
the correct `organization`, `project`, and `repository` from the git remote — no need
to pass them explicitly. This is controlled by `--detect` (defaults to `true`).

> **Only works reliably when the remote URL is an Azure Repos URL** (`dev.azure.com`
> or `<org>.visualstudio.com`). For all other remotes, use `--detect false`.

```bash
# Inside ~/myorg/myrepo$ — org and project are auto-detected
az repos pr list
```

**Priority order** (highest to lowest):

1. Explicit command flags (`--organization`, `--project`)
2. Auto-detected from git context (`--detect true`, the default)
3. Configured defaults (`az devops configure --defaults ...`)

### Git aliases

Enable shorter `git pr` / `git repo` syntax for common Azure Repos operations:

```bash
az devops configure --use-git-aliases true
```

After enabling:

```bash
# Equivalent to: az repos pr create --target-branch main
git pr create --target-branch main

# List PRs
git pr list

# All az repos commands map to git repo
git repo list
```

Disable at any time:

```bash
az devops configure --use-git-aliases false
```

---

## Output formatting

```bash
# Table — best for human review
az repos list --output table

# JSON — default, good for scripting
az repos list                     # same as --output json

# TSV — clean for piping to scripts
az repos list --query "[].name" --output tsv

# YAML
az repos list --output yaml
```

### JMESPath query examples

```bash
# Get just IDs
az pipelines list --query "[].id" -o tsv

# Select multiple fields
az repos list --query "[].{name:name, default_branch:defaultBranch}" -o table

# Filter by property
az pipelines runs list --query "[?result=='succeeded']" -o table

# Get first result's ID
az pipelines variable-group list --group-name Fabrikam-2023 \
  --query "[0].id" -o tsv
```

---

## Policy configuration file (branch policies)

Branch policies can be created from a JSON config file instead of long command flags.

### Minimal policy config format

```json
{
  "isEnabled": true,
  "isBlocking": true,
  "type": {
    "id": "<policy-type-guid>"
  },
  "settings": {
    "scope": [
      {
        "repositoryId": "<repo-guid>",
        "refName": "refs/heads/main",
        "matchKind": "Exact"
      }
    ]
  }
}
```

Common policy type GUIDs:

| Policy | Type GUID |
|---|---|
| Minimum reviewer count | `fa4e907d-c16b-452d-8106-7efa0cb84489` |
| Require a linked work item | `40e92b44-2fe1-4dd6-b3d8-74a9c21d0c6e` |
| Require comment resolution | `c6a1889d-b943-4856-b76f-9e46bb6b0df2` |
| Commit message validation | `cbdc66da-9728-4af8-aada-9a5a32e4a226` |
| Build validation | `0609b952-1397-4640-95ec-e00a01b2cbf` |

```bash
az repos policy create --config ./min-reviewers-policy.json
az repos policy update --id <policy-id> --config ./policy.json
```

---

## Common errors

### Error: DefaultValue (team-level area paths)

**Symptom:** `DefaultValue` error when adding first area path to a team.

**Fix:** Include `--set-as-default` on the first add:

```bash
az boards area team add \
  --path "MyProject\Backend" \
  --team "MyTeam" \
  --set-as-default
```

---

### Error: TF400499 — "You have not set your team field"

**Symptom:** Appears when adding, removing, or updating a team area.

**Fix:** The `--path` parameter must NOT include the literal `Area` keyword:

```bash
# Wrong  ❌
az boards area team add --path "\MyProject\Area\Backend" --team MyTeam

# Correct ✅
az boards area team add --path "\MyProject\Backend" --team MyTeam
```

---

### Error: VS1530019 — Cannot find iteration

**Symptom:** `Cannot find iteration with id '...'` when adding a backlog iteration.

**Fix:** You can only add **child** iterations of the backlog iteration to a team.
Create a child iteration first:

```bash
az boards iteration project create \
  --name "Sprint 6" \
  --path "MyProject\Iteration"

# Then get its ID and add to team
az boards iteration team add \
  --id <iteration-id> \
  --team "MyTeam"
```

---

### 403 / TF401027 — Permission denied in pipeline

**Symptom:** CLI commands fail inside a pipeline with permission errors.

**Fixes:**
1. In **Project Settings → Repositories**, grant the *Project Collection Build Service* account the needed permission.
2. In **Project Settings → Pipelines**, enable *Allow scripts to access the OAuth token*.
3. Consider using a service connection instead of `System.AccessToken`.

---

### Extension not found on macOS hosted agent

**Symptom:** `az devops` command not found on macOS pipeline agent.

**Fix:** Add the extension install step before any DevOps CLI calls:

```yaml
- bash: az extension add -n azure-devops
  displayName: 'Install Azure DevOps extension'
```

---

### Azure CLI version too old

The DevOps extension requires Azure CLI **2.10.1+**.

```bash
# Check current version
az --version

# Upgrade via pip
pip install --pre azure-cli

# Or via package manager
# macOS: brew upgrade azure-cli
# Linux: refer to https://learn.microsoft.com/cli/azure/install-azure-cli-linux
```

---

## Checking what version is installed on hosted agents

Microsoft-hosted agent software lists are at:
https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2204-Readme.md
(replace with the agent image name you use)