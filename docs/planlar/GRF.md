# GRF — Grafik yönergesi yalnız gerektiğinde yüklenir

**Durum: sürüm 1 (2026-12-28). TL onayladı (2026-12-29); tasarım kapısı bekliyor.**

## Sayfa 1 — TL için

**İsteğin (aynen):** "neden kendini hisar diye tanıtıyor talimatı ezmeden bunu da bul". Önerime ("yönerge sunum gibi
yalnız gerektiğinde yüklensin") "uygundur" dedin; bu, planın onayı değildir.

**Neden oluyor:** Genel asistana her soruda grafik çizme yönergesinin tamamı gidiyor. "Hisar" adı modele giden metinde
yalnız orada geçiyor (grafik bloğunun teknik adı). Talimatta kimlik yazmayınca model adı büyük olasılıkla oradan
alıyor. Bu güçlü bir çıkarım, ölçülmüş bir kanıt değil.

**Ne değişecek:**
- Genel asistan grafik yönergesini baştan taşımaz, gerektiğinde açar. Modele giden sabit metin 339 kelimeden 190'a
  iner, "Hisar" adı kalmaz. Kuruma yeni bir talimat eklenmez, kurumun talimatı değişmez.
- Grafik çizilen cevabın adımlarında "Skill yüklendi: Grafik" satırı görünür.
- Skill deposunda ve asistan sihirbazında Grafik, "Biçim" yerine "Görev" grubunda durur; kategorisi "Veri" olur.
- Grafik seçili özel asistan yayındaki hâliyle aynen çalışır. Yeni hâl sonraki yayında geçer; yayın penceresinde
  "Skill güncellendi: Grafik v1 → v2" yazar. Eski sohbetlerdeki grafikler çizilmeye devam eder.

**Riskli alan:** modele giden metin (kalite denetmeni bakar). Güvenlik, kiracı, veri, dış API: yok. Göç yok.
**Risk:** model kendiliğinden daha seyrek grafik çizebilir; istenince yüklemesi beklenir. Ek talimatla telafi edilmez.
**Kapsam dışı:** Sonuç özeti ve öteki biçim skill'leri, kimlik talimatı, ölçüm, uçtan uca test.

**Soru 1 — "Sonuç özeti" skill'i de aynı yola geçsin mi?** O da uzun ve içinde "hisar" adlı bloklar var, ama genel
asistanda yok; yalnız seçen asistanda çalışır. Öneri: bu işte hayır, çünkü özet kartı ve sonraki adım düğmeleri her
cevabın sonunda beklenir; gerektiğinde yüklenirse zafiyet asistanında düşebilir. Alternatif: ayrı küçük plan.
**TL kararı (2026-12-29):** dışarıda kalır.

**Adımlar:** (1) skill, testler, belgeler → agent-engineer; (2) ölçüm düzeneğinin testi ve belge / yorum satırları → sahipleri.

## Teknik ek

### Bugün (ölçüldü, 93961781)
- Genel sohbetin varsayılan ayarı, `compose` + `portal_general_assistant` (belge koleksiyonu yok), boşlukla ayrılan
  kelime sayısı. Yeni satır, aşağıdaki tarif ve türle geçici kopyada üretildi:

| Durum | Kelime | "hisar" | "portal" |
|---|---|---|---|
| Bugün, grafik açık | 339 | 1 | 2 |
| Yeni, grafik açık | 190 | 0 | 1 (Kanal satırı) |
| Grafik kapalı (iki durumda aynı) | 163 | 0 | 1 (Kanal satırı) |

- `catalog/skills/chart/SKILL.md`: `kind: format`. `compose_system_prompt` biçim gövdesini talimata ekler. Görev türü
  dizine girer, gövdeyi `read_skill` verir (`toolbox._read_skill`). `portal_general_assistant` iki türü de zaten ayırıyor
  (`select(...).formats` / `.tasks`): çalışan kod değişmez.
- `catalog/*.yaml` ve `catalog/marketplace` içinde `chart` seçen şablon ya da paket yok. Kurumların özel asistanlarında
  kaç seçim olduğu ölçülmedi; aşağıdaki davranış sayıdan bağımsızdır.

### Hazır çözüm notu (§6)
| İhtiyaç | Bakılan seçenekler | Karar ve gerekçe |
|---|---|---|
| Yönergeyi gerektiğinde yüklemek | Kendi kodumuz: görev skill'i + `read_skill` (ADR-045), `presentation` emsali. Yeni bir grafik aracı | Görev skill'i. Yeni kod yok; araç yeni şema, yeni adım ve yeni çıktı yolu ister |
| Yalnız çitin adını değiştirmek | `hisar-chart` → başka ad | Hayır: saklanan sohbetler, docs/03 dış sözleşmesi ve gömülü pencere bu ada bağlı; uzun yönerge de her turda kalırdı |

### Modele giden metin (harfiyen, §6.1 Ç8)
"Güçlü modelde de gerekir miydi?" Evet: blok biçimini hiçbir model bilemez. "Model değişse kod aynı davranır mı?" Evet:
tür yapılandırmadır, kod modele ya da cevaba bakmaz.

**1. Tarif** (tür: silme; ürün adı, blok adı ve portalın iç işleyişi çıkar, yükleme koşulu bir kez yazılır)

Eski:
```text
Sayısal karşılaştırmayı, dağılımı ya da zaman içindeki değişimi sohbette grafik olarak gösterir: cevaba `hisar-chart` bloğu ekler, portal bloğu grafik olarak çizer. Cevapta kaynaktan gelen ya da hesaplanmış, grafiğe uygun sayılar varsa yükle.
```
Yeni:
```text
Sayısal karşılaştırmayı, dağılımı ya da zaman içindeki değişimi sohbette grafik olarak gösterir. Kullanıcı grafik istediğinde ya da cevaptaki sayılar grafikle daha kolay okunacaksa yükle.
```

**2. Gövdenin ilk cümlesi** (tür: silme; "ne zaman" artık yalnız tarifte, kullanıcı grafik istediğinde "tabloyla zor
okunuyorsa" koşulu onunla çelişirdi)

Eski:
```text
Portal bu bloğu grafik olarak çizer, kullanıcı JSON'u görmez. Sayılar tabloyla zor okunuyorsa cevaba ekle:
```
Yeni:
```text
Cevaba bu bloğu ekle; grafik olarak çizilir, kullanıcı JSON'u görmez:
```

**3. Gövdenin kalanı** (tür: taşıma; talimattan `read_skill` sonucuna). Örnek blok ve sekiz kural aynen kalır.

**4. Ön bilgi:** `kind: task`, `category: Veri` (`excel-report`, `pdf-report` ile aynı), `version: '2'`.

**Dizinde görünen satır:** `- chart (Grafik): <yeni tarif>`.

**"Kanal: kurum portalı sohbeti" kalır.** Olgudur (Ç8 "olgu bildiren ortam satırı"), ürün adı taşımaz ve modelin hangi
kanalda olduğunu bildirir. Kalırsa model kimliği yazılmamış kurumda kendine "portal asistanı" diyebilir; kimliği
kurumun talimatı belirler.

### Kararlar
| Konu | Karar |
|---|---|
| Yayınlanmış sürüm | `skills_snapshot` kaydın kendi `kind` ve gövdesini taşır (`from_snapshot`): eski sürüm biçim skill'i olarak aynen çalışır |
| Taslak, önizleme, değerlendirme | Canlı depoyu okur: yeni hâl hemen geçer. Anlık görüntüsü olmayan eski v1 sürümler de (göç 0036 öncesi) canlı depodan çalışır |
| "Yayınlanmamış değişiklik" | Rozet çıkmaz (`has_unpublished_changes` tanımın özetine bakar, skill içeriği girmez). Yayın penceresi `skill_updates` ile farkı gösterir ve yayına izin verir |
| Göç | Yok: tanım yalnız slug tutar, tür skill dosyasındadır |
| Şablon, pazaryeri paketi | Seçen yok. Paket platform skill'ini açılışta canlı depodan alır (`agent_sources._snapshot`); ileride seçen paket yeni hâli alır |
| Çit adı, `ChartSpec`, çözümleyici | Değişmez |

### Kanal ve araç etkisi
| Yer | Bugün | Sonra |
|---|---|---|
| Portal genel sohbeti | gövde her turda | dizin + `read_skill`; sunum kapalı, grafik açıkken de `read_skill` verilir |
| Genel asistan: API, görev, arka plan, ses; düz model | grafik skill'i yok | aynı |
| Özel asistan (portal, API, görev, gömülü pencere, ses) | gövde talimatta | yeni yayından sonra `read_skill` ile; araç kanala göre kısılmaz. Gömülü pencere bloğu bugünkü gibi gizler; seste "blok yazma" kuralı gövdeyle gelir |
| Alt asistan (delege) | kendi skill'leriyle | aynı kural, kendi `read_skill`'iyle |
| Genel plan adımı / alt görev | gövde kök talimatla miras kalıyordu | miras kalmaz. Son cevabı kök yazar; grafik gerekirse `read_skill`'i kök çağırır |
| Planlayıcı ve `sub_task` | grafik yöntem listesinde yok | `chart` yöntem olarak listelenir (`presentation` gibi). Seçilirse gövde adımın talimatına girer, adım yalnız okuma araçlarını alır (kapsam yazılmamış, `READ_SCOPE`) |

Yükleme bir araç turu ve bir çağrıdır: koşu sınırı 30 çağrı, araç başına 6, asistanın tur sınırı varsayılan 8. Hak
bittiyse model grafiksiz cevap verir. Sınırlar değişmez.

### Etki haritası (§10)
| Tüketici | Etki | Adım |
|---|---|---|
| `harness/domain/assistant.py` (183-184 yorumu, `portal_general_assistant` açıklaması) | yalnız yorum | 1 |
| `tests/modules/harness/test_presentation_skills.py` | tür beklentisi `TASK`; örnek blok denetimi kalır | 1 |
| `tests/modules/harness/test_general_portal.py` (anahtar birleşimleri; grafik anahtarı testi) | gövde talimatta yok, `chart` dizinde; kurum talimatı en sonda | 1 |
| `tests/test_eval_patterns.py` (398, 424, 428) | `format_skills` boş, `task_skills` iki öğe, rapor satırı | 2 |
| `evals/engine_bench.py`, `evals/retrieval_general.py` | türü skill'den okur, kod değişmez | — |
| `studio/contract/records.py:288` yorumu, docs/02:609 yorumu | "biçim skill'i" → "görev skill'i" | 2 |
| `tests/fixtures/model_texts.txt` | `chart` skill'i altın kopyada yok, değişmez | — |
| docs/07 (genel asistan tablosu ve `charts` paragrafı) | yeni yükleme yolu | 1 |
| docs/10:761, docs/03 çit satırları, `embed_static/frame.js`, `answer-format.ts` | değişmez | — |
| Ön yüz (`skills-section.tsx`, `skills-panel.tsx`, `steps.tsx`) | türü API'den okur, kod değişmez | — |
| `docs/adr/README.md` ADR-037 | ek düzeltmesi (aşağıda) | 1 (TL onayıyla) |

**ADR-037 ek düzeltmesi, harfiyen taslak:**
```text
**Ek düzeltmesi (GRF, 2026-12-28, ADR-111).** GY adım 9 ekindeki "grafik, `chart` biçim skill'idir" geçersizdir: `chart`
görev skill'idir, yönergesi talimata girmez, `read_skill` ile gerektiğinde yüklenir. Tarifinde ürün ve blok adı
geçmez. `hisar-chart` blok adı değişmez.
```

### Adımlar
1. **agent-engineer:** `catalog/skills/chart/SKILL.md`, `assistant.py` yorumları, iki harness testi, docs/07, ADR eki. Yeni
   test beklentisi: varsayılan genel sohbetin derlenen talimatında "hisar" geçmez; yalnız grafik açıkken `read_skill`
   modele gider ve `chart` gövdesini döndürür. Birim.
2. **test-engineer** (`tests/test_eval_patterns.py`; danışılan `ai-quality`) ve **platform-engineer** (`records.py`, docs/02
   yorum satırları). Adım 1 `test_eval_patterns` beklentisini kırar; iki adım aynı itişte gider.

### Doğrulama
`uv run pytest tests/modules/harness/test_presentation_skills.py tests/modules/harness/test_general_portal.py
tests/modules/harness/test_project_instructions.py tests/modules/harness/test_shared_project.py
tests/modules/studio/test_skills.py tests/test_eval_patterns.py tests/test_model_texts.py`; ruff (backend, evals); sonda
tek tam koşu. Dağıtımda yeni ayar ya da göç yok. TL sunucuda yeni sohbette "kimsin" ve "bunu grafikle göster" diye bakabilir.

### Bulgular (kapsam dışı)
- **`result-summary`:** biçim türünde, 278 kelime, `hisar-summary` ve `hisar-next` çitleri ve "Portal …" cümleleri var. Seçen
  tek platform şablonu `vulnerability-impact-analysis`. Kimliği yazılmamış asistanda aynı ad sızıntısı olabilir. Soru 1.
- **Öteki altı biçim skill'i** (`bullet-points`, `formal-correspondence`, `routing`, `short-answer`, `step-by-step`,
  `table-output`): 44–52 kelime, ürün adı yok. Üslup yönergesi oldukları için biçim türü doğrudur.
- Görev skill'lerinin yönergelerinde ürün adı yok; üç betiğin açıklama satırında ve `fortios_summary.py` çıktısında var
  (yalnız betik okunur ya da koşarsa görünür).

### İzleme
| İstek | Madde |
|---|---|
| "neden kendini hisar diye tanıtıyor" | Sayfa 1 › Neden oluyor; Bugün tablosu |
| "talimatı ezmeden" | Kurum talimatı ve sırası değişmez; kimlik talimatı eklenmez |
| Yönerge yalnız gerektiğinde yüklensin ("uygundur") | Modele giden metin 1–4, adım 1 |
