// Sandbox Docker vekili süzgeci (ADR-042). Docker soketi makinede kök demektir; sandbox-service'e yalnızca
// şunlar geçer: kısıtları taşıyan `hisar-sandbox` konteyneri oluşturmak ve YALNIZCA bu etiketli konteynerlerde
// başlat / bekle / öldür / sil / exec / arşiv. Oluşturma gövdesi BEYAZ LİSTE ile denetlenir: bilinmeyen alan
// kendiliğinden geçmez. Ayarlar ortamdan (nginx `env` + process.env): izinli imaj, çalışma zamanı, tavanlar.

var LABEL = 'hisar-sandbox';
// Docker'a ham erişim: yalnızca bu konteynerin içinde 127.0.0.1:2376 (nginx.conf › raw sunucusu)
var RAW = 'http://127.0.0.1:2376';

function env(name, fallback) {
  var v = process.env[name];
  return v === undefined || v === '' ? fallback : v;
}

function cfg() {
  return {
    image: env('SANDBOX_IMAGE', 'hisar-sandbox:2'),
    // Sunucuda yalnızca runsc. runc yalnızca geliştirme bayrağıyla (SANDBOX_DEV_RUNC=1, make check-env sunucuda yasaklar)
    runtimes: env('SANDBOX_DEV_RUNC', '') === '1' ? ['runsc', 'runc'] : ['runsc'],
    maxMemory: Number(env('SANDBOX_MAX_MEMORY_BYTES', String(2048 * 1024 * 1024))),
    maxNanoCpus: Number(env('SANDBOX_MAX_NANO_CPUS', String(2 * 1e9))),
    maxPids: Number(env('SANDBOX_MAX_PIDS', '256')),
    maxTmpfsMb: Number(env('SANDBOX_MAX_TMPFS_MB', '1024')),
    // ADR-053: kurumun izin listesi olan oturum yalnızca bu iç ağa bağlanabilir (boşsa ağ hiç açılmaz)
    network: env('SANDBOX_NETWORK', ''),
  };
}

// --- oluşturma gövdesi ------------------------------------------------------------------------------------
var TOP_KEYS = ['Image', 'Cmd', 'User', 'WorkingDir', 'Env', 'Labels', 'HostConfig', 'NetworkDisabled',
  'AttachStdin', 'AttachStdout', 'AttachStderr', 'Tty', 'OpenStdin', 'StopTimeout'];
var HOST_KEYS = ['Runtime', 'NetworkMode', 'Privileged', 'CapDrop', 'ReadonlyRootfs', 'SecurityOpt', 'Tmpfs',
  'Memory', 'MemorySwap', 'NanoCpus', 'PidsLimit', 'AutoRemove', 'Init', 'Dns'];

function onlyKeys(obj, allowed) {
  for (var k in obj) {
    if (Object.prototype.hasOwnProperty.call(obj, k) && allowed.indexOf(k) < 0) return k;
  }
  return null;
}

function tmpfsOk(tmpfs, maxMb) {
  if (!tmpfs || typeof tmpfs !== 'object') return false;
  var paths = Object.keys(tmpfs);
  if (paths.length < 1 || paths.length > 2) return false;
  for (var i = 0; i < paths.length; i++) {
    if (paths[i] !== '/workspace' && paths[i] !== '/tmp') return false;
    var m = /(^|,)size=(\d+)m(,|$)/.exec(String(tmpfs[paths[i]]));
    if (!m || Number(m[2]) < 1 || Number(m[2]) > maxMb) return false;
    if (String(tmpfs[paths[i]]).indexOf('exec') >= 0 && String(tmpfs[paths[i]]).indexOf('noexec') < 0 &&
        paths[i] === '/tmp') return false;
  }
  return true;
}

