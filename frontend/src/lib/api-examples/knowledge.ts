import { translate as t } from "@/lib/i18n"

import { curlAuth, KEY_ENV, type Snippets, str } from "./snippet"

const TOP_K = 5

/** Genel RAG API'si örnekleri (docs/03 › Genel RAG API'si, ADR-061); başlangıç kılavuzu ve koleksiyonun API sekmesi
 * aynı örneği gösterir. Anahtar koda gömülmez, ortamdan okunur. */
export function ragExamples(baseUrl: string, collectionId: string) {
  const auth = curlAuth
  const query = JSON.stringify(t("Yıllık izin kaç gün?"))
  return {
    list: `curl ${baseUrl}/collections \\
  ${auth}`,
    search: `curl ${baseUrl}/search \\
  ${auth} \\
  -H "Content-Type: application/json" \\
  -d '{
    "collection_ids": ["${collectionId}"],
    "query": ${query},
    "top_k": ${TOP_K}
  }'
# ${t("Yanıt: chunks[] — content, filename, heading_path, page_from, page_to, score")}`,
    upload: `curl ${baseUrl}/documents \\
  ${auth} \\
  -H "Idempotency-Key: $(uuidgen)" \\
  -F collection_id=${collectionId} \\
  -F file=@${t("politika")}.pdf
# ${t("Yanıt 202: document.id ve status (pending). Aynı ad yeni içerikle yeni sürüm olur.")}`,
    status: `curl ${baseUrl}/documents/<document-id> \\
  ${auth}
# ${t("status: pending → processing → ready | failed (failed ise error alanında neden)")}`,
  }
}

/** Arama örneği üç dilde (Modeller › Bilgi tabanı). Python standart `urllib`, TypeScript `fetch`: ek paket gerekmez. */
export function searchExample(baseUrl: string, collectionId: string): Snippets {
  const query = t("Yıllık izin kaç gün?")
  const url = str(`${baseUrl}/search`)
  return {
    curl: ragExamples(baseUrl, collectionId).search,
    python: [
      "import os",
      "import json",
      "import urllib.request",
      "",
      "istek = urllib.request.Request(",
      `    ${url},`,
      `    data=json.dumps({"collection_ids": [${str(collectionId)}], "query": ${str(query)}, "top_k": ${TOP_K}}).encode(),`,
      `    headers={"Authorization": f"Bearer {os.environ['${KEY_ENV}']}", "Content-Type": "application/json"},`,
      ")",
      "with urllib.request.urlopen(istek) as yanit:",
      '    for parca in json.load(yanit)["chunks"]:',
      '        print(round(parca["score"], 3), parca["filename"], parca["content"][:80])',
    ].join("\n"),
    typescript: [
      `const yanit = await fetch(${url}, {`,
      '  method: "POST",',
      `  headers: { Authorization: \`Bearer \${process.env.${KEY_ENV}}\`, "Content-Type": "application/json" },`,
      `  body: JSON.stringify({ collection_ids: [${str(collectionId)}], query: ${str(query)}, top_k: ${TOP_K} }),`,
      "})",
      `if (!yanit.ok) throw new Error(\`${t("Arama başarısız")}: \${yanit.status}\`)`,
      "const { chunks } = (await yanit.json()) as { chunks: { score: number; filename: string; content: string }[] }",
      "for (const p of chunks) console.log(p.score.toFixed(3), p.filename, p.content.slice(0, 80))",
    ].join("\n"),
  }
}
