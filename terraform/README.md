# Optional Contabo firewall configuration

Terraform manages firewalls for existing VPSs, not VPS creation. Copy
`terraform.tfvars.example` to an ignored `terraform.tfvars`. Enter one control
plane and one or more workers with distinct Contabo instance IDs and public IPv4
addresses. Set the recovery CIDR narrowly. Use provider credentials in your
environment, not in Git. See the [provider documentation](https://docs.contabo.com/docs/network-services/firewall/).

Run `terraform init`, `terraform validate` and review `terraform plan` against
the actual assigned firewalls before any apply. Verify private access first.
For an existing state from the former two-node configuration, map old state
addresses to the chosen new keys using `terraform state mv` only after review,
or import existing firewall IDs. For example, a former `control_plane` key
must be migrated to the configured server key, not recreated. Do not deploy
changes to a running cluster merely to validate the module. Keep backups of
state and protect credentials.
