import json
import shutil

import pytest

from conftest import FIXTURE, RELEASE, ROOT
from mnemonic_relay import cli
from mnemonic_relay import registry as G
from mnemonic_relay.container import load
from mnemonic_relay.errors import MemoryFormatError

GOOD = [
    {"title": "Smallest test", "text": "Choose the smallest test whose result could change the decision.", "theme": "decisions"},
    {"title": "Units", "text": "Before combining measurements, compare their units and definitions.", "theme": "evidence"},
]


@pytest.fixture
def repo(tmp_path):
    (tmp_path / G.CARDS).mkdir(parents=True)
    written, skipped, findings = G.add(tmp_path, [G.parse_card(c, "seed") for c in GOOD])
    assert len(written) == 2 and not skipped and not [f for f in findings if f.level == "error"]
    return tmp_path


def codes(findings, level=None):
    return {f.code for f in findings if level is None or f.level == level}


def test_fingerprint_ignores_case_punctuation_and_spacing():
    assert G.fingerprint("Check units, twice.") == G.fingerprint("check  UNITS twice")
    assert G.fingerprint("Check units twice") != G.fingerprint("Check units once")
    assert len(G.fingerprint("x")) == 12


def test_add_names_cards_by_fingerprint_and_skips_copies(repo):
    names = sorted(p.stem for p in G.card_paths(repo))
    assert names == sorted(G.fingerprint(c["text"]) for c in GOOD)
    card = json.loads((repo / G.CARDS / f"{names[0]}.json").read_text())
    assert set(card) <= {"title", "text", "theme"}
    written, skipped, _ = G.add(repo, [G.parse_card({"title": "Again", "text": GOOD[0]["text"].upper()}, "x")])
    assert written == [] and skipped == [G.fingerprint(GOOD[0]["text"])]


@pytest.mark.parametrize("card,code", [
    ({"title": "Ask first", "text": "Email jane@example.org before you publish anything."}, "email"),
    ({"title": "Ask first", "text": "We always ask the owner before publishing data."}, "first_person"),
    ({"title": "Ask Jane Smith", "text": "Ask the data owner before publishing anything."}, "proper_name"),
    ({"title": "Deadlines", "text": "Since 2019, freeze the analysis a week before the deadline."}, "date"),
    ({"title": "Links", "text": "Read the guide at example.com before starting."}, "url"),
    ({"title": "Long", "text": " ".join(["word%d" % i for i in range(45)])}, "long_record"),
])
def test_add_refuses_identifying_cards_and_writes_nothing(repo, card, code):
    before = sorted(p.name for p in G.card_paths(repo))
    written, _, findings = G.add(repo, [G.parse_card(GOOD[1] | {"text": "A fine new card about checking sources."}, "ok"),
                                        G.parse_card(card, "bad")])
    assert written == [] and code in codes(findings, "error")
    assert sorted(p.name for p in G.card_paths(repo)) == before


def test_parse_card_rejects_extra_fields_and_unknown_themes():
    with pytest.raises(MemoryFormatError):
        G.parse_card({"title": "t", "text": "x", "author": "someone"}, "c")
    with pytest.raises(MemoryFormatError):
        G.parse_card({"title": "t", "text": "x", "theme": "gossip"}, "c")
    with pytest.raises(MemoryFormatError):
        G.parse_card({"title": " ", "text": "x"}, "c")


def test_cards_from_files(tmp_path):
    listed = tmp_path / "cards.json"
    listed.write_text(json.dumps([GOOD[0] | {"sources": ["private-id#1"], "kind": "rule"}]))
    assert G.cards_from(listed) == [GOOD[0]]
    wrapped = tmp_path / "wrapped.json"
    wrapped.write_text(json.dumps({"license": "CC0-1.0", "cards": GOOD}))
    assert G.cards_from(wrapped) == GOOD
    worksheet = tmp_path / "worksheet.json"
    worksheet.write_text(json.dumps({"items": []}))
    with pytest.raises(MemoryFormatError, match="review compile"):
        G.cards_from(worksheet)
    from_file = G.cards_from(RELEASE)
    assert len(from_file) == 6 and all(set(c) == {"title", "text"} for c in from_file)


def test_cards_from_refuses_a_private_memory_file(tmp_path):
    from mnemonic_relay.container import pack_snapshot
    snapshot = json.loads(json.loads(FIXTURE.read_text())["snapshot_json"])
    snapshot["visibility"] = "private"
    private = tmp_path / "mine.memory"
    private.write_bytes(pack_snapshot(json.dumps(snapshot).encode(), 2))
    with pytest.raises(MemoryFormatError, match="private"):
        G.cards_from(private)


