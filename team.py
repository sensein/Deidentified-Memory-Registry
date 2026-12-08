"""Compatibility shim for the prototype's ``team.py``; use ``mnemonic-relay packet FILE ROLE QUERY``."""
import json
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
warnings.warn("team.py is a compatibility shim; use `mnemonic-relay packet`", DeprecationWarning, stacklevel=2)

from mnemonic_relay.packet import packet  # noqa: E402,F401

if __name__ == "__main__":
    from mnemonic_relay.cli import main
    sys.exit(main(["packet", *sys.argv[1:]]))
