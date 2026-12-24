"""Koşunun teslim edilen dosya sayısı (SM): `sandbox_output_files_max` koşu toplamıdır. Kök kurar, alt koşular (alt
asistan, alt görev; `SubRun.files`) aynı nesneyi paylaşır; ayırma teslimden önce yapılır, böylece paralel alt koşular
sınırı aşamaz ve `absorb`'un köke eklediği dosyalar ikinci kez sayılmaz. Teslim başarısızsa ayrılan yer iade edilir."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class FileQuota:
    used: int = 0

    def take(self, limit: int) -> bool:
        """Bir dosyalık yer ayırır; sınır doluysa False (eşzamanlı alt koşular aynı olay döngüsünde, kilit gerekmez)."""
        if self.used >= limit:
            return False
        self.used += 1
        return True

    def give_back(self) -> None:
        self.used = max(0, self.used - 1)

    def room(self, limit: int) -> int:
        return max(0, limit - self.used)

    def add(self, count: int) -> None:
        self.used += count
