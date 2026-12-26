locals {
  peer_cidrs = {
    for name, node in var.nodes : name => [
      for peer_name, peer in var.nodes : "${peer.public_ipv4}/32" if peer_name != name
    ]
  }
}

resource "contabo_firewall" "cluster" {
  for_each = var.nodes

  name         = "${var.cluster_name}-${each.key}"
  description  = "K3s firewall for ${each.key}"
  status       = "active"
  instance_ids = [each.value.instance_id]

  rules {
    inbound {
      protocol   = "tcp"
      action     = "accept"
      status     = "active"
      dest_ports = ["22"]
      src_cidr {
        ipv4 = [var.admin_cidr]
      }
    }

    inbound {
      protocol   = "tcp"
      action     = "accept"
      status     = "active"
      dest_ports = each.value.control_plane ? ["6443", "10250"] : ["10250"]
      src_cidr {
        ipv4 = local.peer_cidrs[each.key]
      }
    }

    inbound {
      protocol   = "udp"
      action     = "accept"
      status     = "active"
      dest_ports = ["51820"]
      src_cidr {
        ipv4 = local.peer_cidrs[each.key]
      }
    }
  }
}
