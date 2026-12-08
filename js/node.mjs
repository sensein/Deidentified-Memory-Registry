#!/usr/bin/env node
// Node reader and command line: `node js/node.mjs FILE.memory [QUERY [LIMIT]]`.
// With a query, prints `[[id, score], ...]` (the prototype's output); without one, the description.
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { openMemory, MemoryFormatError, MAX_BYTES } from './core.mjs';

export const sha256 = x => createHash('sha256').update(x).digest('hex');

export function decodeDocument(bytes) {
  if (bytes.byteLength > MAX_BYTES) throw new MemoryFormatError('size', 'input larger than 32 MiB');
  if (bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf) throw new MemoryFormatError('encoding', 'a UTF-8 byte-order mark is not permitted');
  try { return new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(bytes); }
  catch { throw new MemoryFormatError('encoding', 'input is not UTF-8'); }
}

export async function load(path) {
  const stat = fs.statSync(path);
  if (stat.size > MAX_BYTES) throw new MemoryFormatError('size', 'file larger than 32 MiB');
  return openMemory(decodeDocument(fs.readFileSync(path)), sha256, { path });
}

export async function main(argv) {
  const [file, query, limit] = argv;
  if (!file) { console.error('usage: node js/node.mjs FILE.memory [QUERY [LIMIT]]'); return 2; }
  try {
    const memory = await load(file);
    if (query === undefined) console.log(JSON.stringify(memory.describe(), null, 2));
    else console.log(JSON.stringify(memory.search(query, limit ? Number(limit) : 3).map(h => [h.id, h.score])));
    return 0;
  } catch (e) {
    console.error(`mnemonic-relay: ${e.code || 'error'}: ${e.message}`);
    return 1;
  }
}

if (process.argv[1] && import.meta.url === new URL(`file://${process.argv[1]}`).href) {
  process.exitCode = await main(process.argv.slice(2));
}
