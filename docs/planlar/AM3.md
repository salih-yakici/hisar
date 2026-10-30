# Plan: AM3 — sub_task: orkestratör + skill kapsamlı alt ajan

**Durum: uygulandı (2026-10-30), ölçüm sunucuda TL ile.** Üst plan: `docs/planlar/AM.md` §3.1–3.3, §3.6. Yeni bağımlılık yok. Ölçüm
uygulama sonunda sunucuda, güçlü modelle (TL).

**Hedef:** çok adımlı işte orkestratör işi bölsün; her parçayı temiz bağlamlı, yalnızca o işin araçlarını gören bir alt
ajan yapsın; sonuçlar tipli dönsün; yazma aracı yalnızca onu isteyen adımda bulunsun.

## Kararlar
- **Asistan ayarı:** "İşi alt görevlere böl" (`subtasks`), varsayılan kapalı. Kapalı asistanın davranışı değişmez; bu
  aynı zamanda ölçümün taban yoludur.
- **Araç:** `sub_task(skill, task, expected_output)`. Bugünkü `asistana_sor` (`delegates`) ayrı asistan için kalır.
- **Kökte yazma aracı yok.** `subtasks` açıkken kök okuma araçlarını, planı, görev belleğini ve `sub_task`'ı alır.
  Bağlı sistem ve tarayıcı yazmaları yalnızca alt görevde çalışır. Sırayı zorlamaz ama "araştırmadan önce yazma"yı
  yapı gereği zorlaştırır.
- **Skill'e yeni alan `tool-scope`** (`Skill.tool_scope`), yalnızca daraltır; skill araç vermez kuralı korunur.
  Alan boşsa içerik özeti ve parmak izi değişmez. Kurumlar arası taşınabilsin diye sabit bir söz dağarcığı:

  | Değer | Kapsam |
  |---|---|
  | `documents` | `search_documents`, `list_documents`, `get_document` |
  | `code` | kod çalıştırma araçları, `calculate` |
  | `browser` | tarayıcı okuma araçları |
  | `browser_write` | tarayıcı okuma ve yazan araçlar (onaylı) |
  | `connections` | bağlı sistemlerin okuma araçları |
  | `connections_write` | bağlı sistemlerin okuma ve yazma araçları (onaylı) |

  Alanı boş skill ya da "genel" alt görev: asistanın okuma araçları. Etkin kapsam her zaman asistanın araçlarıyla
  kesişimdir.
- **Bağlı sistem araçları alt görevin iş tanımına göre seçilir** (bugünkü anlamsal seçim, sorgu = `task`). Böylece AM2'de
  ertelenen adım başına araç seçimi kendiliğinden gelir.
- **Sonuç tipli:** çerçevenin `response_format`'ı (Ç1): `summary`, `findings`, `files`, `status` (`done` / `partial` /
  `needs_user`). Model şemayı doldurmazsa son metin özet sayılır, `status` `partial` olur, koşu düşmez. Adım 2'de
  `GatewayChatModel` ve özet ara katmanıyla uyumu birim testle doğrulanır; uymazsa TL'ye sorulur.
- **Ortak çalışma alanı:** kökün `CodeTools` ve `BrowserTools` nesneleri alt koşuya verilir; oturum tek, kapanış ve
  dosya teslimi kökte. Tarayıcı paylaşımı kilitli (alt görevler sırayla). Alt görev derinliği 1: alt ajan yeniden
  `sub_task` açamaz.
- **Plan onayı (isteğe bağlı, asistan ayarı `plan_approval`):** `write_todos` yazma aracı gibi `WriteGate`'ten geçer
  (kart, düzenle, reddet); yeni onay kodu yok. Yalnızca ilk plan onaya düşer; ilerleme güncellemeleri düşmez. Görevde
  kademe 3–4 onaysız.

## Adımlar (adım başı commit)
1. **Ön hazırlık, davranış değişmez.** `engine.py` 400 satır sınırında: graf yürütme ve bağlam kurulumu kendi
   dosyasına taşınır. Mevcut testler aynen geçer.
