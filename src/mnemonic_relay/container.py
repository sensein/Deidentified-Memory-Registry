"""The ``.memory`` container (wire format ``dot-memory/0.1``): write, verify, search.

A readable, behavior-preserving port of the prototype's ``dotmemory.py``: the same
snapshot packs to the same bytes and the same cue returns the same ranking. The
reader additionally enforces the conformance errata in ``spec/CONTAINER.md``
(UTF-8 without BOM, canonical base64, exactly six members, replay and closed-fit
checks, a noise floor on scores) which reject malformed or tampered files without
changing any byte of a valid one.

A container is one UTF-8 JSON object with six members:

    format        literal ``dot-memory/0.1``
    snapshot_json the personal-memory/1.0 snapshot, held verbatim as a JSON string
    rows_json     JSON array of ``[record id, sha256(text)]`` in snapshot order
    space_json    the fitted encoder: method, vocab, idf, basis, k
    vectors_f32le base64 of unit-normalized float32 rows, one per indexed record
    sha256        one lowercase hex digest per member above (integrity, not authorship)

Retrieval is latent semantic indexing over lowercased ASCII word counts. No model
weights, no network. Numeric members disclose the indexed texts up to word order,
so text always travels with the index and nothing here is a redaction layer.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

from .errors import MemoryFormatError, require

FORMAT = "dot-memory/0.1"
SNAPSHOT_FORMAT = "personal-memory/1.0"
METHOD = "ascii-count-smoothidf-svd-f32/1"
MEMBERS = ("format", "snapshot_json", "rows_json", "space_json", "vectors_f32le", "sha256")
HASHED_MEMBERS = ("snapshot_json", "rows_json", "space_json", "vectors_f32le")
MAX_BYTES = 32 * 1024 * 1024
MAX_TERMS = 4096
MAX_RANK = 128
MAX_CELLS = 2_000_000
MAX_SIDE = 1024
DEFAULT_RANK = 4
VISIBILITY = ("private", "public_candidate")
RECORD_FIELDS = ("id", "kind", "title", "visibility", "review", "native_ref")
NATIVE_REF_FIELDS = ("scope", "source", "id")
REPLAY_TOLERANCE = 1e-4   # max abs difference between a shipped row and its replay
IDF_TOLERANCE = 1e-6      # closed-fit: shipped idf vs idf recomputed from shipped texts
UNIT_TOLERANCE = 2e-5
SCORE_FLOOR = 1e-6        # cosine at or below this is float noise, never a match

_TOKEN = re.compile(r"[A-Za-z0-9]+")
_VOCAB_WORD = re.compile(r"[a-z0-9]+")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


# ── primitives ──────────────────────────────────────────────────────────────────────────

def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def digest_text(text: str) -> str:
    try:
        return digest(text.encode("utf-8"))
    except UnicodeEncodeError as exc:
        raise MemoryFormatError("unicode", "text is not well-formed Unicode (unpaired surrogate)") from exc


def canonical_json(value: Any) -> str:
    """Sorted keys, no whitespace, raw UTF-8, NaN forbidden: the one JSON form the writer emits."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def encode_f32(array: Any) -> str:
    return base64.b64encode(np.asarray(array, dtype="<f4").tobytes()).decode("ascii")


def decode_base64(text: str, member: str) -> bytes:
    """Decode canonical base64 (RFC 4648 section 4: padded, no whitespace or line breaks)."""
    require(isinstance(text, str), "member_type", f"{member} must be a string")
    try:
        raw = base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise MemoryFormatError("base64", f"{member} is not valid base64") from exc
    require(base64.b64encode(raw).decode("ascii") == text, "base64", f"{member} is not canonical base64")
    return raw


def decode_f32(text: str, member: str) -> np.ndarray:
    raw = decode_base64(text, member)
    require(len(raw) % 4 == 0, "shape", f"{member} is not a whole number of float32 values")
    return np.frombuffer(raw, dtype="<f4")


def tokenize(text: str) -> list[str]:
    """Maximal ASCII letter/digit runs, lowercased, no stemming. Not multilingual."""
    return [t.lower() for t in _TOKEN.findall(text)]


def read_bounded(path: str | Path) -> bytes:
    p = Path(path)
    require(p.stat().st_size <= MAX_BYTES, "size", "file larger than 32 MiB")
    return p.read_bytes()


def decode_document(data: bytes) -> str:
    """Strict UTF-8 without a byte-order mark; the only encoding the format permits."""
    require(len(data) <= MAX_BYTES, "size", "input larger than 32 MiB")
    require(not data.startswith(b"\xef\xbb\xbf"), "encoding", "a UTF-8 byte-order mark is not permitted")
    try:
        return data.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise MemoryFormatError("encoding", "input is not UTF-8") from exc


