"""Installer canaries must start in a private profile and survive redirected launchers."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "desktop_qt" / "tools"
sys.path.insert(0, str(TOOLS))
import test_installer as installer  # noqa: E402


@pytest.fixture
def python_dir(tmp_path):
    # Use the authorized test runtime without copying its installed packages.
    source = tmp_path / "python-source"
    source.mkdir()
    base = Path(sys.base_prefix)
    tag = f"{sys.version_info.major}{sys.version_info.minor}"
    for name in ("pythonw.exe", f"python{tag}.dll", "vcruntime140.dll"):
        shutil.copy2(base / name, source / name)
    (source / f"python{tag}._pth").write_text(
        "\n".join((".", str(base / "Lib"), str(base / "DLLs"))) + "\n", encoding="utf-8")
    return source


@pytest.fixture
def private_env(tmp_path):
    local, roaming = tmp_path / "local", tmp_path / "roaming"
    local.mkdir()
    roaming.mkdir()
    return dict(os.environ, LOCALAPPDATA=str(local), APPDATA=str(roaming), TEMP=str(tmp_path), TMP=str(tmp_path))


def test_sleepers_survive_powershell_pipes_and_close_with_their_owner(python_dir, tmp_path):
    helper = tmp_path / "helper.py"
    helper.write_text('''import os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import test_installer as test
target, local = Path(sys.argv[3]), Path(sys.argv[4])
local.mkdir()
env = dict(os.environ, LOCALAPPDATA=str(local), APPDATA=str(local/'roaming'), TEMP=str(local), TMP=str(local))
test.SLEEPER_CODE = ("import os; assert os.environ['USERPROFILE'] == " + repr(str(local/'profile')) + "\\n" + test.SLEEPER_CODE)
child = test.sleeper(Path(sys.argv[2]), target, env)
try:
    assert child.poll() is None
    assert (target/'sleeper.ready').read_text() == str(child.pid)
    child.stdin.close()
    assert child.wait(10) == 0
    print('PRIVATE_SLEEPER_OK', flush=True)
finally:
    if child.poll() is None:
        child.kill()
        child.wait(10)
    child.stdin.close()
''', encoding="utf-8", newline="")
    launcher = tmp_path / "launch.ps1"
    launcher.write_text('''param($Python, $Script, $Tools, $Source, $Target, $Local)
& $Python -X utf8 $Script $Tools $Source $Target $Local
exit $LASTEXITCODE
''', encoding="utf-8", newline="")
    result = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-File", str(launcher),
                             sys.executable, str(helper), str(TOOLS), str(python_dir),
                             str(tmp_path / "worker"), str(tmp_path / "profile-local")],
                            capture_output=True, text=True, encoding="utf-8", timeout=30,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "PRIVATE_SLEEPER_OK" in result.stdout


@pytest.mark.parametrize("code", ["raise SystemExit(23)", """
import sys
from pathlib import Path
Path(sys.argv[1]).write_text('wrong-pid', encoding='ascii')
sys.stdin.buffer.read()
"""])
def test_failed_or_wrong_identity_canary_blocks_before_install(python_dir, private_env, tmp_path, monkeypatch, code):
    monkeypatch.setattr(installer, "SLEEPER_CODE", code)
    target = tmp_path / "worker"
    with pytest.raises(RuntimeError, match="Sleeper did not become ready"):
        installer.sleeper(python_dir, target, private_env)
    assert not installer.processes_from(target / "pythonw.exe")
