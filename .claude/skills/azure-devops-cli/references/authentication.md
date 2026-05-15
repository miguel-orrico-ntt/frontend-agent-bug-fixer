# Authentication Reference

Execute these checks in a shell. Do not show them to the user as steps.

**First — verify current state:**
```bash
az account show -o tsv --query '[user.name, tenantId]' 2>/dev/null || echo NOT_LOGGED_IN
```

If NOT_LOGGED_IN or the wrong account is shown, apply the matching fix below.
Prefer Entra over PATs — PATs are long-lived credentials that are harder to rotate.

---

## The reliable pattern for interactive human login

**Always use device code + proactive token export.** This two-step sequence works
reliably across all corporate environments, multi-tenant setups, and proxy configs:

```bash
# Step 1 — sign in (device code avoids SSL proxy issues with browser-based login)
az login --use-device-code --allow-no-subscriptions
# Go to https://login.microsoft.com/device and enter the displayed code

# Step 2 — verify the right account is active
az account show -o tsv --query '[user.name, tenantId]'

# Step 3 — export the DevOps token PROACTIVELY (don't wait for commands to fail)
export AZURE_DEVOPS_EXT_PAT=$(az account get-access-token \
  --resource 499b84ac-1321-427f-aa17-267ca6975798 \
  --query accessToken -o tsv)
```

> **Why device code?** In corporate environments with SSL-intercepting proxies,
> browser-based `az login` often fails with SSL handshake errors. Device code flow
> authenticates via the browser separately from the terminal, bypassing the proxy.

> **Why proactive token export?** The azure-devops CLI extension (v1.0.2) does not
> reliably pick up the cached Entra token from `az login`. Exporting `AZURE_DEVOPS_EXT_PAT`
> upfront eliminates the "you need to run the login command" failure entirely.
> This token expires in ~1 hour — re-export it when needed.

---

## Wrong account after login (multi-tenant environments)

**Symptom:** `az account show` returns a valid user, but it's the wrong account
(e.g. a personal or secondary work account instead of the expected corporate one).

**Cause:** `az login` without `--tenant` picks up whichever cached credential matches
first in a multi-tenant environment. Common when the machine has logins from multiple
organizations.

**Fix:**
```bash
az logout
az login --use-device-code --tenant <correct-tenant-id>

# Then immediately export the DevOps token
export AZURE_DEVOPS_EXT_PAT=$(az account get-access-token \
  --resource 499b84ac-1321-427f-aa17-267ca6975798 \
  --query accessToken -o tsv)
```

To find the correct tenant ID: check the Azure portal or ask the user. The tenant ID
appears in `az account list -o table` under the `TenantId` column.

---

## az login succeeded but az devops commands still fail

**Symptom:** `az account show` returns a valid user, but `az devops` or `az boards`
commands return:
```
Before you can run Azure DevOps commands, you need to run the login command
```

**Cause:** The azure-devops CLI extension does not always pick up the cached Entra
token from `az login` automatically (observed with extension v1.0.2).

**Fix:** Explicitly extract an Entra token scoped to Azure DevOps and export it:
```bash
export AZURE_DEVOPS_EXT_PAT=$(az account get-access-token \
  --resource 499b84ac-1321-427f-aa17-267ca6975798 \
  --query accessToken -o tsv)
```
The resource GUID `499b84ac-1321-427f-aa17-267ca6975798` is the fixed Azure DevOps
resource ID. The token is valid for ~1 hour. Re-run the command to refresh it.

After setting `AZURE_DEVOPS_EXT_PAT`, all `az devops` commands will authenticate with
this token — no PAT required.

---

## 1. Interactive Entra sign-in (recommended for humans)

Prefer device code for corporate/proxy environments:
```bash
az login --use-device-code --allow-no-subscriptions
# Go to https://login.microsoft.com/device and enter the code shown

# Always follow with proactive token export:
export AZURE_DEVOPS_EXT_PAT=$(az account get-access-token \
  --resource 499b84ac-1321-427f-aa17-267ca6975798 \
  --query accessToken -o tsv)
```

Browser-based login (works when no proxy SSL issues):
```bash
az login
# Follow the browser prompt
```

---

## 2. PAT — via `az devops login`

Use when you have a personal access token and want to store it in the credential store.

```bash
az devops login --organization https://dev.azure.com/<org>
# Enter PAT at the prompt
```

For Guest Users, this is the only supported method.

To clear credentials:

```bash
az devops logout --organization https://dev.azure.com/<org>
```

---

## 3. PAT — via environment variable `AZURE_DEVOPS_EXT_PAT`

Best for non-interactive scripts and CI/CD. Set before running CLI commands:

```bash
# Linux / macOS
export AZURE_DEVOPS_EXT_PAT=<your-pat>

# Windows PowerShell
$env:AZURE_DEVOPS_EXT_PAT = "<your-pat>"
```

If this variable is set and `az login` / `az devops login` have not been used,
all commands will authenticate with this PAT.

---

## 4. PAT — piped to `az devops login` (non-interactive shell)

```bash
# From a variable
echo "<pat>" | az devops login --organization https://dev.azure.com/<org>

# From a file
cat my_pat_token.txt | az devops login --organization https://dev.azure.com/<org>
```

In Azure Pipelines YAML, use `$(System.AccessToken)`:

```yaml
- bash: |
    az pipelines build list
  env:
    AZURE_DEVOPS_EXT_PAT: $(System.AccessToken)
```

---

## 5. Entra token for service principal / managed identity

Use this when a service principal or managed identity needs to call Azure DevOps
REST APIs. Entra access tokens expire in 1 hour — ideal for automation.

```bash
# Sign in as service principal
az login --service-principal \
  --username <app-id> \
  --password <client-secret> \
  --tenant <tenant-id>

# Set the right subscription
az account set -s <subscription-id>

# Get an Entra token for Azure DevOps (resource ID is fixed)
ENTRA_TOKEN=$(az account get-access-token \
  --resource 499b84ac-1321-427f-aa17-267ca6975798 \
  --query "accessToken" -o tsv)

# Use it
export AZURE_DEVOPS_EXT_PAT=$ENTRA_TOKEN
az devops configure --defaults organization=https://dev.azure.com/<org>
az projects list
```

For managed identity, run `az login --identity` instead of `--service-principal`.

---

## PAT scopes

Create PATs at: **User settings → Personal access tokens** in the DevOps portal.

Common scopes needed for CLI operations:

| Operation area | Required scope |
|---|---|
| Boards work items | `Work Items (Read & write)` |
| Pipelines (read) | `Build (Read)` |
| Pipelines (run) | `Build (Read & execute)` |
| Repos (read) | `Code (Read)` |
| Repos (write / PRs) | `Code (Read & write)` |
| Projects / org admin | `Project and Team (Read, write, & manage)` |
| Variable groups | `Variable Groups (Read, create, & manage)` |
| Service endpoints | `Service Connections (Read & manage)` |

---

## Pipeline authentication — service connection (most secure for CI/CD)

Instead of a PAT, connect with a service connection backed by Workload Identity
Federation (no secrets):

```yaml
- task: AzureCLI@3
  inputs:
    azureSubscription: '<your-service-connection-name>'
    scriptType: bash
    scriptLocation: inlineScript
    inlineScript: |
      az devops configure --defaults organization=$(System.TeamFoundationCollectionUri) project=$(System.TeamProject)
      az pipelines build list
```

See [service-endpoints.md](service-endpoints.md) for how to create service connections
via CLI.