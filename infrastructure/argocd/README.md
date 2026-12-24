# Access the UI

With Tailscale connected, open [Argo CD on the control plane](https://vmi3850097.taila01963.ts.net/) or [the worker](https://vmi3850098.taila01963.ts.net/). HTTPS terminates at Tailscale Serve; Traefik forwards HTTP on the cluster network to Argo CD. Keep public inbound ports 80 and 443 closed, because the HTTPRoute is otherwise reachable from the internet. The control-plane and worker links are independent, not an automatic failover address. The Argo CD route catches unmatched paths; more specific routes, such as `/k3s-test`, take priority.

For local troubleshooting, use:

```bash
kubectl -n argocd port-forward service/argocd-server 8080:80
```

Open http://localhost:8080/. The initial username is `admin`. If the initial password has not been changed and its Secret has not been removed, retrieve it without storing it in Git:

```bash
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d; echo
```

Change the initial password after signing in. The initial password Secret remains until removed. Keep the admin password and repository credentials out of Git.

## Connect a repository

The live installation connects to the private `daniss/cluster-gitops` repository with a read-only deploy key. Ansible restores the repository credential from the controller key during installation. Protect repository credentials as Kubernetes Secrets and do not commit unencrypted keys.

The installation is not highly available. Kubernetes and Argo CD reconciliation depend on the single control plane. The chart is pinned so upgrades are deliberate. Review chart and Argo CD release notes, update the version here and in the installation command, then run the upgrade command.

## Restore the repository key

The controller needs a read-only deploy key registered on
`daniss/cluster-gitops`. If the original private key is unavailable, create a
replacement on the controller and register its public key. The following uses
GitHub CLI and creates the key only when it does not already exist.

```bash
ssh-keygen -t ed25519 -f ~/.ssh/argocd-cluster-gitops -N '' -C 'argocd cluster-gitops read-only'
gh repo deploy-key add ~/.ssh/argocd-cluster-gitops.pub \
  --repo daniss/cluster-gitops --title 'argocd cluster-gitops read-only'
```

Ansible reads the private key from that path. Never commit it. When restoring
an existing cluster, a registered key can be reused.

## Bootstrap GitOps

`make deploy` installs K3s and then runs `playbooks/argocd.yml`. Use `make bootstrap` to run just the Argo CD setup. It requires Helm, kubectl, the `contabo-k3s` kubeconfig context, and the existing read-only deploy key at `~/.ssh/argocd-cluster-gitops`. The path and context can be overridden with Ansible extra variables `argocd_gitops_key_path` and `argocd_kube_context`. The key stays outside Git.

Ansible installs the pinned chart, registers the private repository, and applies [httproute.yaml](httproute.yaml) and [bootstrap-app.yaml](bootstrap-app.yaml). The bootstrap Application tracks [bootstrap/applicationset.yaml](bootstrap/applicationset.yaml) in the public kube repository. The ApplicationSet discovers directories under `apps/` in the private cluster-gitops repository.

Each directory becomes an Application and its name is the default namespace. Applications sync automatically and self-heal by default, with automatic pruning disabled. You can disable or re-enable auto-sync on an individual Application in the Argo CD UI; the ApplicationSet preserves that choice. While disabled, manual changes remain until you manually sync or re-enable auto-sync. Re-enabling sync reconciles the app to Git. Removing an app directory removes its Application but leaves its deployed resources. The deploy restores the repository credential from the controller key. It also recreates the configured apps’ pull Secrets if missing, using `GHCR_PULL_TOKEN` or, as a fallback, `GITHUB_TOKEN` from the ignored controller `.env`. Other application secrets must be restored separately.

## Test application

The source website and build workflow are in `daniss/test-app`. A push to its main branch builds a private GHCR image tagged with the full commit SHA and updates the GitOps repository using a write-enabled deploy key stored as the `GITOPS_DEPLOY_KEY` GitHub Actions secret. This key can write to the whole GitOps repository. Argo CD uses a separate read-only deploy key.

The deployment pulls the image using the `ghcr-pull` Kubernetes Secret in the `test-app` namespace. The currently installed credential is the GitHub CLI account token and also has broader GitHub permissions. Replace it with a dedicated classic token that has only `read:packages` and access to the package. Do not commit either token or deploy key. If the package-read token expires or is revoked, update the pull Secret before deploying or restarting pods.

The `gitops_registry_namespaces` list in `inventories/cluster/group_vars/k3s_cluster.yml`
currently includes `test-app` and `bonjour`. Add a namespace there when a new
private GHCR application needs its pull Secret recreated. Existing Secrets are
left untouched. Other application credentials still need their own recovery
process.
