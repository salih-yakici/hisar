# Yönetici kararı — BGD sürüm 5: okuma aracının sonucu durum temizlemesine girmez (2026-12-04)

Plan: docs/planlar/BGD.md sürüm 5 @ 7484a2bd (tasarım-5 UYGUN). TL yetkisi (2026-12-04): "best practice'e hizala, kodu
ana oturum olarak sen yaz, tam otonom yetki verdim. İşi başlat bitir ve sunucuda ölçelim."

**Plan metni:** "bu koşunun son turdan önceki araç iletileri, en eskiden, kalan kısım hedefine inene kadar".
**Uygulamada çıkan:** modelsiz benzetimde (gerçek motor, `scratchpad/bg-teshis/bgd_v5_sim.py`) model ayrıntıyı ortada
yeniden okuyunca okuma sonucu sonraki iki dolgu turundan sonra yeniden temizleniyordu (`notice` politikası 0/4).
**Karar:** `read_tool_result` sonuçları temizlenmez (model onları bilerek geri getirdi; Anthropic context editing'in
`exclude_tools` deseni; okuma → temizleme döngüsü yok). Bütçe kesmesi (istek düzeyi) onları yine keser, bağlam taşmaz.
**Sonuç (benzetim):** `notice`, `listing`, `early` 4/4, koşu içi özet 0; `parallel` 0/4 (kapsam dışı, sınır 6).
**Tür:** davranışın sınırlı bir ayrıntısı, ölçüt ve kabul değişmez; teslimde TL tablosuna girer.
**Test:** `test_clearing_is_oldest_first_to_target_and_keeps_last_turn_and_previous_runs` (okuma sonucu kalır).
