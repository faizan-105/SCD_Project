# Local Jenkins for the project pipeline

This local-only setup runs the repository's Jenkinsfile with a Jenkins controller and an isolated Docker-in-Docker daemon. The first run should use the existing non-main branch so the Jenkinsfile runs its Checks and Build stages but skips registry push and Kubernetes deployment. The Jenkinsfile runs Push, Deploy, and Smoke only for `main`.

## Start Jenkins

From the repository root in PowerShell:

```powershell
docker compose -f jenkins/local/compose.yaml up -d --build
```

Check startup:

```powershell
docker compose -f jenkins/local/compose.yaml ps
```

Print the one-time setup password locally; do not send it in chat:

```powershell
docker compose -f jenkins/local/compose.yaml exec jenkins cat /var/jenkins_home/secrets/initialAdminPassword
```

Open `http://localhost:18080`, paste the password, choose **Install suggested plugins**, then create a local administrator account.

## Create the safe first pipeline

1. Select **New Item**, enter `SCD Project Local CI`, and choose **Multibranch Pipeline**.
2. Under **Branch Sources**, add **GitHub** and set the repository to `faizan-105/SCD_Project`. It is public, so credentials are not needed for checkout.
3. Add the **Filter by name (with wildcards)** behavior. Include only `docs/finalization-runbook`; leave Excludes empty. This prevents the local demo from building `main`, whose Jenkinsfile can push images and deploy to Minikube.
4. Set the script path to `Jenkinsfile`, save, then select **Scan Multibranch Pipeline Now**.
5. Open the discovered `docs/finalization-runbook` branch and select **Build Now**.

The branch build should execute **Checks** and **Build and tag**. **Push**, **Deploy to test**, and **Smoke** should be skipped because this is not `main`. The Docker daemon used by this job is isolated in the `docker` service; built images and Jenkins data persist in Docker volumes.

## Prepare the main-branch release demonstration

The Jenkins container needs `kubectl` and a route to the Minikube API. The local Compose file attaches the Jenkins service to the existing Docker network named `minikube`; keep the Minikube profile running. The Dockerfile installs the same kubectl minor version observed on the current cluster (v1.37.0). Rebuild and restart Jenkins after pulling a change to these files:

```powershell
docker compose -f jenkins/local/compose.yaml up -d --build
```

In Jenkins, add these global credentials:

1. **Username with password**, ID `container-registry`: use Docker Hub username `dgfaizan` and a Docker Hub access token as the password. The Jenkinsfile defaults to `REGISTRY=docker.io/dgfaizan` and `REGISTRY_HOST=docker.io`.
2. **Secret file**, ID `idea-validator-kubeconfig`: upload a flattened kubeconfig with embedded certificates. Keep the source file outside the repository; it contains cluster credentials.

For this Minikube Docker network, the kubeconfig API server must be reachable as `https://192.168.49.2:8443` from Jenkins. Create a temporary flattened copy in PowerShell, then change only its server URL from the host-only `https://127.0.0.1:61783` to that address before uploading it as the secret file:

```powershell
$jenkinsKubeconfig = Join-Path $env:TEMP 'jenkins-minikube.yaml'
kubectl config view --minify --raw --flatten -o yaml | Set-Content -Encoding ascii $jenkinsKubeconfig
(Get-Content $jenkinsKubeconfig -Raw).Replace('https://127.0.0.1:61783', 'https://192.168.49.2:8443') | Set-Content -Encoding ascii $jenkinsKubeconfig
```

After uploading, verify the Jenkinsfile's credentials IDs match exactly. In the multibranch pipeline's branch filter, include `main` as well as `docs/finalization-runbook`; scan branches to discover `main`. The Jenkinsfile runs Push, Deploy, and Smoke only on `main`.

Before starting the release, verify from a Jenkins build that `kubectl config current-context` and `kubectl get pods -n idea-validator` work. Then run the `main` branch job. It pushes 12 commit-tagged images, updates the Deployments and CronJobs, waits for Deployment rollouts, and smoke-tests the verdict service. Capture the successful stages and resulting pod state. If a release stage fails, inspect the Jenkins console and confirm rollback before retrying.

Do not place registry tokens or kubeconfig contents in the repository, Jenkinsfile, build parameters, or console output. Do not run the release against a cluster or namespace that is not the team's test environment.

## Stop Jenkins

Stop the services and keep Jenkins configuration and build history:

```powershell
docker compose -f jenkins/local/compose.yaml down
```

**Observed status (2026-12-06):** Jenkins build #3 ran on `docs/finalization-runbook`, passed the configured Checks stage, built and tagged all 12 local images, and finished `SUCCESS`. Because this is a feature branch, Push, Deploy to test, Smoke, and nightly evaluation were skipped. This verifies the feature-branch local build only. The main deployment stage updates the application Deployments and both CronJobs (`public-scout` and `m11-verdict-evaluation`). Main-branch delivery still requires a non-`local` registry and credentials plus a Kubernetes context available inside Jenkins; this Compose file does not mount the host kubeconfig or configure registry credentials.
