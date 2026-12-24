"""Seed once. Preserve GitOps edits and refuse to revive a removed app."""
import os
from pathlib import Path
import re

directory = Path("gitops/apps/__APP__")
manifest = directory / "manifest.yaml"
if directory.is_symlink() or directory.parent.is_symlink() or manifest.is_symlink():
    raise SystemExit("Unexpected symlink in GitOps path")
if not directory.exists() and os.environ["FIRST_PUSH"] == "true":
    directory.mkdir(parents=True)
    manifest.write_text(Path(".github/initial.yaml").read_text().replace("INITIAL_SHA", os.environ["GITHUB_SHA"]))
else:
    text, count = re.subn(
        r"(?m)^([ \t]*image:[ \t]*)ghcr\.io/daniss/__APP__:[a-f0-9]{40}$",
        lambda m: m[1] + os.environ["IMAGE"], manifest.read_text()
    )
    if count != 1:
        raise SystemExit(f"Expected exactly one __APP__ image, found {count}")
    manifest.write_text(text)
