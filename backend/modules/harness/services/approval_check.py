"""Bekleyen onayın yeniden denetimi (ARC, ADR-040 eki): onay, önerinin yazıldığı bağlantı ve araç için verilir. Araç bu
arada kapandıysa, adı bırakıldıysa ya da bağlantı silinip aynı adla yeniden kurulduysa onay hiçbir şeyi çalıştırmaz.

Dayanak kayıttır, koşunun bağı değil: modele giden ad 64 karakterde kesilir, iki araç aynı ada inebilir. Bağlantı
kurum düzeyinde aranır; alt asistanın önerisi kökün kaydında durur, kök asistanın bağlantı listesi onu taşımayabilir.
"""
from __future__ import annotations

from uuid import UUID

from modules.harness.ports import PendingAction, ToolCatalog

APPROVAL_STALE = "Araç değişti ya da onayın süresi doldu; asistandan yeniden iste"
# Kurtarılan koşu (DBOS): süreç dış çağrıdan sonra, sonuç kaydedilmeden düşmüş olabilir; yapılmadı denemez
OUTCOME_UNKNOWN = "Araç değişti ve işlemin sonucu bilinmiyor; yeniden istemeden önce hedef sistemden kontrol et"
# Dış çağrı başlamıştı, sonucu kaydedilmeden süreç düştü (CY, `unknown_outcome.py`): araç aynı, çağrı yinelenmez
WRITE_INTERRUPTED = ("İşlem sırasında kesinti oldu, sonucu bilinmiyor; yeniden istemeden önce hedef sistemden kontrol "
                     "et")

# Çağrı gitti, süre doldu ya da bağ koptu (CY2 Y1)
WRITE_TIMED_OUT = "Zaman aşımı: sistemden cevap gelmedi, işlem yapılmış olabilir"
# Çağrı bitmişti, sonucu kaydedilmeden süreç düştü (CY2): çıktısı yok, çağrı yinelenmez
WRITE_DONE = "İşlem yapıldı; araya giren kesinti yüzünden ayrıntılı sonucu yok"
WRITE_FAILED = "Bağlı sistem hata döndü; araya giren kesinti yüzünden ayrıntısı yok"
CODE_INTERRUPTED = ("Ağa çıkan kod çalışırken kesinti oldu, sonucu bilinmiyor; yan etki olmasın diye yeniden "
                    "çalıştırılmadı")


async def still_open(directory: ToolCatalog | None, tenant_id: UUID, action: PendingAction) -> bool:
    """Kayıttaki araç, öneriden önce kurulmuş onaylı bağlantının açık yazma listesinde mi. Bilinmeyen bağlantı: hayır.
    Zamanlardan biri bilinmiyorsa (isteğe bağlı alanlar; Postgres ikisini de doldurur) yalnız liste sınanır."""
    if directory is None:
        return False
    server = next((s for s in await directory.approved(tenant_id, (action.connection_slug,))
                   if s.slug == action.connection_slug), None)
    if server is None or action.tool not in server.write_tools:
        return False
    return server.created_at is None or action.created_at is None or server.created_at <= action.created_at
