from __future__ import annotations

import io
import json
import os
import shlex
import subprocess  # ruff: ignore[suspicious-subprocess-import]
from typing import TYPE_CHECKING

import pytest

import readonly_bash

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


@pytest.mark.parametrize(
    "command",
    [
        "ls -la",
        "git "
        + " ".join(readonly_bash.GIT_PREFIX)
        + " log --no-show-signature --no-ext-diff --no-textconv"
        " --submodule=short --oneline | head -5",
        "grep -rn foo . && wc -l x",
        'find . -name "*.md"',
        "sort x",
        "git " + " ".join(readonly_bash.GIT_PREFIX) + " grep foo",
        "rg --no-config -n foo .",
        "date",
        'echo "a;b"',
        "systemctl --no-pager status sshd",
        "",
    ],
)
def test_allows_read_only_commands(command: str) -> None:
    assert readonly_bash.check(command) is None


@pytest.mark.parametrize(
    "command",
    [
        "rm -rf /",
        "cat a > b",
        "ls; rm x",
        "echo $(id)",
        "echo `id`",
        "find . -name x -delete",
        "git push",
        "git -c core.pager=x log",
        "git diff --output=x",
        "git grep -Osh foo",
        "sort -o f x",
        "date -s now",
        "file -C x",
        "FOO=1 ls",
        "/bin/rm x",
        "ls &",
        "cat <(ls)",
        "python3 -c 1",
        "sed -i s/a/b/ f",
        'awk "BEGIN{system(1)}"',
        "cat x | tee y",
        "ls\nrm x",
        "ls | | wc",
        "'unterminated",
        "echo foo#bar; rm target",
        "printf %s abc#def | sh",
        "printf -v PATH /tmp",
        "printf %n PATH && ls",
        "rg pattern .",
        "uniq input output",
        "rg --pre=sh pattern .",
        "rg --pre sh pattern .",
        "fd -x sh",
        "ast-grep run --rewrite x --update-all .",
        "ugrep --filter=sh pattern .",
        "sort -uo out",
        "sort --outp=out",
        "sort -oout input",
        "tree -oout",
        "date --set=now",
        "date --iso-8601 --set=now",
        "date -I --set=now",
        "date 110812002026",
        "ip link delete dummy0",
        "ifconfig lo down",
        "ss -K",
        "git -ccore.pager=sh log",
        "git --config-env=core.pager=PAGER log",
        "git diff",
        "git show HEAD",
        "git status",
        "find . ${EXTRA}",
        "sort *",
        "find . -- -delete",
    ],
)
def test_blocks_anything_that_can_write_or_chain(command: str) -> None:
    assert readonly_bash.check(command) is not None


def test_one_bad_segment_blocks_the_whole_pipeline() -> None:
    assert readonly_bash.check("ls | cat | rm x") is not None


@pytest.fixture
def run_hook(monkeypatch: pytest.MonkeyPatch) -> Callable[[str], int]:
    def run(stdin: str) -> int:
        monkeypatch.setattr("sys.stdin", io.StringIO(stdin))
        return readonly_bash.main()

    return run


def test_hook_exit_codes(
    run_hook: Callable[[str], int], capsys: pytest.CaptureFixture[str]
) -> None:
    allowed = json.dumps({"tool_name": "Bash", "tool_input": {"command": "ls"}})
    blocked = json.dumps({"tool_name": "Bash", "tool_input": {"command": "rm x"}})
    assert run_hook(allowed) == 0
    assert run_hook(blocked) == 2
    assert "not on the read-only list" in capsys.readouterr().err


def test_hook_ignores_other_tools(run_hook: Callable[[str], int]) -> None:
    assert run_hook(json.dumps({"tool_name": "Read", "tool_input": {}})) == 0


def test_hook_fails_closed_on_garbage(run_hook: Callable[[str], int]) -> None:
    assert run_hook("{not json") == 2


@pytest.mark.parametrize(
    "event",
    [
        [],
        None,
        {},
        {"tool_name": None},
        {"tool_name": "Bash"},
        {"tool_name": "Bash", "tool_input": {"command": []}},
    ],
)
def test_hook_refuses_malformed_events(run_hook: Callable[[str], int], event: object) -> None:
    assert run_hook(json.dumps(event)) == 2


