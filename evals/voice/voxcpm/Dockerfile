# Ses PoC ölçüm imajı (docs/planlar/SES.md): vLLM-Omni + VoxCPM2'nin model kodu. vLLM-Omni VoxCPM2'yi `voxcpm`
# paketinden içe aktarır ama imajda yok. Paket bağımlılıksız kurulur: tam bağımlılık listesi (gradio, funasr,
# modelscope, datasets, torch>=2.5 …) imajın CUDA'ya göre derlenmiş torch'unu değiştirebilir; çalışma yolunda
# (voxcpm.core, model/voxcpm2, utils/text_normalize) kullanılmazlar. Kullanılıp imajda olmayabilenler açıkça,
# torch'a bağlı olmayan sürümlerle eklenir. Yüklemeler weights_only=True (audiovae.pth pickle ama güvenli kip).
FROM vllm/vllm-omni:v0.26.0

RUN python3 -m pip install --no-cache-dir --no-deps voxcpm==2.0.3 \
 && python3 -m pip install --no-cache-dir "einops>=0.8,<0.9" "librosa>=0.10,<1" "regex>=2024.1" \
      inflect==7.5.0 wetext==0.1.8 \
 && python3 -c "import torch, vllm, voxcpm.core, voxcpm.model.voxcpm2, voxcpm.utils.text_normalize; \
print('voxcpm hazır | torch', torch.__version__, '| vllm', vllm.__version__)"
