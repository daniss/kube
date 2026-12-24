# Infrastructure and agent instructions

## Keep this briefing and the diagrams current

- After **every change**, review this file and `docs/infrastructure.md` against
  the final result. Update this briefing and the relevant diagrams or text in
  the same change whenever the infrastructure, configuration, traffic paths,
  deployment workflow, security boundaries, versions, or operational assumptions
  change. If they are still accurate, leave them unchanged.
- Distinguish repository configuration, observed live state, and external
  configuration that has not been verified. Live-state details below were
  observed on 17 December 2026 and can become stale. Verify relevant facts
  before acting, including state in other repositories or services when needed.
- Preserve the user's changes. Never put credentials, tokens, private keys,
  kubeconfig contents, or secret values in this file, diagrams, Git, or output.
- The user prefers a clear, simple personal cluster, Gateway API HTTPRoutes,
  reproducible configuration in this repository and Ansible, and private
  access through Tailscale. Avoid adding unnecessary components.

## What this repository does

`daniss/kube` provisions and configures a personal K3s cluster on two existing
Contabo VPSs. It includes Ansible, Ansible Navigator, the pinned upstream
`k3s-io/k3s-ansible` collection, Traefik HelmChartConfig, Argo CD bootstrap,
host-level Tailscale, and a separate Terraform configuration for Contabo
firewalls. VPS creation and Contabo firewall changes are not done by Ansible.
The complete diagrams are in `docs/infrastructure.md`.

| Node | Role | Public IPv4 | Tailscale IPv4 | Tailscale MagicDNS |
| --- | --- | --- | --- | --- |
| `control-1` | Only K3s server / control plane | `109.199.119.188` | `100.86.140.19` | `vmi3850097.taila01963.ts.net` |
| `worker-1` | K3s agent / worker | `109.199.120.70` | `100.89.147.23` | `vmi3850098.taila01963.ts.net` |

The inventory is `inventories/cluster/hosts.yml`, including each node’s
Tailscale IP and MagicDNS name. Group variables are under
`inventories/cluster/group_vars/`. Both hosts were Ubuntu 24.04, use SSH user
`root`, and run K3s `v1.37.3+k3s1` with containerd. The control plane uses
SQLite, has Secrets encryption enabled, and has a `PreferNoSchedule` taint so
normal workloads prefer the worker but may run on the server. There is only one
control plane: this is not a highly available Kubernetes control plane.

## Access, firewall and networking

- Tailscale runs on each VPS host and on client devices. Ansible uses the
  Tailscale IPs for SSH; `ansible_host` remains the public address because K3s
  uses it for external node and peer networking. The `contabo-k3s` kubeconfig
  context uses the control plane's Tailscale IP on TCP 6443, included in the
  server TLS SANs. Host-level Tailscale keeps SSH and API recovery independent
  of Kubernetes. The two MagicDNS names identify individual VPSs; there is no
  single floating IP or automatic DNS failover.
- Tailscale Serve runs on each host and terminates HTTPS for that host's
  MagicDNS name, then proxies to `http://127.0.0.1:80`. Tailscale Serve is
  private to the tailnet; Tailscale HTTPS hostnames appear in public certificate
  transparency logs. No Tailscale Kubernetes operator is installed.
- K3s Flannel uses `wireguard-native` over the nodes' public IPs. Relevant
  Contabo inbound policy is default DROP, with public SSH TCP 22 restricted to
  the administrator CIDR, worker-to-control-plane TCP 6443, and TCP 10250 plus
  UDP 51820 between peer public IPs. Public TCP 80/443 and administrator access
  to public TCP 6443 were removed manually. Do not remove peer rules when
  changing administrator access. Outbound traffic is allowed. These firewall
  settings were manually configured and connectivity-tested; verify actual
  Contabo state independently. `terraform/` describes desired firewall rules
  and attachment to existing VPSs; it was not applied by Ansible.
- The bundled K3s Traefik is a DaemonSet with one pod per node. Its Service is
  `LoadBalancer`; K3s ServiceLB exposes host ports 80/443 and forwards to the
  Traefik Service. This is currently required for Tailscale Serve's localhost
  backend. Changing Traefik to `ClusterIP` without providing a replacement path
  breaks access. The Service's observed ClusterIP was `10.43.18.137` and its
  advertised external IPs were the two public VPS IPs; these are not a floating
  IP. Traefik configuration is `manifests/traefik-config.yaml`, applied by K3s
  via Ansible. The chart supplies Gateway API support and creates one shared
  `traefik` GatewayClass and `kube-system/traefik-gateway` HTTP Gateway.
