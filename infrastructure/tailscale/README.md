# Private access with Tailscale

`playbooks/tailscale.yml` installs the official Tailscale package and starts its
daemon on both Ubuntu 24.04 VPSs. `playbooks/site.yml` includes this playbook;
run it alone with `ansible-playbook playbooks/tailscale.yml`. It does not alter
the Contabo firewall or the existing K3s node network.

For new servers, either run `tailscale up --accept-dns=false` on each host and
authorize its login URL, or supply a short-lived reusable Tailscale auth key as
the `TAILSCALE_AUTH_KEY` environment variable when running Ansible. Never commit
the key. Depending on your tailnet settings, device approval may also be needed.
See [Tailscale auth keys](https://tailscale.com/docs/features/access-control/auth-keys).

Enable MagicDNS and HTTPS certificates in the Tailscale admin console. The
playbook configures Tailscale Serve on each authenticated host to proxy HTTPS
to Traefik on localhost port 80. The device DNS names used for certificates
are published in certificate transparency logs. Serve is private to the tailnet.

Install and sign in to Tailscale on your client devices using the same tailnet.
The host Tailscale addresses can provide private SSH and access to Traefik's
existing listener. Existing HTTPRoutes must match the host/path being requested.
The Gateway listens on HTTP; Tailscale Serve terminates HTTPS before Traefik.
For the deployed cluster, `tailscale ip -4` on each host shows its current
address. The test app is at `http://<tailscale-ip>/k3s-test`. Private network
access does not itself turn off the existing public listener.
Do not close public web or admin ports until private access has been tested from
your own devices and a recovery path is available. Configure tailnet policy and
MFA; consider device key expiry and recovery for unattended servers.

Ansible uses `tailscale_ip` for SSH and the control-plane API certificate, while
`ansible_host` remains the public address for K3s node networking. The site
playbook updates the local `contabo-k3s` kubeconfig context to the private API.
For replacement or fresh VPSs, first allow temporary SSH from your admin IP,
set their public addresses in inventory, run `ansible-playbook
playbooks/tailscale.yml -e tailscale_ssh_enabled=false`, and authorize each node.
Read each new Tailscale IP with `tailscale ip -4` and its MagicDNS name with
`tailscale status --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))'`.
Update `tailscale_ip` and `tailscale_dns_name` for both nodes in inventory,
then confirm connectivity from the Ansible machine before running `make deploy`.
Hermes reconciles its listener, URLs and worker tool wrappers from those values. Keep the control-plane IP current if the device is
re-enrolled. A new private GitOps repository key must also be registered with
GitHub before the Argo CD bootstrap can fetch the repository.

Run `make check` for a full Ansible check against an existing cluster. The K3s
collection skips token retrieval in check mode, so the wrapper supplies a dummy
token only in check mode; token-related predicted changes can be misleading.
Ansible check mode skips Tailscale installation and registration, so it cannot
validate package installation or tailnet authentication on a fresh server.
Likewise, a check on an existing cluster cannot prove that a fresh deployment
will succeed. The Argo CD bootstrap also requires Helm, kubectl, a working
`contabo-k3s` kubeconfig context and the GitOps SSH key on the Ansible machine.
