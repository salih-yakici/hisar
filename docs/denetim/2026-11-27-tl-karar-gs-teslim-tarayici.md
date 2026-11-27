# TL kararı — GS Faz 2 teslim kapısı şartı: analitik ekranı için yerel görüşme

Tarih: 2026-11-27

Bağlam: teslim kapısı (`2026-11-27-gs-teslim-faz2.md`) ŞARTLI UYGUN; tek şart ekranın son hâlinin tarayıcıda (1440 ve
390, klavye) görülmesi. Sihirbaz görüldü; yerelde sesli görüşme olmadığından görüşme listesi (CSV düğmesi) ve detaydaki
sonuç bölümü ekrana gelmiyor.

TL'ye soru: "… Ama yerelde hiç sesli görüşme olmadığından görüşme listesi (CSV düğmesi) ve detaydaki sonuç bölümü ekrana
gelmiyor. Nasıl ilerleyeyim?" (seçenekler: "Yerel görüşme üret (Önerilen)", "Bileşen testi yeter", "Ben görüşme yaparım")

TL'nin sözü (aynen): "Yerel görüşme üret (Önerilen)"

Karar: demo kurumunda bir test API anahtarıyla (`make eval-setup`) iç kayıt ucuna birkaç görüşme gönderilir; analiz
yereldeki modelle koşar. Liste, CSV ve detay iki genişlikte görülür. Yerel veritabanına test görüşmesi yazılır; bu bir
ölçüm değildir (K7 ölçümü sunucuda, sonda).

## 2. Geçit hatası: bileşen testi yeter

Bağlam: test anahtarı alınamadı; `make eval-setup s=deneme-1884ab t=hr-policy` iki denemede de
"HATA [gateway_unavailable]: Model geçidine ulaşılamıyor" verdi (LiteLLM ayakta, portal-api'den sağlık ucu 200, Ollama
cevap veriyor). Görüşme analizi aynı geçidi kullandığından yerelde sonuç üretilemiyor.

TL'ye soru: "… Görüşme analizi de aynı geçidi kullandığı için bu çözülmeden yerelde sonuç üretilemez. Nasıl
ilerleyeyim?" (seçenekler: "Nedenini bul (Önerilen)", "Bileşen testi yeter")

TL'nin sözü (aynen): "Bileşen testi yeter"

Karar: analitik ekranının görüşme gerektiren kısımları (liste ve CSV düğmesi, detaydaki sonuç bölümü) bileşen testleriyle
kapalı sayılır (`frontend/src/features/analytics/components/calls.test.tsx`: detay bölümü, metni silinmiş görüşme, CSV
düğmesinin iki durumu). Gerçek görüşmeyle görüntü sunucudaki ilk ölçümde görülür. Yerel geçit hatası ayrı iş.
