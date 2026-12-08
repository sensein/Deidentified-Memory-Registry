"""Compatibility shim for the prototype's ``release.py``.

The release edition is now data: ``releases/team-practice/cards.json`` and
``release.json``, pinned in ``releases/RELEASES.json``. Use ``mnemonic-relay release ...``.
"""
import json
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
warnings.warn("release.py is a compatibility shim; use `mnemonic-relay release build|verify|pin`", DeprecationWarning, stacklevel=2)

from mnemonic_relay import release as _release  # noqa: E402
from mnemonic_relay.container import canonical_json  # noqa: E402

RELEASES = ROOT / "releases"
EDITION = "team-practice"
_edition = _release.load_edition(RELEASES, EDITION)
CARDS = tuple((card["title"], card["text"]) for card in _edition["cards"])


def snapshot():
    return _release.edition_snapshot(_edition)


def build(out=None):
    out = Path(out) if out else _edition["file"]
    out.write_bytes(_release.edition_bytes(_edition))


def verify(file):
    return _release.verify(file, RELEASES)


if __name__ == "__main__":
    from mnemonic_relay.cli import main
    sys.exit(main(["release", *sys.argv[1:]]))
