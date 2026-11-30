const test = require('node:test');
const assert = require('node:assert/strict');
const { sanitizeWebOsHlsManifest, rewriteDashManifest } = require('../service/com.codex.jtvwebos.service/hls_utils');

test('HLS cleanup preserves segment ordering and duration', () => {
  const input = '#EXTM3U\r\n#EXT-X-ALLOW-CACHE:YES\r\n#EXTINF:4,\r\nfirst.ts\r\n#EXTINF:3,\r\nnext.ts';
  assert.equal(sanitizeWebOsHlsManifest(input), '#EXTM3U\n#EXTINF:4,\nfirst.ts\n#EXTINF:3,\nnext.ts');
});

test('non-playlist response passes through unchanged', () => {
  assert.equal(sanitizeWebOsHlsManifest('Service unavailable'), 'Service unavailable');
});

const manifestUrl = 'https://example.test/tv/live.mpd?session=fixture';
test('DASH sets the directory for relative segments', () => {
  assert.equal(rewriteDashManifest('<MPD><Period/></MPD>', manifestUrl),
    '<MPD><BaseURL>https://example.test/tv/</BaseURL><Period/></MPD>');
});
test('DASH preserves an absolute base', () => {
  const text = '<MPD><BaseURL>https://example.test/media/</BaseURL></MPD>';
  assert.equal(rewriteDashManifest(text, manifestUrl), text);
});
test('DASH resolves an existing relative base', () => {
  assert.equal(rewriteDashManifest('<MPD><BaseURL>media/</BaseURL></MPD>', manifestUrl),
    '<MPD><BaseURL>https://example.test/tv/media/</BaseURL></MPD>');
});
