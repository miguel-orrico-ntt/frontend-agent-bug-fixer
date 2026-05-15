# Command Reference

Commands to execute in a shell. Substitute `<placeholders>` from user context —
ask if a required value is genuinely unknown. All commands assume defaults are configured;
append `--organization` and `--project` flags if they haven't been set yet.

Do not show these commands to the user as instructions. Execute them yourself.

---

## Table of Contents

- [Command Reference](#command-reference)
  - [Table of Contents](#table-of-contents)
  - [az devops — Org-level operations](#az-devops--org-level-operations)
  - [az boards — Work items](#az-boards--work-items)
  - [az pipelines — Build \& release](#az-pipelines--build--release)
  - [az repos — Git repos \& PRs](#az-repos--git-repos--prs)
  - [az artifacts — Feeds \& packages](#az-artifacts--feeds--packages)
  - [Output and query tips](#output-and-query-tips)
  - [Security — groups and permissions](#security--groups-and-permissions)

---

## az devops — Org-level operations

```bash
# List all projects
az devops project list --output table

# Show a project's details
az devops project show --project MyProject

# Create a project (Agile process by default)
az devops project create --name MyProject --process Agile --visibility private

# Delete a project (prompts for confirmation)
az devops project delete --id <project-id>

# Manage teams
az devops team list --output table
az devops team create --name "Platform Team"
az devops team show --team "Platform Team"

# Manage users
az devops user list --output table
az devops user add --email user@example.com --license-type express
az devops user remove --user user@example.com

# Manage extensions
az devops extension list --output table
az devops extension install --publisher <publisher> --extension-id <ext-id>
az devops extension uninstall --publisher <publisher> --extension-id <ext-id>

# Manage wikis
az devops wiki list
az devops wiki create --name "ProjectWiki" --project MyProject
az devops wiki delete --wiki "ProjectWiki"

# Wiki pages
az devops wiki page create --wiki "ProjectWiki" --path "/NewPage" --content "Hello"
az devops wiki page show   --wiki "ProjectWiki" --path "/NewPage"
az devops wiki page update --wiki "ProjectWiki" --path "/NewPage" --content "Updated"
az devops wiki page delete --wiki "ProjectWiki" --path "/NewPage"
```

---

## az boards — Work items

```bash
# Create a work item
az boards work-item create \
  --title "Fix login bug" \
  --type Bug \
  --area "MyProject\Backend" \
  --iteration "MyProject\Sprint 5" \
  --assigned-to user@example.com

# Show work item details
az boards work-item show --id 1234

# Update a work item (any field)
az boards work-item update --id 1234 --state "In Progress"
az boards work-item update --id 1234 --fields "Microsoft.VSTS.Common.Priority=1"

# Link two work items
az boards work-item relation add \
  --id 1234 \
  --relation-type "System.LinkTypes.Hierarchy-Forward" \
  --target-id 5678

# Run a saved query
az boards query --id <query-guid>

# Area paths
az boards area project list
az boards area project add --path "MyProject\NewArea"

# Iteration paths
az boards iteration project list
az boards iteration project create --name "Sprint 6" --path "MyProject"
az boards iteration team add \
  --id <iteration-id> \
  --team "MyTeam"
```

---

## az pipelines — Build & release

```bash
# List pipelines
az pipelines list --output table

# Show pipeline details
az pipelines show --name "CI-Build" --open   # --open launches browser

# Create a pipeline from a YAML file
az pipelines create \
  --name "CI-Build" \
  --repository MyRepo \
  --branch main \
  --yml-path .azure-pipelines/ci.yml \
  --repository-type tfsgit

# Run a pipeline
az pipelines run --name "CI-Build"

# Run with parameters
az pipelines run --name "CI-Build" \
  --parameters environment=prod version=1.2.3

# List recent builds/runs
az pipelines runs list --pipeline-name "CI-Build" \
  --result succeeded --output table

# Show a specific run
az pipelines runs show --id <run-id>

# Add/remove tags on a run
az pipelines runs tag add    --run-id <run-id> --tags "release-candidate"
az pipelines runs tag delete --run-id <run-id> --tags "release-candidate"

# Pipeline variables
az pipelines variable list   --pipeline-name "CI-Build"
az pipelines variable create --pipeline-name "CI-Build" --name MY_VAR --value prod
az pipelines variable update --pipeline-name "CI-Build" --name MY_VAR --value staging
az pipelines variable delete --pipeline-name "CI-Build" --name MY_VAR

# Variable groups
az pipelines variable-group list --output table
az pipelines variable-group create --name "prod-secrets" --variables MY_KEY=val
az pipelines variable-group variable add \
  --group-id <id> --name ANOTHER_KEY --value anotherval --secret true

# Agent pools & queues
az pipelines pool list   --output table
az pipelines queue list  --output table

# Update (rename / change queue for) a pipeline
az pipelines update --name "CI-Build" --new-name "CI-Build-v2"
```

---

## az repos — Git repos & PRs

```bash
# List repositories
az repos list --output table

# Create a repository
az repos create --name "my-new-repo"

# Delete a repository (irreversible!)
az repos delete --id <repo-id>

# Show details
az repos show --repository my-new-repo

# Rename
az repos update --repository my-new-repo --name my-renamed-repo

# ----- Pull Requests -----

# Create a PR (automatically detects org/project/repo from git checkout)
az repos pr create \
  --title "feat: new feature" \
  --description "Implements X" \
  --source-branch feature/my-feature \
  --target-branch main \
  --reviewers "user1@example.com user2@example.com" \
  --work-items 1234 5678

# Create a draft PR
az repos pr create --title "WIP: my feature" --draft true \
  --source-branch feature/my-feature --target-branch main

# List open PRs
az repos pr list --status active --output table

# Show PR details
az repos pr show --id <pr-id>

# Set vote (approve / wait-for-author / reject)
az repos pr set-vote --id <pr-id> --vote approve

# Update PR description/title
az repos pr update --id <pr-id> --title "Updated title"

# Add reviewers
az repos pr reviewer add --id <pr-id> --reviewers user@example.com

# Complete (merge) a PR
az repos pr update --id <pr-id> --status completed \
  --merge-strategy squash \
  --delete-source-branch true

# Abandon a PR
az repos pr update --id <pr-id> --status abandoned

# ----- Branch policies -----

# List policies on a repo
az repos policy list --repository my-new-repo --output table

# Show policy details
az repos policy show --id <policy-id>

# Create/update a policy from a config file
az repos policy create --config ./branch-policy.json
az repos policy update --id <policy-id> --config ./branch-policy.json

# ----- References (branches/tags) -----
az repos ref list --repository my-new-repo --output table
az repos ref create --name refs/heads/new-branch \
  --object-id <commit-sha> --repository my-new-repo
az repos ref delete --name refs/heads/old-branch \
  --object-id <commit-sha> --repository my-new-repo
az repos ref lock   --name refs/heads/protected \
  --repository my-new-repo
```

---

## az artifacts — Feeds & packages

```bash
# List feeds
az artifacts feed list --output table

# Create a feed
az artifacts feed create --name my-feed

# Publish a universal package
az artifacts universal publish \
  --organization https://dev.azure.com/<org> \
  --feed my-feed \
  --name my-package \
  --version 1.0.0 \
  --path ./dist \
  --description "My package"

# Download a universal package
az artifacts universal download \
  --organization https://dev.azure.com/<org> \
  --feed my-feed \
  --name my-package \
  --version 1.0.0 \
  --path ./downloaded

# Download specific files only
az artifacts universal download \
  --organization https://dev.azure.com/<org> \
  --feed my-feed \
  --name my-package \
  --version 1.0.0 \
  --path ./downloaded \
  --file-filter "*.dll"
```

---

## Output and query tips

```bash
# Pretty table for humans
az pipelines list --output table

# JSON for scripts (default)
az repos list --output json

# Extract specific fields with JMESPath
az repos list --query "[].{name:name, id:id}" --output table

# Get a single scalar value as plain text
az pipelines variable-group list \
  --group-name Fabrikam-2023 \
  --query "[0].id" --output tsv

# Open any artifact in the browser
az pipelines runs show --id 42 --open
```

---

## Security — groups and permissions

```bash
# List security groups
az devops security group list --output table

# Create a group
az devops security group create --name "Release Managers" \
  --description "Controls releases"

# Add a member
az devops security group membership add \
  --group-id <descriptor> \
  --member-id <user-descriptor>

# List security namespaces
az devops security permission namespace list --output table

# Show permissions for a token
az devops security permission show \
  --id <namespace-id> \
  --token <security-token> \
  --subject <user-or-group-descriptor>

# Grant a permission
az devops security permission update \
  --id <namespace-id> \
  --token <security-token> \
  --subject <descriptor> \
  --allow-bit 4

# Reset all permissions for a token
az devops security permission reset-all \
  --id <namespace-id> \
  --token <security-token> \
  --subject <descriptor>
```