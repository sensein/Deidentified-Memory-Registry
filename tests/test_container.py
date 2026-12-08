"""Container format: the prototype's interchange tests plus the reader errata."""
import json
import tempfile
from pathlib import Path

import numpy as np
import pytest

from conftest import FIXTURE, SOURCE, node_search, requires_node
from mnemonic_relay import container as c
from mnemonic_relay.errors import MemoryFormatError

QUERIES = ["camera clock calibration", "cold freezer storage", "rights permission dataset", "graph claim evidence"]


def rehash(a, member):
    value = a[member].encode() if member != "vectors_f32le" else c.decode_base64(a[member], member)
    a["sha256"][member] = c.digest(value)


def mutated(change):
    a = json.loads(FIXTURE.read_text("utf-8"))
    change(a)
    return json.dumps(a).encode("utf-8")


def rejects(data: bytes, code: str):
    with pytest.raises(MemoryFormatError) as info:
        c.load_bytes(data)
    assert info.value.code == code, f"expected {code}, got {info.value.code}: {info.value}"
    return info.value


# ── prototype tests, ported ──────────────────────────────────────────────────────────────

def test_roundtrip_snapshot_bytes():
    assert c.load(FIXTURE).envelope["snapshot_json"].encode() == SOURCE.read_bytes()
    assert c.unpack_bytes(FIXTURE.read_bytes()) == SOURCE.read_bytes()


def test_pack_is_byte_identical_to_fixture():
    assert c.pack_snapshot(SOURCE.read_bytes(), 6) == FIXTURE.read_bytes()


@requires_node
def test_rank_and_score_agree_with_node():
    m = c.load(FIXTURE)
    for q in QUERIES:
        p, j = m.search(q), node_search(FIXTURE, q)
        assert len(p) == 3
        assert [x[0] for x in p] == [x[0] for x in j]
        assert max(abs(a[1] - b[1]) for a, b in zip(p, j)) < 1e-6


def test_unknown_cue_abstains():
    assert c.search(FIXTURE, "zzznomatch") == []


def test_checksum_mutation():
    rejects(mutated(lambda a: a.update(rows_json=a["rows_json"] + " ")), "checksum")


def test_edited_text_is_not_its_old_vector():
    def change(a):
        s = json.loads(a["snapshot_json"])
        s["records"][0]["text"] += " Changed."
        a["snapshot_json"] = json.dumps(s)
        rehash(a, "snapshot_json")
    err = rejects(mutated(change), "row_binding")
    assert "binding" in str(err)


def test_rebuild_uses_new_space(tmp_path, source_snapshot):
    s = source_snapshot
    s["records"][0]["text"] += " uniquelexicalfeature"
    (tmp_path / "n.json").write_text(json.dumps(s))
    c.pack(tmp_path / "n.json", tmp_path / "n.memory", 6)
    old, new = c.load(FIXTURE), c.load(tmp_path / "n.memory")
    assert old.k == new.k
    assert old.space_id != new.space_id


def test_original_metadata_retained(tmp_path, source_snapshot):
    s = source_snapshot
    s["records"][0]["evidence"] = [{"speaker": "observer", "quote": "trial note"}]
    s["records"][0]["new_field"] = "must-survive"
    s["visibility"] = "private"
    s["records"][0]["visibility"] = "private"
    s["records"].append(dict(s["records"][0], id="demo:public:note:index-only", text=""))
    (tmp_path / "in.json").write_text(json.dumps(s))
    c.pack(tmp_path / "in.json", tmp_path / "m.memory", 6)
    m = c.load(tmp_path / "m.memory")
    assert m.snapshot == s
    assert len(m.rows) == 8
    assert m.private


# ── reader errata ───────────────────────────────────────────────────────────────────────

def test_rejects_byte_order_mark_and_other_encodings():
    data = FIXTURE.read_bytes()
    rejects(b"\xef\xbb\xbf" + data, "encoding")
    rejects(data.decode().encode("utf-16"), "encoding")
    rejects(b"\xff" + data, "encoding")


