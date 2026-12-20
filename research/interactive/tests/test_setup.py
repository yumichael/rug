"""Exercise research/interactive/setup.sh against temporary directories."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

SETUP_SCRIPT = Path(__file__).resolve().parents[1] / "setup.sh"

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="POSIX shell setup script")


@dataclass(frozen=True)
class SetupFixture:
    base: Path
    project: Path
    bin_dir: Path
    log: Path

    def run(self, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ)
        env["PATH"] = f"{self.bin_dir}:{env.get('PATH', '')}"
        env["SETUP_LOG"] = str(self.log)
        env["VIRTUAL_ENV"] = "stale"
        env.pop("UV_PROJECT_ENVIRONMENT", None)
        if extra_env:
            env.update(extra_env)
        return subprocess.run(
            [str(self.project / "setup.sh")],
            cwd=self.project,
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )

    def calls(self) -> list[list[str]]:
        if not self.log.exists():
            return []
        content = self.log.read_text(encoding="utf-8").strip()
        return [line.split("\t") for line in content.splitlines()] if content else []


@pytest.fixture
def setup_fixture(tmp_path: Path) -> SetupFixture:
    base = tmp_path.resolve()
    repo = base / "repo"
    project = repo / "research/interactive"
    bin_dir = base / "bin"
    log = base / "calls.tsv"
    project.mkdir(parents=True)
    bin_dir.mkdir()
    shutil.copy2(SETUP_SCRIPT, project / "setup.sh")
    uv_stub = bin_dir / "uv"
    uv_stub.write_text(
        """#!/bin/sh
{
    printf '%s\\t%s' "${UV_PROJECT_ENVIRONMENT-unset}" "${VIRTUAL_ENV-unset}"
    printf '\\t%s' "$@"
    printf '\\n'
} >> "$SETUP_LOG"
""",
        encoding="utf-8",
    )
    uv_stub.chmod(0o755)
    return SetupFixture(base=base, project=project, bin_dir=bin_dir, log=log)


EXPECTED_KERNEL_CMD = [
    "run",
    "--no-sync",
    "python",
    "-m",
    "ipykernel",
    "install",
    "--user",
    "--name",
    "rug-research",
    "--display-name",
    "Rug research",
]


def test_local_setup_when_unset(setup_fixture: SetupFixture) -> None:
    result = setup_fixture.run()
    assert result.returncode == 0, result.stderr
    calls = setup_fixture.calls()
    assert [call[2:] for call in calls] == [["sync", "--locked"], EXPECTED_KERNEL_CMD]
    assert all(call[:2] == ["unset", "unset"] for call in calls)
    assert not (setup_fixture.project / ".venv").is_symlink()


def test_explicit_external_env_creates_symlink(setup_fixture: SetupFixture) -> None:
    external = setup_fixture.base / "venvs/rug-research"
    result = setup_fixture.run({"UV_PROJECT_ENVIRONMENT": str(external)})
    assert result.returncode == 0, result.stderr
    calls = setup_fixture.calls()
    assert [call[2:] for call in calls] == [["sync", "--locked"], EXPECTED_KERNEL_CMD]
    assert all(call[:2] == [str(external), "unset"] for call in calls)
    assert os.readlink(setup_fixture.project / ".venv") == str(external)


def test_infers_external_env_from_existing_symlink(setup_fixture: SetupFixture) -> None:
    external = setup_fixture.base / "venvs/rug-research"
    external.mkdir(parents=True)
    (setup_fixture.project / ".venv").symlink_to(external)

    result = setup_fixture.run()
    assert result.returncode == 0, result.stderr
    calls = setup_fixture.calls()
    assert [call[2:] for call in calls] == [["sync", "--locked"], EXPECTED_KERNEL_CMD]
    assert all(call[:2] == [str(external), "unset"] for call in calls)
    assert os.readlink(setup_fixture.project / ".venv") == str(external)


def test_infers_external_env_when_target_dir_is_missing_inside_existing_parent(setup_fixture: SetupFixture) -> None:
    parent = setup_fixture.base / "venvs"
    parent.mkdir()
    external = parent / "rug-research"
    (setup_fixture.project / ".venv").symlink_to(external)

    result = setup_fixture.run()
    assert result.returncode == 0, result.stderr
    assert all(call[:2] == [str(external), "unset"] for call in setup_fixture.calls())


def test_infers_and_matches_through_non_canonical_parent_symlink(setup_fixture: SetupFixture) -> None:
    real_parent = setup_fixture.base / "real-venvs"
    alias_parent = setup_fixture.base / "alias-venvs"
    real_env = real_parent / "rug-research"
    real_env.mkdir(parents=True)
    alias_parent.symlink_to(real_parent)
    (setup_fixture.project / ".venv").symlink_to(f"{alias_parent / 'rug-research'}/")

    inferred = setup_fixture.run()
    assert inferred.returncode == 0, inferred.stderr
    explicit = setup_fixture.run({"UV_PROJECT_ENVIRONMENT": str(real_env)})
    assert explicit.returncode == 0, explicit.stderr
    calls = setup_fixture.calls()
    assert len(calls) == 4
    assert all(call[:2] == [str(real_env), "unset"] for call in calls)


def test_default_venv_env_var_uses_local_or_inferred(setup_fixture: SetupFixture) -> None:
    local_venv = setup_fixture.project / ".venv"
    local_venv.mkdir()
    local_run = setup_fixture.run({"UV_PROJECT_ENVIRONMENT": str(local_venv)})
    assert local_run.returncode == 0, local_run.stderr
    assert all(call[:2] == ["unset", "unset"] for call in setup_fixture.calls())

    local_venv.rmdir()
    external = setup_fixture.base / "venvs/rug-research"
    external.mkdir(parents=True)
    local_venv.symlink_to(external)
    symlink_run = setup_fixture.run({"UV_PROJECT_ENVIRONMENT": ".venv"})
    assert symlink_run.returncode == 0, symlink_run.stderr
    assert all(call[:2] == [str(external), "unset"] for call in setup_fixture.calls()[2:])


def test_refuses_to_replace_symlink_pointing_elsewhere(setup_fixture: SetupFixture) -> None:
    first = setup_fixture.base / "venvs/first"
    second = setup_fixture.base / "venvs/second"
    first.mkdir(parents=True)
    (setup_fixture.project / ".venv").symlink_to(first)

    result = setup_fixture.run({"UV_PROJECT_ENVIRONMENT": str(second)})
    assert result.returncode == 1
    assert "different virtual environment" in result.stderr
    assert os.readlink(setup_fixture.project / ".venv") == str(first)
    assert setup_fixture.calls() == []


def test_refuses_when_local_venv_directory_exists(setup_fixture: SetupFixture) -> None:
    local_venv = setup_fixture.project / ".venv"
    local_venv.mkdir()
    external = setup_fixture.base / "venvs/rug-research"

    result = setup_fixture.run({"UV_PROJECT_ENVIRONMENT": str(external)})
    assert result.returncode == 1
    assert "not a symbolic link" in result.stderr
    assert local_venv.is_dir() and not local_venv.is_symlink()
    assert setup_fixture.calls() == []
    assert not external.parent.exists()


@pytest.mark.parametrize("with_repo_link", [False, True])
def test_rejects_explicit_chained_symlink(setup_fixture: SetupFixture, with_repo_link: bool) -> None:
    parent = setup_fixture.base / "venvs"
    real = setup_fixture.base / "real-env"
    parent.mkdir()
    real.mkdir()
    chained = parent / "rug-research"
    chained.symlink_to(real)
    if with_repo_link:
        (setup_fixture.project / ".venv").symlink_to(chained)

    result = setup_fixture.run({"UV_PROJECT_ENVIRONMENT": str(chained)})
    assert result.returncode == 1
    assert "external virtual environment is a symbolic link" in result.stderr
    assert setup_fixture.calls() == []


def test_rejects_reserved_relative_and_file_paths(setup_fixture: SetupFixture) -> None:
    repo = setup_fixture.project.parents[1]
    alias_base = setup_fixture.base / "base-alias"
    alias_base.symlink_to(setup_fixture.base)

    for bad_path in [
        "/",
        str(setup_fixture.project),
        f"{setup_fixture.project}/",
        str(alias_base / "repo/research/interactive"),
        str(repo),
        str(alias_base / "repo"),
        str(setup_fixture.project / ".venv/nested"),
        str(alias_base / "repo/research/interactive/.venv/nested/deeper"),
        f"{setup_fixture.base}/venvs/..",
    ]:
        result = setup_fixture.run({"UV_PROJECT_ENVIRONMENT": bad_path})
        assert result.returncode == 1, f"expected failure for {bad_path}"
        assert "dedicated external directory" in result.stderr
        assert not (setup_fixture.project / ".venv").exists()

    relative = setup_fixture.run({"UV_PROJECT_ENVIRONMENT": "relative/venv"})
    assert relative.returncode == 1
    assert "absolute path" in relative.stderr

    regular_file = setup_fixture.base / "not-a-dir"
    regular_file.write_text("file\n", encoding="utf-8")
    file_result = setup_fixture.run({"UV_PROJECT_ENVIRONMENT": str(regular_file)})
    assert file_result.returncode == 1
    assert "directory path" in file_result.stderr
    assert setup_fixture.calls() == []


@pytest.mark.parametrize("case", ["relative", "missing_parent", "chained", "self_referencing", "repo_root"])
def test_rejects_uninferable_symlinks(setup_fixture: SetupFixture, case: str) -> None:
    link = setup_fixture.project / ".venv"
    if case == "relative":
        link.symlink_to("../external-venv")
    elif case == "missing_parent":
        link.symlink_to(setup_fixture.base / "missing/rug-research")
    elif case == "chained":
        parent = setup_fixture.base / "venvs"
        real = setup_fixture.base / "real-env"
        parent.mkdir()
        real.mkdir()
        chained = parent / "rug-research"
        chained.symlink_to(real)
        link.symlink_to(chained)
    elif case == "self_referencing":
        link.symlink_to(link)
    else:
        link.symlink_to(setup_fixture.project.parents[1])

    result = setup_fixture.run()
    assert result.returncode == 1
    assert "could not infer UV_PROJECT_ENVIRONMENT" in result.stderr
    assert setup_fixture.calls() == []