def test_build_is_deterministic_and_reads_only_the_cards(repo, tmp_path):
    first = G.build_bytes(repo)
    copy = tmp_path / "copy"
    shutil.copytree(repo / G.POOL, copy / G.POOL)
    assert G.build_bytes(copy) == first
    target, sha, count = G.build(repo)
    assert target == repo / G.GLOBAL and count == 2 and G.is_current(repo)
    assert (repo / "memory" / "global.memory.sha256").read_text() == f"{sha}  global.memory\n"
    memory = load(target)
    assert memory.indexed_ids == sorted(memory.indexed_ids) == sorted(G.fingerprint(c["text"]) for c in GOOD)
    assert {k: memory.snapshot[k] for k in G.GLOBAL_META} == G.GLOBAL_META and not memory.private
    assert memory.search("smallest test decision", limit=1)[0][0] == G.fingerprint(GOOD[0]["text"])
    G.add(repo, [G.parse_card({"title": "Handoff", "text": "At handoff, say what changed and what remains open."}, "x")])
    assert not G.is_current(repo)


def test_build_refuses_a_misnamed_card(repo):
    path = G.card_paths(repo)[0]
    path.rename(path.with_name("0123456789ab.json"))
    with pytest.raises(MemoryFormatError, match="fingerprint"):
        G.build_bytes(repo)


def test_check_contribution_rules(repo):
    new = {"title": "Sources", "text": "Name the source of every number in a report."}
    fp = G.fingerprint(new["text"])
    (repo / G.CARDS / f"{fp}.json").write_bytes(G.card_bytes(new))
    findings, checked, total = G.check(repo, changes=f"A\tmemory/cards/{fp}.json\n", author="someone")
    assert codes(findings, "error") == set() and (checked, total) == (1, 3)

    old = G.card_paths(repo)[0].name
    findings, _, _ = G.check(repo, changes=f"M\tmemory/cards/{old}\n")
    assert "existing_card" in codes(findings, "error")
    findings, _, _ = G.check(repo, changes=f"D\tmemory/cards/{old}\n", maintainer=True)
    assert "existing_card" in codes(findings, "warning") and not codes(findings, "error")

    (repo / G.CARDS / "my-cards.json").write_bytes(G.card_bytes({"title": "Notes", "text": "Write down why a choice was made."}))
    findings, _, _ = G.check(repo, changes="A\tmemory/cards/my-cards.json\n")
    assert any(f.code == "card_name" and "rename it to" in f.message for f in findings)
    (repo / G.CARDS / "my-cards.json").unlink()

    findings, _, _ = G.check(repo, changes="A\tmemory/cards/extra/thing.json\n")
    assert "layout" in codes(findings, "error")


def test_check_strict_rules_apply_only_to_new_cards(repo):
    legacy = {"title": "Old card", "text": "We kept this card from before the strict rules."}
    fp = G.fingerprint(legacy["text"])
    (repo / G.CARDS / f"{fp}.json").write_bytes(G.card_bytes(legacy))
    findings, _, _ = G.check(repo)
    assert "first_person" in codes(findings, "warning") and not codes(findings, "error")
    findings, _, _ = G.check(repo, changes=f"A\tmemory/cards/{fp}.json\n")
    assert "first_person" in codes(findings, "error")


def test_check_flags_near_duplicates_and_the_authors_account(repo):
    twin = {"title": "Smallest test", "text": "Choose the smallest test whose result could change a decision."}
    fp = G.fingerprint(twin["text"])
    (repo / G.CARDS / f"{fp}.json").write_bytes(G.card_bytes(twin))
    findings, _, _ = G.check(repo, changes=f"A\tmemory/cards/{fp}.json\n")
    assert "near_duplicate" in codes(findings, "warning")

    named = {"title": "Reviews", "text": "Ask quietfox to review every release before it ships."}
    fp = G.fingerprint(named["text"])
    (repo / G.CARDS / f"{fp}.json").write_bytes(G.card_bytes(named))
    findings, _, _ = G.check(repo, changes=f"A\tmemory/cards/{fp}.json\n", author="QuietFox")
    assert "author_named" in codes(findings)


def test_cli_add_check_build(repo, capsys):
    root = ["--root", str(repo)]
    assert cli.main(["global", "add", "--title", "Sources", "--text", "Name the source of every number.", *root]) == 0
    out, _ = capsys.readouterr()
    assert out.strip().startswith("memory/cards/")
    assert cli.main(["global", "add", "--title", "Ask Jane Smith", "--text", "Ask before publishing.", *root]) == 1
    assert "nothing was added" in capsys.readouterr()[1]
    assert cli.main(["global", "check", *root]) == 0
    assert cli.main(["global", "build", "--check", *root]) == 1
    assert cli.main(["global", "build", *root]) == 0
    assert cli.main(["global", "build", "--check", *root]) == 0
    assert cli.main(["global", "build", "-o", str(repo / "memory" / "global.memory"), *root]) == 1


def test_the_repository_pool_passes_and_its_global_memory_verifies():
    findings, _, total = G.check(ROOT)
    assert total >= 6 and not codes(findings, "error")
    memory = load(ROOT / G.GLOBAL)
    assert {k: memory.snapshot[k] for k in G.GLOBAL_META} == G.GLOBAL_META


def test_context_export_of_the_global_memory_speaks_of_contributors(repo):
    from mnemonic_relay.bridges.context import render
    G.build(repo)
    text = render(load(repo / G.GLOBAL).snapshot, "claude")
    assert "people who contributed them" in text and "that person" not in text
