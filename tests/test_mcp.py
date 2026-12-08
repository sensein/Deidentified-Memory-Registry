import io
import json
import shutil
import subprocess
import sys

import pytest

from conftest import FIXTURE, RELEASE, ROOT
from mnemonic_relay import mcp_server as srv
from mnemonic_relay.errors import MemoryFormatError


@pytest.fixture(scope="module")
def server():
    return srv.Server(srv.MemoryFile(RELEASE))


def call(server, method, params=None, msg_id=1):
    return server.handle({"jsonrpc": "2.0", "id": msg_id, "method": method, "params": params or {}})


def test_initialize_negotiates_version(server):
    r = call(server, "initialize", {"protocolVersion": "2025-03-26"})["result"]
    assert r["protocolVersion"] == "2025-03-26" and r["serverInfo"]["name"] == "mnemonic-relay"
    assert "quoted data" in r["instructions"]
    assert call(server, "initialize", {"protocolVersion": "1999-01-01"})["result"]["protocolVersion"] == srv.LATEST_HANDSHAKE
    assert server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None


def test_tools(server):
    names = [t["name"] for t in call(server, "tools/list")["result"]["tools"]]
    assert names == ["relay_search", "relay_get", "relay_list", "relay_describe"]
    r = call(server, "tools/call", {"name": "relay_search", "arguments": {"query": "smallest test decision", "limit": 2}})["result"]
    assert r["isError"] is False and r["structuredContent"]["matches"][0]["id"] == "r02" and "notice" in r["structuredContent"]
    r = call(server, "tools/call", {"name": "relay_search", "arguments": {"query": "zzznomatch"}})["result"]
    assert r["structuredContent"]["matches"] == []
    r = call(server, "tools/call", {"name": "relay_search", "arguments": {"query": "x", "limit": 99}})["result"]
    assert r["isError"] is True
    r = call(server, "tools/call", {"name": "relay_get", "arguments": {"id": "r03"}})["result"]
    assert r["structuredContent"]["record"]["title"] == "Access"
    assert call(server, "tools/call", {"name": "relay_get", "arguments": {"id": "nope"}})["result"]["isError"] is True
    assert call(server, "tools/call", {"name": "relay_list"})["result"]["structuredContent"]["count"] == 6
    assert call(server, "tools/call", {"name": "relay_describe"})["result"]["structuredContent"]["space_id"].startswith("0badfc52")
    assert call(server, "tools/call", {"name": "bogus"})["error"]["code"] == -32602
    assert call(server, "nonsense")["error"]["code"] == -32601


def test_resources(server):
    resources = call(server, "resources/list")["result"]["resources"]
    assert resources[0]["uri"] == "memory://team-practice/snapshot" and len(resources) == 7
    r = call(server, "resources/read", {"uri": "memory://team-practice/records/r01"})["result"]
    assert r["contents"][0]["text"].startswith("Separate an observation")
    assert call(server, "resources/read", {"uri": "memory://nope"})["error"]["code"] == -32002


def test_serve_transport_and_private_refusal(tmp_path):
    stdin = io.BytesIO(b'{"jsonrpc":"2.0","id":1,"method":"ping"}\nnot json\n[{"jsonrpc":"2.0","id":2,"method":"tools/list"}]\n')
    stdout = io.BytesIO()
    assert srv.serve(str(RELEASE), stdin, stdout) == 0
    lines = [json.loads(l) for l in stdout.getvalue().decode().splitlines()]
    assert lines[0]["result"] == {} and lines[1]["error"]["code"] == -32700 and isinstance(lines[2], list)
    # a private file is refused unless allowed
    snap = json.loads(FIXTURE.read_text())
    s = json.loads(snap["snapshot_json"])
    s["visibility"] = "private"
    from mnemonic_relay import container as c
    (tmp_path / "p.json").write_text(json.dumps(s))
    c.pack(tmp_path / "p.json", tmp_path / "p.memory", 6)
    with pytest.raises(MemoryFormatError) as info:
        srv.MemoryFile(tmp_path / "p.memory")
    assert info.value.code == "private"
    assert srv.MemoryFile(tmp_path / "p.memory", allow_private=True).describe()["private"] is True


def test_with_reference_sdk_client():
    pytest.importorskip("mcp")
    script = ROOT / "tests" / "mcp_client_probe.py"
    out = subprocess.run([sys.executable, str(script), str(RELEASE)], capture_output=True, text=True, timeout=120,
                         env={**__import__("os").environ, "PYTHONPATH": str(ROOT / "src")})
    assert out.returncode == 0, out.stderr
    assert "search top: r02" in out.stdout and "ping ok" in out.stdout
