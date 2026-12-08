import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

FIXTURE = ROOT / "examples" / "research-notes.memory"
SOURCE = ROOT / "examples" / "notes.json"
RELEASE = ROOT / "releases" / "team-practice" / "team-practice.memory"
RELEASES = ROOT / "releases"
RELEASE_SHA = "b6830dc54ad43407b833452f8392f8f28229f64dce133ba554d786b28eebf33a"
RELEASE_SPACE = "0badfc52dcf7fa34e6b2c7bb8f8b609b2bb67965a55613498178be2806f178f2"
NODE = shutil.which("node")


def node_search(file, query, limit=3):
    import subprocess
    out = subprocess.check_output([NODE, str(ROOT / "js" / "node.mjs"), str(file), query, str(limit)], text=True)
    return json.loads(out)


@pytest.fixture
def fixture_envelope():
    return json.loads(FIXTURE.read_text("utf-8"))


@pytest.fixture
def source_snapshot():
    return json.loads(SOURCE.read_text("utf-8"))


@pytest.fixture
def private_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("MNEMONIC_RELAY_HOME", str(tmp_path / "home"))
    import importlib
    import mnemonic_relay.cli as cli
    importlib.reload(cli)
    return tmp_path / "home" / "private"


requires_node = pytest.mark.skipif(NODE is None, reason="node is not installed")
