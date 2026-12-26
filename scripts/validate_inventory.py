"""Validate the supported YAML inventory layout without contacting any host."""
import argparse
import ipaddress
from pathlib import Path
import re
import sys

import yaml


def validate(data, enrollment_only=False):
    cluster = data["k3s_cluster"]
    children = cluster["children"]
    servers = children["server"]["hosts"]
    agents = children["agent"]["hosts"]
    if len(servers) != 1 or len(agents) < 1 or set(servers) & set(agents):
        raise ValueError("Require one control plane and at least one distinct worker")
    vars_ = cluster.get("vars", {})
    nodes = dict(servers, **agents)
    addresses, tailscale = set(), set()
    for name, node in nodes.items():
        if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?", name) or len(name) > 63:
            raise ValueError("Invalid node name")
        public = ipaddress.IPv4Address(node["ansible_host"])
        if any(public in ipaddress.IPv4Network(n) for n in
               ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")):
            raise ValueError("Replace documentation addresses before deployment")
        if public in addresses:
            raise ValueError("Duplicate public IPv4 address")
        addresses.add(public)
        if not enrollment_only:
            private = ipaddress.IPv4Address(node["tailscale_ip"])
            if private not in ipaddress.IPv4Network("100.64.0.0/10") or private in tailscale:
                raise ValueError("Require a unique Tailscale IPv4 on each node")
            tailscale.add(private)
            context = vars_.get("cluster_context", "")
            if not isinstance(context, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,62}", context):
                raise ValueError("Set a unique, safe cluster_context in k3s_cluster.vars")
            if node.get("cluster_context", context) != context:
                raise ValueError("All nodes must use the same context")
    return len(nodes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("--enrollment-only", action="store_true")
    args = parser.parse_args()
    try:
        # Keep group_vars and the relative upstream manifest path deterministic.
        if args.inventory.resolve().parent != Path(__file__).resolve().parents[1] / "inventories/cluster":
            raise ValueError("Use an inventory file in inventories/cluster/")
        count = validate(yaml.safe_load(args.inventory.read_text()), args.enrollment_only)
    except (OSError, KeyError, TypeError, ValueError, yaml.YAMLError) as exc:
        sys.exit(f"Inventory rejected: {exc}")
    print(f"Inventory OK: {count} nodes")
