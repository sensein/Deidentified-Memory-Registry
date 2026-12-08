"""Release editions: the prototype's release tests plus the pinning gate."""
import json
import shutil
from datetime import date

import pytest

from conftest import RELEASE, RELEASES, RELEASE_SHA, RELEASE_SPACE, node_search, requires_node
from mnemonic_relay import container as c
from mnemonic_relay import release as R
from mnemonic_relay.errors import MemoryFormatError
from mnemonic_relay.packet import packet

CUES = [("planner", "smallest test decision", "r02"), ("reviewer", "observation inference unverified", "r01"),
        ("steward", "permission publish audience", "r03")]


def test_allowed_snapshot():
    assert R.verify(RELEASE) == 6


def test_role_handoffs():
    for role, q, want in CUES:
        p = packet(RELEASE, role, q)
        assert p["matches"][0]["id"] == want
        assert p["pinned"] and p["edition"] == "team-practice"
        assert "notice" in p


@requires_node
def test_role_handoffs_agree_with_node():
    for role, q, want in CUES:
        j = node_search(RELEASE, q, 1)
        p = packet(RELEASE, role, q)
        assert j[0][0] == want
        assert abs(j[0][1] - p["matches"][0]["score"]) < 1e-6


def test_abstain():
    assert packet(RELEASE, "reviewer", "zzznomatch")["matches"] == []


def test_edition_reproduces_shipped_bytes_and_pin():
    edition = R.load_edition(RELEASES, "team-practice")
    data = RELEASE.read_bytes()
    assert R.edition_bytes(edition) == data
    assert c.digest(data) == RELEASE_SHA
    entry = R.pin_for(RELEASES, name="team-practice")
    assert entry["sha256"] == RELEASE_SHA and entry["space_id"] == RELEASE_SPACE and entry["status"] == "published"
    assert R.lint_edition(edition) == []
    assert R.verify_all(RELEASES)[0]["reproducible"] is True


def test_unpinned_file_is_refused():
    with pytest.raises(MemoryFormatError) as info:
        packet(RELEASES.parent / "examples" / "research-notes.memory", "x", "camera")
    assert info.value.code == "unpinned"
    assert packet(RELEASES.parent / "examples" / "research-notes.memory", "x", "camera clock", allow_unpinned=True)["matches"]


@pytest.fixture
def releases_copy(tmp_path):
    target = tmp_path / "releases"
    shutil.copytree(RELEASES, target)
    return target


def test_changed_card_changes_digest_and_breaks_the_pin(releases_copy):
    cards_path = releases_copy / "team-practice" / "cards.json"
    cards = json.loads(cards_path.read_text())
    cards[1]["text"] = "Choose the largest test."
    cards_path.write_text(json.dumps(cards))
    with pytest.raises(MemoryFormatError) as info:
        R.verify(releases_copy / "team-practice" / "team-practice.memory", releases_copy)
    assert info.value.code == "mismatch"
    sha = R.build(releases_copy, "team-practice", force=True)
    assert sha != RELEASE_SHA
    with pytest.raises(MemoryFormatError) as info:
        R.verify(releases_copy / "team-practice" / "team-practice.memory", releases_copy)
    assert info.value.code == "unpinned"
    entry = R.pin(releases_copy, "team-practice", today=date(2026, 1, 1))
    assert entry["sha256"] == sha
    assert R.verify(releases_copy / "team-practice" / "team-practice.memory", releases_copy) == 6


def test_identifying_card_blocks_the_build(releases_copy):
    cards_path = releases_copy / "team-practice" / "cards.json"
    cards = json.loads(cards_path.read_text())
    cards.append({"title": "Contact", "text": "Ask jane@example.org before publishing the 2024-05-01 dataset."})
    cards_path.write_text(json.dumps(cards))
    with pytest.raises(MemoryFormatError) as info:
        R.build(releases_copy, "team-practice", force=True)
    assert info.value.code == "lint"


def test_retracted_edition_is_refused(releases_copy):
    R.retract(releases_copy, "team-practice", "test")
    with pytest.raises(MemoryFormatError) as info:
        R.verify(releases_copy / "team-practice" / "team-practice.memory", releases_copy)
    assert info.value.code == "retracted"


def test_scaffold_build_pin(releases_copy):
    folder = R.scaffold(releases_copy, "demo-edition", title="Demo")
    assert (folder / "cards.json").is_file()
    sha = R.build(releases_copy, "demo-edition")
    entry = R.pin(releases_copy, "demo-edition", today=date(2026, 1, 1))
    assert entry["sha256"] == sha and entry["records"] == 1
    assert [e["name"] for e in R.load_registry(releases_copy)["editions"]] == ["demo-edition", "team-practice"]
