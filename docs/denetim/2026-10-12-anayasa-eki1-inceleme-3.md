PLAN SÜRÜMÜ: 4d27b9b (taban cbefeb6). Değişen dosyalar: docs/ANAYASA.md, .claude/agents/denetmen.md, docs/adr/README.md (ADR-055 eki 1), docs/denetim/2026-10-12-anayasa-eki1-inceleme-1.md ve -inceleme-2.md. TL onay satırı commit iletisinde: `TL onayı: 2026-10-12 — "Tamam ikisini de onaylıyorum, Presidio düzenlemesini de işle"`. Yalnızca belge; kod değişmedi.

KARAR: ŞARTLI UYGUN

ÖZET: inceleme-2'nin 10 bulgusundan 9'u ve önerilerin tamamı metinde karşılanmış. Bulgu 10 (ADR eki) yalnızca kısmen: bu commit'in getirdiği yeni kararlar — aralarında değişmez kurala (§7.9) yeni istisna — ADR'de yok. Ayrıca §8'e eklenen DBOS ölçek cümlesi kaynağa göre eksik/yanıltıcı; bu kusuru inceleme-2'de kendi önerdiğim düzeltme metniyle ben doğurdum (§12). İkisi de metin düzeltmesi. Push sorusuna yanıt: hayır — cbefeb6 + 4d27b9b, şartlar işlenip yeni TL onaylı commit UYGUN alana kadar push edilmemeli.

(1) inceleme-2 bulgularının durumu (metinde tek tek doğrulandı):
- B1 karşılandı: "TL'nin kendi commit'i" iki yerden kalkmış (ANAYASA §10 "başka kanıt biçimi yoktur"; denetmen.md:33). Başka kalıntı yok (CLAUDE.md, .claude/, docs/denetim/README.md tarandı).
- B2 karşılandı: kapsama `.github/` (CI), alan belgeleri, `.claude/` altındaki her şey ve kök `CLAUDE.md` girmiş; muafiyet yalnızca yazım/bağlantı — çelişki kalmadı.
- B3 karşılandı ama yeni bulgu 1'e bakın: §8 ölçek cümlesi daraltılmış, §5 kira satırı, Ç5 ve §17#10 eklenmiş.
- B4 karşılandı: istisna "yalnızca `dbos` şeması"; checkpoint tabloları açıkça "RLS + FORCE'a tabi".
- B5 karşılandı: §2'de `dbos migrate --app-role hisar_app`, `run_migrations=False`; §7.9'da tek istisna. (`run_migrations` docstring "migrates out of band with `dbos migrate`" — kaynakta yeniden doğrulandı.)
- B6 karşılandı: node-exporter, dcgm-exporter, mcp-demo, GitHub Actions tabloda; compose servis/imaj listesi tabloyla karşılaştırıldı, eksik kalmadı.
- B7 karşılandı: §10'daki kısa kapı hükmü kalkmış ("tanımlanana kadar acil durumda da tam sıra geçerlidir"); §17#7 ile tutarlı.
- B8 karşılandı: §17#3 artık ADR-009 / docs/05'e atıf veriyor; istisna gerçekten orada yazılı (adr/README.md:183, docs/05:90).
- B9 karşılandı: §17#11 eklendi ve iki karar kaydı `docs/denetim/`'e yazılmış.
- B10 kısmen: bkz. bulgu 2.
- Öneriler: §15.15 mandal testi, DBOS'ta saklanan her şey (hata, olay, ileti, akış) kurala alındı, taşımada yol değişikliğinin yeniden adlandırma sayılması, §1.1 m3 ↔ §4.2.7 sınırı, kayıt adlandırmasının README'ye bağlanması, denetmen.md inceleme listesi — hepsi karşılanmış. docs/20 önerisi bu commit'in kapsamı dışında (sonraki commit cad0a30).

(2) Yeni çelişki / yanlış iddia: aşağıda. Yeni kapı atlatma yolu bulmadım.

(3) Push: hayır. Bulgu 1 bağlayıcı metinde yanlış bir güvenlik iddiası, bulgu 2 değişmez kural istisnasının ADR'siz kalması. Şartlar işlenince yeni TL onaylı commit için kısa bir yeniden inceleme yeter.

BULGULAR (önem sırasıyla):

