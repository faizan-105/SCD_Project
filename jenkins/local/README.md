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

Do not run the `main` pipeline until a registry and Jenkins Kubernetes context have been configured. The pipeline pushes 12 images and changes Minikube deployments on `main`.

## Stop Jenkins

Stop the services and keep Jenkins configuration and build history:

```powershell
docker compose -f jenkins/local/compose.yaml down
```

**Observed status (2026-12-06):** Jenkins build #3 ran on `docs/finalization-runbook`, passed the configured Checks stage, built and tagged all 12 local images, and finished `SUCCESS`. Because this is a feature branch, Push, Deploy to test, Smoke, and nightly evaluation were skipped. This verifies the feature-branch local build only. The main deployment stage updates the application Deployments and both CronJobs (`public-scout` and `m11-verdict-evaluation`). Main-branch delivery still requires a non-`local` registry and credentials plus a Kubernetes context available inside Jenkins; this Compose file does not mount the host kubeconfig or configure registry credentials.
