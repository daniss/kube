# K3s on two Contabo VPSs

See the [infrastructure diagrams](docs/infrastructure.md) for networking,
private access, cluster components and GitOps deployment.

## Deploy a new private app

```sh
make new-app name=photo-app port=3000 path=/photos
```

This creates a separate private repository in `../apps/photo-app`, sets up
Actions and private image access, deploys a starter site and verifies HTTPS.
Use `make plan-app` for an offline preview or `make check-app` for a live dry-run
with the same arguments. Review and commit the local namespace inventory edit.
See [app onboarding](infrastructure/apps/README.md) for credentials and recovery.

## Cluster setup

Use two fresh Linux VPSs in the same location with distinct public IPv4 addresses and WireGuard kernel support. Ubuntu 24.04 LTS is a suitable starting point. The [K3s WireGuard setup](https://docs.k3s.io/networking/distributed-multicloud) encrypts pod traffic between nodes without a separate VPN.

| File | What to configure |
| --- | --- |
| [hosts.yml](inventories/cluster/hosts.yml) | Public IPv4 addresses, Tailscale IPv4 addresses and MagicDNS names for both nodes. |
| [k3s_cluster.yml](inventories/cluster/group_vars/k3s_cluster.yml) | SSH user on both machines, currently `root`, and the pinned K3s release. |
| [server.yml](inventories/cluster/group_vars/server.yml) | Control plane, WireGuard, Secret encryption and scheduling preference |
| [agent.yml](inventories/cluster/group_vars/agent.yml) | Worker name and external address |

The server uses SQLite and generates the join token. Kubernetes prefers the worker for ordinary pods but can use the server when necessary. K3s keeps its bundled Traefik, ServiceLB and local storage. A single control plane has no failover. Local volumes stay on the node that holds them.

## Configure the firewall first

Create inbound allow rules in the [Contabo Firewall](https://docs.contabo.com/docs/network-services/firewall/) before assigning it to both VPSs. The default inbound policy drops everything else. Ansible leaves the host firewall alone. If one is active, also allow the [K3s traffic](https://docs.k3s.io/installation/requirements) there, including pod and service traffic.

| Destination | Source | Allow | Purpose |
| --- | --- | --- | --- |
| Both | Your admin IP | TCP 22 | Optional restricted SSH recovery |
| Server | Worker IP | TCP 6443 | K3s agent connection |
| Both | Other VPS IP | UDP 51820 | WireGuard |
| Both | Other VPS IP | TCP 10250 | Kubelet metrics |

Ansible, administrator API access, and web apps use Tailscale. Configure the
firewall only after testing private access and a recovery path; the repository
does not apply Contabo firewall changes as part of the Ansible deploy.

Keep UDP 8472 closed. This setup uses IPv4 WireGuard. No etcd ports are needed.

## Deploy

On the Ansible machine, install Git, Make, Helm, kubectl and Python 3.13 or
3.14 with venv. Verify both SSH host keys. If you change the SSH account from
root, ensure it can run sudo without a password for unattended deployment.
Hermes currently expects root SSH between the nodes.

For a new controller or replacement VPSs, prepare the following before running
`make deploy`.

1. Enroll both VPSs in the same Tailscale account and update their public IPs,
   Tailscale IPs and MagicDNS names in `inventories/cluster/hosts.yml`. Follow
   the [replacement-node instructions](infrastructure/tailscale/README.md).
2. Keep the controller connected to that tailnet. Make sure the Contabo firewall
   permits the node-to-node traffic listed above and preserve an SSH or console
   recovery path.
3. Keep the private GitOps read-only SSH key at `~/.ssh/argocd-cluster-gitops`
   on the controller and register its public key with `daniss/cluster-gitops`.
   The existing GitOps and application repositories must be accessible.
4. Put `DEEPSEEK_API_KEY` and `GITHUB_TOKEN` in the controller's ignored `.env`
   with mode 0600. Ansible uses them for Hermes and can recreate the configured apps'
   image-pull Secrets. An optional `GHCR_PULL_TOKEN` and `GHCR_PULL_USERNAME`
   can provide a separate package-read credential. If omitted, Ansible falls
   back to `GITHUB_TOKEN`. That token may have broader permissions and is then
   stored in the Kubernetes Secret.

The private-image namespaces are listed as `gitops_registry_namespaces` in
[inventory group variables](inventories/cluster/group_vars/k3s_cluster.yml).
Add a namespace there when another application needs `ghcr-pull` restored.
Existing Secrets are not overwritten.

The site playbook merges the control plane's credentials into the controller's
`contabo-k3s` kubeconfig context before bootstrapping Argo CD. Commit and publish
the intended repository changes before expecting a separate checkout or the
Argo CD bootstrap to see them.

```bash
make setup
make verify
make inventory
make ping
make deploy
```

`make verify` checks the local tools, syntax and repository tests. `make ping` connects to both VPSs. `make deploy` uses Navigator and the [pinned collection](collections/requirements.yml). To use the interactive interface, activate the environment with `source .venv/bin/activate` and run `ansible-navigator run playbooks/site.yml`. Navigator replay files are disabled because task output can include the join token.

The deploy also configures Tailscale, Argo CD, the configured app image-pull Secrets and Hermes. `make hermes` runs only the Hermes provisioning playbooks. The deploy installs Tailscale on both hosts. See the [Tailscale setup](infrastructure/tailscale/README.md) for device registration and private access. `make tailscale` runs just that part, and `make check` runs the full playbook in Ansible check mode.

On the server, run `sudo k3s kubectl get nodes -o wide` and check that both nodes are Ready. If kubectl is installed on the Ansible machine, the collection can merge credentials into `~/.kube/config`. Check with `kubectl --context contabo-k3s get nodes -o wide`.

## Backups

Keep encrypted copies of the server's `/var/lib/rancher/k3s/server/db/` and `/var/lib/rancher/k3s/server/token` off the VPS. Both are needed for [SQLite recovery](https://docs.k3s.io/datastore/backup-restore). Back up application volumes separately.

## Traefik and Gateway API

Ansible copies [traefik-config.yaml](manifests/traefik-config.yaml) to the K3s server's manifests directory during deployment. The file configures the bundled Traefik chart to enable its Gateway API provider. The cluster's K3s installation supplies the Gateway API definitions.

Traefik's chart creates the shared GatewayClass and Gateway in the kube-system namespace. HTTPRoutes from any namespace can attach to its HTTP listener. The [test application](examples/test-app.yaml) attaches its route to this Gateway. The example is a snapshot of the application configuration, which is managed in the cluster-gitops repository.
