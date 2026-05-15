# Service Endpoints (Service Connections)

Azure DevOps service connections let pipelines communicate with external services
(Azure, GitHub, generic HTTP APIs, etc.).

---

## List and inspect

```bash
az devops service-endpoint list --output table
az devops service-endpoint show --id <endpoint-id>
```

---

## Create a GitHub service connection

```bash
# Interactive — prompts for GitHub PAT
az devops service-endpoint github create \
  --name "MyGitHubConnection" \
  --github-url https://github.com/<org>/<repo>

# Non-interactive — set PAT via env var
export AZURE_DEVOPS_EXT_GITHUB_PAT=<github-pat>
az devops service-endpoint github create \
  --name "MyGitHubConnection" \
  --github-url https://github.com/<org>/<repo>
```

---

## Create an Azure Resource Manager (AzureRM) service connection

```bash
# Interactive — prompts for service principal secret
az devops service-endpoint azurerm create \
  --name "MyAzureConnection" \
  --azure-rm-service-principal-id <app-id> \
  --azure-rm-subscription-id <subscription-id> \
  --azure-rm-subscription-name "My Subscription" \
  --azure-rm-tenant-id <tenant-id>

# Non-interactive — client secret via env var
export AZURE_DEVOPS_EXT_AZURE_RM_SERVICE_PRINCIPAL_KEY=<client-secret>
az devops service-endpoint azurerm create \
  --name "MyAzureConnection" \
  --azure-rm-service-principal-id <app-id> \
  --azure-rm-subscription-id <subscription-id> \
  --azure-rm-subscription-name "My Subscription" \
  --azure-rm-tenant-id <tenant-id>

# Certificate authentication — create a .pem first
openssl pkcs12 -in cert.pfx -out cert.pem -nodes -passin pass:<passphrase>
az devops service-endpoint azurerm create \
  --name "MyCertConnection" \
  --azure-rm-service-principal-id <app-id> \
  --azure-rm-subscription-id <subscription-id> \
  --azure-rm-subscription-name "My Subscription" \
  --azure-rm-tenant-id <tenant-id> \
  --azure-rm-service-principal-certificate-path ./cert.pem
```

---

## Create any endpoint type from a configuration file

For connection types not covered by CLI subcommands (Bitbucket, Kubernetes, Maven,
Chef, Generic, etc.), use a JSON configuration file.

### Endpoint config file format

```json
{
  "data": {},
  "name": "MyNewServiceEndpoint",
  "type": "Generic",
  "url": "https://myserver",
  "authorization": {
    "parameters": {
      "username": "myuser",
      "password": "mypassword"
    },
    "scheme": "UsernamePassword"
  },
  "isShared": false,
  "isReady": true,
  "serviceEndpointProjectReferences": [
    {
      "projectReference": {
        "id": "<project-guid>",
        "name": "<project-name>"
      },
      "name": "MyNewServiceEndpoint"
    }
  ]
}
```

Supported `type` values and their required parameters:

```
GET https://dev.azure.com/{org}/_apis/serviceendpoint/types?api-version=6.0-preview.1
```

### Create from file

```bash
az devops service-endpoint create \
  --service-endpoint-configuration ./endpoint-config.json
```

---

## Update and delete

```bash
# Update (e.g. rename or change URL)
az devops service-endpoint update --id <endpoint-id> --enable-for-all true

# Delete
az devops service-endpoint delete --id <endpoint-id>
```

---

## Managed Service Identity (MSI) endpoint

For connections using MSI instead of service principal:

```json
{
  "name": "MsiEndpoint",
  "type": "AzureRM",
  "url": "https://management.azure.com/",
  "authorization": {
    "parameters": {
      "tenantid": "<tenant-id>"
    },
    "scheme": "ManagedServiceIdentity"
  },
  "isShared": false,
  "isReady": true,
  "serviceEndpointProjectReferences": [...]
}
```