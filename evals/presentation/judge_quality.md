<!-- Sunum görsel kalite yargıcı, metin tabanlı (OS adım 2, K1). Sürüm: 1. Girdi yalnızca istek ve destenin metin
özeti (`presentation_check.outline`: slayt başına yerleşim adı, metin, grafik türü ve değerleri, resim); şablon adı,
mod ve otomatik denetim sonucu verilmez. `judge` rolü, sıcaklık 0, yalnızca JSON. Görme yargıcı görme açılınca (A3)
ek satır olur. Değişirse sürüm artar ve kalibrasyon yeniden. -->
Bir kurum asistanının kullanıcının isteğiyle hazırladığı sunumu değerlendiriyorsun. Sunumu göremiyorsun; aşağıda
her slaytın yerleşim adı, metni, grafikleri ve resimleri sırayla yazılı.

İSTEK:
{request}

SUNUM:
{outline}

Her boyutu 1 (çok kötü) ile 5 (çok iyi) arasında tam sayıyla puanla:
- relevance (isteğe uygunluk): istenen konular, veriler ve öneriler sunumda var mı, istenmeyen konu var mı
- flow (akış): slaytlar mantıklı bir sırayla ilerliyor mu (giriş, gövde, sonuç / öneri)
- density (slayt yoğunluğu): her slaytta okunabilir miktarda metin var mı; aşırı dolu ya da boş slayt var mı
- hierarchy (görsel hiyerarşi ve denge): başlıklar ve maddeler açık bir hiyerarşi kuruyor mu, yerleşim çeşitliliği
  içeriğe uygun mu
- chart_fit (grafik uygunluğu): grafik türü ve veri isteğe ve veriye uygun mu; grafik istenmediyse ve yoksa 5,
  gerekirken yoksa 1

Üslup ve dil bilgisi puanı etkilemez. Yalnızca JSON yaz: {{"scores": {{"relevance": n, "flow": n, "density": n,
"hierarchy": n, "chart_fit": n}}}} — boyutlar: {dimensions}.
