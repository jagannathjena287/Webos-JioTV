// Stage only the files required by the TV. Always keep build output outside staging.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

const root = path.resolve(__dirname, '..');
const stage = fs.mkdtempSync(path.join(os.tmpdir(), 'jtv-package-'));
const app = path.join(stage, 'app');
const serviceId = 'com.codex.jtvwebos.service';
const service = path.join(stage, serviceId);
const output = path.join(root, 'dist');
const cli = process.platform === 'win32' ? 'ares-package.cmd' : 'ares-package';

function copyFiles(files, source, destination) {
  for (const file of files) {
    const target = path.join(destination, file);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.copyFileSync(path.join(source, file), target);
  }
}

try {
  copyFiles(['appinfo.json', 'index.html', 'styles.css', 'app.js', 'remote-controls.js',
    'icon.png', 'largeIcon.png', 'webOSTVjs-1.2.13/webOSTV.js', 'shaka-player.compiled.js',
    'SHAKA-LICENSE.txt'], root, app);
  copyFiles(['package.json', 'services.json', 'jio_service.js', 'hls_utils.js'],
    path.join(root, 'service', serviceId), service);
  fs.mkdirSync(output, { recursive: true });
  // Relative paths avoid quoting temporary directory names in the Windows shell.
  execFileSync(cli, ['-o', 'output', 'app', serviceId], {
    cwd: stage, stdio: 'inherit', shell: process.platform === 'win32'
  });
  const { id, version } = require('../appinfo.json');
  const name = id + '_' + version + '_all.ipk';
  fs.copyFileSync(path.join(stage, 'output', name), path.join(output, name));
} finally {
  fs.rmSync(stage, { recursive: true, force: true });
}
