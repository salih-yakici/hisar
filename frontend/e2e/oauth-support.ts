/** Kullanıcı başına OAuth denemeleri (ADR-072) için ortak yardımcılar: yerel Keycloak'ta deneme alanı ve deneme MCP ucu
 * (`scripts.dev_oauth_mcp`). Yönetim kimliği konteyner ortamından okunur, ana makinenin komut satırına düşmez. */
import { type ChildProcess, execFileSync, spawn } from "node:child_process"

export const PORTAL = process.env.E2E_BASE_URL ?? "http://localhost:5173"

/** Keycloak deneme alanı: yönetim kimliği konteyner ortamından okunur, ana makinenin komut satırına düşmez. */
export function keycloak(script: string, env: Record<string, string> = {}): string {
  const flags = Object.keys(env).flatMap((k) => ["-e", k])
  return execFileSync(
    "docker",
    ["compose", "--project-directory", "../infra", "exec", "-T", ...flags, "keycloak", "bash", "-c", script],
    { stdio: "pipe", timeout: 60_000, env: { ...process.env, ...env } }
  )
    .toString()
    .trim()
}

export const LOGIN =
  'K=/opt/keycloak/bin/kcadm.sh; C="--config /tmp/kk-e2e.config"; ' +
  '$K config credentials $C --server http://localhost:8080 --realm master --user "$KC_BOOTSTRAP_ADMIN_USERNAME" ' +
  '--password "$KC_BOOTSTRAP_ADMIN_PASSWORD" >/dev/null; '

export function createRealm(realm: string, password: string): string {
  keycloak(LOGIN + `$K delete realms/${realm} $C >/dev/null 2>&1; true`)
  return keycloak(
    LOGIN +
      `$K create realms $C -s realm=${realm} -s enabled=true -s sslRequired=none ` +
      `-s attributes.frontendUrl=http://host.docker.internal:8180 >/dev/null; ` +
      `$K create users $C -r ${realm} -s username=ayse -s enabled=true -s emailVerified=true ` +
      `-s email=ayse@kk-e2e.test -s firstName=Ayşe -s lastName=Deneme >/dev/null; ` +
      `$K set-password $C -r ${realm} --username ayse --new-password "$E2E_PW"; ` +
      `ID=$($K create clients $C -r ${realm} -s clientId=hisar-e2e -s publicClient=false ` +
      `-s standardFlowEnabled=true -s "redirectUris=[\\"$E2E_REDIRECT\\"]" -i); ` +
      `$K get clients/$ID/client-secret $C -r ${realm} --fields value --format csv --noquotes`,
    { E2E_PW: password, E2E_REDIRECT: `${PORTAL}/api/mcp/oauth/callback` }
  )
}

/** Deneme MCP ucu kendi süreç grubunda: kapatınca `uv` ile birlikte altındaki Python süreci de kapanır (aksi halde
 * port açık kalır ve sonraki koşu eski sunucuya bağlanır). */
export type McpProcess = { kill: () => void }

export async function startMcp(realm: string, port: number): Promise<McpProcess> {
  const child = spawn(
    "uv",
    [
      "--directory",
      "../backend",
      "run",
      "python",
      "-m",
      "scripts.dev_oauth_mcp",
      "--realm",
      realm,
      "--port",
      String(port),
    ],
    { stdio: "ignore", detached: true }
  )
  const stop = { kill: () => killGroup(child) }
  for (let i = 0; i < 60; i++) {
    try {
      if ((await fetch(`http://localhost:${port}/mcp`, { method: "POST" })).status === 401) return stop
    } catch {
      // henüz açılmadı
    }
    await new Promise((r) => setTimeout(r, 500))
  }
  stop.kill()
  throw new Error("deneme MCP ucu açılmadı")
}

function killGroup(child: ChildProcess) {
  try {
    if (child.pid) process.kill(-child.pid, "SIGTERM")
  } catch {
    // zaten kapanmış
  }
}

export function dropRealm(realm: string) {
  keycloak(LOGIN + `$K delete realms/${realm} $C >/dev/null 2>&1; true`)
}
