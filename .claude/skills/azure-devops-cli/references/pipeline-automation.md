# Pipeline Automation Reference

How to use Azure DevOps CLI inside Azure Pipelines YAML.

---

## Authentication inside a pipeline

### Option A — PAT with System.AccessToken (simple)

`$(System.AccessToken)` is a built-in pipeline variable containing a scoped PAT.
Pass it as `AZURE_DEVOPS_EXT_PAT` in each step that calls the CLI:

```yaml
- bash: |
    az devops configure --defaults \
      organization='$(System.TeamFoundationCollectionUri)' \
      project='$(System.TeamProject)'
    az pipelines build list
  displayName: 'List builds'
  env:
    AZURE_DEVOPS_EXT_PAT: $(System.AccessToken)
```

> Add `AZURE_DEVOPS_EXT_PAT: $(System.AccessToken)` to **every step** that needs auth —
> environment variables are not inherited between steps.

### Option B — Service connection (most secure, no PAT needed)

Use the `AzureCLI@3` task with a Workload Identity Federation service connection.
This eliminates any long-lived credential from your pipeline:

```yaml
- task: AzureCLI@3
  displayName: 'Run DevOps CLI via service connection'
  inputs:
    azureSubscription: 'my-azure-service-connection'
    scriptType: bash
    scriptLocation: inlineScript
    inlineScript: |
      az devops configure --defaults \
        organization='$(System.TeamFoundationCollectionUri)' \
        project='$(System.TeamProject)'
      az repos pr list --status active --output table
```

---

## Full YAML example — hosted Linux agent

Microsoft-hosted Windows and Linux agents have Azure CLI and the DevOps extension
pre-installed. macOS agents need a manual install step.

```yaml
trigger:
- main

pool:
  vmImage: 'ubuntu-latest'

steps:
- bash: az --version
  displayName: 'Show Azure CLI version'

- bash: |
    az devops configure --defaults \
      organization='$(System.TeamFoundationCollectionUri)' \
      project='$(System.TeamProject)' \
      --use-git-aliases true
  displayName: 'Set DevOps defaults'

- bash: |
    az pipelines build list
    git pr list
  displayName: 'Show builds and PRs'
  env:
    AZURE_DEVOPS_EXT_PAT: $(System.AccessToken)
```

---

## macOS hosted agents — install the extension first

```yaml
# macOS agents don't include the DevOps extension
- bash: az extension add -n azure-devops
  condition: contains(variables.imageName, 'mac')
  displayName: 'Install Azure DevOps extension'
```

---

## Self-hosted agents

Install once on the agent image (faster than installing per-run):

```bash
pip install --pre azure-cli
az extension add -n azure-devops
```

Or install at run-time in the pipeline:

```yaml
- task: UsePythonVersion@0
  inputs:
    versionSpec: '3.x'
    architecture: 'x64'

- bash: python -m pip install --upgrade pip
  displayName: 'Upgrade pip'

- bash: pip install --pre azure-cli
  displayName: 'Upgrade Azure CLI'

- bash: az extension add -n azure-devops
  displayName: 'Install Azure DevOps extension'
```

---

## Capture CLI output as a pipeline variable

```yaml
- bash: |
    GROUP_ID=$(az pipelines variable-group list \
      --group-name Fabrikam-2023 \
      --query "[0].id" -o tsv)
    echo "##vso[task.setvariable variable=variableGroupId]$GROUP_ID"
  env:
    AZURE_DEVOPS_EXT_PAT: $(System.AccessToken)
  displayName: 'Get variable group ID'

- bash: |
    az pipelines variable-group variable list \
      --group-id '$(variableGroupId)'
  env:
    AZURE_DEVOPS_EXT_PAT: $(System.AccessToken)
  displayName: 'List variables in group'
```

The `##vso[task.setvariable ...]` syntax makes a value available to subsequent steps
in the same job. Use `isOutput=true` to share across jobs.

---

## Conditionally install across a matrix of images

```yaml
strategy:
  matrix:
    ubuntu22:
      imageName: "ubuntu-22.04"
    mac15:
      imageName: "macos-15"
    win2025:
      imageName: "windows-2025"
  maxParallel: 3

pool:
  vmImage: $(imageName)

steps:
- bash: az extension add -n azure-devops
  condition: contains(variables.imageName, 'mac')
  displayName: 'Install DevOps extension (macOS only)'

- bash: |
    az devops configure --defaults \
      organization='$(System.TeamFoundationCollectionUri)' \
      project='$(System.TeamProject)'
    az pipelines build list
  env:
    AZURE_DEVOPS_EXT_PAT: $(System.AccessToken)
  displayName: 'Run DevOps CLI'
```

---

## Scope of System.AccessToken

By default, `$(System.AccessToken)` has the permissions of the **Project Collection
Build Service** account. If a command returns 403 / TF401027 errors, you may need
to explicitly grant that account permissions in Project Settings → Repositories or
Pipelines. You can also use a PAT with wider scopes via a secret pipeline variable.