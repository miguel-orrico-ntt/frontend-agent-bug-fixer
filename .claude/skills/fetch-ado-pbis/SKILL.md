---
name: fetch-ado-pbis
description: Fetch Product Backlog Items (user stories) from Azure DevOps using the ADO MCP server
license: MIT
---

# Fetch ADO PBIs

Retrieve Product Backlog Items (PBIs) and user stories from Azure DevOps to use as source material for test case generation.

## When to Use

- You need to fetch user stories from Azure DevOps for test case creation
- You want to process multiple PBIs from a sprint or iteration
- You need to extract acceptance criteria from ADO work items
- You're building test documentation for stories in ADO

## Prerequisites

**Required:**
- ADO MCP server configured and connected
- Azure DevOps organization URL
- Personal Access Token (PAT) with Work Items: Read permission
- Project name and optional team name

**Environment Variables:**
```bash
ADO_ORG_URL=https://dev.azure.com/your-org
ADO_PAT=your-personal-access-token
ADO_PROJECT=YourProject
ADO_TEAM=YourTeam  # Optional
```

## Steps

### Step 1: Load and Verify ADO MCP Connection // turbo

**1a. Load the tools** — call `tool_search` with query `"azure devops work item get_work_item"` to load the ADO MCP server (`ado`) into the session.

**1b. Verify availability** — confirm a tool named `get_work_item` (or similar) is returned. If not:
- Attempt to start the server by running in terminal:
  ```bash
  npx -y @azure-devops/mcp <your-org-name>
  ```
  where `<your-org-name>` is the organisation from `ADO_ORG_URL` (e.g. `mnevesor`).
- Then retry `tool_search`. If still not found, treat as a connection failure.

**1c. Confirm authentication** — make a lightweight probe call:
```
get_work_item({ id: 1 })
```
If this succeeds or returns a "not found" error → the server is authenticated and ready.

If connection fails:
- Verify the `ado` entry exists in `mcp.json` (key: `"ado"`, command: `npx`, args: `["-y", "@azure-devops/mcp", "<org>"]`)
- Verify a Personal Access Token (PAT) with **Work Items: Read** permission is configured
- Check ADO MCP server logs for authentication errors
- Restart VS Code to reload MCP servers, then try again

### Step 2: Determine Query Strategy

Ask user how they want to fetch PBIs:

**Option A: By Iteration/Sprint**
- Fetch all PBIs from a specific sprint or iteration path
- Use for bulk processing of sprint backlog

**Option B: By Work Item IDs**
- Fetch specific PBIs by ID (comma-separated list)
- Use when you know exact story IDs

**Option C: By Query (WIQL)**
- Execute custom Azure DevOps query
- Use for advanced filtering (area path, tags, state, etc.)

**Option D: By Area Path**
- Fetch all PBIs under specific area path
- Use for feature-based or team-based filtering

### Step 3: Execute Query via ADO MCP // turbo

Based on user's choice, execute the appropriate MCP call:

#### Option A: Fetch by Iteration

```typescript
// Use ADO MCP server to execute WIQL query
const query = `
  SELECT [System.Id], [System.Title], [System.State], [System.Description], 
         [Microsoft.VSTS.Common.AcceptanceCriteria], [System.AreaPath]
  FROM WorkItems
  WHERE [System.TeamProject] = '${project}'
    AND [System.WorkItemType] = 'Product Backlog Item'
    AND [System.IterationPath] = '${iterationPath}'
    AND [System.State] <> 'Removed'
  ORDER BY [System.Id] ASC
`;

// Call: ado_mcp.query_work_items(query)
```

#### Option B: Fetch by IDs

```typescript
// For each work item ID in the list
const workItemIds = [1234, 1235, 1236];

// Call: ado_mcp.get_work_item(id) for each ID
// Or batch: ado_mcp.get_work_items(ids)
```

#### Option C: Fetch by Custom Query

```typescript
// User provides WIQL query string
const customQuery = userProvidedWIQL;

// Call: ado_mcp.query_work_items(customQuery)
```

