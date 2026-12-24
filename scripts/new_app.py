"""Onboard a new private web app from the kube controller."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

import yaml

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "infrastructure/apps/template"
INVENTORY = ROOT / "inventories/cluster/group_vars/k3s_cluster.yml"
GITOPS = "daniss/cluster-gitops"
KUBE = ["kubectl", "--context", "contabo-k3s", "--request-timeout=15s"]


def run(*args, cwd=ROOT, data=None, env=None):
    return subprocess.run(args, cwd=cwd, text=True, input=data, env=env,
                          stdout=subprocess.PIPE, check=True).stdout.strip()


def kube(*args):
    return run(*KUBE, *args)


def validate(name, path, port):
    if not re.fullmatch(r"[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?", name):
        raise SystemExit("Use name=my-app (lowercase letters, digits and hyphens, starting with a letter).")
    if name.startswith("kube-") or name in {"default", "argocd", "hermes", "cluster-bootstrap", "cluster-gitops", "kube"}:
        raise SystemExit("Reserved app name")
    if not re.fullmatch(r"/[a-z0-9][a-z0-9_-]*", path):
        raise SystemExit("Use a single URL prefix such as path=/photos")
    if not re.fullmatch(r"[1-9][0-9]{3,4}", port) or not 1024 <= int(port) <= 65535:
        raise SystemExit("Use an unprivileged port from 1024 to 65535")


def render(dest, name, path, port):
    dest.mkdir(parents=True)
    # Do not publish editor files or ignored local credentials from the template directory.
    files = (".dockerignore", ".gitignore", "Dockerfile", "README.md", "site/index.html",
             ".github/initial.yaml", ".github/update.py", ".github/workflows/deploy.yml")
    for relative in files:
        target = dest / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text((TEMPLATE / relative).read_text().replace("__APP__", name)
                          .replace("__PATH__", path).replace("__PORT__", port))
    return (dest / ".github/initial.yaml").read_text()


def ensure_free(path, routes):
    for route in routes:
        for rule in route["spec"]["rules"]:
            for match in rule.get("matches", []):
                used = match.get("path", {}).get("value", "/").rstrip("/")
                if used and (used == path or used.startswith(path + "/") or path.startswith(used + "/")):
                    raise SystemExit(f"Route already in use: {used}")


def credentials():
    # Match playbooks/private-registry.yml without executing shell from .env.
    values = {}
    for line in (ROOT / ".env").read_text().splitlines():
        match = re.match(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)", line)
        if match:
            values[match[1].upper()] = match[2].strip().strip("\"'")
    if not (values.get("GHCR_PULL_TOKEN") or values.get("GITHUB_TOKEN")):
        raise SystemExit("Provide GHCR_PULL_TOKEN in the controller .env")
    if not values.get("GHCR_PULL_TOKEN"):
        print("Warning: Ansible will store the fallback GITHUB_TOKEN in ghcr-pull. Prefer GHCR_PULL_TOKEN.")
    env = os.environ.copy()
    if values.get("GITHUB_TOKEN"):
        env.setdefault("GH_TOKEN", values["GITHUB_TOKEN"])
    return env


def preflight(name, path, dest, manifest, gh, tmp):
    if dest.exists() or dest.is_symlink():
        raise SystemExit(f"Already exists: {dest}")
    if name in yaml.safe_load(INVENTORY.read_text())["gitops_registry_namespaces"]:
        raise SystemExit("Name already registered in the inventory")
    if gh("api", "user", "--jq", ".login") != "daniss":
        raise SystemExit("Expected GitHub account daniss")
    if gh("api", f"repos/{GITOPS}", "--jq", ".permissions.admin") != "true":
        raise SystemExit("GitOps admin access required to register a deploy key")
    repos = gh("api", "--paginate", "user/repos?affiliation=owner&per_page=100", "--jq", ".[].name")
    if name in repos.lower().splitlines():
        raise SystemExit(f"GitHub repository daniss/{name} already exists")
    packages = gh("api", "--paginate", "user/packages?package_type=container&per_page=100", "--jq", ".[].name")
    if name in packages.lower().splitlines():
        raise SystemExit(f"Container ghcr.io/daniss/{name} already exists")
    run("git", "var", "GIT_AUTHOR_IDENT")
    run("git", "clone", "-q", "--depth=1", "--branch=main", f"git@github.com:{GITOPS}.git", tmp / "gitops")
    apps = tmp / "gitops/apps"
    if not apps.is_dir() or apps.is_symlink() or (apps / name).exists() or (apps / name).is_symlink():
        raise SystemExit("GitOps app already exists")
    for file in apps.rglob("*"):
        if file.suffix in (".yml", ".yaml") and not file.is_symlink() and file.is_file():
            ensure_free(path, [r for r in yaml.safe_load_all(file.read_text()) if r and r.get("kind") == "HTTPRoute"])
    if kube("get", "namespace", name, "--ignore-not-found", "-o", "name"):
        raise SystemExit("Namespace already exists")
    if kube("-n", "argocd", "get", "applications.argoproj.io", name, "--ignore-not-found", "-o", "name"):
        raise SystemExit("Application already exists")
    kube("-n", "argocd", "get", "applicationset", "cluster-apps")
    kube("-n", "kube-system", "get", "gateway.gateway.networking.k8s.io", "traefik-gateway")
    ensure_free(path, json.loads(kube("get", "httproutes.gateway.networking.k8s.io", "-A", "-o", "json"))["items"])
    run(*KUBE, "-n", "default", "create", "--dry-run=server", "-f", "-", data=manifest.replace("INITIAL_SHA", "0"*40))


def register(name):
    original = INVENTORY.read_text()
    before = yaml.safe_load(original)
    updated = original.rstrip() + f"\n  - {name}\n"
    before["gitops_registry_namespaces"].append(name)
    if yaml.safe_load(updated) != before:
        raise SystemExit("Inventory format changed. Add the namespace manually.")
    INVENTORY.write_text(updated)
    print(f"Review and commit the namespace added to {INVENTORY.relative_to(ROOT)}.")


def create(name, path, port, dest, gh, tmp):
    repo = f"daniss/{name}"
    key = tmp / "deploy"
    run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", repo, "-f", key)
    render(dest, name, path, port)

    def git(*args):
        return run("git", *args, cwd=dest)

    git("init", "-q", "-b", "main")
    git("add", ".")
    git("commit", "-qm", f"Start {name}")
    git("remote", "add", "origin", f"git@github.com:{repo}.git")
    print(f"Creating private repository https://github.com/{repo}")
    gh("repo", "create", repo, "--private")
    gh("secret", "set", "GITOPS_DEPLOY_KEY", "--repo", repo, data=key.read_text())
    gh("api", f"repos/{GITOPS}/keys", "--method", "POST", "-f", f"title={repo} Actions",
       "-f", f"key={key.with_suffix('.pub').read_text().strip()}", "-F", "read_only=false", "--silent")
    print("Preparing namespace and ghcr-pull")
    subprocess.run(["ansible-playbook", "playbooks/private-registry.yml", "-e", f"registry_namespace={name}"],
                   cwd=ROOT, check=True)
    kube("-n", name, "get", "secret", "ghcr-pull", "-o", "name")
    register(name)
    print(f"Pushing {dest} to main")
    git("push", "-u", "origin", "main")


def verify(name, dest, gh, url):
    sha = run("git", "rev-parse", "HEAD", cwd=dest)
    repo = f"daniss/{name}"
    print(f"Waiting for https://github.com/{repo}/actions at {sha}")
    deadline = time.monotonic() + 900
    while time.monotonic() < deadline:
        runs = json.loads(gh("api", f"repos/{repo}/actions/runs?event=push&head_sha={sha}",
                             "--jq", '[.workflow_runs[] | select(.path == ".github/workflows/deploy.yml")]'))
        if runs and runs[0]["status"] == "completed":
            if runs[0]["conclusion"] != "success":
                raise SystemExit("Check workflow: " + runs[0]["html_url"])
            break
        time.sleep(8)
    else:
        raise SystemExit("Timed out waiting for GitHub Actions")
    print("Waiting for Argo CD and the private route")
    kube("-n", "argocd", "annotate", "applicationset", "cluster-apps",
         "argocd.argoproj.io/application-set-refresh=true", "--overwrite")
    for _ in range(60):
        status = kube("-n", "argocd", "get", "applications.argoproj.io", name, "--ignore-not-found",
                      "-o", "jsonpath={.status.sync.status}/{.status.health.status}")
        if status == "Synced/Healthy":
            image = kube("-n", name, "get", "deployment", name,
                         "-o", "jsonpath={.spec.template.spec.containers[0].image}")
            if image == f"ghcr.io/{repo}:{sha}":
                kube("-n", name, "rollout", "status", f"deployment/{name}", "--timeout=90s")
                try:
                    page = run("curl", "-fsS", "--max-time", "10", url)
                except subprocess.CalledProcessError:
                    page = ""  # The route may not be programmed yet.
                if f"<title>{name}</title>" in page:
                    print(f"Verified {image} at {url}")
                    return
        time.sleep(6)
    raise SystemExit("Timed out waiting for the expected SHA and starter page. Check Argo CD and the HTTPRoute.")


def main(action):
    name = os.getenv("name", "")
    path = os.getenv("path") or "/" + name
    port = os.getenv("port") or "8080"
    validate(name, path, port)
    dest = ROOT.parent / "apps" / name
    hosts = yaml.safe_load((ROOT / "inventories/cluster/hosts.yml").read_text())
    server = next(iter(hosts["k3s_cluster"]["children"]["server"]["hosts"].values()))
    url = "https://" + server["tailscale_dns_name"] + path + "/"
    print(f"daniss/{name} → {dest} → apps/{name} → {url} (port {port})")
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        manifest = render(tmp / "preview", name, path, port)
        if action == "plan-app":
            print(manifest)
            return
        env = credentials()

        def gh(*args, data=None):
            return run("gh", *args, data=data, env=env)

        if action in ("check-app", "new-app"):
            preflight(name, path, dest, manifest, gh, tmp)
            print("Preflight passed")
            if action == "check-app":
                return
            create(name, path, port, dest, gh, tmp)
        verify(name, dest, gh, url)


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)
    try:
        main(sys.argv[1])
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"{exc.cmd[0]} failed (exit {exc.returncode}). See infrastructure/apps/README.md for recovery.")
