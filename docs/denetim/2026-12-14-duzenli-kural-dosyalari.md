# Düzenli denetim — kural-dosyalari (2026-12-14)

PLAN SÜRÜMÜ: main HEAD `3e66e69b402eca468b5c5d6530171e63f73a7be2` (`git log -1` ile doğrulandı). Düzenli denetim (ANAYASA §12). Kapsam: `docs/ANAYASA.md`, `CLAUDE.md`, `.claude/README.md`, `.claude/agents/*.md`, `.claude/skills/*/SKILL.md`. Karşılaştırılan taslak: wt-hg `333ac951`, `docs/planlar/HG.md` (sürüm 3) + `HG-ekler.md`.
KARAR: ŞARTLI UYGUN
ÖZET: Kritik bulgu yok. Ama 7 çelişki var ve 3'ü kopya metnin kaymasından doğmuş: guard modülü 4 yerde eksik, playwright.config.ts'in sahibi tutarsız, devops profil tablosunda guard-service yok. Ayrıca 10 atıl kural ya da ölü yol, HG'nin kapsamadığı 8 süreç kuralı, 6 kopya kural öbeği ve aşağı yukarı 330 satır kısaltma payı bulundu. Adı verilen eski skill'lerin hepsi 2026-11-24'te silinmiş; bugün aynı işi yapan iki skill yok. Şart: 1–17. bulgular HG adım 3'e ya da ayrı bir TL onaylı anayasa değişikliğine girmeli.

BULGULAR (önem sırasıyla; dosya:satır | tür | kanıt | öneri)