def parse_json(text: str, what: str) -> Any:
    def reject(token: str) -> Any:
        raise MemoryFormatError("json", f"{what} contains the non-JSON constant {token}")
    try:
        return json.loads(text, parse_constant=reject)
    except json.JSONDecodeError as exc:
        raise MemoryFormatError("json", f"{what} is not valid JSON: {exc.msg}") from exc


def unit(vector: np.ndarray) -> np.ndarray:
    norm = np.linalg.norm(vector)
    return vector / norm if norm > 1e-12 else vector * 0


# ── snapshot ────────────────────────────────────────────────────────────────────────────

def validate_snapshot(snapshot: Any) -> tuple[list[list[str]], list[str]]:
    """Validate a personal-memory/1.0 snapshot; return ``(rows, texts)``.

    ``rows`` are ``[record id, sha256(text)]`` for every record whose text holds at
    least one ASCII alphanumeric token, in snapshot order; ``texts`` are those texts.
    Records without such text stay in the snapshot but are not indexed.
    """
    require(isinstance(snapshot, dict), "snapshot_type", "snapshot must be a JSON object")
    require(snapshot.get("format") == SNAPSHOT_FORMAT, "snapshot_format", "unexpected snapshot format")
    require(snapshot.get("visibility") in VISIBILITY, "visibility", "snapshot visibility must be private or public_candidate")
    for key in ("provider", "owner", "snapshot_date"):
        require(isinstance(snapshot.get(key), str) and snapshot[key], "metadata", f"snapshot {key} must be a non-empty string")
    for key in ("records", "relations", "external_reference_ids"):
        require(isinstance(snapshot.get(key), list), "snapshot_fields", f"snapshot {key} must be an array")
    records = snapshot["records"]
    for record in records:
        require(isinstance(record, dict), "record_type", "every record must be an object")
        for key in RECORD_FIELDS:
            require(key in record, "record_fields", f"record is missing {key}")
        require(isinstance(record["id"], str) and record["id"], "record_id", "record id must be a non-empty string")
        require(record["visibility"] in VISIBILITY, "visibility", f"record {record['id']} visibility must be private or public_candidate")
        require(isinstance(record["native_ref"], dict) and all(k in record["native_ref"] for k in NATIVE_REF_FIELDS),
                "native_ref", f"record {record['id']} native_ref needs scope, source and id")
        require(isinstance(record.get("text", ""), str), "record_text", f"record {record['id']} text must be a string")
    ids = [r["id"] for r in records]
    require(len(ids) == len(set(ids)), "duplicate_record", "duplicate record id")
    externals = snapshot["external_reference_ids"]
    require(all(isinstance(x, str) for x in externals), "external_refs", "external_reference_ids must be strings")
    endpoints = set(ids) | set(externals)
    edge_ids = []
    for edge in snapshot["relations"]:
        require(isinstance(edge, dict) and all(k in edge for k in ("id", "from", "to", "relation")), "relation_fields", "relation needs id, from, to, relation")
        require(edge["from"] in endpoints and edge["to"] in endpoints, "dangling_edge", f"relation {edge['id']} points outside the snapshot")
        edge_ids.append(edge["id"])
    require(len(edge_ids) == len(set(edge_ids)), "duplicate_edge", "duplicate relation id")
    rows, texts = [], []
    for record in records:
        text = record.get("text", "")
        if text and tokenize(text):
            rows.append([record["id"], digest_text(text)])
            texts.append(text)
    return rows, texts


def skipped_records(snapshot: dict[str, Any]) -> list[str]:
    """Ids of records whose text cannot be indexed by this encoder (no ASCII token)."""
    return [r["id"] for r in snapshot["records"] if r.get("text") and not tokenize(r["text"])]


def is_private(snapshot: dict[str, Any]) -> bool:
    return snapshot.get("visibility") == "private" or any(r.get("visibility") == "private" for r in snapshot.get("records", []))


# ── encoder ─────────────────────────────────────────────────────────────────────────────

def select_vocab(counts: list[Counter]) -> tuple[list[str], Counter]:
    frequency: Counter = Counter()
    for c in counts:
        frequency.update(c.keys())
    by_frequency = sorted(frequency, key=lambda w: (-frequency[w], w))[:MAX_TERMS]
    return sorted(by_frequency), frequency


def smoothed_idf(vocab: list[str], frequency: Counter, n: int) -> np.ndarray:
    return np.asarray([1 + np.log((1 + n) / (1 + frequency[w])) for w in vocab], dtype="<f4")