// Saf işlev: test edilebilir. Hata metni ya da null döner.
function checkCreate(body, c) {
  if (!body || typeof body !== 'object') return 'gövde JSON nesnesi olmalı';
  var extra = onlyKeys(body, TOP_KEYS);
  if (extra) return 'izinsiz alan: ' + extra;
  if (body.Image !== c.image) return 'izinsiz imaj';
  if (!body.Labels || body.Labels[LABEL] !== '1') return 'etiket eksik';
  if (!body.User || /^(0|root)(:|$)/.test(String(body.User))) return 'kök kullanıcı yasak';
  if (body.Tty || body.OpenStdin || body.AttachStdin) return 'etkileşimli konteyner yasak';
  var h = body.HostConfig;
  if (!h || typeof h !== 'object') return 'HostConfig gerekli';
  extra = onlyKeys(h, HOST_KEYS);
  if (extra) return 'izinsiz HostConfig alanı: ' + extra;
  if (c.runtimes.indexOf(h.Runtime) < 0) return 'izinsiz çalışma zamanı';
  // Ağ: ya hiç yok (none + NetworkDisabled) ya da YALNIZCA sandbox iç ağı, DNS kapalı (ad çözümü vekilde)
  if (h.NetworkMode === 'none') {
    if (body.NetworkDisabled !== true) return 'ağ kapalı olmalı';
    if (h.Dns !== undefined) return 'ağsız konteynerde Dns yok';
  } else if (c.network && h.NetworkMode === c.network) {
    if (body.NetworkDisabled !== false) return 'ağlı konteynerde NetworkDisabled false olmalı';
    if (!Array.isArray(h.Dns) || h.Dns.length !== 1 || h.Dns[0] !== '127.0.0.1') return 'Dns yalnızca 127.0.0.1';
  } else {
    return 'ağ kipi none ya da sandbox ağı olmalı';
  }
  if (h.Privileged !== false) return 'ayrıcalıklı konteyner yasak';
  if (!Array.isArray(h.CapDrop) || h.CapDrop.length !== 1 || h.CapDrop[0] !== 'ALL') return 'CapDrop=ALL zorunlu';
  if (h.ReadonlyRootfs !== true) return 'kök salt okunur olmalı';
  if (!Array.isArray(h.SecurityOpt) || h.SecurityOpt.indexOf('no-new-privileges') < 0 ||
      h.SecurityOpt.some(function (o) { return o !== 'no-new-privileges'; })) return 'SecurityOpt yalnızca no-new-privileges';
  if (!tmpfsOk(h.Tmpfs, c.maxTmpfsMb)) return 'tmpfs yalnızca /workspace ve /tmp, boyutlu';
  if (!(h.Memory > 0 && h.Memory <= c.maxMemory)) return 'bellek sınırı zorunlu';
  if (h.MemorySwap !== undefined && h.MemorySwap !== h.Memory) return 'takas yasak';
  if (!(h.NanoCpus > 0 && h.NanoCpus <= c.maxNanoCpus)) return 'CPU sınırı zorunlu';
  if (!(h.PidsLimit > 0 && h.PidsLimit <= c.maxPids)) return 'süreç sınırı zorunlu';
  if (h.Init !== undefined && h.Init !== true) return 'Init yalnızca true';
  if (body.Env !== undefined && (!Array.isArray(body.Env) || body.Env.length > 12)) return 'ortam değişkeni sınırı';
  return null;
}

async function create(r) {
  if (r.method !== 'POST') { r.return(405); return; }
  var body;
  try {
    body = JSON.parse(r.requestText || '');
  } catch (e) {
    r.return(400, 'sandbox-docker-api: geçersiz JSON');
    return;
  }
  var err = checkCreate(body, cfg());
  if (err) {
    r.error('sandbox-docker-api: oluşturma reddedildi: ' + err);
    r.return(403, 'sandbox-docker-api: ' + err);
    return;
  }
  var res = await ngx.fetch(RAW + '/containers/create', { method: 'POST', body: JSON.stringify(body),
    headers: { 'Content-Type': 'application/json' } });
  r.headersOut['Content-Type'] = 'application/json';
  r.return(res.status, await res.text());
}

// --- kimliğe dayalı uçlar: auth_request ile etiket denetimi --------------------------------------------------
async function labelled(id) {
  var res = await ngx.fetch(RAW + '/containers/' + id + '/json');
  if (res.status !== 200) return false;
  try {
    var c = JSON.parse(await res.text());
    return !!(c.Config && c.Config.Labels && c.Config.Labels[LABEL] === '1');
  } catch (e) {
    return false;
  }
}

async function authorize(r) {
  var uri = r.variables.request_uri.split('?')[0].replace(/^\/v[0-9.]+/, '');
  var m = /^\/containers\/([A-Za-z0-9_.-]+)(\/|$)/.exec(uri);
  var id = m ? m[1] : null;
  var e = /^\/exec\/([A-Za-z0-9]+)\//.exec(uri);
  if (e) {
    var res = await ngx.fetch(RAW + '/exec/' + e[1] + '/json');
    if (res.status !== 200) { r.return(403); return; }
    try { id = JSON.parse(await res.text()).ContainerID; } catch (x) { r.return(403); return; }
  }
  if (!id || !(await labelled(id))) { r.return(403); return; }
  r.return(204);
}

// Liste: yalnızca sandbox konteynerleri (süpürücü). Filtre sunucuda zorlanır; yanıt beyaz listede.
async function list(r) {
  var filters = encodeURIComponent(JSON.stringify({ label: [LABEL + '=1'] }));
  var res = await ngx.fetch(RAW + '/containers/json?all=1&filters=' + filters);
  if (res.status !== 200) { r.return(502); return; }
  var items = JSON.parse(await res.text()).map(function (c) {
    return { Id: c.Id, Created: c.Created, State: c.State, Labels: c.Labels };
  });
  r.headersOut['Content-Type'] = 'application/json';
  r.return(200, JSON.stringify(items));
}

// İnceleme: yalnızca durum (Env, Cmd dönmez)
async function inspect(r) {
  var id = /containers\/([A-Za-z0-9_.-]+)\/json/.exec(r.uri)[1];
  var res = await ngx.fetch(RAW + '/containers/' + id + '/json');
  if (res.status !== 200) { r.return(res.status); return; }
  var c = JSON.parse(await res.text());
  if (!(c.Config && c.Config.Labels && c.Config.Labels[LABEL] === '1')) { r.return(403); return; }
  r.headersOut['Content-Type'] = 'application/json';
  r.return(200, JSON.stringify({ Id: c.Id, State: c.State && { Status: c.State.Status, Running: c.State.Running,
    ExitCode: c.State.ExitCode, OOMKilled: c.State.OOMKilled } }));
}

export default { create, authorize, list, inspect, checkCreate };
