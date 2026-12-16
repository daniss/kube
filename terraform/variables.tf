variable "admin_cidr" {
  description = "Public IPv4 CIDR allowed to access SSH and the Kubernetes API."
  type        = string

  validation {
    condition     = can(cidrnetmask(var.admin_cidr)) && try(tonumber(split("/", var.admin_cidr)[1]) >= 1, false)
    error_message = "Provide an IPv4 CIDR such as your public IP followed by /32."
  }
}

variable "control_plane_instance_id" {
  description = "Contabo instance ID for 109.199.119.188."
  type        = number
}

variable "worker_instance_id" {
  description = "Contabo instance ID for 109.199.120.70."
  type        = number
}
