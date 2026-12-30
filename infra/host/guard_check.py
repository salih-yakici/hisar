"""guard-service açılabilir mi (KAY, ADR-112): sürecin kendi açılış denetimi (`token_problems`) kendi kasa kimliğiyle,
servisler kurulmadan önce. Açılmayan guard-service'te model çağrıları korumasız geçer (docs/08 › `guard-service`), bu
yüzden eksik belirteç kurulumu baştan durdurur. `make guard-check` yeni imajdan tek seferlik konteynerde stdin'den
çalıştırır. Yalnızca ad basılır, değer basılmaz."""
from apps.guard_service.config import get_guard_settings

if problems := get_guard_settings().token_problems():
    raise SystemExit(f"HATA: guard-service açılmaz: {'; '.join(problems)} (kasa). Uygulama servisleri kurulmadı. "
                     "Belirteçleri kasa üretir: make bao-import, sonra yeniden dene (docs/08 › Koşu ayrıntısı kaydı)")
print(">> guard-service belirteçleri tam")
