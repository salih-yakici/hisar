/** Denetim eylemi → Türkçe cümle ve gezinme hedefi (panel › son etkinlikler). */
export const ACTIVITY: Record<string, { text: string; to?: string }> = {
  "collection.created": { text: "Koleksiyon oluşturuldu", to: "/koleksiyonlar" },
  "collection.updated": { text: "Koleksiyon güncellendi", to: "/koleksiyonlar" },
  "collection.deleted": { text: "Koleksiyon silindi" },
  "document.uploaded": { text: "Doküman yüklendi", to: "/koleksiyonlar" },
  "document.deleted": { text: "Doküman silindi" },
  "document.indexed": { text: "Doküman işlendi, aramaya hazır", to: "/koleksiyonlar" },
  "document.failed": { text: "Doküman işlenemedi", to: "/koleksiyonlar" },
  "assistant.created": { text: "Asistan oluşturuldu", to: "/asistanlar" },
  "assistant.updated": { text: "Asistan güncellendi", to: "/asistanlar" },
  "assistant.deleted": { text: "Asistan silindi" },
  "api_key.created": { text: "API anahtarı oluşturuldu", to: "/anahtarlar" },
  "api_key.deleted": { text: "API anahtarı silindi" },
  "user.invited": { text: "Kullanıcı davet edildi", to: "/kullanicilar" },
  "user.updated": { text: "Kullanıcı güncellendi", to: "/kullanicilar" },
  "user.removed": { text: "Kullanıcı kurumdan çıkarıldı" },
}

export const SERVICE_LABEL: Record<string, string> = {
  gateway: "Model geçidi",
  search: "Doküman arama (RAG)",
  agent: "Asistan servisi",
  ingest: "Doküman işleme",
}
