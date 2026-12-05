# TL kararı — Q4 denemesinde vLLM `qwen4` kanal etiketi (2026-12-05)

Bağlam: Q4 tasarım kapısı (docs/denetim/2026-12-05-q4-tasarim.md, bulgu 4). Qwen4-35B-A3B'yi çalıştıran resmî vLLM
imajının sürüm numaralı etiketi yok; yalnızca `vllm/vllm-openai:qwen4` kanal etiketi var. ANAYASA §8 ve
`backend/tests/test_images_pinned.py` "ad:tam-sürüm@sha256:…" biçimini istiyor.

Soru (AskUserQuestion): "Qwen4 vLLM imajının sürüm numaralı etiketi yok, yalnızca 'qwen4' kanal etiketi var. İçerik
digest ve vLLM yapı commit'iyle sabit. Kuralımız tam sürüm etiketi istiyor. Nasıl ilerleyelim?"

TL cevabı: "Deneme için TL kararı (Önerilen)"

Karar:
- Deneme `vllm/vllm-openai:qwen4@sha256:63a160daa7b2c7eac713d2097c6d84d52d4ccf9a935788acdd610a563d39d286` ile yapılır
  (vLLM yapı commit'i f247de72ba79b767ef778ec3b8ae042f77f56c13, CUDA 13.2.1). İçerik özetle sabittir.
- Kural ve istisna listesi (`CHANNEL_EXEMPT`) değişmez.
- Koşul: Qwen4 kabul edilirse, main'e birleşmeden önce ya da kabulden sonraki ilk işte, Qwen4'ü destekleyen resmî
  sürümlü vLLM etiketine geçilir. Böyle bir etiket yoksa durum TL'ye yeniden getirilir; kanal etiketi kalıcı olmaz.
