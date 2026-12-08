// Mnemonic Relay reader core: validate and search a `.memory` container (wire format
// dot-memory/0.1) with no dependencies. Pure functions over an already-decoded text;
// `node.mjs` and `browser.mjs` supply file access and SHA-256.
//
// The checks mirror the Python reader exactly (spec/CONFORMANCE.md): a file either
// opens in both or in neither, and the same cue returns the same ranking.

export const FORMAT = 'dot-memory/0.1';
export const SNAPSHOT_FORMAT = 'personal-memory/1.0';
export const METHOD = 'ascii-count-smoothidf-svd-f32/1';
export const MAX_BYTES = 32 * 1024 * 1024;
export const MAX_TERMS = 4096;
export const MAX_RANK = 128;
export const SCORE_FLOOR = 1e-6;
const MEMBERS = ['format', 'snapshot_json', 'rows_json', 'space_json', 'vectors_f32le', 'sha256'];
const HASHED = ['snapshot_json', 'rows_json', 'space_json', 'vectors_f32le'];
const REPLAY_TOLERANCE = 1e-4, IDF_TOLERANCE = 1e-6, UNIT_TOLERANCE = 2e-5;
const VISIBILITY = ['private', 'public_candidate'];

export class MemoryFormatError extends Error {
  constructor(code, message) { super(message || code); this.code = code; this.name = 'MemoryFormatError'; }
}
const fail = (code, message) => { throw new MemoryFormatError(code, message); };
const need = (ok, code, message) => { if (!ok) fail(code, message); };

