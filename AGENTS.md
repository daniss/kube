# Infrastructure repository rules

This repository provisions a reusable single-control-plane K3s platform.
Keep its scope limited to cluster networking, security, access, storage,
Gateway API, Argo CD installation and infrastructure verification/recovery.

- No application names, manifests, application factory, host AI agents,
  registry namespace lists, live IPs, tailnet DNS names or credentials.
- Keep environment inventories and application GitOps in a private repository.
- Preserve the pinned versions and explicit security defaults unless a tested
  change is requested. Keep ServiceLB while Tailscale Serve uses localhost:80.
- Never run deploy, Terraform apply, Argo sync, deletion or a migration against
  a live cluster to test changes. Use an isolated disposable environment.
- Before a change, check the exact inventory and kubeconfig context. Do not
  reuse context names across clusters. Never reveal secrets in logs.
- Update the short README and relevant architecture notes when behavior changes.
  Use `make verify` for offline regression checks; real provisioning needs
  separately authorized disposable hosts.
