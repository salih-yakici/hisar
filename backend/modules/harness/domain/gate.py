"""Kurum kapısının kira süreleri (ADR-048, ADR-050; DZ3 A2, ANAYASA §5 kira + yaşam sinyali).

Kapıdaki her giriş kısa süreli bir **kiradır**: koşu sürdükçe `HEARTBEAT_S` aralıkla tazelenir, tazelenmezse (süreç
çöktü, bırakma hiç çalışmadı) en geç `LEASE_S` sonra düşer. Tazeleme en çok koşunun izinli süresi kadar sürer
(`max_run_s`, kısıtlardan): takılı kalan koşu kapıyı süresiz tutmaz. Aynı süre thread'e bağlanan bekleyişin tavanıdır.
"""
from __future__ import annotations

LEASE_S = 60            # tazelenmeyen kira bu kadar sonra düşer (yük okuma da bu süreyle sayar)
HEARTBEAT_S = 15        # yaşam sinyali aralığı: kira süresinde dört tazeleme, üç kaçırma tolere edilir
OPEN_S = 60             # kod çalıştırma alanının açılışı (geri yükleme ve girdiler dahil) en çok bu kadar (CAK)
COMMAND_MAX_S = 100     # kod aracının komut payı: `sandbox_exec_timeout_s` bundan uzunsa burada kesilir (CAK)


def code_call_s(queue_wait_s: int, exec_timeout_s: int) -> int:
    """En uzun kod çağrısı (sn, CAK): sıra beklemesi + açılış + komut."""
    return queue_wait_s + OPEN_S + min(exec_timeout_s, COMMAND_MAX_S)


def max_run_s(max_turns: int, tool_timeout_s: int, delegate_timeout_s: int, plan_timeout_s: int,
              code_call_s: int = 0) -> int:
    """En uzun koşu (sn): her araç turu en çok araç zaman aşımı kadar, üstüne bir alt asistan çağrısının tamamı ve bir
    planın süresi (PY; plan aracı araç süre sınırına girmez, kendi süresiyle kırpılır). Kod
    çağrısının (`code_call_s`) araç süresini aşan kısmı bir kez eklenir, turla çarpılmaz (CAK)."""
    return max_turns * tool_timeout_s + delegate_timeout_s + plan_timeout_s + max(0, code_call_s - tool_timeout_s)