def test_rejects_non_canonical_base64():
    rejects(mutated(lambda a: a.update(vectors_f32le=a["vectors_f32le"][:8] + "\n" + a["vectors_f32le"][8:])), "base64")
    rejects(mutated(lambda a: a.update(vectors_f32le=a["vectors_f32le"] + "=")), "base64")


def test_requires_exactly_six_members():
    rejects(mutated(lambda a: a.update(extra=1)), "members")
    rejects(mutated(lambda a: a.pop("rows_json")), "members")


def test_unknown_format_and_encoder():
    rejects(mutated(lambda a: a.update(format="dot-memory/0.2")), "unknown_format")

    def change(a):
        sp = json.loads(a["space_json"])
        sp["method"] = "other/1"
        a["space_json"] = json.dumps(sp)
        rehash(a, "space_json")
    rejects(mutated(change), "unknown_encoder")
    assert c.unpack_bytes(mutated(change), source_only=True) == SOURCE.read_bytes()


def test_swapped_rows_fail_replay():
    def change(a):
        sp = json.loads(a["space_json"])
        v = np.frombuffer(c.decode_base64(a["vectors_f32le"], "v"), dtype="<f4").reshape(-1, sp["k"]).copy()
        v[[0, 1]] = v[[1, 0]]
        a["vectors_f32le"] = c.encode_f32(v)
        rehash(a, "vectors_f32le")
    rejects(mutated(change), "replay")


def test_encoder_fitted_on_withheld_text_fails_closed_fit(source_snapshot):
    """Fit on eight records, ship six: the vocabulary betrays the withheld text."""
    full = c.pack_snapshot(json.dumps(source_snapshot).encode(), 6)
    a = json.loads(full)
    sp = json.loads(a["space_json"])
    s = json.loads(a["snapshot_json"])
    s["records"] = s["records"][:6]
    s["relations"] = []
    a["snapshot_json"] = json.dumps(s)
    a["rows_json"] = json.dumps(json.loads(a["rows_json"])[:6])
    v = np.frombuffer(c.decode_base64(a["vectors_f32le"], "v"), dtype="<f4").reshape(-1, sp["k"])[:6]
    a["vectors_f32le"] = c.encode_f32(v)
    for member in ("snapshot_json", "rows_json", "vectors_f32le"):
        rehash(a, member)
    rejects(json.dumps(a).encode(), "closed_fit_vocab")


def test_rejects_nan_and_lone_surrogates(source_snapshot):
    text = json.dumps(source_snapshot).replace('"records"', '"nan": NaN, "records"', 1)
    with pytest.raises(MemoryFormatError) as info:
        c.pack_snapshot(text.encode())
    assert info.value.code == "json"
    s = source_snapshot
    s["records"][0]["text"] = "lone \\ud800 surrogate"
    with pytest.raises(MemoryFormatError) as info:
        c.pack_snapshot(json.dumps(s).replace("\\\\ud800", "\\ud800").encode())
    assert info.value.code == "unicode"


def test_score_floor_and_min_score():
    m = c.load(FIXTURE)
    hits = m.search("camera clock calibration", 10)
    assert all(score > 1e-6 for _, score in hits)
    assert len(m.search("camera clock calibration", 10, min_score=0.5)) < len(hits)
    with pytest.raises(MemoryFormatError):
        m.search("x", 0)


def test_rank_bounds_and_auto(source_snapshot):
    data = json.dumps(source_snapshot).encode()
    for bad in (0, 129):
        with pytest.raises(MemoryFormatError) as info:
            c.pack_snapshot(data, bad)
        assert info.value.code == "rank"
    assert c.load_bytes(c.pack_snapshot(data, None)).k == 8


def test_describe_reports_edition():
    d = c.load(FIXTURE).describe()
    assert d["records"] == 8 and d["indexed_records"] == 8 and d["rank"] == 6 and d["private"] is False
    assert d["space_id"] == c.load(FIXTURE).space_id


def test_pack_refuses_to_overwrite(tmp_path):
    out = tmp_path / "x.memory"
    c.pack(SOURCE, out, 6)
    with pytest.raises(MemoryFormatError) as info:
        c.pack(SOURCE, out, 6)
    assert info.value.code == "exists"
    c.pack(SOURCE, out, 6, force=True)
