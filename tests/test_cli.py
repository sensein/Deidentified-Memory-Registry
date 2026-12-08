import json
import os

import pytest

from conftest import FIXTURE, RELEASE, RELEASES, SOURCE
from mnemonic_relay import cli


def run(args, capsys):
    code = cli.main(args)
    out, err = capsys.readouterr()
    return code, out, err


def test_pack_unpack_verify_search(tmp_path, capsys):
    out = tmp_path / "rn.memory"
    assert run(["pack", str(SOURCE), str(out), "--rank", "6"], capsys)[0] == 0
    assert out.read_bytes() == FIXTURE.read_bytes()
    code, text, _ = run(["unpack", str(out)], capsys)
    assert code == 0 and text.encode() == SOURCE.read_bytes()
    code, text, _ = run(["verify", str(out)], capsys)
    assert code == 0 and json.loads(text)["records"] == 8
    code, text, _ = run(["search", str(out), "camera clock calibration", "-k", "2", "--json"], capsys)
    assert json.loads(text)["matches"][0]["id"] == "demo:public:note:clock"
    code, text, _ = run(["search", str(out), "zzznomatch"], capsys)
    assert "no match" in text
    code, _, err = run(["verify", str(tmp_path / "missing.memory")], capsys)
    assert code == 1


def test_import_private_defaults_and_export_refusal(private_dir, tmp_path, capsys):
    sample = tmp_path / "export.txt"
    sample.write_text("## Preferences\n[2025-03-01] - Likes short answers.\n")
    code, _, err = run(["import", "paste", str(sample), "--source", "chatgpt", "--date", "2026-01-01"], capsys)
    assert code == 0 and "1 private record" in err
    target = private_dir / "chatgpt-2026-01-01.json"
    assert target.is_file()
    if os.name == "posix":
        assert oct(private_dir.stat().st_mode & 0o777) == "0o700"
    code, _, err = run(["export", "paste", str(target)], capsys)
    assert code == 1 and "private" in err
    code, out, _ = run(["export", "paste", str(target), "--allow-private"], capsys)
    assert code == 0 and "[2025-03-01] - Likes short answers." in out
    code, _, err = run(["redact", str(target), "-o", str(tmp_path / "red.json")], capsys)
    assert code == 0 and (tmp_path / "red.json").is_file()
    code, _, err = run(["review", "draft", str(target), "-o", str(tmp_path / "ws.json")], capsys)
    assert code == 0 and "1 item" in err
    code, _, err = run(["review", "compile", str(tmp_path / "ws.json")], capsys)
    assert code == 1 and "pending" in err


def test_export_release_variants(tmp_path, capsys):
    code, out, _ = run(["export", "context", str(RELEASE), "--style", "claude"], capsys)
    assert code == 0 and "Mnemonic Relay" in out and "`r01`" in out
    code, out, _ = run(["export", "paste", str(RELEASE)], capsys)
    assert code == 0 and out.startswith("## Rules")
    code, _, err = run(["export", "portable-memory", str(RELEASE), "-o", str(tmp_path / "tp.mem")], capsys)
    assert code == 0 and (tmp_path / "tp.mem" / "manifest.json").is_file()
    code, _, err = run(["import", "portable-memory", str(tmp_path / "tp.mem"), "-o", str(tmp_path / "back.json")], capsys)
    assert code == 0 and "6 private" in err


def test_lint_release_and_packet(capsys):
    code, out, _ = run(["lint", str(RELEASE), "--strict"], capsys)
    assert code == 0 and out.strip() == "no findings"
    code, out, _ = run(["release", "list", "--releases", str(RELEASES)], capsys)
    assert code == 0 and "team-practice" in out and "published" in out
    code, out, _ = run(["release", "verify", "--releases", str(RELEASES)], capsys)
    assert code == 0 and json.loads(out)[0]["reproducible"] is True
    code, out, _ = run(["packet", str(RELEASE), "planner", "smallest test decision"], capsys)
    assert code == 0 and json.loads(out)["matches"][0]["id"] == "r02"
    code, _, err = run(["packet", str(FIXTURE), "planner", "camera"], capsys)
    assert code == 1 and "unpinned" in err
    code, out, _ = run(["schema", "--check", str(SOURCE)], capsys)
    assert code == 0


def test_merge(tmp_path, capsys):
    a, b = tmp_path / "a.txt", tmp_path / "b.txt"
    a.write_text("- Prefers metric units\n")
    b.write_text("- Likes short answers\n")
    for p in (a, b):
        assert run(["import", "paste", str(p), "--source", "x", "--date", "2026-01-01", "-o", str(p.with_suffix(".json"))], capsys)[0] == 0
    code, _, err = run(["merge", str(a.with_suffix(".json")), str(b.with_suffix(".json")), "-o", str(tmp_path / "m.json"), "--date", "2026-01-02"], capsys)
    assert code == 0 and "merged 2 record" in err
