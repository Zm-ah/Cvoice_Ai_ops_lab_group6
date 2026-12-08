# Deploy to Azure Container Apps

This guide deploys a containerised backend (FastAPI) and frontend (Streamlit) to Azure with the Azure CLI. It is written so it can be reused for other projects: change the variables in step 1 and run the steps in order.

## Architecture

| Resource | Name in this project | Purpose |
|---|---|---|
| Resource group | `rg-cvoice` | Holds every resource below. Deleting it removes everything. |
| Container registry (ACR) | `acrcvoicegroup6` | Stores the Docker images. |
| Container Apps environment | `cae-cvoice` | Shared network and logging for the apps. |
| Log Analytics workspace | created automatically | Container logs. |
| User-assigned managed identity | `id-cvoice-acrpull` | Lets the apps pull images from ACR without a password. Role: `AcrPull`. |
| User-assigned managed identity | `id-cvoice-github` | Lets GitHub Actions push images and update the apps, without a password. Roles: `AcrPush` on the registry, `Contributor` on each app. See Continuous deployment. |
| Container app | `ca-cvoice-backend` | Runs the backend image. |
| Container app | `ca-cvoice-frontend` | Runs the frontend image. |

Naming follows the Azure prefix convention: `rg-` resource group, `acr` registry, `cae-` Container Apps environment, `id-` managed identity, `ca-` container app.

## Prerequisites

