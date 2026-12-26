# Private K3s cluster

Reusable Ansible provisioning for Ubuntu 24.04 VPSs: one SQLite control plane,
one or more workers, encrypted WireGuard pod traffic, Tailscale host access and
private HTTPS, bundled Traefik/Gateway API, ServiceLB, local-path storage,
metrics-server and Argo CD. No application, GitHub account, registry or AI
service is required. Application GitOps is explicitly configured outside this
repository.

## New cluster

On your controller install Git, Make, Python 3.13+ (with venv), Helm, kubectl,
and Tailscale. Join your private tailnet. Prepare Ubuntu VPSs, verify SSH host
keys and restrict inbound public traffic to the [required ports](docs/infrastructure.md).

```sh
make setup PYTHON=python3.13
make verify                    # offline syntax and unit tests
make smoke-local               # optional Ansible runtime ping to localhost only
cp inventories/cluster/hosts.example.yml inventories/cluster/hosts.yml
# Edit the ignored hosts.yml: real public addresses, SSH account if needed,
# unique cluster_context and, after enrollment, each Tailscale IPv4 address.
make enroll                    # enroll via restricted initial SSH
# Record the assigned Tailscale IP for each host; verify private SSH works.
make check                     # topology and syntax; no remote writes
make ping                      # verify private SSH
make deploy                    # provisions only the selected inventory
make observe CONTEXT=<your-context>
```

For enrollment, optionally export a short-lived Tailscale auth key in your
controller shell (`TAILSCALE_AUTH_KEY`), or authorize each host manually via a
restricted SSH session. Do not commit credentials. Make deploy requires each
node already enrolled and checks that its Tailscale identity matches inventory
before provisioning K3s. Tailscale Serve uses the shared Traefik HTTP listener
on each host. See [private access](infrastructure/tailscale/README.md).

The default inventory is `inventories/cluster/hosts.yml`; use another ignored
`hosts-<name>.yml` in that same directory with `INVENTORY=...`. Keep a unique
`cluster_context` per cluster; the controller kubeconfig merger preserves
unrelated contexts. Inventory defaults and pinned versions are under
`inventories/cluster/group_vars/`. Do not reuse example addresses.

## Scale and operate

Add a worker to the same inventory, enroll it with
`make enroll ENROLL_LIMIT=<new-worker>` and update all peer firewall
allowlists **before** running deploy. The server may also schedule ordinary pods.
The profile intentionally rejects a second server; embedded etcd/HA requires a
separate design and a planned migration. Removing a worker requires a separate
drain/storage migration; deleting it from inventory does not decommission it.

`make bootstrap` installs only Argo CD and its route. A fresh cluster has no
Application or ApplicationSet by default. Configure a separate private GitOps
repository explicitly; see [Argo CD](infrastructure/argocd/README.md).
`make tailscale` reapplies the private HTTPS configuration. `make check`
validates inventory and syntax offline; it is **not** a remote Ansible dry run.
An upstream install script may report changed even when its restart fingerprint
prevents an unnecessary K3s restart. Do not run deployment against an existing
cluster without reviewing the inventory and maintenance risk.

This repository's Contabo Terraform module configures existing VPS firewalls
only, separately from Ansible. Never apply it blindly to an existing cluster:
see [Terraform](terraform/README.md).

## Recovery

Encrypt and copy the server database directory and original K3s server token
off-host as a pair; back up workload volumes independently. See
[architecture and recovery](docs/infrastructure.md). This repository recreates
the platform configuration, not workload data or live credentials.
