import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { openMemory, MemoryFormatError, compareCodePoints } from '../core.mjs';
import { load, sha256, decodeDocument } from '../node.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const FIXTURE = path.join(root, 'examples', 'research-notes.memory');
const RELEASE = path.join(root, 'releases', 'team-practice', 'team-practice.memory');
const text = fs.readFileSync(FIXTURE, 'utf8');
const open = t => openMemory(t, sha256);
const rejects = async (t, code) => { await assert.rejects(() => open(t), e => e instanceof MemoryFormatError && e.code === code, `expected ${code}`); };
const mutate = fn => { const a = JSON.parse(text); fn(a); return JSON.stringify(a); };
const rehash = (a, k) => { a.sha256[k] = sha256(k === 'vectors_f32le' ? Buffer.from(a[k], 'base64') : a[k]); };

test('fixture opens and ranks as the Python reader does', async () => {
  const m = await load(FIXTURE);
  assert.equal(m.search('camera clock calibration').map(h => h.id).join(','), 'demo:public:note:clock,demo:public:note:pulse,demo:public:note:graph');
  assert.equal(m.search('rights permission dataset')[0].id, 'demo:public:note:consent');
  assert.deepEqual(m.search('zzznomatch'), []);
  assert.equal(m.describe().rank, 6);
});

test('release edition opens, role cues land on the expected cards', async () => {
  const m = await load(RELEASE);
  assert.equal(m.spaceId, '0badfc52dcf7fa34e6b2c7bb8f8b609b2bb67965a55613498178be2806f178f2');
  for (const [q, want] of [['smallest test decision', 'r02'], ['observation inference unverified', 'r01'], ['permission publish audience', 'r03']]) assert.equal(m.search(q, 1)[0].id, want);
  assert.equal(m.private, false);
});

test('score floor drops float noise; min score is adjustable', async () => {
  const m = await load(FIXTURE);
  assert.ok(m.search('camera clock calibration', 10).every(h => h.score > 1e-6));
  assert.ok(m.search('camera clock calibration', 10, 0.5).length < m.search('camera clock calibration', 10, 0).length);
});

test('checksum, binding and member errors', async () => {
  await rejects(mutate(a => { a.rows_json += ' '; }), 'checksum');
  await rejects(mutate(a => { const s = JSON.parse(a.snapshot_json); s.records[0].text += ' Changed.'; a.snapshot_json = JSON.stringify(s); rehash(a, 'snapshot_json'); }), 'row_binding');
  await rejects(mutate(a => { a.extra = 1; }), 'members');
  await rejects(mutate(a => { delete a.rows_json; }), 'members');
  await rejects(mutate(a => { a.format = 'dot-memory/0.2'; }), 'unknown_format');
  await rejects('﻿' + text, 'encoding');
  await rejects(mutate(a => { a.vectors_f32le = a.vectors_f32le.slice(0, 8) + '\n' + a.vectors_f32le.slice(8); }), 'base64');
});

test('swapped vector rows fail the replay check; a foreign vocabulary fails closed fit', async () => {
  await rejects(mutate(a => {
    const sp = JSON.parse(a.space_json), k = sp.k, v = Buffer.from(a.vectors_f32le, 'base64');
    const row = Buffer.from(v.subarray(0, 4 * k)); v.copy(v, 0, 4 * k, 8 * k); row.copy(v, 4 * k);
    a.vectors_f32le = v.toString('base64'); rehash(a, 'vectors_f32le');
  }), 'replay');
  await rejects(mutate(a => {
    const sp = JSON.parse(a.space_json); sp.vocab[0] = 'aaaa'; a.space_json = JSON.stringify(sp); rehash(a, 'space_json');
  }), 'replay');
});

test('strict UTF-8 and code point ordering helpers', () => {
  assert.throws(() => decodeDocument(Buffer.from([0xff, 0xfe, 0x7b, 0x00])), e => e.code === 'encoding');
  assert.equal(compareCodePoints('a', 'b'), -1);
  assert.equal(compareCodePoints('\u{1F600}', '￿'), 1); // Python order: U+1F600 > U+FFFF
  assert.ok('\u{1F600}' < '￿'); // what plain JS comparison would say
});