- Azure CLI installed. Container Apps commands come from the `containerapp` extension, which the CLI offers to install the first time.
- Long commands are split over several lines with `\` at the end of each line. Copy the whole block and paste it at once. Copying a long one-line command from a rendered page can insert a line break, which splits it into two broken commands.
- Run all commands from the repository root. The Dockerfiles copy files relative to it.
- A `.env` file with the keys the backend reads. Compare it with `.env.example`: the variable names must match exactly, with no spaces around `=`.

## Step 0: Log in and check the subscription

Do this first, before preparing anything else. Many people have access to several subscriptions (personal, school, one per team or environment at work), and every resource below is created in the active one.

```bash
az login
```

```bash
az account show --output table
```

Check `Name` and `TenantDisplayName`. If it is the wrong subscription, list the ones you have access to:

```bash
az account list --output table
```

Then switch to the right one, by name or id:

```bash
az account set --subscription "<name or id>"
```

Run `az account show --output table` again to confirm.

## Step 1: Variables and keys

Set these once per terminal session. Every command below uses them, so the guide works for another project by changing only this block.

```bash
RG=rg-cvoice
LOCATION=germanywestcentral
ACR=acrcvoicegroup6
ENV=cae-cvoice
IDENTITY=id-cvoice-acrpull
BACKEND_APP=ca-cvoice-backend
FRONTEND_APP=ca-cvoice-frontend
TAG=$(git rev-parse --short HEAD)
```

Check that every variable has a value (eight values, in this order):

```bash
echo $RG $LOCATION $ACR $ENV $IDENTITY $BACKEND_APP $FRONTEND_APP $TAG
```

Notes:

- `TAG` is the short id of the latest git commit, for example `f320d71`. The image tag then points to exactly the code it was built from. It is calculated when the line runs: if you commit or pull before building, run the `TAG=` line again. Build from a clean, up-to-date branch (`git status` shows nothing to commit), otherwise the image contains changes that the commit id does not describe.
- `ACR` must be globally unique in Azure, 5 to 50 characters, lowercase letters and digits only. A registry cannot be renamed; to change the name, delete and recreate it.
- Some subscriptions (for example Azure for Students) only allow certain regions. If a command fails with `RequestDisallowedByPolicy`, pick another region.
- Use the same region for every resource.

Load the keys from `.env` into the session, so they never have to be typed into a command or end up in shell history:

```bash
set -a; source .env; set +a
```

Check that a key was loaded, without printing it (prints the number of characters, should be more than 0):

```bash
echo ${#NVIDIA_API}
```

## Step 2: Resource group

```bash
az group create \
  --name $RG \
  --location $LOCATION \
  --output table
```

## Step 3: Container registry

`Basic` is the cheapest tier and enough for a few images. The admin user stays disabled; the apps pull with a managed identity instead (step 6).

```bash
az acr create \
  --resource-group $RG \
  --name $ACR \
  --sku Basic \
  --location $LOCATION \
  --output table
```

## Step 4: Build and push the images

`az acr build` uploads the source and builds the image in Azure. The result is always `linux/amd64`, which is what Azure runs, even when you work on an ARM Mac. The trailing `.` is the build context (the repository root). `.dockerignore` keeps `.env` and `.venv` out of the upload.

```bash
az acr build \
  --registry $ACR \
  --image cvoice-backend:$TAG \
  --file dockerfiles/backend.Dockerfile \
  .
```

```bash
az acr build \
  --registry $ACR \
  --image cvoice-frontend:$TAG \
  --file dockerfiles/frontend.Dockerfile \
  .
```

The build log is shown in red in many terminals because it is written to stderr. That is not an error. Success is the last line: `Run ID: ... was successful`.

Tag with the commit id (step 1), not `latest`, so it is always clear which code is running. A CD workflow uses the same tag, so manual and automated deploys name images the same way.

## Step 5: Container Apps environment

Creates the environment and a Log Analytics workspace for the logs. **Always set `--environment-mode WorkloadProfiles`.**

Why: without the flag, the Azure CLI may create an **Express** environment instead of a standard one, depending on the CLI version. The command succeeds either way and nothing looks wrong, but in Express the apps cannot reach each other's internal ingress. The frontend then cannot reach the backend, and you only find out at the very end, in step 8. Setting the mode explicitly makes the result the same for everyone, whatever CLI version they have. The table further down compares the two modes.

```bash
az containerapp env create \
  --name $ENV \
  --resource-group $RG \
  --location $LOCATION \
  --environment-mode WorkloadProfiles
```

Check in the output:

- `provisioningState: Succeeded`
- `environmentMode: WorkloadProfiles` (not `Express`)
- `workloadProfiles` contains `Consumption`, where you pay only while the apps run
- `defaultDomain`: the domain the apps' addresses will end with

The CLI may warn that `--environment-mode` is in preview. That refers to the CLI flag, not to the environment.

**Why the mode matters.** Container Apps environments come in two modes:

| | Express | Standard (`WorkloadProfiles`) |
|---|---|---|
| Built for | A single HTTP app or prototype, fast cold starts | Several apps that talk to each other, production |
| Apps reach each other internally | No. App-to-app calls go through the public addresses, so an app with internal ingress cannot be reached | Yes, through the address containing `.internal.` |
| System-assigned managed identity | No | Yes |
| User-assigned managed identity | Yes | Yes |

Without the flag, the Azure CLI used in this project created an **Express** environment. Everything appeared to work until the frontend tried to call the internal backend and got `404: {"error":"Not found"}` from Azure's gateway. The fix was to delete the apps and the environment and recreate the environment in standard mode. The registry, images and identity are separate resources and were kept.

## Step 6: Managed identity for pulling images

The container apps need permission to pull from the private registry. A user-assigned managed identity with the `AcrPull` role gives them exactly that, and nothing more. No password is stored anywhere.

A user-assigned identity is used rather than `--registry-identity system` because it is a separate resource: it is created once, can be shared by both apps, survives if an app is deleted and recreated, and works in both environment modes (Express supports only user-assigned).

A role assignment has three parts: **who** (the identity's principal id), **what** (the role), **where** (the scope, here the registry).

Create the identity:

```bash
az identity create \
  --name $IDENTITY \
  --resource-group $RG \
  --location $LOCATION \
  --output table
```

Save the ids that the next commands need:

```bash
PRINCIPAL_ID=$(az identity show \
  --name $IDENTITY \
  --resource-group $RG \
  --query principalId \
  --output tsv)
```

```bash
IDENTITY_ID=$(az identity show \
  --name $IDENTITY \
  --resource-group $RG \
  --query id \
  --output tsv)
```

```bash
ACR_ID=$(az acr show --name $ACR --query id --output tsv)
```

Give the identity `AcrPull` on the registry only. `--assignee-principal-type ServicePrincipal` avoids a lookup that can fail for a newly created identity.

```bash
az role assignment create \
  --assignee-object-id $PRINCIPAL_ID \
  --assignee-principal-type ServicePrincipal \
  --role AcrPull \
  --scope $ACR_ID \
  --output table
```

The output shows `RoleDefinitionId` ending in `7f951dda-4ed3-4680-a7ca-43fe172d538d`, which is the built-in id for `AcrPull`. The role can take a minute to take effect.

The three ids of a managed identity:

| Id | Used for |
|---|---|
| Principal id (object id) | Role assignments |
| Client id | Logging in as the identity, for example `AZURE_CLIENT_ID` in GitHub Actions |
| Resource id | Attaching the identity to a resource, such as a container app |

In the portal they are on the identity's Overview page and in JSON View.

## Step 7: Backend container app

> Status: settings verified one by one in a standard environment. Combined into a single `create` command afterwards.

Everything the app needs is set when it is created, in one command. Settings such as secrets, ingress and size are properties of the app, not separate resources, so they cannot be prepared before the app exists. Creating the app with everything at once means it starts correctly from the first second: one revision, the right size, and the keys in place. Creating it bare and adding settings afterwards with `update` works too, but the app then runs with default settings and without keys in between, crashes until the keys arrive, and gets a new revision for every change.

### 7a: What the backend needs

**Image and identity**

| Flag | Value | Why |
|---|---|---|
| `--image` | `$ACR.azurecr.io/cvoice-backend:$TAG` | The image built in step 4 |
| `--registry-server` | `$ACR.azurecr.io` | The registry to pull from |
| `--user-assigned` | `$IDENTITY_ID` | Attaches the identity from step 6 to the app |
| `--registry-identity` | `$IDENTITY_ID` | Uses that identity, with its `AcrPull` role, to pull the image. No password. |

**Ingress: internal**

| Flag | Value | Why |
|---|---|---|
| `--ingress` | `internal` | Only apps in the same environment can reach the backend |
| `--target-port` | `8000` | The port uvicorn listens on (`EXPOSE 8000` in the Dockerfile) |
| `--transport` | `auto` | Azure chooses HTTP/1 or HTTP/2 |

Why internal: only expose what users actually need to reach. Users talk to the frontend; only the frontend talks to the backend. With internal ingress the backend can only be reached from other apps in the same Container Apps environment, not from the internet. A public backend without authentication would let anyone call the API, upload files and spend the project's LLM credits.

This requires the frontend to run as a container app in the same environment (step 8). If the frontend instead runs somewhere outside the environment, such as Azure App Service, it cannot reach an internal backend. The backend would then need external ingress, and an API layer with authentication in front of it (for example Azure API Management) before it is used in production.

A typical company setup for comparison:

| Part | Typical setup |
|---|---|
| Backend | Internal ingress, or inside a VNet with private endpoints |
| Frontend | Public, behind sign-in (for example Microsoft Entra ID via Easy Auth) |
| In front of the frontend | Sometimes Azure Front Door or Application Gateway with a web application firewall and a custom domain |
| Keys | Azure Key Vault, read by the apps with a managed identity |

**Size and number of replicas**

| Flag | Value | Why |
|---|---|---|
| `--cpu` | `1` | The default (0.5) is too small for LanceDB and pyarrow |
| `--memory` | `2Gi` | Same reason. CPU and memory must match, 0.5 CPU per 1 GiB. |
| `--min-replicas` | `1` | Never scale to zero |
| `--max-replicas` | `1` | Never more than one container. The default is 10. |

Why exactly one: LanceDB and the profiles are stored on the container's temporary disk, which is wiped on restart. Scaling to zero would delete uploaded CVs, and two replicas would each have different data.

**Keys: secrets and environment variables**

| Flag | Why |
|---|---|
| `--secrets` | Stores each key in the app as a secret. The value comes from the variables loaded from `.env` in step 1, so the key is never typed into the command. Secret names may only contain lowercase letters, digits and hyphens. |
| `--env-vars` | Creates the environment variables the code reads (`os.environ["NVIDIA_API"]`). `secretref:` makes each one read its value from a secret, so the key never appears in the app's configuration. |

| Secret | Environment variable | Used for |
|---|---|---|
| `nvidia-api` | `NVIDIA_API` | LLM and embeddings (Nvidia Build) |
| `logfire-token` | `LOGFIRE_TOKEN` | Sending traces to Logfire |
| `logfire-api-key` | `LOGFIRE_API_KEY` | Reading the system prompt from Logfire |
| `groq-api-key` | `GROQ_API_KEY` | Voice (Groq) |

This covers the requirement that keys are set as secrets in Azure and not built into the images: `.dockerignore` keeps `.env` out of the build, and the running app gets the keys only through secrets.

### 7b: Create the backend

One command with everything from 7a. Each line is one group from the tables above. Copy the whole block; the `\` at the end of a line means the command continues on the next line, and must be the last character on the line.

```bash
az containerapp create \
  --name $BACKEND_APP \
  --resource-group $RG \
  --environment $ENV \
  --image $ACR.azurecr.io/cvoice-backend:$TAG \
  --registry-server $ACR.azurecr.io \
  --user-assigned $IDENTITY_ID \
  --registry-identity $IDENTITY_ID \
  --ingress internal \
  --target-port 8000 \
  --transport auto \
  --cpu 1 \
  --memory 2Gi \
  --min-replicas 1 \
  --max-replicas 1 \
  --secrets \
    nvidia-api="$NVIDIA_API" \
    logfire-token="$LOGFIRE_TOKEN" \
    logfire-api-key="$LOGFIRE_API_KEY" \
    groq-api-key="$GROQ_API_KEY" \
  --env-vars \
    NVIDIA_API=secretref:nvidia-api \
    LOGFIRE_TOKEN=secretref:logfire-token \
    LOGFIRE_API_KEY=secretref:logfire-api-key \
    GROQ_API_KEY=secretref:groq-api-key \
  --query properties.provisioningState
```

`--query` prints only the state instead of the whole app. Expected: `"Succeeded"`. Step 7c checks the address.

Every line is kept short on purpose, with one secret or variable per line. A long line can be broken when it is copied from a rendered page. If a line break lands in the middle of a secret, the shell runs the rest as a separate command and **prints the key in the error message**. If that happens, treat the key as leaked: revoke it, create a new one and update `.env`.

The command may print `User identity ... is already assigned to containerapp`. It is harmless, because `--user-assigned` and `--registry-identity` both attach the same identity.

### 7c: Check the backend

Read the latest container logs:

```bash
az containerapp logs show \
  --name $BACKEND_APP \
  --resource-group $RG \
  --tail 50
```

Expected lines:

- `Application startup complete` and `Uvicorn running on http://0.0.0.0:8000`: the app has started on the right port
- `Logfire project URL: ...`: `LOGFIRE_TOKEN` was read from its secret
- No `KeyError` or traceback: the other keys are in place

Each line may start with `F`. That is a marker from the log format meaning the line is complete, not part of the app's output. If the log is empty, the app has not started yet. Wait half a minute and run it again.

Check the settings that were applied:

```bash
az containerapp show \
  --name $BACKEND_APP \
  --resource-group $RG \
  --query "properties.template" \
  --output yaml
```

Expected: `cpu: 1.0`, `memory: 2Gi`, `minReplicas: 1`, `maxReplicas: 1`, and an `env` list where every variable has a `secretRef` instead of a value.

Save the backend's address. The frontend needs it in step 8.

```bash
BACKEND_FQDN=$(az containerapp show \
  --name $BACKEND_APP \
  --resource-group $RG \
  --query properties.configuration.ingress.fqdn \
  --output tsv)
```

```bash
echo $BACKEND_FQDN
```

Expected: an address containing `.internal.`, for example `ca-cvoice-backend.internal.<environment-domain>`. That address is only routed for other apps in the same environment.

Check that the backend is **not** reachable from the internet. `-w "%{http_code}\n"` prints only the HTTP status code:

```bash
curl -s -o /dev/null -w "%{http_code}\n" https://$BACKEND_FQDN/health
```

Expected: `404`. Without a custom VNet, the environment has one public IP address (`staticIp` when the environment was created), and the internal address also points there. Azure's gateway sees that the request comes from outside and that the app is internal, and answers `404`. FastAPI would answer `/health` with `200`, so a `200` would mean the backend is public. Making the internal address impossible to even resolve from outside requires a custom VNet (see Known simplifications).

## Step 8: Frontend container app

> Status: settings verified one by one. Combined into a single `create` command afterwards.

### 8a: What the frontend needs

The frontend needs no keys, only the backend's address.

| Flag | Value | Why |
|---|---|---|
| `--image`, `--registry-server`, `--user-assigned`, `--registry-identity` | As for the backend, with `cvoice-frontend` | Same identity; it already has `AcrPull` on the registry |
| `--ingress` | `external` | The frontend is what users open in the browser |
| `--target-port` | `8501` | The port Streamlit listens on (`EXPOSE 8501` in the Dockerfile) |
| `--transport` | `auto` | Streamlit keeps a websocket open between the browser and the server; `auto` supports it |
| `--env-vars` | `API_URL=https://$BACKEND_FQDN` | Where the frontend finds the backend |

About `API_URL`:

- The frontend reads it in `frontend/src/cvoice_frontend/constants.py`. Locally it is `http://localhost:8000`, in docker-compose `http://backend:8000`. In Azure it is the backend's internal address from step 7c.
- Use `https://` and no port. The ingress accepts HTTPS on 443 and forwards to port 8000 in the container.
- The short form `http://<backend-app-name>` also exists inside an environment, but the backend only accepts HTTPS (`allowInsecure: false`). A plain `http://` call gets a redirect, which the frontend's `httpx` client does not follow by default.
- `API_URL` is not a secret, so it is a plain value.

### 8b: Create the frontend

Check first that `echo $BACKEND_FQDN` prints the address from step 7c. If it is empty, `API_URL` becomes `https://` and the frontend cannot find the backend.

```bash
az containerapp create \
  --name $FRONTEND_APP \
  --resource-group $RG \
  --environment $ENV \
  --image $ACR.azurecr.io/cvoice-frontend:$TAG \
  --registry-server $ACR.azurecr.io \
  --user-assigned $IDENTITY_ID \
  --registry-identity $IDENTITY_ID \
  --ingress external \
  --target-port 8501 \
  --transport auto \
  --env-vars API_URL=https://$BACKEND_FQDN \
  --query properties.configuration.ingress.fqdn
```

Expected: the frontend's public address. It does **not** contain `.internal.`.

Check the stored value of `API_URL`. Commands that change the app show only the variable's name, `show` shows the value:

```bash
az containerapp show \
  --name $FRONTEND_APP \
  --resource-group $RG \
  --query "properties.template.containers[0].env" \
  --output table
```

Expected: `API_URL` with the backend address containing `.internal.`.

### 8c: Test the whole chain

Open the frontend's address from step 8b in a browser (on macOS, `open https://<address>` from the terminal does the same). Test in this order; each step proves one more link:

1. **The page loads**: the frontend runs and its external ingress works.
2. **Upload a CV** (Upload and index): the frontend reaches the internal backend, the backend reaches Nvidia for embeddings, and LanceDB stores the passages. Expected: `Indexed 1 document(s) into N searchable passages` and a profile id.
3. **Profile** shows a summary: the LLM call works.
4. **Chat** answers questions about the CV: the persona agent, the search in LanceDB and the system prompt from Logfire work.
5. **Voice**: if `GROQ_API_KEY` is set and the image includes the voice feature.

If a step fails, read the logs of the app involved (`az containerapp logs show`). An error text in the browser that is not FastAPI's format (`{"detail": ...}`), such as `{"error":"Not found"}`, comes from Azure's gateway, which means the request never reached the backend.

## Changing a running app

Every change below creates a new revision of the app. Keys, ingress and scaling that are not mentioned stay as they are.

### New version of the code

When new code is merged, pull it, set a new tag from the new commit, build, and point the app to the new image. Example for the backend:

```bash
git switch main
```

```bash
git pull
```

```bash
TAG=$(git rev-parse --short HEAD)
```

```bash
az acr build \
  --registry $ACR \
  --image cvoice-backend:$TAG \
  --file dockerfiles/backend.Dockerfile \
  .
```

```bash
az containerapp update \
  --name $BACKEND_APP \
  --resource-group $RG \
  --image $ACR.azurecr.io/cvoice-backend:$TAG \
  --query "properties.template.containers[0].image"
```

The frontend works the same way with `cvoice-frontend` and `$FRONTEND_APP`. A new backend revision starts with an empty disk, so uploaded CVs are lost (see Known simplifications). With CD set up, this happens automatically on every merge (see Continuous deployment with GitHub Actions). Do it by hand only when CD is not available.

### New or changed key

Update the secret, then restart the active revision so the app reads the new value. No image rebuild is needed.

```bash
az containerapp secret set \
  --name $BACKEND_APP \
  --resource-group $RG \
  --secrets nvidia-api="$NVIDIA_API"
```

```bash
REVISION=$(az containerapp show \
  --name $BACKEND_APP \
  --resource-group $RG \
  --query properties.latestRevisionName \
  --output tsv)
```

```bash
az containerapp revision restart \
  --name $BACKEND_APP \
  --resource-group $RG \
  --revision $REVISION
```

A new key also needs an environment variable that points to it:

```bash
az containerapp update \
  --name $BACKEND_APP \
  --resource-group $RG \
  --set-env-vars NEW_KEY=secretref:new-key \
  --query "properties.template.containers[0].env"
```

### Size, replicas or ingress

The same flags as in `create` work with `update`, for example:

```bash
az containerapp update \
  --name $BACKEND_APP \
  --resource-group $RG \
  --cpu 2 \
  --memory 4Gi \
  --query "properties.template.containers[0].resources"
```

Ingress is changed with `az containerapp ingress update`.

## Continuous deployment with GitHub Actions

Once set up, every merge to `main` is deployed automatically. The workflow `.github/workflows/cd.yml` does the same as "New version of the code" above, for both apps:

1. Runs CI (lint and tests) again on the merged code. Nothing is deployed if it fails.
2. Logs in to Azure with OIDC. No password or key is stored in GitHub.
3. Builds both images and pushes them to ACR, tagged with the short commit id.
4. Points the backend, then the frontend, to the new images.
5. Checks that the frontend answers.

A deploy takes a few minutes. A new backend revision starts with an empty disk, so uploaded CVs are lost on every deploy (see Known simplifications).

### Who does what

The setup needs three kinds of access. In a small project one person may have all of them; at a workplace they usually belong to different roles.

| Part | Needs | Typical role at a workplace |
|---|---|---|
| Deploy identity, federated credential and role assignments in Azure | Owner or User Access Administrator on the resource group | Cloud or platform team |
| Environment `production` and its secrets in GitHub | Admin on the repository. Write and Maintain are not enough. | Repository admin, often the platform team |
| `cd.yml`, `ci.yml` and this guide | Write on the repository | Developer |

In a repository owned by a personal GitHub account, only the owner has admin. Collaborators cannot be given admin; that requires moving the repository to a GitHub organization. The repository admin's part is a small, separate task: create the environment and add three values.

### CD setup, part 1: Azure

Done once, by someone who can assign roles on the resource group. Use the variables from step 1, plus these two:

```bash
DEPLOY_IDENTITY=id-cvoice-github
GITHUB_REPO=Zm-ah/Cvoice_Ai_ops_lab_group6
```

GitHub puts the numeric ids of the owner and the repository in the token's subject, for example `repo:Zm-ah@232755147/Cvoice_Ai_ops_lab_group6@1468614996:environment:production`. The ids never change, even if the repository is renamed, so a new repository with the same name cannot log in. Get them with:

```bash
gh api repos/$GITHUB_REPO --jq '.owner.id, .id'
```

The first number is the owner id, the second the repository id:

```bash
OWNER_ID=<first number>
REPO_ID=<second number>
```

**Create the deploy identity.** A second user-assigned identity, separate from `id-cvoice-acrpull`. The apps use one identity to pull images, the workflow uses the other to push images and update the apps. Each has only the rights it needs.

```bash
az identity create \
  --name $DEPLOY_IDENTITY \
  --resource-group $RG \
  --location $LOCATION \
  --output table
```

Save its client id (used to log in) and principal id (used for role assignments):

```bash
DEPLOY_CLIENT_ID=$(az identity show \
  --name $DEPLOY_IDENTITY \
  --resource-group $RG \
  --query clientId \
  --output tsv)
```

```bash
DEPLOY_PRINCIPAL_ID=$(az identity show \
  --name $DEPLOY_IDENTITY \
  --resource-group $RG \
  --query principalId \
  --output tsv)
```

**Trust GitHub.** A federated credential tells Azure to accept a token from GitHub, but only for this repository and only for jobs that run in the GitHub environment `production`. No other branch, workflow or pull request can log in. No secret is created.

```bash
az identity federated-credential create \
  --name github-production \
  --identity-name $DEPLOY_IDENTITY \
  --resource-group $RG \
  --issuer https://token.actions.githubusercontent.com \
  --subject "repo:${GITHUB_REPO%%/*}@$OWNER_ID/${GITHUB_REPO#*/}@$REPO_ID:environment:production" \
  --audiences api://AzureADTokenExchange \
  --output table
```

Expected: `Subject` is `repo:Zm-ah@232755147/Cvoice_Ai_ops_lab_group6@1468614996:environment:production`.

| Part | Value | Meaning |
|---|---|---|
| Issuer | `https://token.actions.githubusercontent.com` | GitHub's OIDC service issues the token |
| Subject | `repo:<owner>@<owner id>/<repo>@<repo id>:environment:production` | The token must come from this repository and this environment. The ids change only if the repository is moved to another owner or deleted and recreated. |
| Audience | `api://AzureADTokenExchange` | The default value `azure/login` sends |

**Give the identity three roles**, each on a single resource rather than the whole resource group.

| Role | Scope | Why |
|---|---|---|
| `AcrPush` | The registry | Push the new images. Includes pull, but not delete or ACR Tasks. |
| `Contributor` | The backend app | Point the app to a new image |
| `Contributor` | The frontend app | Same for the frontend |

`AcrPush` does not include running ACR Tasks, which `az acr build` needs. The workflow therefore builds with `docker` on the GitHub runner and only pushes to ACR.

Save the three scopes:

```bash
ACR_ID=$(az acr show --name $ACR --query id --output tsv)
```

```bash
BACKEND_ID=$(az containerapp show \
  --name $BACKEND_APP \
  --resource-group $RG \
  --query id \
  --output tsv)
```

```bash
FRONTEND_ID=$(az containerapp show \
  --name $FRONTEND_APP \
  --resource-group $RG \
  --query id \
  --output tsv)
```

Assign the roles:

```bash
az role assignment create \
  --assignee-object-id $DEPLOY_PRINCIPAL_ID \
  --assignee-principal-type ServicePrincipal \
  --role AcrPush \
  --scope $ACR_ID \
  --output table
```

```bash
az role assignment create \
  --assignee-object-id $DEPLOY_PRINCIPAL_ID \
  --assignee-principal-type ServicePrincipal \
  --role Contributor \
  --scope $BACKEND_ID \
  --output table
```

```bash
az role assignment create \
  --assignee-object-id $DEPLOY_PRINCIPAL_ID \
  --assignee-principal-type ServicePrincipal \
  --role Contributor \
  --scope $FRONTEND_ID \
  --output table
```

`RoleDefinitionId` ends in `8311e382-0749-4cb8-b61a-304f252e45ec` for `AcrPush` and `b24988ac-6180-42a0-ab88-20f7382dd24c` for `Contributor`.

**Check everything the identity may do.** `--all` includes roles on single resources:

```bash
az role assignment list \
  --assignee $DEPLOY_PRINCIPAL_ID \
  --all \
  --query "[].{role:roleDefinitionName, resource:scope}" \
  --output table
```

Expected: exactly three rows, `AcrPush` on the registry and `Contributor` on each app.

**Values for GitHub.** Print the three values the repository admin needs:

```bash
echo $DEPLOY_CLIENT_ID
```

```bash
az account show --query tenantId --output tsv
```

```bash
az account show --query id --output tsv
```

They are ids, not keys. Without the federated credential above they cannot be used to log in. Still, send them privately rather than in a public issue: tenant and subscription ids make it easier to map an organisation.

### CD setup, part 2: GitHub

Done once, by an admin of the repository. Run the commands one at a time.

Check that GitHub CLI is logged in:

```bash
gh auth status
```

Create the environment `production`. The name must match the subject in the federated credential above, or the login fails. `gh secret set --env` does not create the environment, so this comes first.

```bash
gh api --method PUT repos/Zm-ah/Cvoice_Ai_ops_lab_group6/environments/production
```

Add the three values from part 1 as environment secrets. Each command asks for the value, so it never ends up in shell history.

```bash
gh secret set AZURE_CLIENT_ID --env production --repo Zm-ah/Cvoice_Ai_ops_lab_group6
```

```bash
gh secret set AZURE_TENANT_ID --env production --repo Zm-ah/Cvoice_Ai_ops_lab_group6
```

```bash
gh secret set AZURE_SUBSCRIPTION_ID --env production --repo Zm-ah/Cvoice_Ai_ops_lab_group6
```

Check:

```bash
gh secret list --env production --repo Zm-ah/Cvoice_Ai_ops_lab_group6
```

Expected: the three names. Values are never shown.

In the browser: Settings, Environments, New environment, then Add environment secret for each value.

Environment secrets are only available to jobs that declare `environment: production`. Other workflows in the repository, such as CI, cannot read them.

Optional settings for the same admin:

| Setting | Where | Effect |
|---|---|---|
| Branch protection on `main` | Settings, Branches | Require a pull request and the status check `lint-and-test`, so only tested code reaches `main` |
| Required reviewers | Settings, Environments, `production` | Every deploy waits in the Actions tab until someone approves it |

### How the workflow works

The workflow is in `.github/workflows/cd.yml`. It has two jobs.

**Triggers and safety settings**

| Setting | Value | Why |
|---|---|---|
| `on: push: branches: [main]` | Every merge to `main` | The requirement: merged code goes live without manual steps |
| `on: workflow_dispatch` | A "Run workflow" button in the Actions tab | Deploy again without changing the code, for example after a failed run |
| `concurrency` | Group `cd-production`, `cancel-in-progress: false` | At most one deploy at a time. A new run waits instead of cancelling one that has started, so the backend and frontend never end up on different versions halfway through. |
| `permissions` at the top | `contents: read` | The workflow's GitHub token can only read the code. Only the deploy job gets more. |
| `env` at the top | `RG`, `ACR`, `BACKEND_APP`, `FRONTEND_APP` | The same names as step 1, in one place. They are not secrets. |

**Job 1: `ci`**

Calls `ci.yml` with `uses: ./.github/workflows/ci.yml`. This works because `ci.yml` has the trigger `workflow_call`. Lint and tests are defined in one place and run both on pull requests and on the merged code.

**Job 2: `deploy`**

`needs: ci` makes it start only if CI passed.

| Setting | Why |
|---|---|
| `environment: production` | Required for the login. Without it, GitHub's token says `ref:refs/heads/main` instead of `environment:production`, and Azure refuses it. It also gives the job access to the environment secrets. |
| `permissions: id-token: write` | Lets the job ask GitHub for an OIDC token. It is not write access to the repository. Setting `permissions` in a job replaces the top-level value, so `contents: read` is repeated for checkout. |

The steps, in order:

| Step | What it does | Same as in the manual guide |
|---|---|---|
| Log in to Azure | `azure/login` sends GitHub's token to Azure and gets a short-lived Azure token back. Only the three ids are used, no key. | `az login` |
| Set image tag | `TAG=${GITHUB_SHA::7}`, written to `$GITHUB_ENV` so later steps can use it | `TAG=$(git rev-parse --short HEAD)` |
| Log in to ACR | `az acr login` gives `docker` a short-lived token for the registry (`AcrPush`) | Not needed with `az acr build` |
| Build and push backend / frontend | `docker build` and `docker push` on the runner. The runner is `linux/amd64`, like Azure. | `az acr build` (step 4) |
| Install containerapp extension | The runner has Azure CLI, but not always this extension, and cannot answer the install question | Done once on your own machine |
| Deploy backend, then frontend | `az containerapp update --image`. Only the image changes; secrets, ingress and scaling stay. Backend first, so a new frontend never meets an old backend. | "New version of the code" |
| Smoke test frontend | `curl` against Streamlit's `/_stcore/health`, with retries while the new revision starts. The step fails if the answer is not 200. | Opening the page in step 8c |

The smoke test only proves that the frontend runs. The backend has internal ingress and cannot be reached from the GitHub runner, so the test does not prove that the frontend can reach the backend. Check that by hand after a deploy that changes the backend (step 8c, point 2).

### Day to day

**Deploy.** Merge a pull request to `main`. Nothing else is needed.

**Follow a run.** In the browser: the Actions tab, workflow `CD`. From the terminal, list the latest runs:

```bash
gh run list --workflow cd.yml --limit 5
```

Follow the newest run live until it finishes:

```bash
gh run watch
```

**Deploy again without a code change**, for example after a run that failed for a temporary reason. Needs write access to the repository.

```bash
gh workflow run cd.yml --ref main
```

If the environment has required reviewers, the run waits for approval in the Actions tab.

**See which version is running.** The image tag is the short commit id, so it can be compared with `git log`:

```bash
az containerapp show \
  --name $BACKEND_APP \
  --resource-group $RG \
  --query "properties.template.containers[0].image" \
  --output tsv
```

```bash
az containerapp show \
  --name $FRONTEND_APP \
  --resource-group $RG \
  --query "properties.template.containers[0].image" \
  --output tsv
```

```bash
git log --oneline -5 origin/main
```

The tag on both apps should match the newest commit on `main` once the latest run has finished.

### Rollback

When a deploy breaks something, there are two ways back. Both create a new backend revision, so uploaded CVs are lost again.

**Preferred: revert the change.** Undo the bad commit on a branch, open a pull request and merge it. CD then deploys the previous code as a new version. `main` and what runs in Azure stay the same, and the history shows what happened.

```bash
git revert <commit id>
```

**Fast: point the apps to an earlier image.** Use this when the app has to work again right away. It needs `Contributor` on the apps, which the developer role in "Who does what" may not have.

List the latest tags in the registry:

```bash
az acr repository show-tags \
  --name $ACR \
  --repository cvoice-backend \
  --orderby time_desc \
  --top 5 \
  --output table
```

Point the backend to the previous tag. The frontend works the same way with `cvoice-frontend` and `$FRONTEND_APP`.

```bash
az containerapp update \
  --name $BACKEND_APP \
  --resource-group $RG \
  --image $ACR.azurecr.io/cvoice-backend:<previous tag> \
  --query "properties.template.containers[0].image"
```

After a fast rollback, Azure runs older code than `main`. The next merge deploys `main` again, including the bad change. Follow up with a revert as above.


## Known simplifications

These are deliberate choices for this project. Revisit them before production use.

| Now | Production practice |
|---|---|
| Infrastructure created with CLI commands by hand; code deployed by CD | Infrastructure as code (Terraform), applied from the same pipeline |
| One environment, deployed straight from `main` | A staging environment that every change reaches first, then production after approval |
| The CD smoke test only checks that the frontend answers | An end-to-end test through the frontend to the backend after each deploy |
| LanceDB and profiles on the container's own disk, so exactly one backend replica and data lost on every restart or new version | Azure Files or Blob Storage, so data survives restarts and can scale |
| Keys read from a local `.env` | Azure Key Vault, or GitHub secrets in CD |
| Frontend is public without sign-in | Sign-in with Microsoft Entra ID (Easy Auth), optionally Front Door with a web application firewall |
| Backend isolated with internal ingress only; its address resolves to the environment's public IP | VNet integration and private endpoints |
| One Nvidia key belonging to one person | A shared project or team account for the keys the deployed app uses |

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `RequestDisallowedByPolicy` | Region not allowed in the subscription | Choose another region |
| `AlreadyInUse` when creating ACR | Registry name taken by someone else | Choose another name |
| `echo ${#VAR}` prints `0` | Variable missing or named differently in `.env` | Compare `.env` with `.env.example` (`cut -d= -f1 .env` shows only the names) |
| `environmentMode: Express` in step 5 | The CLI defaulted to Express | Delete the environment and recreate it with `--environment-mode WorkloadProfiles` |
| `ExpressRegistrySystemIdentityNotSupported` | Express environment does not support system-assigned identities | Use a standard environment, or a user-assigned identity (step 6) |
| Frontend shows `404: {"error":"Not found"}` when uploading | The request never reached the backend. In this project: an Express environment, where apps cannot reach each other's internal ingress | Recreate the environment in standard mode (step 5) |
| Red text during `az acr build` | Build log goes to stderr | Check the last line for `successful` |
| `Secrets must be in format ...` and `zsh: command not found:` followed by part of a key | A long line was broken when copied, splitting a secret in two | Revoke and replace the printed key, then copy the command again; keep one secret per line |
| `zsh: no such file or directory: https://...` | A URL was run as a command in the terminal | Open it in the browser, or use `open https://...` on macOS |
| `az upgrade` fails on macOS | Homebrew moved `azure-cli` to a cask | Not needed for this guide; the installed version works |
| CD: `AADSTS700213: No matching federated identity record found for presented assertion subject` | The subject in Azure does not match the one GitHub sent. Common causes: the subject lacks the owner and repository ids, `environment: production` is missing in the job, or the repository was moved or recreated | The error message shows the subject GitHub sent. Update the federated credential with exactly that value: `az identity federated-credential update --name github-production --identity-name $DEPLOY_IDENTITY --resource-group $RG --issuer https://token.actions.githubusercontent.com --subject "<subject from the error>" --audiences api://AzureADTokenExchange` |
| CD: `azure/login` says client-id or tenant-id is missing | The secrets are missing, or the job cannot read them because it does not declare `environment: production` | `gh secret list --env production --repo <owner>/<repo>`, and check `environment:` in the job |
| CD: `Unable to get ACTIONS_ID_TOKEN_REQUEST_URL` | The job lacks `id-token: write` | Add it under the job's `permissions` |
| CD: `docker push` fails with `unauthorized` or `denied` | The deploy identity lacks `AcrPush`, or the role is less than a minute old | Check with `az role assignment list --assignee $DEPLOY_PRINCIPAL_ID --all --output table`, then run the workflow again |
| CD: `AuthorizationFailed` on `az containerapp update` | The deploy identity lacks `Contributor` on that app | Assign it (CD setup, part 1) |
| CD: smoke test fails after all retries | The new frontend revision did not start | `az containerapp logs show --name $FRONTEND_APP --resource-group $RG --tail 50`, then roll back if needed |
| VS Code marks `secrets.AZURE_...` in `cd.yml` | The GitHub Actions extension cannot read the repository's secrets without admin access | Harmless. Check the names against `gh secret list` instead |

## Clean up

Deletes every resource created by this guide, including the Log Analytics workspace. It cannot be undone.

```bash
az group delete --name $RG
```

Deleting the resource group also deletes `id-cvoice-github` and its federated credential, so CD can no longer log in. The environment `production` and its secrets stay in GitHub. Remove them in Settings, Environments, or the next CD run fails at the Azure login.

Deleting a Container Apps environment on its own does not delete its Log Analytics workspace. If you recreate an environment, list the leftover workspaces with `az monitor log-analytics workspace list --resource-group $RG --output table` and delete the ones no longer used.
