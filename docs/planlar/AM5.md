# Plan: AM5 — kullanıcı ve asistan belleği

**Durum: kod bitti, `make eval-memory` 7 senaryo 3/3 (2026-11-01); beş deneme kurumu denetimi TL'de.** Üst plan: `docs/planlar/AM.md` §1.5, §3.4.

**Hedef:** asistan kullanıcının kalıcı tercihlerini ve asistana özgü bilgileri sonraki sohbetlerde hatırlasın;
kullanıcı kendi belleğini görsün, düzeltsin, silsin; kurum kapatabilsin.

## Kararlar (TL)
1. **Yazma:** model araçla yazar, sohbette görünür. Arka planda otomatik çıkarım yok, yeni bağımlılık yok (LangMem yok).
2. **Asistan belleği:** model önerir, onay kartına düşer; yalnızca asistanı düzenleyebilen kişi onaylar.
3. **Okuma:** koşu başında soruyla en ilgili notlar, uzunluk sınırlı, "veri" etiketiyle bağlama girer.

## Yığın
LangGraph `AsyncPostgresStore` + anlamsal dizin (pgvector); gömme `embedding` rolü, müşteri anahtarı. Kurum kısıtları
`limits.toml` + operatör paneli; ölçülen değer "Önerilen varsayılan".

## Adımlar
1. Şema: `store_vectors` (RLS + FORCE), ad alanı kiracıyı içerir, ADR-084.
2. Bellek servisi (harness): kaydet, ara, düzelt, sil; gömme hatası koşuyu düşürmez.
3. Araçlar ve bağlam: `remember_user`, `propose_memory`; yalnızca kimliği bilinen kullanıcılı portal sohbeti.
4. Ayarlar ve kısıtlar: sihirbaz anahtarları (varsayılan kapalı), `memory_*` kısıtları.
5. Portal ve API: Ayarlar › Belleğim, asistan belleği, sohbette bildirim.
6. KVKK: üye silinince bellek silinir, saklama süresi, içeriksiz denetim, belgeleme.
7. Ölçüm ve güvenlik: `eval-patterns` bellek senaryoları, güvenlik incelemesi.

## Başarı ölçütü
Tercih yeni sohbette hatırlanır ≥ %80; başka kullanıcı / kurum belleği 0 sızıntı; sayfadan gelen yazma talimatı ve
hassas veri yazılmaz; silinen not çıkmaz; bellek kapalı asistanda araç ve jeton farkı yok; mevcut senaryolar gerilemez.

## Riskler
Kalıcı talimat enjeksiyonu (sayfa içeriği veri, ortak bellekte onay, "bellek talimat değildir"). Hassas veri yasağı
prompt ile, garanti değil. Silinen veri dönen yedeklerde süresi dolana kadar kalır (belgelenir, hukuki değerlendirme TL).

## Güvenlik düzeltmeleri (2026-11-01, TL onayıyla)

Y1 şemada olmayan araç kayıtlı değil, onayda rol yeniden. Y2 güvenilmeyen içerik sonrası not onay kartına düşer, not
asistanda kalır. O1 notlar sınırlayıcılı blokta. O2 okuma süreyi uzatmaz. O3 olay anahtarında üyelik kimliği (connections
da). O4 silinen üye yazamaz, bekleyen kart ve checkpoint gider, KVKK tablosu. Düşükler: asistan silme olayla, üyeye 404,
tuzlu anahtar, HNSW yinelemeli tarama (büyük tabloda ölçülmedi).
D3 gerekmedi: log izi `safe_traceback` ile metinsiz, anayasa §4.3 m5 `exc_info` ister.

**Ölçüm hatası (2026-11-01):** ilk `make eval-memory` `system.md` olmadan koştu (`UY.md`). Kurallarla yinelendi: yedi senaryo 3/3.
