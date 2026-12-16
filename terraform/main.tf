locals {
  nodes = {
    control_plane = {
      name        = "k3s-control-plane"
      instance_id = var.control_plane_instance_id
      peer_cidr   = "109.199.120.70/32"
      api_ports   = ["6443"]
    }
    worker = {
      name        = "k3s-worker"
      instance_id = var.worker_instance_id
      peer_cidr   = "109.199.119.188/32"
      api_ports   = []
    }
  }
}

resource "contabo_firewall" "cluster" {
  for_each = local.nodes

  name         = each.value.name
  description  = "K3s firewall for ${each.key}"
  status       = "active"
  instance_ids = [each.value.instance_id]

  rules {
    inbound {
      protocol   = "tcp"
      action     = "accept"
      status     = "active"
      dest_ports = concat(["22"], each.value.api_ports)
      src_cidr {
        ipv4 = [var.admin_cidr]
      }
    }

    inbound {
      protocol   = "tcp"
      action     = "accept"
      status     = "active"
      dest_ports = concat(["10250"], each.value.api_ports)
      src_cidr {
        ipv4 = [each.value.peer_cidr]
      }
    }

    inbound {
      protocol   = "udp"
      action     = "accept"
      status     = "active"
      dest_ports = ["51820"]
      src_cidr {
        ipv4 = [each.value.peer_cidr]
      }
    }

    inbound {
      protocol   = "tcp"
      action     = "accept"
      status     = "active"
      dest_ports = ["80", "443"]
      src_cidr {
        ipv4 = ["0.0.0.0/0"]
        ipv6 = ["::/0"]
      }
    }
  }
}