export const tokenize = s => (String(s).match(/[A-Za-z0-9]+/g) || []).map(t => t.toLowerCase());
const isObject = x => x !== null && typeof x === 'object' && !Array.isArray(x);
const wellFormed = s => typeof s.isWellFormed === 'function' ? s.isWellFormed() : !/[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/.test(s);

export function compareCodePoints(a, b) {
  // Python compares str by code point; JS `<` compares UTF-16 code units. Match Python.
  const ia = a[Symbol.iterator](), ib = b[Symbol.iterator]();
  for (;;) {
    const x = ia.next(), y = ib.next();
    if (x.done && y.done) return 0;
    if (x.done) return -1;
    if (y.done) return 1;
    const cx = x.value.codePointAt(0), cy = y.value.codePointAt(0);
    if (cx !== cy) return cx < cy ? -1 : 1;
  }
}

export function decodeBase64(text, member) {
  need(typeof text === 'string', 'member_type', `${member} must be a string`);
  need(/^[A-Za-z0-9+/]*={0,2}$/.test(text) && text.length % 4 === 0, 'base64', `${member} is not canonical base64`);
  let raw;
  try { raw = atob(text); } catch { fail('base64', `${member} is not valid base64`); }
  const bytes = Uint8Array.from(raw, c => c.charCodeAt(0));
  let re = '';
  for (let i = 0; i < bytes.length; i += 0x8000) re += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  need(btoa(re) === text, 'base64', `${member} is not canonical base64`);
  return bytes;
}

export function decodeF32(bytes, member) {
  need(bytes.byteLength % 4 === 0, 'shape', `${member} is not a whole number of float32 values`);
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const out = new Float64Array(bytes.byteLength / 4);
  for (let i = 0; i < out.length; i++) out[i] = view.getFloat32(i * 4, true);
  return out;
}

export function parseJson(text, what) {
  need(!/(?:^|[^"\w])(?:NaN|Infinity|-Infinity)(?=[^"\w]|$)/.test(text.replace(/"(?:[^"\\]|\\.)*"/g, '""')), 'json', `${what} contains a non-JSON constant`);
  try { return JSON.parse(text); } catch (e) { fail('json', `${what} is not valid JSON: ${e.message}`); }
}

export function validateSnapshot(snapshot) {
  need(isObject(snapshot), 'snapshot_type', 'snapshot must be a JSON object');
  need(snapshot.format === SNAPSHOT_FORMAT, 'snapshot_format', 'unexpected snapshot format');
  need(VISIBILITY.includes(snapshot.visibility), 'visibility', 'snapshot visibility must be private or public_candidate');
  for (const k of ['provider', 'owner', 'snapshot_date']) need(typeof snapshot[k] === 'string' && snapshot[k], 'metadata', `snapshot ${k} must be a non-empty string`);
  for (const k of ['records', 'relations', 'external_reference_ids']) need(Array.isArray(snapshot[k]), 'snapshot_fields', `snapshot ${k} must be an array`);
  const ids = new Set();
  for (const r of snapshot.records) {
    need(isObject(r), 'record_type', 'every record must be an object');
    for (const k of ['id', 'kind', 'title', 'visibility', 'review', 'native_ref']) need(k in r, 'record_fields', `record is missing ${k}`);
    need(typeof r.id === 'string' && r.id, 'record_id', 'record id must be a non-empty string');
    need(VISIBILITY.includes(r.visibility), 'visibility', `record ${r.id} visibility must be private or public_candidate`);
    need(isObject(r.native_ref) && ['scope', 'source', 'id'].every(k => k in r.native_ref), 'native_ref', `record ${r.id} native_ref needs scope, source and id`);
    need(r.text === undefined || typeof r.text === 'string', 'record_text', `record ${r.id} text must be a string`);
    need(!ids.has(r.id), 'duplicate_record', 'duplicate record id');
    ids.add(r.id);
  }
  need(snapshot.external_reference_ids.every(x => typeof x === 'string'), 'external_refs', 'external_reference_ids must be strings');
  const endpoints = new Set([...ids, ...snapshot.external_reference_ids]);
  const edges = new Set();
  for (const e of snapshot.relations) {
    need(isObject(e) && ['id', 'from', 'to', 'relation'].every(k => k in e), 'relation_fields', 'relation needs id, from, to, relation');
    need(endpoints.has(e.from) && endpoints.has(e.to), 'dangling_edge', `relation ${e.id} points outside the snapshot`);
    need(!edges.has(e.id), 'duplicate_edge', 'duplicate relation id');
    edges.add(e.id);
  }
  const indexed = [];
  for (const r of snapshot.records) if (r.text && tokenize(r.text).length) {
    need(wellFormed(r.text), 'unicode', 'text is not well-formed Unicode (unpaired surrogate)');
    indexed.push(r);
  }
  return indexed;
}

function selectVocab(counts) {
  const df = new Map();
  for (const c of counts) for (const w of c.keys()) df.set(w, (df.get(w) || 0) + 1);
  const byFrequency = [...df.keys()].sort((a, b) => (df.get(b) - df.get(a)) || compareCodePoints(a, b)).slice(0, MAX_TERMS);
  return { vocab: byFrequency.sort(compareCodePoints), df };
}
const counter = words => { const c = new Map(); for (const w of words) c.set(w, (c.get(w) || 0) + 1); return c; };

function projectCounts(counts, vocab, index, idf, basis, k) {
  const m = vocab.length, x = new Float64Array(m);
  for (const [w, n] of counts) { const j = index.get(w); if (j !== undefined) x[j] = n * idf[j]; }
  const z = new Float64Array(k);
  for (let i = 0; i < k; i++) { let s = 0; const row = i * m; for (let j = 0; j < m; j++) if (x[j]) s += x[j] * basis[row + j]; z[i] = s; }
  let n = 0; for (const v of z) n += v * v; n = Math.sqrt(n);
  if (n <= 1e-12) return null;
  for (let i = 0; i < k; i++) z[i] /= n;
  return z;
}

/** Open a container from its decoded text. `sha256(bytesOrString)` must return a hex digest (async allowed). */
export async function openMemory(text, sha256, { path = null } = {}) {
  need(typeof text === 'string', 'encoding', 'input must be text');
  need(!text.startsWith('﻿'), 'encoding', 'a UTF-8 byte-order mark is not permitted');
  const envelope = parseJson(text, 'container');
  need(isObject(envelope), 'container_type', 'container must be a JSON object');
  need(envelope.format === FORMAT, 'unknown_format', `unknown format ${JSON.stringify(envelope.format)}; only ${FORMAT} is scored`);
  const keys = Object.keys(envelope).sort();
  need(keys.length === MEMBERS.length && [...MEMBERS].sort().every((k, i) => k === keys[i]), 'members', `container must have exactly the members ${MEMBERS.join(', ')}`);
  for (const k of HASHED) need(typeof envelope[k] === 'string', 'member_type', `${k} must be a string`);
  const sums = envelope.sha256;
  need(isObject(sums) && Object.keys(sums).sort().join() === [...HASHED].sort().join() && HASHED.every(k => /^[0-9a-f]{64}$/.test(sums[k])), 'sha256_shape', 'sha256 must hold one lowercase hex digest per hashed member');
  const vectorBytes = decodeBase64(envelope.vectors_f32le, 'vectors_f32le');
  for (const k of HASHED) need(await sha256(k === 'vectors_f32le' ? vectorBytes : envelope[k]) === sums[k], 'checksum', `checksum ${k} does not match`);
  const space = parseJson(envelope.space_json, 'space_json'), rows = parseJson(envelope.rows_json, 'rows_json'), snapshot = parseJson(envelope.snapshot_json, 'snapshot_json');
  const indexed = validateSnapshot(snapshot);
  const expected = [];
  for (const r of indexed) expected.push([r.id, await sha256(r.text)]);
  need(JSON.stringify(expected) === JSON.stringify(rows), 'row_binding', 'text/row binding: rows_json does not match the snapshot\'s indexed texts');
  need(isObject(space) && space.method === METHOD, 'unknown_encoder', 'unknown encoder; the file can be unpacked but not scored');
  const vocab = space.vocab, k = space.k;
  need(Array.isArray(vocab) && vocab.every(w => typeof w === 'string' && /^[a-z0-9]+$/.test(w)), 'space_definition', 'vocab must be a list of lowercase ASCII words');
  const m = vocab.length;
  need(vocab.every((w, i) => i === 0 || compareCodePoints(vocab[i - 1], w) < 0), 'space_definition', 'vocab must be sorted and unique');
  need(Number.isInteger(k) && k >= 1 && k <= Math.min(m, MAX_RANK), 'space_definition', `k must be an integer from 1 to min(${m}, ${MAX_RANK})`);
  const idf = decodeF32(decodeBase64(space.idf ?? '', 'idf'), 'idf');
  const basis = decodeF32(decodeBase64(space.basis ?? '', 'basis'), 'basis');
  const vectors = decodeF32(vectorBytes, 'vectors_f32le');
  need(idf.length === m && basis.length === k * m && vectors.length === rows.length * k, 'shape', 'idf, basis or vectors have the wrong shape');
  for (const xs of [idf, basis, vectors]) for (const v of xs) need(Number.isFinite(v), 'nonfinite', 'idf, basis and vectors must be finite');
  need(idf.every(v => v > 0), 'invalid_parameters', 'idf must be positive');
  for (let r = 0; r < rows.length; r++) { let s = 0; for (let i = 0; i < k; i++) s += vectors[r * k + i] ** 2; need(Math.abs(Math.sqrt(s) - 1) <= UNIT_TOLERANCE, 'non_unit_row', 'every vector row must have unit norm'); }
  const index = new Map(vocab.map((w, j) => [w, j]));
  const counts = indexed.map(r => counter(tokenize(r.text)));
  counts.forEach((c, r) => {
    const z = projectCounts(c, vocab, index, idf, basis, k);
    need(z !== null, 'replay', `vector row ${r} is not the projection of its record text`);
    for (let i = 0; i < k; i++) need(Math.abs(z[i] - vectors[r * k + i]) <= REPLAY_TOLERANCE, 'replay', `vector row ${r} is not the projection of its record text`);
  });
  const { vocab: expectedVocab, df } = selectVocab(counts);
  need(expectedVocab.length === m && expectedVocab.every((w, j) => w === vocab[j]), 'closed_fit_vocab', 'vocabulary is not the term set of the shipped records (encoder fitted on other text?)');
  const n = counts.length;
  vocab.forEach((w, j) => need(Math.abs(Math.fround(1 + Math.log((1 + n) / (1 + df.get(w)))) - idf[j]) <= IDF_TOLERANCE, 'closed_fit_idf', 'idf was not computed from the shipped records'));

  const records = Object.fromEntries(snapshot.records.map(r => [r.id, r]));
  const isPrivate = snapshot.visibility === 'private' || snapshot.records.some(r => r.visibility === 'private');
  const search = (query, limit = 3, minScore = SCORE_FLOOR) => {
    need(Number.isInteger(limit) && limit >= 1, 'limit', 'limit must be a positive integer');
    const z = projectCounts(counter(tokenize(query || '')), vocab, index, idf, basis, k);
    if (z === null) return [];
    const hits = [];
    rows.forEach(([id], r) => { let s = 0; for (let i = 0; i < k; i++) s += z[i] * vectors[r * k + i]; if (s > minScore) hits.push({ id, score: s, title: records[id].title, text: records[id].text }); });
    hits.sort((p, q) => (q.score - p.score) || compareCodePoints(p.id, q.id));
    return hits.slice(0, limit);
  };
  const describe = () => ({
    file: path, format: envelope.format, snapshot_format: snapshot.format, provider: snapshot.provider, owner: snapshot.owner,
    snapshot_date: snapshot.snapshot_date, visibility: snapshot.visibility, private: isPrivate, records: snapshot.records.length,
    indexed_records: rows.length, skipped_records: snapshot.records.filter(r => r.text && !tokenize(r.text).length).map(r => r.id),
    terms: m, rank: k, space_id: sums.space_json,
  });
  return { envelope, snapshot, records, rows, vocab, k, spaceId: sums.space_json, private: isPrivate, search, describe };
}
