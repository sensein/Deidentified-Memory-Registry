#!/usr/bin/env node
// Compatibility entry point for the prototype's `node reader.mjs FILE QUERY`.
// The reader now lives in js/ (core.mjs, node.mjs, browser.mjs); this file only forwards to it.
import { main } from './js/node.mjs';
process.exitCode = await main(process.argv.slice(2));
