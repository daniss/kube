# Hermes Agent

The worker runs a single Hermes Agent v1.0.6 container under systemd and
Podman. Ansible builds the image from a pinned upstream digest, generates a
Webapp password and a dedicated SSH key, provisions cluster administration
access, and creates a Service, EndpointSlice and Gateway API HTTPRoutes.
`make hermes` applies these playbooks. `make deploy` includes them after
Tailscale. Ansible check mode skips Hermes provisioning.

Open <https://vmi3850097.taila01963.ts.net/hermes/> while connected to
Tailscale. The worker hostname redirects to the control-plane hostname. These
are the current names. After replacing nodes, update their `tailscale_ip` and
`tailscale_dns_name` inventory values and run `make hermes`. The login is
`admin`. To display the generated password on your own terminal:

```bash
ssh root@100.89.147.23 "sed -n 's/^HERMES_DASHBOARD_BASIC_AUTH_PASSWORD=//p' /etc/hermes/web.env"
```

Do not copy the password into Git or chat. The listener binds to the worker's
K3s bridge and is reachable from the cluster. The HTTPRoute is also reachable
through the Gateway, so preserve the public firewall restrictions.

## DeepSeek

The controller's ignored `.env` supplies `DEEPSEEK_API_KEY` to Ansible. Run
`make hermes` after updating that key to provision it and restart Hermes if
needed. For manual recovery, edit the existing `/opt/hermes/data/.env` on the
worker and preserve its other entries:

```bash
ssh root@100.89.147.23
nano /opt/hermes/data/.env
chown 10000:10000 /opt/hermes/data/.env
chmod 600 /opt/hermes/data/.env
systemctl restart hermes
```

Do not add the key to this repository. The configured model is
`deepseek-flash`, currently served as DeepSeek V4.1 Flash 1214. A live test
used Hermes and its terminal tool to inspect node readiness.

## Access and limitations

Hermes has an unrestricted K3s admin kubeconfig, root SSH access to both VPSs,
autonomous command execution and access to cluster Secrets and databases.
Anyone who signs in can control these resources. The kubeconfig is copied
from the server and must be refreshed by rerunning `make hermes` after K3s
rotates it. Keep the independent workstation and Contabo console recovery
paths available.

The image includes Git, GitHub CLI, Ansible Navigator, SSH, database clients,
Helm, Terraform, Argo CD CLI, kubectl, K9s and development tools. For Argo CD,
use `argocd --core --kube-context argocd-core`. Podman uses the worker's service
over SSH. Buildah also runs on the worker and needs its build context under
`/opt/data`, which maps to `/opt/hermes/data` on the worker. Use `hermes-restart`
to schedule a detached restart from within the container.

Hermes CLI tests verified node inspection, browser use, a PostgreSQL query and
repair of a temporary broken deployment. A separate AI-driven test created a
private application repository and deploy key, published an image with GitHub
Actions, updated GitOps and verified the deployed app through HTTPS. The
verification resources were removed afterward.

On boot, systemd waits for the worker K3s bridge and retries if it is not ready.
Until that bridge exists, use SSH for recovery.

The runtime state and credentials reside on the worker under `/opt/hermes/data`
and `/etc/hermes`. No off-node backups are configured. Hermes runs outside
Kubernetes but its normal URL depends on the cluster Gateway. The following
SSH tunnel provides independent Webapp access at `http://localhost:19120/`:

```bash
ssh -N -L 19120:127.0.0.1:9120 root@100.89.147.23
```

When a dedicated GitHub token is available, the GitHub CLI can be authenticated
without putting the token in a command or chat. Store the token in a protected
local file and use it as standard input:

```bash
ssh root@100.89.147.23 'podman exec -i --user 10000 --env HOME=/opt/data/home hermes gh auth login --with-token' < /path/to/hermes-github-token
```

The token needs repository and workflow access and package-write permissions
for the intended GitHub Actions and GHCR workflow. Authentication alone does
not configure that workflow. `gh` stores its credential in the persistent
Hermes home.

## Scheduled checks

The script-only health check runs every 15 minutes and writes
`/opt/data/health/cluster-health.txt`. Daily summaries run at 08:00 and weekly
dependency reviews on Monday at 09:00 in Europe/Berlin. AI jobs use DeepSeek and
incur usage charges. Results stay local in Hermes; no external notification
destination is configured. Inspect them with `hermes cron list` and
`hermes cron runs <job-id>` in the container.

The controller's ignored, owner-only `.env` can supply `GITHUB_TOKEN` and
`DEEPSEEK_API_KEY` for provisioning. Existing valid Hermes GitHub authentication
is preserved on reruns. The DeepSeek key is also stored in the persistent Hermes
`.env` on the worker. Keep both copies private.

The official Hermes base image is pinned by digest and the main tools have
explicit version selections. Debian packages and transitive dependencies may
change when the image is rebuilt, so rebuilds are not guaranteed to be
byte-for-byte identical. A complete deployment on two replacement VPSs has
not been tested.

On a replacement worker, Ansible generates a new Webapp password and SSH key.
It recreates configured skills and schedules, but not previous conversations,
memories, local work or other state. Restore those separately if they have been
saved elsewhere.