2. **Skill ve kapsam.** `tool-scope` ayrıştırma ve anlık görüntü, `domain/subtask.py`: söz dağarcığı → araç süzgeci
   (saf, testli). Tanım alanları `subtasks`, `plan_approval` (yanlışsa `to_dict`'e girmez). Sihirbaz ve skill
   düzenleyicide alanlar, çeviri, OpenAPI ve tipler.
3. **`sub_task` aracı.** `services/subtask_tool.py`: `DelegateTool` deseni (iç içe grafik, kök onayı, semafor, süre
   bölüşümü). Motor kapsamı uygular; alt koşu kökün oturumlarını kullanır. Kökte yazma araçları kalkar. Adım
   `sub_task:<skill>`, alt adımlar `steps[]`.
4. **Maliyet ayarları.** `subtasks_per_run` ve `run_token_budget`: varsayılan 0 = sınırsız; kurum Ayarlar'dan
   koyabilir (bugünkü görev ayarları paneli deseni). `subtask_output_chars` (6000) bağlamı korur, Ayarlar'dan
   değişir. GPU'yu koruyan kurum eşzamanlılık kapısı ve `delegate_parallel_max` bugünkü gibi. Özet çağrısının jetonu
   da koşu kullanımına yazılır (bugün sayılmıyor).
5. **Plan onayı.** `plan_approval` ile `write_todos` onayı, portalda plan kartı onay kartında.
6. **Portal.** Sohbette alt görev adımı iç içe (skill adı, durum, alt adımlar); canlı satırda "Alt görev: …".
7. **Örnek şablon.** `zafiyet-etki-analizi` ve skill'leri `tool-scope` ile ayrılır; yeni `bulten-okuma` skill'i.
   `subtasks: true`.
8. **Ölçüm yolu.** `evals/patterns` bugün motoru değil çıplak çerçeveyi koşuyor; alt görev orada ölçülemez. Bench
   gerçek `AgentRunner` ile (sahte araçlar, ADR-047 kayıtlı yanıt deseni) iki yolu koşar: `--yol taban|orkestrator`.
   Senaryolara skill ve `tool-scope` eklenir.
9. **Belge.** ADR-083, docs/07, docs/19, docs/11, docs/10; docs/19 §3.2'ye `tool-scope`.

## Bilinçli sınırlar (ilk sürüm)
- **Sıra garantisi yok.** Sıra planın ve talimatın işi; garanti gerekirse ölçüm sonrası AM7 (AM.md §3.5).
- **Onaydan sonra `ara/` dosyaları kalıcı değil.** Sandbox oturumu onayda kapanır; portal konuşmasında kalıcı alan var,
  görev ve API'de yok. Onay sonrası gereken bilgi tipli sonuçta taşınır.
- **Paralel alt görevler aynı çalışma alanını paylaşır;** dosya çakışmasını önleyen kilit yok, yalnızca tarayıcıda var.
- **Gömülü pencerede `sub_task` yok** (kod ve tarayıcı oturumu kısıtları).

## Doğrulama
pytest, ruff, tsc -b, eslint, prettier, vitest. Yerel modelle ölçüm yok; tarayıcıda yalnızca sihirbaz ve iç içe adım
görünümü, kısa. E2E yalnızca TL isterse.

Testler: kapsam süzgeci (kesişim, yazma, boş alan); alt görev araç listesi; kökte yazma yok; alt görevde yazma kökte
tek kart, devam ediyor; ortak oturum tek açılıyor, teslim kökte; 0 = sınırsız, kurum ayarıyla sınır ve bütçe reddi; `subtasks` kapalıyken araç ve
parmak izi değişmiyor; mühürlü ajanda adım içeriği gizli.

## Adlandırma
Yeni kod, araç ve alan adları İngilizce (`sub_task`, `tool_scope`). Mevcut Türkçe araç adları (`asistana_sor`,
`kod_calistir`, `hatirla` vb.) bu planda değişmez; modelin ve kayıtlı koşuların gördüğü addır, ayrı iş.

## TL kararı beklenen
1. `subtasks` açıkken yazma araçlarının yalnızca alt görevde olması.
2. `tool-scope` söz dağarcığı.
