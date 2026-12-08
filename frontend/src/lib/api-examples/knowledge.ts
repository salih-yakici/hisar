import { translate as t } from "@/lib/i18n"

import { curlAuth } from "./snippet"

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
