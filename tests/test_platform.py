import copy
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "infrastructure/kube-access/merge.py"


def merge(path, context, ip="100.64.0.10"):
    source = {
        "apiVersion": "v1", "kind": "Config",
        "clusters": [{"name": "default", "cluster": {
            "server": "https://127.0.0.1:6443", "certificate-authority-data": "fixture"}}],
        "users": [{"name": "default", "user": {"token": "fixture"}}],
        "contexts": [{"name": "default", "context": {"cluster": "default", "user": "default"}}],
    }
    return subprocess.run([sys.executable, SCRIPT, ip, context],
                          input=yaml.safe_dump(source), text=True, capture_output=True,
                          env=dict(os.environ, KUBECONFIG=str(path)), check=True)


class Platform(unittest.TestCase):
    def test_merge_two_clusters_and_repeat(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "config"
            self.assertEqual(merge(dest, "lab-a").stdout.strip(), "updated")
            original = yaml.safe_load(dest.read_text())
            self.assertEqual(merge(dest, "lab-a").stdout.strip(), "unchanged")
            merge(dest, "lab-b", "100.64.0.20")
            changed = yaml.safe_load(dest.read_text())
            self.assertEqual(changed["current-context"], "lab-a")
            self.assertEqual(changed["clusters"][0], original["clusters"][0])
            self.assertEqual(changed["clusters"][1]["cluster"]["server"], "https://100.64.0.20:6443")
            self.assertEqual(dest.stat().st_mode & 0o777, 0o600)
            self.assertEqual(merge(dest, "lab-b", "100.64.0.20").stdout.strip(), "unchanged")

    def test_merge_does_not_replace_shared_objects(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "config"
            merge(dest, "lab")
            before = yaml.safe_load(dest.read_text())
            before["contexts"].append({"name": "other", "context": copy.deepcopy(before["contexts"][0]["context"])})
            dest.write_text(yaml.safe_dump(before))
            merge(dest, "lab", "100.64.0.20")
            after = yaml.safe_load(dest.read_text())
            shared = next(x for x in after["clusters"] if x["name"] == "lab")
            self.assertEqual(shared["cluster"]["server"], "https://100.64.0.10:6443")
            lab = next(x for x in after["contexts"] if x["name"] == "lab")
            self.assertNotEqual(lab["context"]["cluster"], "lab")

    def test_invalid_context_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(subprocess.CalledProcessError):
                merge(Path(tmp) / "config", "../../bad")

    def test_platform_has_no_workloads(self):
        site = yaml.safe_load((ROOT / "playbooks/site.yml").read_text())
        imports = [x["ansible.builtin.import_playbook"] for x in site if "ansible.builtin.import_playbook" in x]
        self.assertEqual(imports, ["preflight.yml", "k3s.orchestration.site", "private-kubeconfig.yml", "argocd.yml", "tailscale.yml"])
        self.assertFalse((ROOT / "infrastructure/argocd/bootstrap").exists())
        self.assertFalse((ROOT / "inventories/cluster/hosts.yml").exists() and
                         (ROOT / "inventories/cluster/hosts.yml").samefile(ROOT / "inventories/cluster/hosts.example.yml"))

    def test_gateway_contract(self):
        cfg = yaml.safe_load((ROOT / "manifests/traefik-config.yaml").read_text())
        values = yaml.safe_load(cfg["spec"]["valuesContent"])
        self.assertEqual(values["deployment"]["kind"], "DaemonSet")
        self.assertTrue(values["providers"]["kubernetesGateway"]["enabled"])
        self.assertTrue(values["gateway"]["enabled"])
        self.assertEqual(values["gateway"]["listeners"]["web"]["port"], 8000)
        route = yaml.safe_load((ROOT / "infrastructure/argocd/httproute.yaml").read_text())
        self.assertEqual(route["spec"]["parentRefs"][0]["name"], "traefik-gateway")

class Inventory(unittest.TestCase):
    def fixture(self):
        return {"k3s_cluster": {
            "vars": {"cluster_context": "lab-2"},
            "children": {
                "server": {"hosts": {"control-1": {
                    "ansible_host": "10.1.0.1", "tailscale_ip": "100.64.0.1"}}},
                "agent": {"hosts": {
                    "worker-1": {"ansible_host": "10.1.0.2", "tailscale_ip": "100.64.0.2"},
                    "worker-2": {"ansible_host": "10.1.0.3", "tailscale_ip": "100.64.0.3"},
                }},
            },
        }}

    def test_scale_and_invalid_topologies(self):
        from scripts.validate_inventory import validate
        fixture = self.fixture()
        self.assertEqual(validate(fixture), 3)
        fixture["k3s_cluster"]["children"]["server"]["hosts"]["control-2"] = {}
        with self.assertRaises(ValueError):
            validate(fixture)

    def test_duplicate_and_enrollment(self):
        from scripts.validate_inventory import validate
        fixture = self.fixture()
        workers = fixture["k3s_cluster"]["children"]["agent"]["hosts"]
        workers["worker-2"]["tailscale_ip"] = workers["worker-1"]["tailscale_ip"]
        with self.assertRaises(ValueError):
            validate(fixture)
        del workers["worker-2"]["tailscale_ip"]
        self.assertEqual(validate(fixture, enrollment_only=True), 3)

    def test_reject_examples(self):
        from scripts.validate_inventory import validate
        with self.assertRaises(ValueError):
            validate(yaml.safe_load((ROOT / "inventories/cluster/hosts.example.yml").read_text()))
