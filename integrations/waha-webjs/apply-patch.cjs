// Preserve navigation-logout state on the pinned vendor release; keep its guards.
const fs = require('node:fs');
const crypto = require('node:crypto');
const patch = require('./socket-patch.json');
const app = process.env.WAHA_VERIFY_ROOT || '/app';
const target = app + '/node_modules/whatsapp-web.js/src/Client.js';
const digest = text => crypto.createHash('sha256').update(text).digest('hex');
let source = fs.readFileSync(target, 'utf8');
if (digest(source) !== patch.source_sha256) throw new Error('Unexpected WEBJS source');
for (const {before, after} of patch.hunks) {
  if (source.split(before).length !== 2) throw new Error('Non-unique WEBJS patch hunk');
  source = source.replace(before, after);
}
if (digest(source) !== patch.result_sha256) throw new Error('Unexpected WEBJS patch result');
fs.writeFileSync(target, source);
const core = app + '/dist/core/engines/webjs/WebjsClientCore.js';
const coreSource = fs.readFileSync(core, 'utf8');
const marker = '        super(options);';
if (coreSource.split(marker).length !== 2) throw new Error('Unexpected WEBJS constructor');
fs.writeFileSync(core, coreSource.replace(marker,
  marker + "\n        require('/opt/waha-safe-events.cjs')(this);"));
