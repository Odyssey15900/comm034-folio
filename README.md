# Folio

[Watch the Folio demonstration](https://github.com/Odyssey15900/comm034-folio/releases/tag/v1.0)

A Flask application for comparing up to fourteen UTF-8 books. The Azure implementation is a course demonstration. The supplied brief specifies Google Cloud for A4–A6 and GCP billing for A7. Obtain course approval before relying on Azure as a substitute.

## Run locally

Use Python 3.12 or 3.13 in a clean virtual environment. From the project root run the following commands.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python app.py
```

Open http://127.0.0.1:5084 and choose **Try a sample pair**, then **Analyse texts**. Repeat and check both rows switch to **Cached**. On **Corpus report**, choose **Publish now**. The local Flask development server uses SQLite and a DuckDB file under `data/` and does not run the Azure timer. Set FOLIO_HOME to keep these outside the checkout. Do not expose the development server to a network.

## Azure deployment

Use a separate Azure CLI profile, the intended student identity and a new local state path outside source control and cloud sync. Install Terraform 1.9 or newer (1.x), Python and a current Azure CLI. Select a subscription with permission to create resource groups and assign roles. Register Microsoft.Storage, Microsoft.Web and Microsoft.ManagedIdentity if needed. Use a region allowed by subscription policy with Python Flex support.

Example PowerShell for a **new** deployment. For the existing demo reuse its original state and profile. Creating a second state can incur duplicate costs.

```powershell
$dir = Join-Path $env:LOCALAPPDATA 'FolioStudent'
$env:AZURE_CONFIG_DIR = Join-Path $dir 'azure'
az login --tenant surrey.ac.uk --use-device-code -o none
az account set --subscription "Azure for Students"
$account = az account show | ConvertFrom-Json
if ($account.name -ne "Azure for Students" -or $account.user.name -notlike '*@surrey.ac.uk') { throw "Unexpected account" }
$env:TF_VAR_subscription_id = $account.id
$env:TF_VAR_tenant_id = $account.tenantId
Set-Location infra
terraform init -backend-config="path=$dir/folio.tfstate"
terraform fmt -check -recursive
terraform validate
terraform plan -out="$dir/folio.plan"
terraform apply "$dir/folio.plan"
terraform output -raw url
```

Open the HTTPS URL directly. The public portal has no accounts or login prompt. Protect the Terraform state and plans. The default timer fires every six hours in UTC. For a short supervised test set TF_VAR_schedule to `0 */5 * * * *` before planning, then restore the default and review a new plan. To dismantle a dedicated demo, select its original profile, variables and state and review `terraform plan -destroy` before `terraform destroy`. This removes the cache and report along with the app. Export evidence first.

## HTTP contract

The Functions host uses its system-assigned identity for host blobs. The user-assigned identity is used for the deployment container, cache and analytical snapshot. Both identities are scoped to this project's storage account. The release script removes only matching provider-generated empty storage connections and checks the application build at /health. It skips a new build when that same version is already running.

The portal, analysis and reports are public. The browser sends the custom header `X-Folio: 1` with POST requests and queues up to four requests at a time.

- POST /api/analyse accepts one multipart file under `file` and repeated `analysis` fields containing any of `words`, `starts` and `lengths`. The limit is 3 MiB per file. The response includes the SHA-256, first and current filenames, UTC timestamp, cache status, counts, requested outputs and server processing time.
- POST /api/publish is local only. On Azure the operator can use the PublishNow function in the Azure portal. Its separate POST /ops/publish route requires Azure Functions authorisation. The timer calls the same publication code independently.
- GET /reports and GET /api/report open a fresh copy of the published DuckDB warehouse and query its tables. GET / shows the upload form.

## What to verify

Compare renamed copies, then change one byte. A fresh digest claims a row for up to 180 seconds. A competing request waits up to 45 seconds. A worker crash can require a later retry. A successful result stores all statistics so later selections do not rerun the analysis. The raw bytes are not kept in the application database. Use public, non-sensitive material only. Anyone can view the published corpus, including statistics and ranked words. New cloud records store a generated label in place of the supplied filename. The 17 original course examples retain their book titles.

The transfer reads all completed records and inserts missing digests into a private DuckDB snapshot. Conditional blob replacement prevents overlapping runs from overwriting a newer file. A conflicting publisher should retry. Snapshot size and cache scanning limit scale. Aggregate terms are drawn only from retained per-file rankings. Sentence boundaries are heuristic, numbers are excluded and digitisation headers are included. Do not present the weighted mean as an average of file means.

## Provenance

Developed with OpenAI Codex assistance for COMM034. The course handout supplies the analysis specification and stop list. The submitted sample texts, personal identifiers, reports, credentials and Terraform state are excluded from this repository. See the report for test conditions and results.
