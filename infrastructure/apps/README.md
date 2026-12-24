# Start a private web app

Run from the kube checkout on the Ansible controller. For a new static site
with a container listening on port 3000 and a public path inside the tailnet
of `/photos/`, use

```sh
make new-app name=photo-app port=3000 path=/photos
```

Only `name` is required. Defaults are port 8080 and `/<name>`. Names must be
lowercase DNS labels starting with a letter. Use one URL segment and a port
in 1024–65535. This creates a **new** repository. Existing repositories,
namespaces, packages and conflicting routes are refused.

| Command with the same arguments | Effect |
| --- | --- |
| `make plan-app` | Print the initial manifest locally, without credentials. |
| `make check-app` | Check GitHub, GitOps, live routes and Kubernetes server-side dry-run. No persistent changes. |
| `make new-app` | Check, provision, push and verify the starter page. |
| `make verify-app` | Recheck the local starter HEAD against Actions, Argo CD, rollout and HTTPS. Request an ApplicationSet refresh. |

## Before the first app

Run `make setup`. Use Git with a configured author and SSH access to
daniss repositories, GitHub CLI, ssh-keygen, curl, kubectl with context
`contabo-k3s`, and Tailscale with MagicDNS. Use the ignored controller
`.env` described in the root README. The CLI uses an exported GH_TOKEN
first, then GITHUB_TOKEN from .env or its own login. The daniss account
needs private repo creation, package read, Actions secret management, GitOps
deploy key administration and permission to push workflows over SSH.

Prefer a dedicated read:packages GHCR_PULL_TOKEN in .env. Without it the
existing Ansible playbook stores the broader GITHUB_TOKEN in ghcr-pull.
Anyone able to run pods in the namespace can potentially read this credential.
Only onboard trusted code. Each app has a separate SSH key with **write access
to all of cluster-gitops**. Protect the app's main branch and workflows.

## What happens

1. The controller creates a sibling checkout at `../apps/<name>` from
   [template](template). It creates a private GitHub repo and puts a new
   temporary key's private half into its Actions secret GITOPS_DEPLOY_KEY.
   The public half becomes a write deploy key on daniss/cluster-gitops.
2. The existing private-registry playbook prepares only the new namespace
   and its pull Secret. The command adds the namespace to the local
   `gitops_registry_namespaces` list. **Review and commit that inventory
   change in kube** for disaster recovery. The tool never commits other
   work in the infrastructure checkout.
3. The initial push builds and smoke-tests the container. After publishing
   the full commit SHA to GHCR, Actions seeds apps/<name>/manifest.yaml.
   Argo CD discovers the directory. The controller checks Synced, Healthy,
   rollout, image SHA, and the page title at the control-plane MagicDNS URL.
4. Edit `site/index.html` in the new checkout and push to main. For a custom
   app replace the Dockerfile and .dockerignore as needed. Run as non-root,
   listen on the configured port, serve / and account for prefix stripping.
   Set application secrets outside Git. Adjust resources, storage, probes
   and routes in cluster-gitops. Future CI pushes only update the image.
   Disabling auto-sync in Argo CD still pauses deployment.

## Partial failures

Provisioning spans several systems. A failed step leaves previous successful
steps in place. Inspect the local checkout, GitHub repo, Actions secret,
GitOps deploy key, namespace and inventory before retrying. No automatic
rollback deletes repositories or workloads. Before the first push, complete
any missing credentials or namespace setup, then use `git push -u origin main`
in the generated checkout. Re-run a failed initial Actions run on GitHub
before pushing more commits. Only the branch creation event seeds a missing
manifest. If the branch has advanced, review the initial manifest, replace
INITIAL_SHA with a published commit SHA and seed it manually in GitOps.
Use `make verify-app` with the original arguments after recovery. Its page
check expects the starter title. Automatic pruning remains disabled.
