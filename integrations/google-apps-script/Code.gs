// Proprietățile scriptului: MAIL_SIGNING_SECRET și PUBLIC_ORIGIN (originea HTTPS a site-ului).
function doPost(event) {
  function response(ok) {
    return ContentService.createTextOutput(JSON.stringify({ok: ok}))
      .setMimeType(ContentService.MimeType.JSON);
  }
  try {
    const raw = event.postData.contents;
    if (raw.length > 3000) return response(false);
    const props = PropertiesService.getScriptProperties();
    const secret = props.getProperty('MAIL_SIGNING_SECRET') || '';
    const origin = props.getProperty('PUBLIC_ORIGIN') || '';
    const body = JSON.parse(raw);
    if (secret.length < 32 || !/^https:\/\/[a-z\d.-]+$/i.test(origin) ||
        typeof body.payload !== 'string' || !/^[a-f\d]{64}$/.test(body.signature)) return response(false);
    const expected = Utilities.computeHmacSha256Signature(body.payload, secret)
      .map(function (b) { return ('0' + (b & 255).toString(16)).slice(-2); }).join('');
    let diff = 0;
    for (let i = 0; i < expected.length; i++) diff |= expected.charCodeAt(i) ^ body.signature.charCodeAt(i);
    if (diff !== 0) return response(false);
    const data = JSON.parse(Utilities.newBlob(Utilities.base64Decode(body.payload)).getDataAsString('UTF-8'));
    const now = Math.floor(Date.now() / 1000);
    if (!Number.isInteger(data.ts) || Math.abs(now - data.ts) > 180 ||
        !/^[a-f\d]{32}$/.test(data.nonce)) return response(false);
    const probe = data.purpose === 'diagnostic';
    if (!probe && (!/^[a-zA-Z\d_-]{43}$/.test(data.token) ||
        !['confirmare', 'resetare'].includes(data.purpose) || typeof data.to !== 'string' ||
        data.to.length > 100 || !/^[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$/.test(data.to))) return response(false);
    const key = 'nonce_' + data.nonce;
    const lock = LockService.getScriptLock();
    lock.waitLock(3000);
    try {
      if (props.getProperty(key)) return response(false);
      const entries = props.getProperties();
      Object.keys(entries).forEach(function (k) {
        if (k.startsWith('nonce_') && Number(entries[k]) < now) props.deleteProperty(k);
      });
      props.setProperty(key, String(data.ts + 181));
    } finally { lock.releaseLock(); }
    if (probe) return response(origin === 'https://fitnessmanagerbd2.onrender.com' && MailApp.getRemainingDailyQuota() > 0);
    const subject = data.purpose === 'confirmare' ? 'Confirmă adresa de e-mail' : 'Resetează parola';
    const link = origin + '/interfata/#/' + data.purpose + '?token=' + data.token;
    MailApp.sendEmail({to: data.to, subject: 'Fitness Manager · ' + subject,
      body: subject + ' în Fitness Manager:\n' + link + '\nDacă nu ai solicitat acest mesaj, îl poți ignora.'});
    return response(true);
  } catch (error) {
    return response(false);
  }
}
