const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const { createRequire } = require('node:module');
const entry = require.resolve('../service/com.codex.jtvwebos.service/jio_service.js');
const serviceRequire = createRequire(entry);

function createBus() {
  const methods = new Map();
  class Service {
    register(name, handler) { methods.set(name, handler); }
  }
  vm.runInNewContext(fs.readFileSync(entry, 'utf8'), {
    require: (name) => name === 'webos-service' ? Service : serviceRequire(name),
    Buffer, Promise, setTimeout, clearTimeout
  });
  return (method, payload = {}) => new Promise((respond) => methods.get(method)({ payload, respond }));
}

test('service responds with the packaged version', async () => {
  const response = await createBus()('diagnostic/ping');
  assert.equal(response.version, require('../appinfo.json').version);
  assert.equal(response.returnValue, true);
});

test('signed-out service reports a sign-in requirement', async () => {
  const response = await createBus()('proxy/start');
  assert.equal(response.returnValue, false);
  assert.match(response.errorText, /Sign in/);
});

test('repeated sign-out and stop are safe', async () => {
  const call = createBus();
  for (let i = 0; i < 2; i++) {
    assert.equal((await call('auth/signOut')).signedOut, true);
    assert.equal((await call('proxy/stop')).stopped, true);
  }
  assert.equal((await call('proxy/start')).returnValue, false);
});
