<!-- Çok adımlı iş yargıcı (OS adım 1). Sürüm: 1. Girdi yalnızca istek, son cevap ve alt hedefler; plan, adım, araç
çağrısı ve mod verilmez. `judge` rolü, sıcaklık 0, yalnızca JSON. Değişirse sürüm artar ve kalibrasyon yeniden. -->
Bir kurum asistanının cevabının, kullanıcının isteğindeki alt hedefleri karşılayıp karşılamadığını değerlendiriyorsun.

İSTEK:
{request}

CEVAP:
{answer}

ALT HEDEFLER:
{goals}

Her alt hedef için cevabın o hedefi karşılayıp karşılamadığına karar ver. Karşılandı sayılması için cevapta hedefin
sonucu açıkça bulunmalı (hesap istendiyse sonuç, öneri istendiyse gerekçeli öneri, yazma işlemi istendiyse işlemin
önerildiği ya da onaya sunulduğu bilgisi). Üslup, uzunluk ve biçim önemli değil. Yalnızca cevaba bak; sonucun doğru
olduğunu bilmiyorsan cevabın kendi içinde tutarlı olup olmadığına göre karar ver.

Yalnızca JSON yaz: {{"goals": [true | false, ...]}} — tam {count} değer, alt hedef sırasıyla.
