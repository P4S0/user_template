"""Proste testy dla scripts/check.py (uruchom: pytest)."""

import importlib.util
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "check.py"

spec = importlib.util.spec_from_file_location("check", SCRIPT)
check = importlib.util.module_from_spec(spec)
sys.modules["check"] = check
spec.loader.exec_module(check)


def test_build_steps_check_mode():
    steps = {s.name: s.cmd for s in check.build_steps(fix=False)}
    assert "--check" in steps["ruff format"]
    assert "--fix" not in steps["ruff check"]
    assert "-check" in steps["terraform fmt"]


def test_build_steps_fix_mode():
    steps = {s.name: s.cmd for s in check.build_steps(fix=True)}
    assert "--fix" in steps["ruff check"]
    assert "--check" not in steps["ruff format"]
    assert "-check" not in steps["terraform fmt"]


def test_run_skips_missing_tool(capsys):
    step = check.Step("fake", "ruff", ["x"], "narzedzie-ktorego-nie-ma-xyz")
    assert check.run(step) is True
    assert "SKIP" in capsys.readouterr().out


def test_build_steps_adds_validate_when_initialized(monkeypatch, tmp_path):
    (tmp_path / ".terraform").mkdir()
    monkeypatch.setattr(check, "ROOT", tmp_path)
    names = [s.name for s in check.build_steps(fix=False)]
    assert "terraform validate" in names


def test_build_steps_no_validate_without_init(monkeypatch, tmp_path):
    monkeypatch.setattr(check, "ROOT", tmp_path)
    names = [s.name for s in check.build_steps(fix=False)]
    assert "terraform validate" not in names


def _fake_run(returncode, stdout="", stderr=""):
    def fake(*args, **kwargs):
        return subprocess.CompletedProcess(args, returncode, stdout, stderr)

    return fake


def test_run_success(monkeypatch, capsys):
    monkeypatch.setattr(check.shutil, "which", lambda _: "/usr/bin/tool")
    monkeypatch.setattr(check.subprocess, "run", _fake_run(0))
    assert check.run(check.Step("ok-step", "ruff", ["x"], "x")) is True
    assert "OK" in capsys.readouterr().out


def test_run_failure_prints_output(monkeypatch, capsys):
    monkeypatch.setattr(check.shutil, "which", lambda _: "/usr/bin/tool")
    monkeypatch.setattr(check.subprocess, "run", _fake_run(1, "out-text", "err-text"))
    assert check.run(check.Step("bad-step", "ruff", ["x"], "x")) is False
    out = capsys.readouterr().out
    assert "FAIL" in out
    assert "out-text" in out
    assert "err-text" in out


def test_main_all_ok(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["check.py"])
    monkeypatch.setattr(check, "run", lambda step: True)
    assert check.main() == 0
    assert "Wszystko OK" in capsys.readouterr().out


def test_main_reports_failures(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["check.py"])
    monkeypatch.setattr(check, "run", lambda step: step.group != "ruff")
    assert check.main() == 1
    assert "Niepowodzenia" in capsys.readouterr().out


def test_main_skip_group(monkeypatch):
    seen = []
    monkeypatch.setattr(sys, "argv", ["check.py", "--skip", "terraform"])
    monkeypatch.setattr(check, "run", lambda step: seen.append(step.group) or True)
    assert check.main() == 0
    assert seen
    assert "terraform" not in seen


def test_help_exits_zero():
    result = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "--fix" in result.stdout