#### Option D: Fetch by Area Path

```typescript
const query = `
  SELECT [System.Id], [System.Title], [System.State], [System.Description], 
         [Microsoft.VSTS.Common.AcceptanceCriteria]
  FROM WorkItems
  WHERE [System.TeamProject] = '${project}'
    AND [System.WorkItemType] = 'Product Backlog Item'
    AND [System.AreaPath] UNDER '${areaPath}'
    AND [System.State] IN ('New', 'Active', 'Committed')
  ORDER BY [Microsoft.VSTS.Common.Priority] ASC
`;

// Call: ado_mcp.query_work_items(query)
```

### Step 4: Parse Work Item Response // turbo

Extract key fields from each PBI:

**Required fields:**
- `System.Id` - Work item ID
- `System.Title` - Story title
- `System.State` - Current state (New, Active, Resolved, etc.)

**Important fields:**
- `System.Description` - Story description (usually in HTML)
- `Microsoft.VSTS.Common.AcceptanceCriteria` - Acceptance criteria (usually in HTML)
- `System.AreaPath` - Feature/component area
- `System.IterationPath` - Sprint/iteration
- `System.Tags` - Tags (comma-separated)
- `Microsoft.VSTS.Common.Priority` - Priority (1-4)
- `Microsoft.VSTS.Scheduling.StoryPoints` - Story points

**Custom fields (if present):**
- Check for custom fields defined in ADO process template
- Example: `Custom.BusinessValue`, `Custom.RiskLevel`

### Step 5: Convert HTML to Markdown // turbo

ADO stores Description and Acceptance Criteria as HTML. Convert to clean markdown:

```typescript
// Pseudo-code for HTML to Markdown conversion
function convertHtmlToMarkdown(html: string): string {
  // Remove HTML tags: <p>, <div>, <span>
  // Convert <ul><li> to markdown lists
  // Convert <h1-h6> to markdown headers
  // Convert <strong>, <em> to **bold**, *italic*
  // Convert <a href=""> to [text](url)
  // Remove inline styles and classes
  
  return cleanMarkdown;
}
```

**Common patterns in ADO:**

```html
<!-- ADO Acceptance Criteria HTML -->
<div>
  <div><strong>Given:</strong> User is on the dashboard</div>
  <div><strong>When:</strong> User clicks "Convert to USD"</div>
  <div><strong>Then:</strong> All values update to USD</div>
</div>
```

Convert to:

```markdown
**Given:** User is on the dashboard  
**When:** User clicks "Convert to USD"  
**Then:** All values update to USD
```

### Step 6: Structure PBI Content // turbo

For each fetched PBI, create a structured document:

```markdown
# PBI-{id}: {title}

**Work Item ID:** {id}  
**State:** {state}  
**Area Path:** {area-path}  
**Iteration:** {iteration-path}  
**Priority:** {priority}  
**Story Points:** {story-points}  
**Tags:** {tags}

---

## Description

{converted-description-markdown}

---

## Acceptance Criteria

{converted-acceptance-criteria-markdown}

---

## Additional Information

**Link:** {ado-org-url}/{project}/_workitems/edit/{id}

**Related Work Items:**
- Parent: {parent-id} ({parent-title})
- Children: {child-ids}
- Related: {related-ids}

**Metadata:**
- Created By: {created-by}
- Created Date: {created-date}
- Modified By: {modified-by}
- Modified Date: {modified-date}
```

### Step 7: Save PBI Documents

Save each PBI to a local file:

```
output/
  PBI-1234-currency-conversion.md
  PBI-1235-export-pdf.md
  PBI-1236-audit-log.md
```

**File naming convention:**
- `PBI-{id}-{sanitized-title}.md`
- Sanitize title: lowercase, replace spaces with hyphens, remove special chars
- Example: "PBI-1234-foreign-currency-conversion.md"

### Step 8: Generate Index File

Create an index of fetched PBIs:

