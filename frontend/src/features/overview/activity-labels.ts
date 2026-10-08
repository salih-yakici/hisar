import { k } from "@/lib/i18n"

/** Denetim eylemi → cümle (çeviri anahtarı) ve gezinme hedefi (panel › son etkinlikler). */
export const ACTIVITY: Record<string, { text: string; to?: string }> = {
  "collection.created": { text: k("Koleksiyon oluşturuldu"), to: "/koleksiyonlar" },
  "collection.updated": { text: k("Koleksiyon güncellendi"), to: "/koleksiyonlar" },
  "collection.deleted": { text: k("Koleksiyon silindi") },
  "document.uploaded": { text: k("Doküman yüklendi"), to: "/koleksiyonlar" },
  "document.deleted": { text: k("Doküman silindi") },
  "document.indexed": { text: k("Doküman işlendi, aramaya hazır"), to: "/koleksiyonlar" },
  "document.failed": { text: k("Doküman işlenemedi"), to: "/koleksiyonlar" },
  "assistant.created": { text: k("Asistan oluşturuldu"), to: "/asistanlar" },
  "assistant.updated": { text: k("Asistan güncellendi"), to: "/asistanlar" },
  "assistant.deleted": { text: k("Asistan silindi") },
  "api_key.created": { text: k("API anahtarı oluşturuldu"), to: "/anahtarlar" },
  "api_key.deleted": { text: k("API anahtarı silindi") },
  "user.invited": { text: k("Kullanıcı davet edildi"), to: "/kullanicilar" },
  "user.updated": { text: k("Kullanıcı güncellendi"), to: "/kullanicilar" },
  "user.removed": { text: k("Kullanıcı kurumdan çıkarıldı") },
  "user.sso_joined": { text: k("Kurumsal girişle yeni kullanıcı katıldı"), to: "/kullanicilar" },
  "sso.submitted": { text: k("Kurumsal giriş onaya gönderildi"), to: "/kurumsal-giris" },
  "sso.approved": { text: k("Kurumsal giriş onaylandı"), to: "/kurumsal-giris" },
  "sso.rejected": { text: k("Kurumsal giriş isteği reddedildi"), to: "/kurumsal-giris" },
  "sso.removed": { text: k("Kurumsal giriş kaldırıldı"), to: "/kurumsal-giris" },
}

export const SERVICE_LABEL: Record<string, string> = {
  gateway: k("Model geçidi"),
  search: k("Doküman arama (RAG)"),
  agent: k("Asistan servisi"),
  ingest: k("Doküman işleme"),
}
