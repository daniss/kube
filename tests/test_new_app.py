import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import yaml

from scripts import new_app as app


class Onboarding(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.dest = self.tmp / "sample"
        manifest = app.render(self.dest, "sample", "/photos", "3000")
        self.resources = list(yaml.safe_load_all(manifest))
        self.workflow = yaml.safe_load((self.dest / ".github/workflows/deploy.yml").read_text())

    def test_inputs(self):
        app.validate("sample-2", "/photos", "3000")
        for values in [("../x", "/ok", "3000"), ("argocd", "/ok", "3000"),
                       ("a", "/", "3000"), ("a", "/a;echo", "3000"),
                       ("a", "/ok", "80"), ("a", "/ok", "65536")]:
            with self.assertRaises(SystemExit):
                app.validate(*values)

    def test_routing(self):
        deploy, service, route = self.resources
        pod = deploy["spec"]["template"]["spec"]
        self.assertEqual(pod["imagePullSecrets"], [{"name": "ghcr-pull"}])
        self.assertEqual(pod["containers"][0]["ports"][0]["containerPort"], 3000)
        self.assertEqual(service["spec"]["selector"], deploy["spec"]["selector"]["matchLabels"])
        rule = route["spec"]["rules"][0]
        self.assertEqual(rule["backendRefs"][0]["name"], service["metadata"]["name"])
        self.assertEqual(rule["filters"][0]["urlRewrite"]["path"]["replacePrefixMatch"], "/")
        app.ensure_free("/photos2", [route])
        with self.assertRaises(SystemExit):
            app.ensure_free("/photos", [route])

    def test_registration(self):
        inventory = self.tmp / "inventory"
        inventory.write_text("# preserve\ngitops_registry_namespaces:\n  - tidal\n")
        with patch.object(app, "INVENTORY", inventory), patch.object(app, "ROOT", self.tmp):
            app.register("sample")
        self.assertEqual(inventory.read_text(), "# preserve\ngitops_registry_namespaces:\n  - tidal\n  - sample\n")

    def test_workflow_scripts(self):
        for job in self.workflow["jobs"].values():
            for step in job["steps"]:
                if "run" in step:
                    subprocess.run(["bash", "-n"], input=step["run"], text=True, check=True)

    def test_first_and_subsequent_gitops_push(self):
        # Run the actual deployment shell against isolated local Git remotes.
        env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.org",
                   GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.org",
                   GIT_CONFIG_GLOBAL=os.devnull, GIT_ALLOW_PROTOCOL="file")
        def git(*args, cwd=self.dest):
            return app.run("git", *args, cwd=cwd, env=env)

        def init(directory, name):
            remote = self.tmp / (name + ".git")
            git("init", "--bare", "-q", "-b", "main", remote)
            git("init", "-q", "-b", "main", cwd=directory)
            git("remote", "add", "origin", remote, cwd=directory)
            git("add", ".", cwd=directory)
            git("commit", "--allow-empty", "-qm", "Initial", cwd=directory)
            git("push", "-q", "origin", "main", cwd=directory)
            return remote

        init(self.dest, "source")
        ops = self.dest / "gitops"
        ops.mkdir()
        remote = init(ops, "ops")
        script = self.workflow["jobs"]["deploy"]["steps"][-1]["run"]
        def publish(first):
            sha = git("rev-parse", "HEAD")
            env.update(GITHUB_SHA=sha, FIRST_PUSH=first, IMAGE="ghcr.io/daniss/sample:" + sha)
            subprocess.run(["bash", "-eo", "pipefail", "-c", script], cwd=self.dest,
                           env=env, check=True, stdout=subprocess.PIPE)
            return sha

        first = publish("true")
        manifest = ops / "apps/sample/manifest.yaml"
        self.assertIn(first, manifest.read_text())
        manifest.write_text(manifest.read_text().replace("replicas: 1", "replicas: 2"))
        git("commit", "-qam", "Scale", cwd=ops)
        git("commit", "--allow-empty", "-qm", "Change")
        git("push", "-q", "origin", "main")
        second = publish("false")
        text = git("show", "main:apps/sample/manifest.yaml", cwd=remote)
        self.assertIn(second, text)
        self.assertNotIn(first, text)
        self.assertIn("replicas: 2", text)
        manifest.parent.rename(ops / "archived")
        result = subprocess.run(["python3", ".github/update.py"], env=env,
                                cwd=self.dest, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(manifest.exists())
