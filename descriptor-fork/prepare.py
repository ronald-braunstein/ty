"""Apply the pinned descriptor patch and set the wheel metadata."""

import argparse
import subprocess
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RELEASE = tomllib.loads((HERE / "release.toml").read_text())


def git(directory: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(directory), *args], text=True
    ).strip()


def replace_once(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        raise ValueError(f"Expected one occurrence of {old!r} in upstream metadata")
    return source.replace(old, new, 1)


def prepare(source_url: str) -> None:
    upstream_version = RELEASE["upstream_version"]
    version = RELEASE["version"]
    git(ROOT, "merge-base", "--is-ancestor", RELEASE["ty_commit"], "HEAD")
    if git(ROOT, "rev-parse", "HEAD:ruff") != RELEASE["ruff_commit"]:
        raise ValueError("Ruff submodule does not match the release manifest")

    git(ROOT, "submodule", "update", "--init", "--", "ruff")
    ruff = ROOT / "ruff"
    for patch in RELEASE["patches"]:
        git(ruff, "apply", "--index", str(HERE / patch))
    git(ruff, "diff", "--cached", "--check")

    project = ROOT / "pyproject.toml"
    contents = replace_once(
        project.read_text(),
        '[project]\nname = "ty"\n',
        f'[project]\nname = "{RELEASE["name"]}"\n',
    )
    contents = replace_once(
        contents, f'version = "{upstream_version}"', f'version = "{version}"'
    )
    contents = replace_once(
        contents,
        "[project.urls]\n",
        f'[project.urls]\n"Fork source" = "{source_url}"\n',
    )
    project.write_text(contents)

    dist = ROOT / "dist-workspace.toml"
    dist.write_text(
        replace_once(
            dist.read_text(),
            f'version = "{upstream_version}"',
            f'version = "{version}"',
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-url", required=True)
    prepare(parser.parse_args().source_url)
