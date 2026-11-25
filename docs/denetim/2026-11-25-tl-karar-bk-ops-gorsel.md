# TL kararı — BK operatör konsolu, §13 tarayıcı şartı (2026-11-25)

Bağlam: BK teslim kapısı (`docs/denetim/2026-11-25-bk-teslim.md`) bulgu 1 — adım 21'in kabulü (operatör konsolu yerel
test operatörüyle tarayıcıda açılır) karşılanmadı; BK (a5a8cbef) konsoldaki kurum sağlığı raporunun gün hesabını değiştirdi.
Yerel test operatörü kurulu (`make kc-operator-test`); parola `infra/.env`'de (yönetici okumaz), uygulama içi tarayıcıya
panodan yapıştırma çalışmıyor.

Soru: "BK teslim kapısı: ŞARTLI UYGUN. CI'daki bütün kontroller ana ağaçta yeşil (3797 backend, 644 ön yüz testi); taban
hedeflerinin hepsi tuttu. Tek şart kaldı: operatör konsolu tarayıcıda açılmadı. BK, konsoldaki kurum sağlığı raporunun gün
hesabını değiştirdi. Yerel test operatörü hazır, ama parolası .env'de duruyor ve kural gereği .env'i ben okuyamıyorum;
uygulama içi tarayıcıya panodan yapıştırma da çalışmıyor. Ne yapalım?"

TL cevabı (aynen): "Bu teslimde vazgeç (Önerilen)"

Seçeneğin metni: kararınız kayda geçer, teslim UYGUN olur ve push için size sorulur; konsolu sunucu dağıtımından sonraki
kontrolde siz görürsünüz.
