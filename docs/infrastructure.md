# Architecture and recovery

One Ubuntu 24.04 K3s server uses SQLite and generated join credentials, with
one or more agents on distinct IPv4 addresses. Flannel WireGuard encrypts pod
traffic over the node external addresses. Secrets encryption is enabled.
PreferNoSchedule on the server is a scheduling preference, not isolation.
Do not promote this profile to multi-server HA by simply adding a server.

Private administrative SSH and API access use Tailscale; the K3s server's
certificate includes its public and Tailscale addresses. For private web
traffic, Tailscale Serve terminates TLS and proxies to localhost:80 on each
node. ServiceLB binds ports 80/443 and forwards to Traefik DaemonSet using
GatewayClass and a shared Gateway `kube-system/traefik-gateway`; the HTTP
listener `web` accepts routes from namespaces. Argo CD uses internal HTTP
behind the Gateway and private HTTPS edge. Keep public web ports closed:
the Gateway does not independently enforce Tailscale membership. Tailnet
ACLs and host identities remain separate from Kubernetes authorization.

Public peer firewall (repeat for every worker):

| Destination | Source | Permit |
| --- | --- | --- |
| All nodes | Restricted administrator CIDR | TCP 22, SSH recovery only |
| Control plane | All workers | TCP 6443 |
| Each node | Other cluster nodes | UDP 51820 and TCP 10250 |

The provider must default-drop all other inbound public traffic, including
80/443 and public API/SSH from untrusted sources. Allow required outbound
connections and local pod/service traffic. Ansible does not manage firewall
rules. Optional Terraform is provider-specific; validate the real provider
rules and a console recovery path first. No etcd ports or UDP 8472 needed in
this profile.

Argo CD runs a small single-replica installation with no Dex or notifications.
A new cluster does not register any repositories or auto-deploy workloads.
The deployment includes K3s local-path storage (`Delete` reclaim policy,
node-local), CoreDNS and metrics-server. Local volumes and the server are
single points of failure; Tailscale host names are not a shared HA endpoint.

Recover SQLite from encrypted, off-host copies of
`/var/lib/rancher/k3s/server/db/` and the original
`/var/lib/rancher/k3s/server/token` (see
[K3s recovery](https://docs.k3s.io/datastore/backup-restore)).
Recreate private network membership, kubeconfig and registry/GitOps credentials
separately. Back up workload volumes separately. A configuration restore is
not a tested database restore. Validate restoration and scaling in disposable
hosts before relying on them.
