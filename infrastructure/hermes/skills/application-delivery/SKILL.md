---
name: personal-gitops-application-delivery
description: Create application repositories, publish GHCR images, and deploy or update applications through the existing Argo CD ApplicationSet and Gateway API.
---
# Application delivery

Read `/opt/data/workspace/AGENTS.md` and inspect the live cluster, existing repositories and deployment workflow first. GitHub CLI is authenticated as `daniss`. The GitOps repository is `/opt/data/workspace/cluster-gitops` and the existing example is `/opt/data/workspace/test-app`.

For a new starter site from the configured kube controller, prefer
`make new-app name=photo-app port=3000 path=/photos` with the requested values.
See infrastructure/apps/README.md. Run check-app with the same arguments for
a dry-run. Review the namespace inventory edit for recovery. Do not assume
the Hermes container has the controller checkout or its credentials.

For a custom application without the controller tool, create a private `daniss` GitHub repository unless the request says otherwise. Add the application source, tests, a container definition and a GitHub Actions workflow. Use the workflow in `test-app/.github/workflows` as the reference. Build and publish a GHCR image tagged with the full source commit SHA. Configure an application-specific GitOps deploy key as a GitHub Actions secret when automatic image updates are needed. Never put credentials into a repository or logs.

Create `apps/<application>/` in cluster-gitops with the app's Kubernetes manifests. The existing `cluster-apps` ApplicationSet discovers each directory, creates the namespace and reconciles it. Use the shared `kube-system/traefik-gateway` with an HTTPRoute and a more-specific path or an explicitly configured hostname. Provision any private GHCR pull secret outside Git. Add namespaces that need `ghcr-pull` to `gitops_registry_namespaces` in `kube/inventories/cluster/group_vars/k3s_cluster.yml`, and persist that infrastructure change in the kube repository so Ansible can recreate the secret. Do not create a GatewayClass per application. Pull current changes before pushing, preserve unrelated work, and reconcile direct emergency changes back to Git.

To request an immediate ApplicationSet refresh and bypass its Git cache, run `kubectl -n argocd annotate applicationset cluster-apps argocd.argoproj.io/application-set-refresh=true --overwrite`. Wait for the image workflow, ApplicationSet, Argo CD synchronization, rollout and an actual HTTP response. Investigate and fix failures. Report the repository, deployed image SHA, application URL and verification result. Automatic pruning is disabled, so cleanup can require removing Kubernetes resources separately.

The `podman` command builds through the worker's host service. `buildah` also
runs on the worker and needs the build context under `/opt/data`. GHCR login can
use `gh auth token | podman login --username daniss --password-stdin ghcr.io`.
Avoid putting tokens in command arguments, source files or logs.
