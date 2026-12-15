# K3s on two Contabo VPSs

Use two fresh Linux VPSs in the same location with distinct public IPv4 addresses and WireGuard kernel support. Ubuntu 24.04 LTS is a suitable starting point. The [K3s WireGuard setup](https://docs.k3s.io/networking/distributed-multicloud) encrypts pod traffic between nodes without a separate VPN.

| File | What to configure |
| --- | --- |
| [hosts.yml](inventories/cluster/hosts.yml) | Replace both `.invalid` names with public IPv4 addresses. |
| [k3s_cluster.yml](inventories/cluster/group_vars/k3s_cluster.yml) | Set the SSH user on both machines. The default is `ubuntu`. The K3s release is pinned here. |
| [server.yml](inventories/cluster/group_vars/server.yml) | Control plane, WireGuard, Secret encryption and scheduling preference |
| [agent.yml](inventories/cluster/group_vars/agent.yml) | Worker name and external address |

The server uses SQLite and generates the join token. Kubernetes prefers the worker for ordinary pods but can use the server when necessary. K3s keeps its bundled Traefik, ServiceLB and local storage. A single control plane has no failover. Local volumes stay on the node that holds them.

## Configure the firewall first

Create inbound allow rules in the [Contabo Firewall](https://docs.contabo.com/docs/network-services/firewall/) before assigning it to both VPSs. The default inbound policy drops everything else. Ansible leaves the host firewall alone. If one is active, also allow the [K3s traffic](https://docs.k3s.io/installation/requirements) there, including pod and service traffic.

| Destination | Source | Allow | Purpose |
| --- | --- | --- | --- |
| Both | Your admin IP | TCP 22 | SSH and Ansible |
| Server | Worker IP and your admin IP | TCP 6443 | K3s API |
| Both | Other VPS IP | UDP 51820 | WireGuard |
| Both | Other VPS IP | TCP 10250 | Kubelet metrics |
| Both, only for public websites | Internet | TCP 80 and 443 | Traefik ingress |

Keep UDP 8472 closed. This setup uses IPv4 WireGuard. No etcd ports are needed.

## Deploy

On the Ansible machine, use Git, Make and Python 3.13 or 3.14 with venv. Verify both SSH host keys and check that your SSH account can run sudo without a password for unattended deployment.

```bash
make setup
make verify
make inventory
make ping
make deploy
```

`make verify` checks the local tools and syntax. `make ping` connects to both VPSs. `make deploy` uses Navigator and the [pinned collection](collections/requirements.yml). To use the interactive interface, activate the environment with `source .venv/bin/activate` and run `ansible-navigator run playbooks/site.yml`. Navigator replay files are disabled because task output can include the join token.

On the server, run `sudo k3s kubectl get nodes -o wide` and check that both nodes are Ready. If kubectl is installed on the Ansible machine, the collection can merge credentials into `~/.kube/config`. Check with `kubectl --context contabo-k3s get nodes -o wide`.

## Backups

Keep encrypted copies of the server's `/var/lib/rancher/k3s/server/db/` and `/var/lib/rancher/k3s/server/token` off the VPS. Both are needed for [SQLite recovery](https://docs.k3s.io/datastore/backup-restore). Back up application volumes separately.
