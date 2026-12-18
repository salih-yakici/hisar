"""Kurum kapısının kira süreleri (ADR-048, ADR-050; DZ3 A2, ANAYASA §5 kira + yaşam sinyali).

Kapıdaki her giriş kısa süreli bir **kiradır**: koşu sürdükçe `HEARTBEAT_S` aralıkla tazelenir, tazelenmezse (süreç
çöktü, bırakma hiç çalışmadı) en geç `LEASE_S` sonra düşer. Tazeleme en çok koşunun izinli süresi kadar sürer
(`max_run_s`, kısıtlardan): takılı kalan koşu kapıyı süresiz tutmaz. Aynı süre thread'e bağlanan bekleyişin tavanıdır.
"""
from __future__ import annotations

LEASE_S = 60            # tazelenmeyen kira bu kadar sonra düşer (yük okuma da bu süreyle sayar)
HEARTBEAT_S = 15        # yaşam sinyali aralığı: kira süresinde dört tazeleme, üç kaçırma tolere edilir


def max_run_s(max_turns: int, tool_timeout_s: int, delegate_timeout_s: int, plan_timeout_s: int) -> int:
    """En uzun koşu (sn): her araç turu en çok araç zaman aşımı kadar, üstüne bir alt asistan çağrısının tamamı ve bir
    planın süresi (PY; plan aracı araç süre sınırına girmez, kendi süresiyle kırpılır)."""
    return max_turns * tool_timeout_s + delegate_timeout_s + plan_timeout_s
