variable "cluster_name" {
  description = "Name prefix for the firewall resources."
  type        = string
  default     = "k3s"
}

variable "admin_cidr" {
  description = "Public IPv4 CIDR allowed to use restricted SSH recovery."
  type        = string
  validation {
    condition     = can(cidrnetmask(var.admin_cidr)) && try(tonumber(split("/", var.admin_cidr)[1]) >= 1, false)
    error_message = "Provide a restricted IPv4 CIDR (normally /32)."
  }
}

variable "nodes" {
  description = "Map of existing Contabo VPSs with public IPv4 addresses and one control plane."
  type = map(object({
    instance_id   = number
    public_ipv4   = string
    control_plane = bool
  }))
  validation {
    condition = (
      length(var.nodes) >= 2 &&
      length([for node in values(var.nodes) : node if node.control_plane]) == 1 &&
      length(distinct([for node in values(var.nodes) : node.instance_id])) == length(var.nodes) &&
      length(distinct([for node in values(var.nodes) : node.public_ipv4])) == length(var.nodes) &&
      alltrue([for node in values(var.nodes) : can(cidrnetmask("${node.public_ipv4}/32"))])
    )
    error_message = "Require one control plane and at least one worker, distinct instance IDs and IPv4 addresses."
  }
}