def fit_space(texts: list[str], rank: int) -> tuple[dict[str, Any], np.ndarray]:
    """Fit vocabulary, smoothed IDF and an SVD basis on ``texts`` alone.

    Returns the space definition and the unit-normalized document matrix. The sign of
    each basis vector is fixed so that its largest-magnitude entry is positive.
    """
    require(bool(texts), "empty_corpus", "no record has indexable text")
    require(isinstance(rank, int) and 1 <= rank <= MAX_RANK, "rank", f"rank must be an integer from 1 to {MAX_RANK}")
    counts = [Counter(tokenize(t)) for t in texts]
    vocab, frequency = select_vocab(counts)
    n, m = len(texts), len(vocab)
    require(n * m <= MAX_CELLS and min(n, m) <= MAX_SIDE, "capacity",
            f"{n} records x {m} terms exceeds the reference writer's capacity; split the snapshot into topical files")
    idf = smoothed_idf(vocab, frequency, n)
    weighted = np.array([[c.get(w, 0) for w in vocab] for c in counts], dtype=float) * idf
    _, singular, vt = np.linalg.svd(weighted, full_matrices=False)
    significant = int(np.sum(singular > np.finfo(float).eps * max(weighted.shape) * singular[0]))
    k = min(rank, significant)
    require(k > 0, "empty_space", "the fitted space is empty")
    basis = vt[:k].astype("<f4")
    for row in basis:
        if row[np.argmax(abs(row))] < 0:
            row *= -1
    space = {"method": METHOD, "vocab": vocab, "idf": encode_f32(idf), "basis": encode_f32(basis), "k": k}
    matrix = np.vstack([unit(z) for z in weighted @ basis.T])
    norms = np.linalg.norm(matrix, axis=1)
    require(bool(np.all(norms > 0.99)), "zero_projection",
            "a record projects to zero in the fitted space; increase the rank (try --rank auto)")
    return space, matrix


def auto_rank(texts: list[str]) -> int:
    return max(1, min(len(texts), MAX_RANK))


def project(query: str, vocab: list[str], idf: np.ndarray, basis: np.ndarray) -> np.ndarray:
    counts = Counter(tokenize(query))
    return unit((np.array([counts.get(w, 0) for w in vocab], dtype=float) * idf) @ basis.T)


# ── writer ──────────────────────────────────────────────────────────────────────────────

def pack_snapshot(source_bytes: bytes, rank: int | None = DEFAULT_RANK) -> bytes:
    """Build a container from the exact bytes of a snapshot JSON document.

    ``rank`` defaults to 4 like the prototype; ``None`` chooses ``min(records, 128)``.
    """
    source = decode_document(source_bytes)
    snapshot = parse_json(source, "snapshot")
    rows, texts = validate_snapshot(snapshot)
    space, matrix = fit_space(texts, auto_rank(texts) if rank is None else rank)
    members: dict[str, Any] = {
        "format": FORMAT,
        "snapshot_json": source,
        "rows_json": canonical_json(rows),
        "space_json": canonical_json(space),
        "vectors_f32le": encode_f32(matrix),
    }
    members["sha256"] = {
        name: digest(decode_base64(value, name) if name == "vectors_f32le" else value.encode("utf-8"))
        for name, value in members.items() if name != "format"
    }
    result = (canonical_json(members) + "\n").encode("utf-8")
    require(len(result) <= MAX_BYTES, "size", "output larger than 32 MiB")
    return result


def pack(source: str | Path, out: str | Path, rank: int | None = DEFAULT_RANK, *, force: bool = False) -> None:
    out = Path(out)
    require(force or not out.exists(), "exists", f"{out} exists; pass --force to overwrite")
    out.write_bytes(pack_snapshot(read_bounded(source), rank))


# ── reader ──────────────────────────────────────────────────────────────────────────────

