// Rewrites a GIF as the map's page does to play it slower, in Node, with a stand-in for the browser.
// Usage: node clip_speed.js <assets folder> <gif> <rate> <out>. Writes nothing when the page can't read the file.
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');

global.window = global;
global.document = { getElementById: () => null, querySelectorAll: () => [] };
vm.runInThisContext(fs.readFileSync(path.join(process.argv[2], 'clip-speed.js'), 'utf8'), { filename: 'clip-speed.js' });
const made = global.ClipSpeed.stretched(new Uint8Array(fs.readFileSync(process.argv[3])), Number(process.argv[4]));
if (made) fs.writeFileSync(process.argv[5], made);
