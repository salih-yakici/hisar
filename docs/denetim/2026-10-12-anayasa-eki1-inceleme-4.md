PLAN SÜRÜMÜ: 80b6ffd (taban 4d27b9b). ADR-055 eki 1'in tamamı `cbefeb6..80b6ffd` aralığında. Commit iletisinde TL onay satırı var: `TL onayı: 2026-10-12 — "ikisinide onaylıyorum uyarlama ve kodlamaya geçebilirsin"`. Değişen dosyalar: CLAUDE.md, docs/ANAYASA.md, docs/adr/README.md, docs/denetim/2026-10-12-anayasa-eki1-inceleme-3.md. Yalnızca belge değişti, kod değişmedi.

KARAR: UYGUN

ÖZET: inceleme-3'ün iki bulgusu ve üç önerisi metinde karşılanmış. DBOS iddialarını birincil kaynakta yeniden doğruladım. Yeni çelişki, kapı atlatma yolu ya da yanlış iddia bulmadım. ADR-055 eki 1 (`cbefeb6..80b6ffd`) bütün olarak UYGUN. Anayasa açısından push'a engel yok. Yalnız K12 henüz anayasada değil, docs/20'deki planın bir kararı; §17.11 hâlâ açık. Bu yüzden "UYGUN gelince push et ve yürürlüğe girsin" sırası anayasadan değil, TL'nin kararından gelir.

(1) inceleme-3 bulgularının durumu
- B1 (DBOS ölçek koşulu) karşılandı. Yer: ANAYASA §8 "Ölçek" (docs/ANAYASA.md:403–408). Metin şimdi dört şeyi söylüyor:
  - kurtarma "aynı uygulama sürümününkiler" ile sınırlı;
  - varsayılan kimlik `local` bütün kopyalarda aynı ve çakışıyor;
  - koşul "benzersiz ve kalıcı executor kimliği (`DBOS__VMID`) + uygulama sürümü politikası";
  - §17#10 (:709) "uygulama sürümü değişince bekleyen iş akışlarının kurtarılması" kalemini içeriyor.

  Kaynakta yeniden doğrulandı (dbos-transact-py ana dal):
  - `_dbos.py:517` `GlobalParams.executor_id = os.environ.get("DBOS__VMID") or "local"`.
  - `_dbos.py:516` `DBOS__APPVERSION`; boşsa `compute_app_version` (:626–627).
  - `_dbos.py:630–631`: rastgele UUID yalnızca Conductor anahtarıyla atanıyor, Conductor da yasak.
  - `_recovery.py:56–57` `get_pending_workflows(executor_id, GlobalParams.app_version)`.
  - docs.dbos.dev/production/workflow-recovery: "You should assign each executor … an executor ID"; "only recovers pending workflows assigned to that executor ID and owned by that application".

  Metin kaynakla uyumlu.
- B2 (ADR eksik kalemler) karşılandı. ADR-055 eki 1 "Karar 6" (docs/adr/README.md:2181–2202) inceleme-3'te eksik saydığım kalemlerin hepsini içeriyor:
  - tek onay kanıtı;
  - kapı kapsamının genişlemesi;
  - acil durum kısa yolunun kaldırılması;
  - altyapı tablosu istisnasının yalnızca `dbos` ile sınırlanması, checkpoint tablolarının RLS + FORCE'a tabi olması;
  - §7.9 istisnası: gerekçe (§1.1 m1), reddedilen (Alembic'te DBOS göçlerinin kopyası) ve geri dönüş koşulu yazılı;
  - kiranın canlı istek kapılarıyla sınırlanması;
  - DBOS ölçek koşulu.

  ADR metni §2:82–86, §5:228, §7.9:302 ve §17#10 ile tutarlı.
- Öneriler:
  - §8 "DBOS" maddesi artık kuralın kapsamı için §2'ye atıf veriyor ("DBOS'ta saklanan her şeyde yalnızca kimlik bulunur"). Karşılandı.
  - "Platform / altyapı" sınıfı açılmış. Portu olmayan servisler (Traefik, Docker API süzgeci, Mailpit, `mcp-demo`, çıkış vekilleri, gVisor, Compose) ve CI bu sınıfa taşınmış; "Port arkasında" sınıfında artık yalnızca bir porta ya da değişim yoluna bağlı satırlar var. CLAUDE.md'deki sınıf listesi de güncellenmiş. Karşılandı.
  - aiobotocore tanımı düzeltilmiş: aio-libs topluluğu, Apache-2.0, botocore'a sıkı sürüm bağı. Karşılandı.
  - §5 / §15.8 / §17#10 kira iş bölümünü H17'de birlikte kapatma önerisi doğası gereği H17'nin işi. docs/20 v3'te K11 olarak planlanmış (85fa2ad; bu incelemenin kapsamı dışında).

(2) Yeni çelişki / kapı atlatma yolu / yanlış iddia: yok.
- "Platform / altyapı" başlığı "değişimi ADR" diyor. §8 başlığı zaten her eklemeyi, çıkarmayı ya da değişikliği ADR + TL + denetmene bağlıyor. Bu yüzden daraltma ya da muafiyet yok.
- Esneklik cümlesi ("test ve kalite araçları sürümle") kilit dosyası ve §7.14 ile çelişmiyor.

(3) ADR-055 eki 1'in bütünü (`cbefeb6`, `4d27b9b`, `80b6ffd`) UYGUN. inceleme-1, -2 ve -3'ün bulgularından açık kalan yok.

BULGULAR: yok.

ÖNERİLER (karar etkilemez):
- docs/adr/README.md:2102 ADR-055 "Ek kararlar 8 — Teknoloji yığını üç sınıftır" eski anlatımla duruyor. Diğer ADR'lerde kullanılan "> **Kısmen geçersiz — … ADR-055 eki 1**" notu buraya da eklenebilir. ADR tarihçe olduğu için ihlal değil, ama okuyanı yanıltabilir.
- CLAUDE.md:20'deki sınıf listesinde §8'in "Kuruma açılan araçlar (yol haritası)" sınıfı yok. Liste tam olsun ya da "(§8 tablosu)" diye kısaltılsın.
- Anayasa boşluğu: K12 (yürürlük anı) yalnızca docs/20'de, §17.11 açık. Bu push'ta yürürlük TL kararıyla olur. K12 anayasaya ADR-055 eki 2 ile işlenene kadar bu durum açık kalır. TL'nin farkında olması yeterli.

Kaynaklar:
- https://github.com/dbos-inc/dbos-transact-py (ana dal; `dbos/_dbos.py:516–528, 618–634`, `dbos/_recovery.py:56–70`)
- https://docs.dbos.dev/production/workflow-recovery

Okunan dosyalar: docs/ANAYASA.md, docs/adr/README.md, CLAUDE.md, docs/denetim/2026-10-12-anayasa-eki1-inceleme-3.md. Mimari testler koşulmadı (yalnızca belge değişti).