@pytest.mark.parametrize(
    "command",
    [
        "rg --no-config --pre=sh pattern .",
        "rg --no-config --pre sh pattern .",
        "rg --no-config --search-zip pattern .",
        "find . -name '*.md' -exec sh -c evil +",
        "systemctl --no-pager restart sshd",
        "systemctl --no-pager status --helpful",
    ],
)
def test_safe_prefix_does_not_allow_unsafe_options(command: str) -> None:
    assert readonly_bash.check(command) is not None


@pytest.mark.parametrize(
    "command",
    [
        "log --no-show-signature --no-ext-diff --no-textconv --submodule=short --oneline",
        "show --no-show-signature --no-ext-diff --no-textconv --submodule=short HEAD",
        "diff --no-ext-diff --no-textconv --submodule=short --cached",
        "diff --no-ext-diff --no-textconv --submodule=short --cached -U5",
        "diff --no-ext-diff --no-textconv --submodule=short --cached --unified=5",
    ],
)
def test_safe_git_history_queries(command: str) -> None:
    assert readonly_bash.check("git " + " ".join(readonly_bash.GIT_PREFIX) + " " + command) is None


@pytest.mark.parametrize(
    "command",
    [
        "log --no-show-signature --no-ext-diff --no-textconv --submodule=short --format=%G?",
        "show --no-show-signature --no-ext-diff --no-textconv --submodule=short --pretty=custom",
        "diff --no-ext-diff --no-textconv --submodule=short",
        "status --short",
        "blame file",
        "describe --dirty",
        "show -- --no-show-signature --no-ext-diff --no-textconv --submodule=short",
        "log --grep --no-show-signature --no-ext-diff --no-textconv --submodule=short",
        "diff --no-ext-diff --no-textconv --submodule=short --cached -U --output=/tmp/target",
        "diff --no-ext-diff --no-textconv --submodule=short --cached"
        " --unified --output=/tmp/target",
    ],
)
def test_safe_git_prefix_does_not_allow_implicit_helpers(command: str) -> None:
    assert (
        readonly_bash.check("git " + " ".join(readonly_bash.GIT_PREFIX) + " " + command) is not None
    )


def run_git(repository: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
    # ruff: ignore[subprocess-without-shell-equals-true, start-process-with-partial-path]
    return subprocess.run(
        ["git", *args],
        cwd=repository,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )


def test_git_queries_disable_configured_helpers(tmp_path: Path) -> None:
    run_git(tmp_path, "init", "-q")
    file = tmp_path / "sample.txt"
    file.write_text("before\n", encoding="utf-8")
    (tmp_path / ".gitattributes").write_text(
        "*.txt filter=sentinel diff=sentinel\n", encoding="utf-8"
    )
    run_git(tmp_path, "add", ".")
    run_git(
        tmp_path,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "-c",
        "commit.gpgSign=false",
        "-c",
        "core.hooksPath=/dev/null",
        "commit",
        "-qm",
        "initial",
    )
    file.write_text("staged\n", encoding="utf-8")
    run_git(tmp_path, "add", ".")
    file.write_text("working-tree\n", encoding="utf-8")
    marker = tmp_path / "helper-ran"
    helper = tmp_path / "helper"
    helper.write_text("#!/bin/sh\ntouch " + shlex.quote(str(marker)) + "\ncat\n", encoding="utf-8")
    helper.chmod(0o700)
    for key in (
        "core.fsmonitor",
        "core.pager",
        "diff.external",
        "diff.sentinel.textconv",
        "filter.sentinel.clean",
        "filter.sentinel.smudge",
        "gpg.program",
    ):
        run_git(tmp_path, "config", key, str(helper))
    run_git(tmp_path, "config", "format.pretty", "format:%G?")
    run_git(tmp_path, "config", "log.showSignature", "true")
    # Prove the configured sentinel is reachable through an ordinary command.
    run_git(tmp_path, "diff", "--cached")
    assert marker.exists()
    marker.unlink()
    disabled = ["--no-ext-diff", "--no-textconv", "--submodule=short"]
    for args in (
        ["log", "--no-show-signature", *disabled],
        ["show", "--no-show-signature", *disabled, "HEAD"],
        ["diff", *disabled, "--cached"],
    ):
        words = [*readonly_bash.GIT_PREFIX, *args]
        assert readonly_bash.check(shlex.join(["git", *words])) is None
        run_git(tmp_path, *words)
        assert not marker.exists(), args
