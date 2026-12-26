# Argo CD

The platform installs the pinned Argo CD Helm chart, its minimal values and a
HTTPRoute on the private Gateway. `make bootstrap` can install it again
without installing K3s. Access the UI at the enrolled host's HTTPS name.
Initial admin password is retrieved by its authorized owner from the
Argo CD initial admin Secret in the selected context; handle it privately.

No repository, Application or ApplicationSet is configured by default.
An environment-specific private GitOps repository may provide a repository
credential and a root Application/ApplicationSet. Register them explicitly
only on the intended cluster, using a scoped read-only repository credential.
Keep workload lifecycle, routes, registry credentials and manifests outside
the platform repository. Preserve an existing ApplicationSet's identity,
ownership, sync and prune behavior when migrating root source paths.
