// Vekil süzgecinin birim testi (ADR-042): node sandbox/docker-api/filter.test.mjs (CI: make sandbox-filter-test)
import assert from "node:assert/strict"

globalThis.ngx = {}
process.env.SANDBOX_IMAGE = "hisar-sandbox:1"
const { default: f } = await import("./filter.js")
const cfg = { image: "hisar-sandbox:1", runtimes: ["runsc"], maxMemory: 2 ** 31, maxNanoCpus: 2e9, maxPids: 256, maxTmpfsMb: 1024 }
const good = () => ({
  Image: "hisar-sandbox:1", Cmd: ["sleep", "60"], User: "10001:10001", WorkingDir: "/workspace", Env: ["HOME=/tmp"],
  Labels: { "hisar-sandbox": "1" }, NetworkDisabled: true,
  HostConfig: { Runtime: "runsc", NetworkMode: "none", Privileged: false, CapDrop: ["ALL"], ReadonlyRootfs: true,
    SecurityOpt: ["no-new-privileges"], Tmpfs: { "/workspace": "rw,noexec,size=100m", "/tmp": "rw,noexec,size=20m" },
    Memory: 512 * 2 ** 20, MemorySwap: 512 * 2 ** 20, NanoCpus: 1e9, PidsLimit: 64, AutoRemove: true, Init: true },
})
assert.equal(f.checkCreate(good(), cfg), null)
const cases = {
  "ayrıcalıklı": (b) => { b.HostConfig.Privileged = true },
  "bind": (b) => { b.HostConfig.Binds = ["/:/host"] },
  "mounts": (b) => { b.HostConfig.Mounts = [{ Type: "bind", Source: "/", Target: "/h" }] },
  "devices": (b) => { b.HostConfig.Devices = [{ PathOnHost: "/dev/sda" }] },
  "capadd": (b) => { b.HostConfig.CapAdd = ["SYS_ADMIN"] },
  "capdrop eksik": (b) => { b.HostConfig.CapDrop = [] },
  "ağ": (b) => { b.HostConfig.NetworkMode = "host" },
  "ağ açık": (b) => { b.NetworkDisabled = false },
  "runc (sunucu)": (b) => { b.HostConfig.Runtime = "runc" },
  "imaj": (b) => { b.Image = "alpine" },
  "kök": (b) => { b.User = "0:0" },
  "root": (b) => { b.User = "root" },
  "etiket": (b) => { b.Labels = {} },
  "yazılabilir kök": (b) => { b.HostConfig.ReadonlyRootfs = false },
  "seccomp kapalı": (b) => { b.HostConfig.SecurityOpt = ["no-new-privileges", "seccomp=unconfined"] },
  "tmpfs başka yol": (b) => { b.HostConfig.Tmpfs = { "/etc": "size=1m" } },
  "tmpfs boyutsuz": (b) => { b.HostConfig.Tmpfs = { "/workspace": "rw" } },
  "tmpfs dev": (b) => { b.HostConfig.Tmpfs = { "/workspace": "rw,size=99999m" } },
  "bellek yok": (b) => { b.HostConfig.Memory = 0 },
  "bellek tavan": (b) => { b.HostConfig.Memory = 2 ** 40 },
  "takas": (b) => { b.HostConfig.MemorySwap = -1 },
  "cpu": (b) => { b.HostConfig.NanoCpus = 0 },
  "pids": (b) => { b.HostConfig.PidsLimit = 0 },
  "pid host": (b) => { b.HostConfig.PidMode = "host" },
  "ipc host": (b) => { b.HostConfig.IpcMode = "host" },
  "port": (b) => { b.HostConfig.PortBindings = { "80/tcp": [{}] } },
  "tty": (b) => { b.Tty = true },
  "stdin": (b) => { b.OpenStdin = true },
  "bilinmeyen alan": (b) => { b.Volumes = { "/x": {} } },
  "entrypoint": (b) => { b.Entrypoint = ["sh"] },
  "init false": (b) => { b.HostConfig.Init = false },
}
for (const [name, mutate] of Object.entries(cases)) {
  const b = good()
  mutate(b)
  assert.notEqual(f.checkCreate(b, cfg), null, `reddedilmeliydi: ${name}`)
}
assert.equal(f.checkCreate(good(), { ...cfg, runtimes: ["runsc", "runc"] }), null)

// ADR-053: ağlı oturum yalnızca yapılandırılmış iç ağa, DNS kapalı; ağ yapılandırılmamışsa hiç
const net = { ...cfg, network: "hisar_sandboxnet" }
const networked = () => {
  const b = good()
  b.NetworkDisabled = false
  b.HostConfig.NetworkMode = "hisar_sandboxnet"
  b.HostConfig.Dns = ["127.0.0.1"]
  return b
}
assert.equal(f.checkCreate(networked(), net), null)
assert.notEqual(f.checkCreate(networked(), cfg), null, "ağ yapılandırılmamışken ağlı oturum")
const netCases = {
  "başka ağ": (b) => { b.HostConfig.NetworkMode = "bridge" },
  "host ağı": (b) => { b.HostConfig.NetworkMode = "host" },
  "konteyner ağı": (b) => { b.HostConfig.NetworkMode = "container:abc" },
  "dns açık": (b) => { b.HostConfig.Dns = ["8.8.8.8"] },
  "dns yok": (b) => { delete b.HostConfig.Dns },
  "NetworkDisabled true": (b) => { b.NetworkDisabled = true },
}
for (const [name, mutate] of Object.entries(netCases)) {
  const b = networked()
  mutate(b)
  assert.notEqual(f.checkCreate(b, net), null, `reddedilmeliydi: ${name}`)
}
const dnsOnNone = good()
dnsOnNone.HostConfig.Dns = ["8.8.8.8"]
assert.notEqual(f.checkCreate(dnsOnNone, net), null, "ağsızda Dns")
console.log(`vekil süzgeci: ${Object.keys(cases).length + Object.keys(netCases).length + 2} yasak durum reddedildi, izinli gövde geçti`)
