# Infrastructure and traffic

This document describes the configuration in this repository and the live
cluster observed on 17 December 2026. Pod placement, dynamically assigned
addresses and health can change; confirm live state with `kubectl`. Contabo
firewall rules were configured manually and verified by connectivity tests;
Terraform describes the intended rules but has not been applied from this repo.
No credentials are shown here.

## Cluster, access and application traffic

```mermaid
flowchart LR
    user["Your devices"] -->|"Private HTTPS"| tailscale["Tailscale Serve<br/>on either VPS"]
    tailscale --> lb["K3s ServiceLB"] --> gateway["Traefik<br/>shared Gateway"]
    gateway -->|"HTTPRoute: /"| argo["Argo CD"]
    gateway -->|"HTTPRoute: /k3s-test"| app["Test app"]
    gateway -->|"HTTPRoute: /list"| routes["Route list"]
    gateway -->|"HTTPRoute: /hermes"| hermes["Hermes on worker"]
    gateway -->|"HTTPRoute: /evolution"| tidal["TIDAL evolution game"]
    user -. "Private SSH / Kubernetes API" .-> control

    subgraph cluster["Contabo K3s cluster"]
        control["Control plane"] <-->|"WireGuard"| worker["Worker"]
    end
```

The application routes were rechecked on 24 December 2026.
The two MagicDNS names identify the VPSs, not a shared failover address. The
Traefik Service can send traffic to a ready Traefik pod on either node; the
most specific HTTPRoute path wins. Tailscale Serve terminates browser HTTPS;
the local and cluster-side path to Traefik and Argo CD uses HTTP. The
host-level `tailscaled` also provides administrative access independent of an
in-cluster operator; **no Tailscale Kubernetes operator is installed**.

The firewalls allow TCP 22 from the administrator CIDR as a recovery route;
TCP 6443 from the worker to the control plane; and UDP 51820 plus TCP 10250
between the two VPS public IPv4 addresses. Contabo's default inbound rule
drops other traffic, including public web ports. Outbound traffic is allowed.
The Traefik LoadBalancer/ServiceLB is still needed by the current
`localhost:80` Tailscale Serve backend; it is not a floating IP.

## Deployment and GitOps

```mermaid
flowchart LR
    kube["kube repo<br/>cluster configuration"] --> ansible["Ansible"] --> cluster["K3s cluster"]
    kube -->|"bootstrap"| argocd["Argo CD + ApplicationSet"]
    gitops["cluster-gitops repo<br/>app manifests"] -->|"watched by"| argocd
    argocd -->|"syncs apps"| cluster
    kube -->|"make new-app"| source["App repositories"] --> ci["GitHub Actions"]
    ci -->|"push image"| registry["Private GHCR"]
    ci -->|"update image tag"| gitops
    registry -->|"pull image"| cluster
```

`cluster-bootstrap` and generated applications automatically sync and
self-heal by default; the ApplicationSet preserves per-app UI auto-sync changes. Automatic pruning is disabled. Removing an app directory deletes its
Application but preserves the deployed resources. The GitHub Actions write key,
Argo CD read-only key and GHCR pull credential have different purposes and
must be restored separately. Neither credentials nor private image contents are
stored in this diagram.

## Supporting components and operational limits

- K3s uses containerd, the default `local-path` StorageClass, CoreDNS,
  metrics-server, ServiceLB, and the embedded network-policy controller.
  The Argo CD chart creates four ingress NetworkPolicies. There were no PVs or
  PVCs in the live cluster before TIDAL was added. TIDAL declares a 5 GiB PVC. Local-path volumes stay
  on their node; the StorageClass uses `Delete` and `WaitForFirstConsumer`.
- Argo CD uses one each of the server, application controller, ApplicationSet
  controller, repo server and Redis; Dex and notifications are disabled. The
  currently observed Argo CD and test-app pods run on the worker. The server's
  `PreferNoSchedule` taint makes it a preference, not a hard prohibition.
- Back up the control plane's K3s SQLite database and server token together,
  encrypted and off the VPS, and back up application volumes separately. The
  repository describes this procedure; it does not establish that backups run.
- One control plane, one replica of each app, node-local storage and individual
  Tailscale entry names are single points of failure. Two Traefik instances do
  not provide automatic failover for the whole cluster.
- HTTPS certificates for Tailscale names use publicly visible certificate
  transparency records. Keep public web ports closed: the Argo CD HTTPRoute
  itself accepts traffic via the shared HTTP Gateway and does not enforce
  Tailscale access independently.

Relevant configuration: [inventory](../inventories/cluster/hosts.yml),
[Traefik](../manifests/traefik-config.yaml),
[Tailscale](../infrastructure/tailscale/README.md),
[Argo CD](../infrastructure/argocd/README.md),
[Ansible site playbook](../playbooks/site.yml), and
[Contabo firewall configuration](../terraform/README.md).

## Hermes Agent

Hermes runs outside Kubernetes on the worker as a systemd-managed Podman
container. Tailscale and the shared Traefik Gateway route `/hermes/` through a
selectorless Service and EndpointSlice to its bridge listener. The Webapp uses
a generated local password. The worker URL redirects to the control-plane URL.
The container has a cluster-admin kubeconfig and a dedicated root SSH key for
both VPSs. Its systemd unit waits for the worker K3s bridge before starting and
retries if the bridge is not ready. It stores state locally and no Hermes backup is configured.

Hermes uses DeepSeek through the `deepseek-flash` model and has GitHub
credentials. DeepSeek-backed Hermes CLI tests verified node inspection, browser
use and a temporary PostgreSQL query. Hermes also diagnosed and repaired a
temporary broken deployment. An AI-driven
test created a private GitHub repository and GitOps deploy key, published a
commit-tagged image with GitHub Actions, updated GitOps and verified the app
through HTTPS. Temporary test resources were removed. Ansible deploys the
runtime and access configuration, and skips those steps in check mode.

Hermes cron runs a script-only cluster and storage health check every 15 minutes,
a local
daily summary at 08:00 and a weekly dependency review on Monday at 09:00. These
use Europe/Berlin time. The AI summaries can incur DeepSeek charges. Reports
stay local because no external notification destination is configured.

[App onboarding](../infrastructure/apps/README.md) generates a private starter
repository, a dedicated GitOps write key, CI and an initial GitOps manifest.
Ansible prepares ghcr-pull before the first push. The inventory change stays
local until committed. Later pushes change just the image tag.

The controller kubeconfig can be created from the K3s server by Ansible.
Configured image-pull Secrets are recreated when missing from a
dedicated GHCR token, or from the controller's GitHub token if no separate token
is supplied. Additional private-image namespaces belong in the inventory list.
On replacement nodes, update both Tailscale IPs and MagicDNS names in inventory.
A fresh controller and isolated Hermes startup were tested. A full two-VPS
rebuild has not been tested, and application data and Hermes memory are not
restored without separate backups.

The TIDAL game is declared in `cluster-gitops/apps/tidal` and its source
is in `daniss/tidal`. The workflow publishes commit-tagged GHCR images; its
GitOps image tag is updated by TIDAL GitHub Actions with a dedicated deploy key. Its worker-local PVC
stores simulation state and the first-run MiMo key. It uses the key for MiMo family strategists, with local fallbacks and
conservative daily and monthly usage limits. The same volume stores world
state, history, lineage and experiment branches. No off-node backup is configured.
