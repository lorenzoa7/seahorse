"""The studio: the place where the film is drawn, apart from the bot.

Drawing needs heavy packages that nothing else in Seahorse uses, once a year. They live in a Python environment of
their own, made the first time, so the install and the updates of Seahorse stay small, and a film that takes all
the memory cannot stop the bot.
"""
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .. import config, llm

log = logging.getLogger(__name__)
# Runs this module of Seahorse with the packages of the studio first: the ones of the bot can be of other versions.
START = "import runpy, sys; sys.path.append(sys.argv.pop(1)); runpy.run_module('seahorse.year.render', run_name='__main__', alter_sys=True)"
PLACE = config.HOME / "studio"
PACKAGES = ("skia-python==144.1", "uharfbuzz==0.57.0", "numpy==2.5.5", "scipy==1.18.1", "imageio-ffmpeg==0.6.0")
LIBRARIES = "apt-get update -qq && apt-get install -y -qq libegl1 libgl1 libexpat1"  # what Skia needs on a server


class Closed(Exception):
    """The studio cannot work on this machine, or a film failed. The text says why."""


def _python() -> str:
    own = os.environ.get("SEAHORSE_STUDIO_PYTHON")  # for work on Seahorse itself
    return own or str(PLACE / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))


def _call(command: list[str], timeout: int, **more) -> str:
    try:
        done = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, **more)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise Closed(f"{Path(command[0]).name}: {type(error).__name__}") from None
    if done.returncode:
        lines = [line for line in done.stderr.splitlines() if line.strip()]
        raise Closed((lines or ["it stopped with no message, maybe with no memory left"])[-1][:200])
    return done.stdout


def run(*arguments: str, timeout: int = 600) -> str:
    """`seahorse.year.render` in the studio, with low priority: the bot goes first."""
    slow = ["nice", "-n", "15"] if shutil.which("nice") else []
    return _call([*slow, _python(), "-c", START, str(config.CODE.parent), *arguments], timeout,
                 env=llm.safe_env(set()) | {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1", "PYTHONPATH": ""}, cwd=tempfile.gettempdir())


def _works() -> bool:
    try:
        return "ready" in run("--ready", timeout=120)
    except Closed as error:
        log.info("studio: %s", error)
        return False


def prepare() -> None:
    """Makes the studio when it is not there. Raises `Closed` when it cannot."""
    if _works():
        return
    if not os.environ.get("SEAHORSE_STUDIO_PYTHON"):
        uv = shutil.which("uv") or str(Path.home() / ".local/bin/uv")
        shutil.rmtree(PLACE, ignore_errors=True)
        _call([uv, "venv", "--quiet", "--python", "3.12", str(PLACE)], 600, env=llm.safe_env(set()))
        _call([uv, "pip", "install", "--quiet", "--no-cache", "--only-binary", ":all:", "--python", _python(), *PACKAGES], 1800, env=llm.safe_env(set()))
    if not _works() and sys.platform.startswith("linux") and shutil.which("apt-get"):
        root = [] if os.geteuid() == 0 else ["sudo", "-n"]
        _call([*root, "sh", "-c", LIBRARIES], 900, env=llm.safe_env(set()) | {"DEBIAN_FRONTEND": "noninteractive"})
    run("--ready", timeout=120)


def _with(script: dict, *arguments: str, timeout: int) -> str:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder, "script.json")
        path.write_text(json.dumps(script), encoding="utf-8")
        return run(*(str(path) if a == "script" else a for a in arguments), timeout=timeout)


def tried(script: dict) -> list[str]:
    """What only a drawing shows: a film too long, letters too small, letters that the font does not have."""
    return json.loads(_with(script, "--try", "script", timeout=600).strip().splitlines()[-1])


def film(script: dict, out: Path) -> Path:
    """Draws the film. On a small server it takes some minutes."""
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(f"part-{out.name}")
    _with(script, "script", str(part), timeout=3 * 3600)
    part.replace(out)
    return out