class Memory:
    """A verified, decoded container held in memory."""

    def __init__(self, envelope: dict[str, Any], rows: list[list[str]], vocab: list[str],
                 idf: np.ndarray, basis: np.ndarray, vectors: np.ndarray, *, path: Path | None = None,
                 sha256: str | None = None):
        self.envelope, self.rows, self.vocab, self.idf, self.basis, self.vectors = envelope, rows, vocab, idf, basis, vectors
        self.path, self.sha256 = path, sha256
        self.snapshot: dict[str, Any] = json.loads(envelope["snapshot_json"])
        self.records: dict[str, dict[str, Any]] = {r["id"]: r for r in self.snapshot["records"]}
        self._index = {w: j for j, w in enumerate(vocab)}

    @property
    def space_id(self) -> str:
        """SHA-256 of ``space_json``: identifies the coordinate system, and so the edition."""
        return self.envelope["sha256"]["space_json"]

    @property
    def k(self) -> int:
        return int(self.basis.shape[0])

    @property
    def indexed_ids(self) -> list[str]:
        return [row[0] for row in self.rows]

    @property
    def private(self) -> bool:
        return is_private(self.snapshot)

    def matched_terms(self, query: str) -> tuple[list[str], list[str]]:
        tokens = tokenize(query)
        return sorted({t for t in tokens if t in self._index}), sorted({t for t in tokens if t not in self._index})

    def search(self, query: str, limit: int = 3, min_score: float = SCORE_FLOOR) -> list[list]:
        """Top ``limit`` ``[record id, score]`` by descending score, then id (code point order).

        Scores are cosines in the file's own space, not calibrated confidences. Hits at or
        below ``min_score`` are dropped, so the list is empty when the cue shares no
        vocabulary with the file and shorter than ``limit`` when the rest is noise.
        """
        require(isinstance(limit, int) and limit >= 1, "limit", "limit must be a positive integer")
        z = project(query, self.vocab, self.idf, self.basis)
        if not np.any(z):
            return []
        hits = [[row[0], float(score)] for row, score in zip(self.rows, self.vectors @ z) if score > min_score]
        return sorted(hits, key=lambda h: (-h[1], h[0]))[:limit]

    def describe(self) -> dict[str, Any]:
        snap = self.snapshot
        return {
            "file": self.path.name if self.path else None,
            "sha256": self.sha256,
            "format": self.envelope["format"],
            "snapshot_format": snap["format"],
            "provider": snap["provider"],
            "owner": snap["owner"],
            "snapshot_date": snap["snapshot_date"],
            "visibility": snap["visibility"],
            "private": self.private,
            "records": len(snap["records"]),
            "indexed_records": len(self.rows),
            "skipped_records": skipped_records(snap),
            "terms": len(self.vocab),
            "rank": self.k,
            "space_id": self.space_id,
        }


def _replay_check(texts: list[str], vocab: list[str], idf: np.ndarray, basis: np.ndarray, vectors: np.ndarray) -> None:
    """Every shipped row must equal the projection of its text through the shipped space."""
    index = {w: j for j, w in enumerate(vocab)}
    for i, text in enumerate(texts):
        counts = Counter(tokenize(text))
        x = np.zeros(len(vocab))
        for term, count in counts.items():
            j = index.get(term)
            if j is not None:
                x[j] = count
        replay = unit((x * idf) @ basis.T)
        require(bool(np.max(np.abs(replay - vectors[i])) <= REPLAY_TOLERANCE), "replay",
                f"vector row {i} is not the projection of its record text")


def _closed_fit_check(texts: list[str], vocab: list[str], idf: np.ndarray) -> None:
    """The vocabulary and IDF must be derivable from the shipped texts alone."""
    counts = [Counter(tokenize(t)) for t in texts]
    expected_vocab, frequency = select_vocab(counts)
    require(expected_vocab == vocab, "closed_fit_vocab",
            "vocabulary is not the term set of the shipped records (encoder fitted on other text?)")
    expected_idf = smoothed_idf(vocab, frequency, len(texts))
    require(bool(np.allclose(expected_idf, idf, atol=IDF_TOLERANCE, rtol=0)), "closed_fit_idf",
            "idf was not computed from the shipped records")


