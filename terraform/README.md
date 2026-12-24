# Contabo firewalls

This Terraform configuration manages two existing VPS firewalls. It does not create or modify VPS instances. The control-plane firewall attaches to the instance at 109.199.119.188 and the worker firewall attaches to the instance at 109.199.120.70.

Contabo provides the default inbound drop rule. Terraform defines the allowed traffic.

| Destination | Protocol and port | Source |
| --- | --- | --- |
| Both VPSs | TCP 22 | Administrator CIDR |
| Control plane | TCP 6443 | Worker IPv4 |
| Both VPSs | UDP 51820 and TCP 10250 | Other VPS IPv4 |

Web applications and the administrator API use Tailscale. The restricted public
SSH rule remains as a recovery path. Test Tailscale access before changing any
firewall rules. Terraform represents the desired rules but is not applied by
Ansible; import and review the existing firewalls before applying Terraform.

Outbound traffic is unrestricted by the Contabo firewall. The rules apply to public traffic. See the [Contabo firewall documentation](https://docs.contabo.com/docs/network-services/firewall/).

## Configuration

Install Terraform 1.5 or newer. Copy `terraform.tfvars.example` to `terraform.tfvars` and replace the example values with your public administrator IPv4 CIDR and the numeric Contabo instance IDs. The IP addresses and instance IDs are different values. Verify the IDs in the Contabo panel or API.

Set the provider credentials in your shell before running Terraform. Generate the API credentials in the Contabo account security settings. Do not put them in committed files.

```bash
export CNTB_OAUTH2_CLIENT_ID='your-client-id'
export CNTB_OAUTH2_CLIENT_SECRET='your-client-secret'
export CNTB_OAUTH2_USER='your-api-user'
export CNTB_OAUTH2_PASS='your-api-password'
terraform init
```

## Import the existing firewalls

The firewalls already exist and are attached to your VPSs. Import each existing Contabo firewall ID into the matching Terraform resource before planning. Get the firewall IDs from the Contabo panel or API and check which firewall is attached to each VPS.

```bash
terraform import 'contabo_firewall.cluster["control_plane"]' CONTROL_PLANE_FIREWALL_ID
terraform import 'contabo_firewall.cluster["worker"]' WORKER_FIREWALL_ID
terraform plan
```

Review the plan against the current firewall rules and instance assignments before running `terraform apply`. The configured names and descriptions may differ from the existing ones. Applying changes can alter rules or assignments immediately, including SSH access. A changed administrator IP requires updating `admin_cidr`. Keep the Contabo console available in case access is lost.

Terraform stores infrastructure state locally by default. Keep it private and backed up. Local state and variable files are ignored by Git. The provider lock file should be committed.
