import importlib.util
import subprocess
import sys
import warnings

import pytest

from conftest import NODE, RELEASE, ROOT, FIXTURE, requires_node


def load_root_module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        spec.loader.exec_module(module)
    assert any(issubclass(w.category, DeprecationWarning) for w in caught)
    return module


def test_deprecated_root_shims_still_work():
    d = load_root_module("dotmemory")
    assert d.search(FIXTURE, "camera clock calibration")[0][0] == "demo:public:note:clock"
    assert d.read(FIXTURE)[0]["format"] == "dot-memory/0.1"
    release = load_root_module("release")
    assert release.verify(RELEASE) == 6 and len(release.CARDS) == 6
    team = load_root_module("team")
    assert team.packet(RELEASE, "planner", "smallest test decision")["matches"][0]["id"] == "r02"


@requires_node
def test_node_test_suite_passes():
    out = subprocess.run([NODE, "--test", str(ROOT / "js" / "test" / "core.test.mjs")], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stdout + out.stderr


@requires_node
def test_root_reader_shim_matches_python():
    from mnemonic_relay import container as c
    import json
    out = subprocess.check_output([NODE, str(ROOT / "reader.mjs"), str(FIXTURE), "graph claim evidence"], text=True)
    assert [h[0] for h in json.loads(out)] == [h[0] for h in c.search(FIXTURE, "graph claim evidence")]
    bad = ROOT / "examples" / "notes.json"
    assert subprocess.run([NODE, str(ROOT / "js" / "node.mjs"), str(bad), "q"], capture_output=True).returncode == 1
