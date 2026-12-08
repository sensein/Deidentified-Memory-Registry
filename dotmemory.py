"""Compatibility shim for the prototype's ``dotmemory.py``.

The format code now lives in the ``mnemonic_relay`` package (``src/``). This file keeps
``import dotmemory as d`` and ``python dotmemory.py ...`` working for one release cycle.
"""
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
warnings.warn("dotmemory.py is a compatibility shim; use `import mnemonic_relay` or the mnemonic-relay command",
              DeprecationWarning, stacklevel=2)

from mnemonic_relay.container import (FORMAT, METHOD, Memory, canonical_json, digest, load, load_bytes,  # noqa: E402,F401
                                      pack, pack_snapshot, read, search, tokenize)

js = canonical_json
token = tokenize

if __name__ == "__main__":
    from mnemonic_relay.cli import main
    sys.exit(main())
