---
name: contabo-cluster-operations
description: Inspect, administer, troubleshoot and change the personal K3s cluster and its two Contabo VPSs.
---
# Cluster operations

Read `/opt/data/workspace/AGENTS.md` and inspect live state before making changes. The public infrastructure checkout is `/opt/data/workspace/kube`. The private GitOps checkout is `/opt/data/workspace/cluster-gitops`. Pull current changes before editing and preserve existing work.

The Kubernetes context is `contabo-k3s`. Use `argocd --core --kube-context argocd-core` for Argo CD. Root SSH to the Tailscale IPs in `inventories/cluster/hosts.yml` uses the dedicated identity and host keys in the workspace home. Commands such as `kubectl get nodes`, `kubectl get pods -A`, `kubectl get events -A`, `kubectl top nodes`, and `systemctl status k3s` or `k3s-agent` provide live information.

Use the GitOps repository for persistent app changes, and the kube repository and Ansible for infrastructure changes. The current cluster runs one K3s server, one worker, local-path storage, Tailscale Serve, ServiceLB and Traefik Gateway API. The two hostnames have no automatic failover. Report actual verification and any remaining failures.

`ansible-navigator` is installed, execution environments are disabled in the repository, and its pinned collection is under `.ansible/collections`. Run commands from the checkout. Kubernetes, Helm, Terraform and database clients are available. Do not print credentials or commit them to Git.

When Hermes itself needs a restart, use `hermes-restart`. It schedules the restart
on the worker outside the container. The current session will disconnect, then
the service should come back. Verify it through SSH or a fresh session.
