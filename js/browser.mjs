// Browser reader: `const memory = await openMemoryText(await file.text()); memory.search('smallest test decision')`.
// Uses WebCrypto for SHA-256; nothing leaves the page.
import { openMemory, MemoryFormatError } from './core.mjs';

const encoder = new TextEncoder();
const hex = buffer => Array.from(new Uint8Array(buffer), b => b.toString(16).padStart(2, '0')).join('');
export const sha256 = async x => hex(await crypto.subtle.digest('SHA-256', typeof x === 'string' ? encoder.encode(x) : x));

export async function openMemoryBytes(bytes, name = null) {
  if (bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf) throw new MemoryFormatError('encoding', 'a UTF-8 byte-order mark is not permitted');
  let text;
  try { text = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(bytes); }
  catch { throw new MemoryFormatError('encoding', 'input is not UTF-8'); }
  return openMemory(text, sha256, { path: name });
}

export const openMemoryText = (text, name = null) => openMemory(text, sha256, { path: name });
export { MemoryFormatError };