def load_bytes(data: bytes, *, path: Path | None = None) -> Memory:
    """Validate a container completely and return a ``Memory``.

    Checks, in order: encoding, JSON, exactly six members and their types, canonical
    base64, the four checksums, snapshot structure, row binding, encoder method and
    space definition, shapes, finiteness, unit rows, replay, closed fit.
    """
    text = decode_document(data)
    envelope = parse_json(text, "container")
    require(isinstance(envelope, dict), "container_type", "container must be a JSON object")
    require(envelope.get("format") == FORMAT, "unknown_format", f"unknown format {envelope.get('format')!r}; only {FORMAT} is scored")
    require(set(envelope) == set(MEMBERS), "members", f"container must have exactly the members {', '.join(MEMBERS)}")
    for name in HASHED_MEMBERS:
        require(isinstance(envelope[name], str), "member_type", f"{name} must be a string")
    sums = envelope["sha256"]
    require(isinstance(sums, dict) and set(sums) == set(HASHED_MEMBERS) and all(isinstance(v, str) and _HEX64.match(v) for v in sums.values()),
            "sha256_shape", "sha256 must hold one lowercase hex digest per hashed member")
    vector_bytes = decode_base64(envelope["vectors_f32le"], "vectors_f32le")
    for name in HASHED_MEMBERS:
        value = vector_bytes if name == "vectors_f32le" else envelope[name].encode("utf-8")
        require(digest(value) == sums[name], "checksum", f"checksum {name} does not match")
    space = parse_json(envelope["space_json"], "space_json")
    rows = parse_json(envelope["rows_json"], "rows_json")
    snapshot = parse_json(envelope["snapshot_json"], "snapshot_json")
    expected_rows, texts = validate_snapshot(snapshot)
    require(expected_rows == rows, "row_binding", "text/row binding: rows_json does not match the snapshot's indexed texts")
    require(isinstance(space, dict) and space.get("method") == METHOD, "unknown_encoder", "unknown encoder; the file can be unpacked but not scored")
    vocab, k = space.get("vocab"), space.get("k")
    require(isinstance(vocab, list) and all(isinstance(w, str) for w in vocab), "space_definition", "vocab must be a list of strings")
    m = len(vocab)
    require(vocab == sorted(set(vocab)) and all(_VOCAB_WORD.fullmatch(w) for w in vocab), "space_definition", "vocab must be sorted, unique, lowercase ASCII words")
    require(isinstance(k, int) and not isinstance(k, bool) and 1 <= k <= min(m, MAX_RANK), "space_definition", f"k must be an integer from 1 to min({m}, {MAX_RANK})")
    idf = decode_f32(space.get("idf", ""), "idf")
    basis_flat = decode_f32(space.get("basis", ""), "basis")
    vectors_flat = np.frombuffer(vector_bytes, dtype="<f4")
    require(len(vector_bytes) % 4 == 0, "shape", "vectors_f32le is not a whole number of float32 values")
    require(len(idf) == m and len(basis_flat) == k * m and len(vectors_flat) == len(rows) * k, "shape", "idf, basis or vectors have the wrong shape")
    basis = basis_flat.reshape(k, m)
    vectors = vectors_flat.reshape(len(rows), k)
    require(all(np.isfinite(x).all() for x in (idf, basis, vectors)), "nonfinite", "idf, basis and vectors must be finite")
    require(bool(np.all(idf > 0)), "invalid_parameters", "idf must be positive")
    require(bool(np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=UNIT_TOLERANCE)), "non_unit_row", "every vector row must have unit norm")
    _replay_check(texts, vocab, idf, basis, vectors)
    _closed_fit_check(texts, vocab, idf)
    return Memory(envelope, rows, vocab, idf, basis, vectors, path=path, sha256=digest(data))


def load(path: str | Path) -> Memory:
    p = Path(path)
    return load_bytes(read_bounded(p), path=p)


def unpack_bytes(data: bytes, *, source_only: bool = False) -> bytes:
    """Return the exact snapshot bytes. With ``source_only`` the encoder may be unknown:
    only encoding, members, checksums, snapshot structure and row binding are checked."""
    if not source_only:
        return load_bytes(data).envelope["snapshot_json"].encode("utf-8")
    text = decode_document(data)
    envelope = parse_json(text, "container")
    require(isinstance(envelope, dict) and isinstance(envelope.get("format"), str) and envelope["format"].startswith("dot-memory/"),
            "unknown_format", "not a dot-memory container")
    require(all(isinstance(envelope.get(n), str) for n in HASHED_MEMBERS) and isinstance(envelope.get("sha256"), dict), "members", "container members missing")
    for name in HASHED_MEMBERS:
        value = decode_base64(envelope[name], name) if name == "vectors_f32le" else envelope[name].encode("utf-8")
        require(digest(value) == envelope["sha256"].get(name), "checksum", f"checksum {name} does not match")
    snapshot = parse_json(envelope["snapshot_json"], "snapshot_json")
    rows, _ = validate_snapshot(snapshot)
    require(rows == parse_json(envelope["rows_json"], "rows_json"), "row_binding", "rows_json does not match the snapshot")
    if envelope["format"] != FORMAT or parse_json(envelope["space_json"], "space_json").get("method") != METHOD:
        print("warning: unknown container version or encoder; snapshot recovered without scoring validation", file=sys.stderr)
    return envelope["snapshot_json"].encode("utf-8")


# ── functional API kept from the prototype ──────────────────────────────────────────────

def read(path: str | Path):
    """``(envelope, rows, vocab, idf, basis, vectors)`` exactly as the prototype returned them."""
    m = load(path)
    return m.envelope, m.rows, m.vocab, m.idf, m.basis, m.vectors


def search(path: str | Path, query: str, limit: int = 3, min_score: float = SCORE_FLOOR) -> list[list]:
    return load(path).search(query, limit, min_score)