- Traffic: client → Tailscale HTTPS → a host's Tailscale Serve → localhost:80
  → ServiceLB → Traefik Service and pod → shared Gateway → HTTPRoute → app
  Service → pod. The Gateway listener accepts routes from all namespaces and
  the app-facing part is HTTP. The catch-all `/` route serves Argo CD; the
  more-specific `/k3s-test` route rewrites the prefix to `/` and serves the
  test app. The `/list` route serves route-list. The `/hermes` route
  serves the worker-hosted Hermes Webapp. Public firewall closure is important:
  the Gateway and Argo CD route
  do not independently enforce Tailscale identity.

## Cluster services and applications

K3s supplies CoreDNS, metrics-server, the local-path provisioner, ServiceLB,
and the embedded network-policy controller. The default `local-path` storage
is node-local (`WaitForFirstConsumer`, reclaim policy `Delete`); do not assume
volumes move between nodes. The TIDAL prototype uses a 5 GiB node-local PVC. The
Argo CD chart creates four ingress NetworkPolicies. Verify current live state
before relying on any observed workload placement or dynamic IP.

Argo CD is installed in the `argocd` namespace with Helm chart `10.20.12`,
values in `infrastructure/argocd/values.yaml`, one replica each of server,
application controller, ApplicationSet controller, repo server and Redis.
Dex and notifications are disabled; local admin login is enabled. Server TLS
is disabled behind Tailscale Serve and the HTTP Gateway. The root HTTPRoute is
`infrastructure/argocd/httproute.yaml`. The `test-app` namespace has a
single-replica Deployment and ClusterIP Service; it pulls a commit-SHA-tagged
image from private `ghcr.io/daniss/test-app` using `ghcr-pull`. Argo CD and
test-app were observed on the worker; placement can change.

On 24 December 2026 the live Applications and GitOps directories were
`route-list`, `test-app` and `tidal`. The former `bonjour` route and namespace
were absent. The route-list Deployment uses ghcr-pull. Check the restoration
inventory separately when recovering older apps.

## Provisioning and GitOps flow

1. `make setup` installs the local Python environment and pinned collection;
   `make verify`, `make ping`, and `make check` run local validation, reachability
   and Ansible check mode. `make deploy` runs `playbooks/site.yml` via Navigator.
   Site imports upstream K3s deployment, sets the private kubeconfig endpoint,
   bootstraps Argo CD, and installs/configures host Tailscale. `make bootstrap`
   and `make tailscale` run those parts individually. Check mode uses a dummy
   join token for an upstream collection limitation and skips some tasks; it
   cannot prove a fresh deployment will work.
2. `playbooks/private-kubeconfig.yml` merges the server credentials into the
   controller kubeconfig even on a new controller. `playbooks/argocd.yml`
   installs the chart, registers the private GitOps
   repository using a read-only deploy key, applies the Argo CD HTTPRoute, and
   creates `cluster-bootstrap`. The Application tracks
   `https://github.com/daniss/kube.git`, branch `main`, path
   `infrastructure/argocd/bootstrap`.
3. That path defines `cluster-apps`, an ApplicationSet that discovers `apps/*`
   in private `git@github.com:daniss/cluster-gitops.git` on `main` and creates
   one Argo CD Application per directory. Apps automatically sync and self-heal by default; per-app auto-sync changes in the UI are preserved by the ApplicationSet;
   automatic pruning is disabled and removing an Application preserves its
   resources. Each directory name becomes the namespace.
4. `github.com/daniss/test-app` contains app source and a GitHub Actions
   workflow. Pushes to `main` build and push a private GHCR image tagged with
   the full commit SHA, then update the image in the GitOps repository using a
   separate write-enabled deploy key. Argo CD observes that Git change and
   reconciles the cluster. The repo read key, CI write key and GHCR pull
   credential are separate secrets; never expose or commit their values.
   `playbooks/private-registry.yml` recreates configured app pull Secrets when
   absent, using `GHCR_PULL_TOKEN` if present or the broader `GITHUB_TOKEN` as
   a fallback. Existing Secrets are left unchanged.

5. For a new private starter site on the controller use
   `make new-app name=photo-app port=3000 path=/photos` following
   `infrastructure/apps/README.md`. Use plan-app offline or check-app for
   a live dry-run. The tool creates a sibling checkout, a private repo,
   a dedicated repository-wide GitOps write key and Actions secret, prepares
   ghcr-pull via Ansible, and appends to the local registry inventory.
   Review and commit that inventory edit. CI seeds the initial manifest
   on branch creation and subsequently changes only the image. The controller
   verifies the workflow, Argo CD, rollout and starter URL. Existing apps
   retain their own workflows.

## Operations and recovery

Inspect relevant files and live cluster state before deployments or debugging;
especially check `kubectl --context contabo-k3s get nodes`, Argo CD Application
health, and the Service/HTTPRoute involved. Read `infrastructure/tailscale/README.md`
for replacement-node registration and `infrastructure/argocd/README.md` for
Argo CD access and bootstrapping. Two node hostnames do not provide automatic
failover; a single-replica application may still be unavailable after node loss.