A. Çelişki
1. CLAUDE.md:17-19 | çelişki | Modül listesi 11 tane, `guard` yok. ANAYASA §2:96 ve §11:826 guard'ı sayıyor | birleştir: `guard` eklensin ya da liste yerine "§2" atfı yazılsın
2. .claude/README.md:16 | çelişki | platform-engineer satırında guard yok. Oysa team-workflow:16 ve :50 guard'ı veriyor | birleştir: satır "team-workflow matrisi" atfına insin
3. .claude/agents/platform-engineer.md:3, :20, :22-23 | çelişki | description, modül listesi ve `api/` / `wiring/` listelerinde guard yok. team-workflow:16 ve :50'de var (`api/...,guard`, `wiring/...,guard}.py`) | sil: yol listesi matrise bırakılsın (kopya kaydı kanıtı)
4. .claude/agents/test-engineer.md:19 | çelişki | `frontend/playwright.config.ts`'i kendine yazıyor. team-workflow matrisinde yok; en özgül yol kuralına göre dosya `frontend/` → frontend-engineer'ın | birleştir: matrise satır eklensin ya da test-engineer'dan silinsin (TL)
5. .claude/agents/devops.md:135 | çelişki | `app` profil satırında guard-service yok. `infra/compose.yml:927` `guard-service: profiles: [app]` | kısalt: tablo docs/08'e atıfla değişsin
6. docs/ANAYASA.md:804 | çelişki | "Kapıdan muaf olan yalnızca … yazım hatası …; başka istisna yoktur". Aynı bölümde :786-788 (`.claude`/plan/kayıt commit'i, `Acil:`) ve :801-802 (ADR-098 ek 5 madde 5 yol güncellemesi) başka muafiyetler sayıyor | birleştir: tek muafiyet listesi, ADR-105'e al
7. .claude/agents/reviewer.md:3 | çelişki | "Bir adımın ya da aşamanın kodu yazıldıktan sonra … çağır". team-workflow:90 "hat sonunda toplu", ADR-105 madde 6 "tek kontrol, sonda". HG-E5/E7 reviewer.md'ye dokunmuyor | ADR-105'e al (E7'ye satır)
8. .claude/skills/review-format/SKILL.md:36-37 ↔ .claude/agents/auditor.md:185, :192 | çelişki | review-format "denetmen bulgularını bu [4 satırlık blok] biçimde yazar" diyor, auditor tek satır `[ANAYASA §x] dosya:satır — …` biçimini kullanıyor | birleştir: review-format:37 "denetmen kendi biçimiyle" diye düzeltilsin
9. docs/ANAYASA.md:575, :581 | çelişki | OpenBao ve hvac durumu "karar". §15.28 (:1096-1099) "kod kapandı … Sunucuya geçti 2026-11-20" diyor; §8 sözlüğüne göre bu "yürürlükte" demek | kısalt: durum "yürürlükte" olsun

B. Atıl / geçersiz
10. docs/ANAYASA.md:364 | atıl | `scripts/limits.py` yok (silindiği commit `35c22617`). Bağlayıcı liste `backend/tests/test_logging.py:25` `CLI_FILES`'ta ve 9 dosya içeriyor, anayasa 4'ünü sayıyor | kısalt: "liste `tests/test_logging.py` `CLI_FILES`" atfı
11. docs/ANAYASA.md:352-353 | atıl | "kural ve testi DZ4 adım 10 ile yürürlüğe girer". Test zaten var: `backend/tests/test_logging.py:131` | sil (yürürlük ifadesi)
12. docs/ANAYASA.md:586, :639 | atıl | "DZ4 adım 9 ile yürürlüğe girer". `infra/host/drain-required` ve `infra/host/affected.py:40` mevcut | sil (yürürlük ifadesi)
13. docs/ANAYASA.md:341, :528-529 | atıl | "ön yüz … DZ2 adım 6 / 7 ile kurulur", "bugünkü regex yalnızca `role ===`". Kural kurulmuş: `frontend/src/architecture.test.ts:168` `ROLE_ALLOWLIST`, :256 kırmızı örnek | kısalt: denetleyen sütununa `architecture.test.ts` yazılsın
14. docs/ANAYASA.md:629 | atıl | "kuyruk için kullanılmaz (tek istisna H20'ye kadar `/v1/runs` kuyruğu, §15.13)". §15.13 (:1055) "Kapandı … Arq … kalktı" | sil (istisna cümlesi)
15. docs/ANAYASA.md:949-950 | atıl | "Plan bir sonraki TL onaylı sürümünde buna göre düzeltilir". docs/20:7 "Bu belge artık tarihçedir" | sil
16. docs/ANAYASA.md:171, :174 | atıl | `ports.py` dosya düzeni bloğunda iki kez geçiyor | sil (:174 ya da :171)
17. .claude/skills/frontend-gates/SKILL.md:8 | atıl | "§4.1 (düzen ve yedi kural)". ANAYASA §4.1'de 8 madde var (:268-278) | kısalt: sayı silinsin
18. CLAUDE.md:68 | atıl | "`frontend-design` taban estetik". Skill `.claude/skills`'te yok, `~/.claude/plugins` altında kurulu değil (yalnızca `plugin-directory-cache-v2.json`'da adı var). `frontend-engineer.md`'de de geçmiyor | sil ya da frontend-engineer'a bağla (TL)
19. docs/ANAYASA.md:85 | atıl | `tenant_guardrails (okunmuyor; KS sonrası silinir)`. KS main'de; `backend/modules` altında hiç başvuru yok, DROP göçü yok, §15'te kaldırma maddesi yok | §15'e kaldırma koşuluyla madde açılsın ya da göçle silinsin (TL)
20. docs/ANAYASA.md:869 | atıl (uygulanmıyor) | "Düzenli denetim: her üç aşamada bir". Son düzenli kayıt 2026-11-22; o tarihten bu yana 49 ayrı aşamanın teslim kaydı var (`ls docs/denetim`) | ADR-105'e al: ya tetik (ör. N aşama) otomatikleşsin ya da "TL istediğinde"e insin

C. Süreç: HG-ekler'de ele alınmamış (yeniden kontrole sokan ya da ADR-105 sonrası atıl kalacak)
21. docs/ANAYASA.md:665 | süreç | §9 tablosu "(ADR-102 madde 2 A: uygulama kararı, `Tüketici:` satırı)". E2 bu satırı değiştirmiyor, ADR-105 madde 10 `Tüketici:`'yi kaldırıyor | ADR-105'e al: "`Keşif:` satırı"
22. .claude/agents/planner.md:3 ve .claude/README.md:14 | süreç | "denetmen şartının plana işlenmesi". ADR-105 madde 4'te tasarım kapısında ŞARTLI UYGUN yok | ADR-105'e al: "YENİDEN kararı sonrası plan sürümü"
23. .claude/agents/planner.md:95-99 | süreç | "uygulamada zorunlu aranır (ADR-102 madde 2 A)". E6 :93–94, :100–101'e dokunuyor, :97'ye dokunmuyor | ADR-105'e al
24. .claude/README.md:32-33 | süreç | Sıra "… sahip ajan kod → `reviewer` → teslim kapısı" (ayrı inceleme adımı). E7 README'ye dokunmuyor | ADR-105'e al: "tek kontrol (reviewer + auditor)"
25. .claude/skills/team-workflow/SKILL.md:179 ve .claude/agents/auditor.md:127-128 | süreç | db-roles satırında commit başına `security` danışması ve `Güvenlik danışması:` satırı. ADR-105 madde 10 "veto … onayının commit başına verilmesi"ni kaldırıyor; bu satır E4 aralığının (:77–131, :186–195) dışında | ADR-105'e al (TL: tasarımda riskli alan işaretiyle mi?)
26. HG-ekler.md:1 ↔ :12 | süreç | Başlık "plan HG.md sürüm 2", ADR-105 Durum satırı "sürüm 3" diyor; HG.md sürüm 3 | düzelt (plan metni; yeni sürüm gerektirir)
27. HG-ekler.md:275-276 | süreç | Harfiyen metnin içinde koşullu yer tutucu kalmış: "[K1 = (b) ise bu madde …]". HG.md › Kararlar'da TL sorusu açık | TL cevabından sonra tek metin
28. HG-ekler.md E5 "`:91–93`" | süreç | Satır numarası bir kaymış: 3e66e69b'de teslim Girdi paragrafı auditor.md:90-92, :93 "- Arka uç değiştiyse" | düzelt: `:90–92`

D. Süreç: HG-ekler'de ele alınmış (işaret; metin E-bölümüyle karşılaştırıldı)
29. ANAYASA:682-699, :704-713, :718-722, :727-729, :731-736, :739-746, :763-765, :784-786, :793-796, :805-807, §12 :865-867 / :882-889, §13 :895-899 | süreç | ŞARTLI → yeni sürüm → yeni tur; (A)/(B)/(C); iki tur hedefi; ayrı kayıt dosyası; teslimde yeni kayıt | E2 kapsıyor, satırlar 3e66e69b'de doğrulandı | ADR-105'e al (yapılıyor)
30. team-workflow:77-131 (:84-85 üçüncü tur, :90-92 ara inceleme ve commit başına onay, :103-131 (A)/(B)/(C)), :163, :186-195, :200-201 | süreç | E4 kapsıyor, satırlar doğrulandı | ADR-105'e al (yapılıyor)
31. auditor.md:3, :50, :99-100, :128-130, :139, :159-172, :189, :193 | süreç | E5 kapsıyor (:91–93 için 28. bulgu) | ADR-105'e al (yapılıyor)
32. planner.md:53-80, :93-94, :100-101, :126, :135-136; review-format:98; frontend-engineer:27; CLAUDE.md:31-33 | süreç | E6 ve E7 kapsıyor. CLAUDE.md:32'deki "TL onayıyla commit" ANAYASA:698 "push (TL isteyince)" ile çelişiyordu; E7 bunu "push"a çeviriyor | ADR-105'e al (yapılıyor)
33. docs/denetim/README.md (`-2`/`-3` yeniden denetim dosyası; `tl-karar`, `yonetici-karar` kayıtları; bugün 113 dosya) | süreç | E3 kapsıyor | ADR-105'e al (yapılıyor)

E. Kopya
34. planner.md:107-121, team-workflow:167-174, auditor.md:70-76, auditor.md:131-136, backend-gates:43-48 | kopya | ADR-098 ek 2 / ek 3 enum ve alan sırası 5 yerde (42 satır); `enumMap` test dosyası cümlesi planner:118, auditor:75 ve :134'te kelimesi kelimesine aynı | birleştir: tek yer planner › İş bölümü, ötekiler tek satır atıf (yaklaşık −30)
35. platform-engineer.md:18-32, agent-engineer.md:17-19, integrations-engineer.md:17-19, rag-engineer.md:17-18, voice-engineer.md:17-19, test-engineer.md:18-20 | kopya | "Sahip olduğun yollar (team-workflow matrisi): …" matrisi yeniden yazıyor; 1–5. bulgulardaki kayma bundan doğmuş | kısalt: "Dokunmazsın / danışılan" kalsın, yol listesi silinsin (yaklaşık −25)
36. docs/ANAYASA.md:786-788, :790-792, :800-803 | kopya | Anayasa / `.claude` değişikliğinin işlemi §10'da üç ayrı maddede | birleştir (6. bulguyla birlikte)
37. planner.md:33-37, backend-gates:159-165, platform-engineer.md:45-47 | kopya | "Yığın dışı kütüphane yok / önce kurulu paketin API'si / DBOS zamanlayıcı dersi" üç yerde | birleştir: backend-gates'te kalsın
38. devops.md:36-38, security.md:45, backend-gates:166-167, review-format:117 | kopya | `.env` taranmaz kuralı 4 yerde; ADR-105 madde 8 hook'u bunu engelliyor | ADR-105'e al: kural bir yerde kalsın, ötekiler hook atfı
39. 11 ajan dosyasında "Kapı (§10)" satırı (agent-engineer:32, integrations:28, platform:42, rag:31, public-api:45, voice:32, devops:29, frontend:27, ai-quality:31, security:40, test-engineer:32) | kopya | team-workflow hepsine önyükleniyor; her biri 1 satır | dokunma (maliyeti düşük; E7 frontend:27'yi zaten değiştiriyor)

F. Uzun (rol dosyası ya da anayasa, kendini tekrar eden bölümler)
40. docs/ANAYASA.md:966-1136 (§15) | uzun | 36 maddenin 29'u "Kapandı" ve 108 satır tutuyor (awk ile sayıldı). §15'in amacı "bilinen ihlaller" | kısalt: kapananlar ADR'de kalsın, §15'te tek satırlık liste (yaklaşık −95; ANAYASA değişikliği, ADR ister)
41. docs/ANAYASA.md:1195-1203, :1205-1206 (§17) | uzun / çelişki | 12 satırın 11'i "Kapandı". §17:1191 kendi kuralı "Karar verilen madde … buradan silinir" | sil (−11). Dikkat: public-api-engineer.md:14 "§17 satır 12"ye atıf veriyor, birlikte güncellenmeli
42. .claude/agents/devops.md:122-196 | uzun | 75 satırlık "Alan bilgisi" docs/08'i yineliyor (Bakım penceresi :618, Alarmlar :767, Yedekleme :855, `start_period` :109, `IGNORE_EXISTING` :133) ve 5. bulgudaki gibi kaymış | kısalt: docs/08 bölüm atıfları ve yalnızca "Sık sorunlar" kalsın (yaklaşık −50)
43. .claude/agents/platform-engineer.md:64-211 (148 satır örnek) | uzun | Uç ve servis örnekleri backend-gates:104-155 ile çakışıyor (`OutModel.of`, `Idempotency-Key`, `StrEnum` örneği iki yerde) | kısalt: backend-gates'te olan örnek silinsin (yaklaşık −20)
Satır sayıları: ANAYASA 1207, CLAUDE.md 70, .claude/README 46. Ajanlar toplam 2290: platform 223, frontend 211, devops 201, auditor 196, agent 181, public-api 172, planner 164, rag 148, ai-quality 145, test 142, voice 141, integrations 139, security 137, reviewer 90. Skill'ler toplam 812: team-workflow 215, backend-gates 185, frontend-gates 164, multi-tenancy 126, review-format 122. Genel toplam 4425.

G. Eski skill
44. .claude/skills/{portal-screen,portal-ekrani,setup,kurulum,multi-tenant-query} | eski skill | Hiçbiri yok. Geçmiş: `kurulum`→`setup` (R099) ve `portal-ekrani`→`portal-screen` (`2775727f`, 2026-10-30, EN). `portal-screen`, `setup`, `multi-tenant-query`, `new-endpoint`, `chunking-strategy`, `evaluation-set` ise `d3baec37` ile (2026-11-24, AS adım 6) silindi. Bugün 5 skill var, aynı işi yapan çift yok | dokunma
45. Skill kullanımı (önyükleme, `skills:` alanı) | eski skill | team-workflow 14/14 ajan; backend-gates 11; multi-tenancy 8; frontend-gates 5; review-format 4. Önyüklemeyen skill yok | dokunma
46. docs/20-donusum-plani.md:491 "`portal-screen` akışıyla" ve backend/tests/test_agent_docs.py:852 | eski skill | docs/20 tarihçe (:7); test satırı kırık atıf yakalayan kırmızı örnek | dokunma

Şartların durumu: kural dosyaları için önceki düzenli denetim kaydı yok (son düzenli kayıtlar `2026-11-22-duzenli-*` koda bakıyordu); "geçen denetimden beri değişen" bölümü kurulamadı.
TESLİM NOTLARI: yok (KARAR UYGUN değil).
ÖNERİLER (karar etkilemez):
- Kayma 1–5. bulgularda kanıtlı. Kopya tabloların (sahiplik, profil, modül listesi) tek kaynağa inmesi `test_agent_docs.py`'nin yakalayamadığı bu sınıfı kapatır. Alternatif: modül listesinin §2 ile eşitliğini test eden bir satır.
- 21–25. bulgular HG adım 3'e eklenmezse ADR-105 yürürlüğe girdiğinde kaldırılmış satırlara atıf kalır.

ÖZET (sayılar):
- Toplam 4425 satır: ANAYASA 1207, CLAUDE.md 70, README 46, ajanlar 2290, skill'ler 812.
- HG'nin kapsadığı süreç metni yaklaşık 50–60 satır kısaltır (team-workflow −23, planner −10, ANAYASA §10 yaklaşık −15, auditor yaklaşık −5).
- Ek kısaltma payı yaklaşık 260 satır:
  - §15 kapananlar −95, §17 −11, devops −50;
  - enum kopyası −30, sahiplik kopyası −25, platform örnekleri −20;
  - §10 muafiyet birleştirmesi yaklaşık −10, .env ve yığın kopyası yaklaşık −10, atıl ifadeler yaklaşık −10.
- Toplam pay yaklaşık 320 satır, yani yaklaşık %7. Kuralların hiçbiri gevşemiyor, yalnızca tekrar ve tarihçe gidiyor.
- Önce düzeltilecekler: 7 çelişki (1–9), HG'ye eklenecek 8 süreç kalemi (21–28) ve 20. bulgudaki uygulanmayan düzenli denetim kuralı.

Dosyalar: /Users/salihyakici/Documents/hisar/docs/ANAYASA.md, /Users/salihyakici/Documents/hisar/CLAUDE.md, /Users/salihyakici/Documents/hisar/.claude/README.md, /Users/salihyakici/Documents/hisar/.claude/agents/, /Users/salihyakici/Documents/hisar/.claude/skills/, /private/tmp/claude-501/-Users-salihyakici-Documents-hisar/18c1d11e-ba88-45b5-b229-45c1ab26da1f/wt-hg/docs/planlar/HG-ekler.md