1. [ANAYASA §8 "Ölçek", §6 kanıt yükümlülüğü] docs/ANAYASA.md §8 "Ölçek" maddesi — "çoğaltma her kopyaya sabit executor kimliği verilmesi koşuluyla güvenlidir" iki yönden yanlış/eksik.
   (a) Varsayılan kimlik zaten "sabit" ve bütün kopyalarda aynıdır. Kanıt: dbos-transact-py ana dal (1857ac8, 2026-10-12) `dbos/_dbos.py:517`: `GlobalParams.executor_id = os.environ.get("DBOS__VMID") or "local"`; `_sys_db.py:2632–2634` bekleyen iş akışlarını executor_id ile süzer ve satırdaki yorum: "executor_id defaults to "local", so it collides across applications". Kimliği ayarlanmamış kopyaların hepsi "local" olur; yeniden başlayan bir kopya hâlâ çalışan başka kopyanın bekleyen iş akışlarını da kurtarır → aynı iş iki kez yürür. Metin bu kurulumu "sabit" sayıp güvenli ilan ediyor.
   (b) Kurtarma uygulama sürümüne de bağlı. Kanıt: `_recovery.py:56–57` `get_pending_workflows(executor_id, GlobalParams.app_version)`; `_sys_db.py:2633` `application_version == app_version`; sürüm verilmezse kaynak kodun özetinden hesaplanır (`compute_app_version`). Yani her kod dağıtımından sonra eski sürümün bekleyen iş akışları kendiliğinden kurtarılmaz.
   Düzeltme: §8 cümlesini "her kopyaya **benzersiz ve kalıcı** executor kimliği ve dağıtımlar arasında uygulama sürümü politikası koşuluyla" diye yaz; §17#10'a "uygulama sürümü değişince bekleyen iş akışlarının kurtarılması" kalemini ekle. (Bu kusur inceleme-2'de benim önerdiğim düzeltme metninden geldi; §12 gereği kayda geçiyorum.)

2. [ANAYASA §10 "anayasa değişikliği ayrıca ADR ister", denetmen inceleme listesi m5] docs/adr/README.md ADR-055 eki 1 "Karar" — commit iletisi "ADR eki tamamlandı" diyor ama bu commit'in getirdiği kararlar ADR'de yok: `dbos` şemasının Alembic dışında `dbos migrate` ile kurulması (değişmez kural §7.9'a tek istisna); altyapı tablosu istisnasının yalnızca `dbos` ile sınırlanması ve checkpoint tablolarının RLS + FORCE'a tabi olması; TL onayında tek kanıt biçimi; kapı kapsamının `.github/`, alan belgeleri, `.claude/`, `CLAUDE.md`'ye genişlemesi; acil durum kısa yolunun kaldırılması; kiranın yalnızca canlı istek kapılarına daraltılması (§5, Ç5) ve kuyruk/iş kurtarmanın DBOS'a verilmesi; DBOS ölçek koşulu. Düzeltme: bu kalemleri "Karar"a ekle; §7.9 istisnası için gerekçe (DBOS şemasını Alembic'te yeniden yazmak §1.1 m1 olurdu), reddedilen (Alembic'te kopya göç) ve geri dönüş koşulu yaz.

ÖNERİLER (karar etkilemez):
- §8 "DBOS" maddesi hâlâ "İş akışı girdisi ve adım çıktısı yalnızca kimlik taşır" diyor; kapsam §2'dekinden dar (hata, olay, ileti, akış yok). Bağlayıcı olan §2; tek kaynak için §8 §2'ye atıf versin.
- §8 tablosunda "Port arkasında" sınıfında portu olmayan satırlar (Traefik, Mailpit, gVisor, Compose, kendi kodumuz mcp-demo) ve CLAUDE.md'deki "üç sınıf" anlatımının dışında kalan "CI" / "Test ve kalite" sınıfları var; "Platform / altyapı" sınıfı açılabilir.
- §5 kira satırı "kuyruktaki işlerde DBOS" diye karar verip iş bölümünü §17'de açık bırakıyor; bugünkü çalıştırma kirası da §15.8'de. H17 planında üçü birlikte kapatılsın.

Doğrulanan iddialar / kaynaklar:
- DBOS kaynağı: https://github.com/dbos-inc/dbos-transact-py (ana dal 1857ac8) — `dbos/_dbos.py:517,528,631`, `dbos/_recovery.py:50–70`, `dbos/_sys_db.py:2622–2643`, `dbos/_dbos_config.py` (`run_migrations`).
- https://docs.dbos.dev/production/workflow-recovery — "You should assign each executor … an executor ID"; "only recovers pending workflows assigned to that executor ID and owned by that application".
- Ölçüm: compose servis/imaj listesi (`infra/compose.yml`, `compose.gpu.yml`, `compose.gpu.models.yml`) §8 tablosuyla karşılaştırıldı. Mimari testler bu turda yeniden koşulmadı (yalnızca belge değişti).