```markdown
# Fetched PBIs - {date}

**Query:** {query-description}  
**Total PBIs:** {count}

## PBI List

| PBI ID | Title | State | Priority | Story Points | File |
|--------|-------|-------|----------|--------------|------|
| 1234 | Foreign Currency Conversion | Active | 1 | 8 | [PBI-1234-currency-conversion.md](PBI-1234-currency-conversion.md) |
| 1235 | Export to PDF | New | 2 | 5 | [PBI-1235-export-pdf.md](PBI-1235-export-pdf.md) |
| 1236 | Audit Log Enhancement | Active | 2 | 3 | [PBI-1236-audit-log.md](PBI-1236-audit-log.md) |

**Total Story Points:** {sum}

---

## Next Steps

Use `/generate-test-cases` on each PBI file to create test case documentation.

Example:
```bash
/generate-test-cases source="output/PBI-1234-currency-conversion.md"
```
```

Save index as: `output/pbi-index-{date}.md`

### Step 9: Summary and Next Steps

Provide user with summary:

```markdown
✅ Fetched {X} PBIs from Azure DevOps

**Query Details:**
- Project: {project}
- Iteration: {iteration} OR Area Path: {area-path} OR IDs: {ids}
- Total Story Points: {sum}

**Output Files:**
- PBI Documents: output/PBI-{id}-*.md ({X} files)
- Index: output/pbi-index-{date}.md

**State Breakdown:**
- New: {count}
- Active: {count}
- Resolved: {count}

**Next Steps:**
1. Review fetched PBIs in output/ directory
2. Use `/generate-test-cases` on each PBI to create test documentation
3. Use `/create-ado-test-suite` to create test suites in ADO
4. Use `/create-ado-test-cases` to push test cases back to ADO

**Bulk Generation (optional):**
To generate test cases for all fetched PBIs:
```bash
for file in output/PBI-*.md; do
  /generate-test-cases source="$file"
done
```
```

## Related Skills

**Next Steps:**
- `/generate-test-cases` - Generate test cases from fetched PBI documents
- `/create-ado-test-suite` - Create test suite in ADO for a PBI
- `/create-ado-test-cases` - Push generated test cases to ADO

**See Also:**
- Root `AGENTS.md` for ADO MCP server setup
- ADO Integration Guide: `docs/ado-integration.md`

## Example Usage

```bash
# Fetch all PBIs from Sprint 24
/fetch-ado-pbis iteration="Sprint 24"

# Fetch specific PBIs by ID
/fetch-ado-pbis ids="1234,1235,1236"

# Fetch all PBIs in Banking/Adjustments area
/fetch-ado-pbis area-path="Banking/Adjustments"

# Fetch using custom WIQL query
/fetch-ado-pbis query="SELECT [System.Id] FROM WorkItems WHERE [System.Tags] CONTAINS 'test-automation'"
```

## Troubleshooting

**Issue:** ADO MCP server not responding

**Solution:** 
1. Check environment variables: `echo $ADO_ORG_URL`, `echo $ADO_PAT`
2. Verify PAT permissions: Work Items (Read) at minimum
3. Test ADO connection: `curl -u :$ADO_PAT $ADO_ORG_URL/_apis/projects?api-version=7.0`
4. Restart MCP server if needed

---

**Issue:** Query returns 0 results

**Solution:**
1. Verify iteration path or area path is correct (case-sensitive)
2. Check work item type name: might be "User Story" instead of "Product Backlog Item"
3. Try broader query without filters to confirm connection works
4. Check ADO project permissions for authenticated user

---

**Issue:** HTML to Markdown conversion is messy

**Solution:**
1. Review conversion logic for ADO-specific HTML patterns
2. Handle nested lists and tables
3. Strip inline styles: `style="..."`, `class="..."`
4. Manually clean up critical PBIs if needed

---

**Issue:** Missing acceptance criteria

**Solution:**
1. Check if field name is correct: `Microsoft.VSTS.Common.AcceptanceCriteria`
2. Some ADO projects use custom fields - check process template
3. If empty in ADO, note in document and use Description as fallback
4. Consider extracting from related test cases or comments
