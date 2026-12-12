// Test de contract local. Citește un plic semnat de Flask de pe stdin.
// MailApp, LockService, PropertiesService și ContentService sunt simulate.
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const {secret, envelope} = JSON.parse(fs.readFileSync(0, 'utf8'));
const properties = new Map([['MAIL_SIGNING_SECRET', secret], ['PUBLIC_ORIGIN', 'https://fitness.example.test']]);
const messages = [];
const context = {
  PropertiesService: {getScriptProperties: () => ({
    getProperty: k => properties.get(k), setProperty: (k, v) => properties.set(k, v),
    deleteProperty: k => properties.delete(k), getProperties: () => Object.fromEntries(properties),
  })},
  ContentService: {MimeType: {JSON: 'json'}, createTextOutput: text => ({setMimeType: () => JSON.parse(text)})},
  LockService: {getScriptLock: () => ({waitLock() {}, releaseLock() {}})},
  Utilities: {
    computeHmacSha256Signature: (value, key) => Array.from(crypto.createHmac('sha256', key).update(value).digest()),
    base64Decode: value => Buffer.from(value, 'base64'), newBlob: bytes => ({getDataAsString: () => bytes.toString()}),
  },
  MailApp: {getRemainingDailyQuota: () => 10, sendEmail: message => messages.push(message)},
};
vm.createContext(context);
vm.runInContext(fs.readFileSync(path.join(__dirname, 'Code.gs'), 'utf8'), context);
const post = data => context.doPost({postData: {contents: JSON.stringify(data)}}).ok;
assert.equal(post({...envelope, signature: '0'.repeat(64)}), false);
const data = JSON.parse(Buffer.from(envelope.payload, 'base64'));
function signed(changes) {
  const payload = Buffer.from(JSON.stringify({...data, ...changes})).toString('base64');
  return {payload, signature: crypto.createHmac('sha256', secret).update(payload).digest('hex')};
}
assert.equal(post(signed({ts: data.ts - 360})), false);
assert.equal(post(signed({to: 'a@example.test,b@example.test'})), false);
assert.equal(post(envelope), true);
assert.equal(post(envelope), false);
assert.equal(messages.length, 1);
assert.equal(messages[0].to, data.to);
assert.ok(messages[0].body.includes('https://fitness.example.test/interfata/#/' + data.purpose + '?token=' + data.token));

properties.set('PUBLIC_ORIGIN', 'https://fitnessmanagerbd2.onrender.com');
const diagnostic = signed({purpose: 'diagnostic', nonce: '0'.repeat(32), to: undefined, token: undefined});
assert.equal(post(diagnostic), true);
assert.equal(post(diagnostic), false);
assert.equal(messages.length, 1);
