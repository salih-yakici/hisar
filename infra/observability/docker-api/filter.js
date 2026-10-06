// Docker API yanıtlarından sır taşıyabilen alanları ayıklar (3. tur Y5). Konteyner incelemesi (inspect)
// ortam değişkenlerini (Config.Env: parolalar, anahtarlar) ve komut satırını (redis ACL parolaları) döndürür;
// Alloy yalnızca ad, etiket, TTY ve durumu kullanır. Beyaz liste: yeni alan kendiliğinden geçmez.

function pick(obj, keys) {
  var out = {};
  if (!obj) return out;
  for (var i = 0; i < keys.length; i++) {
    if (obj[keys[i]] !== undefined) out[keys[i]] = obj[keys[i]];
  }
  return out;
}

async function relay(r, shape) {
  const res = await r.subrequest('/_raw' + r.uri, { args: r.variables.args || '' });
  if (res.status !== 200) {
    r.return(res.status, res.responseText);
    return;
  }
  let body;
  try {
    body = JSON.parse(res.responseText);
  } catch (e) {
    r.return(502, 'docker-api: geçersiz yanıt');
    return;
  }
  r.headersOut['Content-Type'] = 'application/json';
  r.return(200, JSON.stringify(shape(body)));
}

function inspect(r) {
  return relay(r, (c) => Object.assign(
    pick(c, ['Id', 'Created', 'Name', 'Image', 'RestartCount', 'Driver']),
    {
      State: pick(c.State, ['Status', 'Running', 'Paused', 'Restarting', 'Pid', 'StartedAt', 'FinishedAt', 'ExitCode']),
      Config: pick(c.Config, ['Hostname', 'Image', 'Labels', 'Tty']),
      HostConfig: pick(c.HostConfig, ['LogConfig', 'NetworkMode']),
      NetworkSettings: { Networks: c.NetworkSettings ? c.NetworkSettings.Networks : {} },
    }));
}

function list(r) {
  return relay(r, (items) => items.map((c) => pick(c,
    ['Id', 'Names', 'Image', 'ImageID', 'Created', 'Ports', 'Labels', 'State', 'Status', 'HostConfig',
     'NetworkSettings'])));
}

// Prometheus: konteyner kimliği → adı (cAdvisor ham cgroup kipinde yalnızca kimlik bilir; Alloy soketsiz).
// Yalnızca kimlik, ad ve compose projesi (Alloy başka projeleri atar); etiket değerleri kaçışlanır.
async function metrics(r) {
  const res = await r.subrequest('/_raw/containers/json', { args: '' });
  if (res.status !== 200) {
    r.return(502, 'docker-api: liste alınamadı');
    return;
  }
  var items = JSON.parse(res.responseText);
  var esc = function (v) { return String(v).replace(/\\/g, '\\\\').replace(/"/g, '\\"').replace(/\n/g, ''); };
  var lines = ['# HELP docker_container_info Çalışan konteynerin kimliği ve adı.', '# TYPE docker_container_info gauge'];
  for (var i = 0; i < items.length; i++) {
    var name = (items[i].Names && items[i].Names[0] || '').replace(/^\//, '');
    var project = (items[i].Labels || {})['com.docker.compose.project'] || '';
    lines.push('docker_container_info{container_id="' + esc(items[i].Id) + '",name="' + esc(name) +
               '",compose_project="' + esc(project) + '"} 1');
  }
  r.headersOut['Content-Type'] = 'text/plain; version=0.0.4';
  r.return(200, lines.join('\n') + '\n');
}

export default { inspect, list, metrics };