The documented recovery plan is to keep encrypted off-node backups of the K3s
SQLite database and server token together, plus separate application volume
backups. Documentation alone does not establish that backups are configured or
have been tested. Keep a tested SSH or Contabo-console recovery path when
changing firewalls, certificates, Tailscale or the Kubernetes API.

## Hermes Agent

Hermes runs on the worker in a Podman container managed by systemd, outside
Kubernetes. `playbooks/hermes-prepare.yml`, `playbooks/hermes-runtime.yml` and
`playbooks/hermes-access.yml` are included in the site playbook and `make hermes`.
Check mode skips them. The image extends the official v1.0.6 image pinned by
digest. The live service, HTTPRoutes and dedicated SSH and Kubernetes admin
access were verified on 17 December 2026.

The Webapp uses a local password and lives at `/hermes/` on the control-plane
MagicDNS URL. The worker hostname redirects to it. Traefik routes to a
selectorless Service and EndpointSlice targeting the worker's K3s bridge on
port 9120. Listener and wrapper addresses are derived from inventory, and
managed settings are reconciled while preserving other Hermes settings. The
systemd unit waits for the worker K3s bridge and retries if it is unavailable.
The Webapp also listens on loopback. Hermes has an API server on
worker loopback port 8642. Persistent state,
SSH identity and the cluster-admin kubeconfig are under `/opt/hermes/data`,
with Webapp login credentials under `/etc/hermes/web.env`. The agent can run
commands autonomously and has root SSH access to both hosts. Protect the
Tailscale and HTTPRoute access paths accordingly.

DeepSeek and GitHub credentials are configured in the live Hermes home. The
default model is `deepseek-flash`, which DeepSeek currently serves as V4.1 Flash
1214. Live Hermes CLI tests inspected both nodes, opened a browser page and queried
a temporary PostgreSQL database. A separate AI task diagnosed and repaired a
temporary broken deployment. Hermes also created a private application
repository, configured GitHub Actions and a GitOps deploy key, published a
commit-tagged image, updated GitOps and verified the running application.
The temporary repositories, packages, deploy keys and workloads were removed.
No Hermes backup destination is configured. See
`infrastructure/hermes/README.md` for setup and recovery.

Hermes has managed skills under `infrastructure/hermes/skills/` for cluster,
application and database work. The DeepSeek key and GitHub token can be
provisioned from the controller's
ignored `.env` and are stored in the persistent Hermes home. Podman and Buildah
use the worker's host service over SSH for builds. Buildah contexts need to be
under `/opt/data`, which maps to `/opt/hermes/data` on the worker. Its 15-minute
health script checks cluster status and worker storage and writes
`/opt/data/health/cluster-health.txt`.
Hermes cron also schedules a local daily summary at 08:00 and a weekly dependency
review on Monday at 09:00, using Europe/Berlin time. These jobs use DeepSeek and
may incur usage charges. No external notification destination is configured.

## Reproducibility boundaries

The site playbook expects the controller and VPSs to be enrolled in Tailscale,
the inventory addresses and MagicDNS names to be current, the GitOps read key
to exist on the controller and be registered with GitHub, and external
credentials to be supplied outside Git. Fresh-controller kubeconfig creation,
private image-pull Secret restoration and isolated Hermes startup have been
tested. A complete deployment onto two replacement VPSs has not been tested.
With no off-node backup configured, redeployment does not restore Hermes memory,
chat history, local changes or other application data.

## TIDAL evolution game

The private `daniss/tidal` source repository contains the Rust evolution game.
`apps/tidal` in `cluster-gitops` declares a worker-pinned Deployment, a 5 GiB
local-path PVC and an `/evolution` HTTPRoute to the shared Gateway. The game
simulates inherited traits, predation, habitats and seasonal food. SQLite on
the PVC stores world state, lineage, history and up to three isolated experiment
branches. Export/import and seeded resets are available in the interface;
ancestors that died before lineage tracking was added cannot be recovered.

A first-run screen stores the supplied MiMo key in an owner-only file on the
PVC and starts the simulation. Six MiMo family strategists adjust movement,
exploration and reproduction. Decisions and conservative usage reservations
are stored in SQLite. The key is not validated during setup. GitHub Actions
tests and publishes commit-tagged GHCR images, then updates its GitOps image
tag using a dedicated write-enabled deploy key stored as a TIDAL Actions secret. `tidal` is listed for GHCR Secret
restoration in Ansible. The PVC is node-local and has no off-node backup.
On 17 December 2026 the Application was Synced and Healthy, both URL forms
rendered in Chromium, and a temporary experiment was created, run and removed.
Verify live state before relying on it.
