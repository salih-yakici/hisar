"""Katmanlı sistem talimatı (docs/19 §3.1, ADR-041): sabit sıralı, başlıklı bölümler.

1. Platform kuralları — harness talimatı (`catalog/harness/system.md`, sürümlü, modelden bağımsız)
2. Kurum talimatı — kurumun bütün asistanlarına (varsa)
3. Asistanın görevi — asistan talimatı + seçili skill yönergeleri
4. Skill'ler — seçili görev skill'lerinin dizini (ad + açıklama); gövde `read_skill` ile yüklenir (ADR-045)
5. Ortam — tarih, kanal, bağlı sistemler ve bilgileri, kanal kısıtları

Ortam en sonda (BG): tarih, seçilen bağlantılar ve bellek notları istekten isteğe değişir; asistan başına sabit
Skill dizini önünde kalır ve önek önbelleğinde ortaktır.

Öncelik yukarıdan aşağı: çelişkide üstteki bölüm geçerlidir. Bölümler saf metin; IO yok.
"""
from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from modules.harness.contract import Channel

PLATFORM = "Platform kuralları"
TENANT = "Kurum talimatı"
ASSISTANT = "Asistanın görevi"
ENVIRONMENT = "Ortam"
SKILLS = "Skill'ler"
SKILL_TOOL = "read_skill"

CHANNEL_NAMES = {"portal": "kurum portalı sohbeti", "api": "API (kurumun uygulaması)",
                 "embed": "gömülü pencere (kurumun sitesindeki ziyaretçi)", "eval": "değerlendirme koşusu"}
_MONTHS = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım",
           "Aralık")
_DAYS = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")
UPCOMING_DAYS = 7
_FRONT = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)


@dataclass(frozen=True)
class HarnessPrompt:
    version: int
    text: str
    sealed: str = ""          # yalnızca mühürlü ajanda platform kurallarına eklenir (MP adım 5, sealed.md)


def parse_harness(raw: str) -> HarnessPrompt:
    """`---\\nversion: N\\n---` ön bilgili dosya. Sürüm koşu bilgisine yazılır (hangi kurallarla çalıştı)."""
    match = _FRONT.match(raw)
    if not match:
        raise ValueError("harness talimatı: '---' ön bilgisi (version) gerekli")
    version = re.search(r"^version:\s*(\d+)\s*$", match.group(1), re.MULTILINE)
    if not version:
        raise ValueError("harness talimatı: ön bilgide version gerekli")
    text = raw[match.end():].strip()
    if not text:
        raise ValueError("harness talimatı boş")
    return HarnessPrompt(int(version.group(1)), text)


@dataclass(frozen=True)
class Connection:
    name: str
    context: str | None = None


@dataclass(frozen=True)
class PromptEnvironment:
    """Talimatın "Ortam" bölümünün girdisi (studio'nun yayın ortamı `Environment` ayrı kavram)."""
    today: date
    channel: Channel
    connections: tuple[Connection, ...] = ()
    write_tools: tuple[str, ...] = ()              # bu çalıştırmada modele verilen onaylı yazma araçları
    write_blocked: bool = False                    # asistanda onaylı yazma açık ama bu kanalda kapalı
    unreachable: bool = False                      # asistanın bağlı sistemleri var ama hiçbirine ulaşılamadı
    access_blocked: bool = False                   # bağlı sistemlerden en az biri bu kişiye erişim izniyle kapalı
    extra: tuple[str, ...] = field(default_factory=tuple)
    timezone: str = ""                             # kurumun saat dilimi (IANA, DZ3 A5); boşsa metinde yazılmaz


def _day_name(day: date) -> str:
    return f"{day.day} {_MONTHS[day.month - 1]} {_DAYS[day.weekday()]}"


def _upcoming(today: date) -> str:
    """Hafta gününü model hesaplamasın (UY: "2 Kasım Cumartesi" yazdı): takvim koddan."""
    days = [_day_name(today + timedelta(days=n)) for n in range(1, UPCOMING_DAYS + 1)]
    days[0] += " (yarın)"
    return ", ".join(days)


# Kurum → (saat dilimi, o dilimdeki saat) (DZ3 A5): ajan çalıştırmasının bugünü ve saat notu
TenantClock = Callable[[UUID], Awaitable[tuple[str, Callable[[], datetime]]]]


def local_clock(now: Callable[[], datetime], timezone: str) -> Callable[[], datetime]:
    """Saat kaynağını kurumun saat dilimine çevirir (DZ3 A5): bugün, saat notu ve aylık dönem kurumun saatiyle."""
    zone = ZoneInfo(timezone)
    return lambda: now().astimezone(zone)


def time_note(now: datetime) -> str:
    """Her model çağrısında son kullanıcı iletisinin hemen önüne eklenen saat (KSD A). Sistem talimatında değil:
    dakikada bir değişip önek önbelleğini bozardı."""
    return (f"[Sistem notu, kullanıcı yazmadı; bu nottan söz etme.] Şu an: {now.day} {_MONTHS[now.month - 1]} "
            f"{now.year} {_DAYS[now.weekday()]}, {now:%H:%M}.")


def clock_text(now: datetime, timezone: str) -> str:
    """`current_time` aracının sonucu (KSD2 K4): kurumun saatiyle tarih, hafta günü, saat:dakika ve dilim adı."""
    return (f"Şu an: {now.day} {_MONTHS[now.month - 1]} {now.year} {_DAYS[now.weekday()]}, {now:%H:%M} "
            f"({timezone}).")


def environment_text(env: PromptEnvironment) -> str:
    zone = f" Saat dilimi: {env.timezone}." if env.timezone else ""
    lines = [f"- Bugün: {env.today.day} {_MONTHS[env.today.month - 1]} {env.today.year}, {_DAYS[env.today.weekday()]} "
             f"({env.today.isoformat()}).{zone}",
             f"- Önümüzdeki günler: {_upcoming(env.today)}.",
             f"- Kanal: {CHANNEL_NAMES.get(env.channel, env.channel)}."]
    if env.connections:
        lines.append("- Bağlı sistemler (canlı veri): " + ", ".join(dict.fromkeys(c.name for c in env.connections))
                     + ".")
        for c in env.connections:
            if c.context:
                lines.append(f"- {c.name} bağlantı bilgisi: {c.context}")
    if env.write_tools:
        lines.append(f"- Onaylı yazma araçları: {', '.join(env.write_tools)} (her çağrı kullanıcı onayı ister). "
                     "Değişiklik için aracı çağır; onay kartını sistem gösterir. Onay isteyen cümleyi kendin yazma "
                     "(\"onayın gerekiyor\", \"karttan onayla\" gibi): araç çağrılmadan kart oluşmaz.")
    if env.write_blocked:
        lines.append("- Bu kanalda bağlı sistemlerde değişiklik (kayıt açma, güncelleme, yorum) yapılamaz; "
                     "değişiklik yalnızca kurum portalının Sohbet ekranında, kullanıcı onayıyla yapılabilir.")
    if env.unreachable:
        lines.append("- Bağlı sistemlere şu an ulaşılamıyor. O sistemlerdeki bilgiyle ilgili sorularda cevap "
                     "uydurma; sisteme şu an ulaşılamadığını söyle.")
    if env.access_blocked:
        lines.append("- Bağlı sistemlerin bir kısmı erişim izinleri nedeniyle bu kullanıcıya açık değil. O "
                     "sistemlerdeki bilgiyle ilgili sorularda cevap uydurma; bu bilgiye erişim izni olmadığını, "
                     "gerekirse kurum yöneticisinden erişim isteyebileceğini söyle.")
    lines.extend(f"- {x}" for x in env.extra)
    return "\n".join(lines)


# Plan aracı (AM): çerçevenin varsayılanının kısası; kural aynı, uzunluğu çağrı başına jeton demek
PLAN_PROMPT = """## `write_todos`
Üç ya da daha çok adımlı işte planı `write_todos` ile yaz; basit işte kullanma. Aynı turda birden çok kez çağırma.
Bitirdiğin adımı hemen `completed` yap, plan değişirse güncelle. Son cevabı son `write_todos` çağrısından sonraki
iletide metin olarak ver: kullanıcı sonucu ister, işin bittiği bilgisini değil."""
PLAN_TOOL_DESCRIPTION = ("Çok adımlı işin yapılacaklar listesini yazar ve günceller. Durumlar: pending, in_progress, "
                         "completed. Her çağrıda listenin tamamını gönder. Üç adımdan kısa işte kullanma.")


def skills_text(skills: tuple[tuple[str, str, str], ...]) -> str:
    """(kısa ad, görünen ad, açıklama) → dizin. Gövde talimata girmez: model gerektiğinde yükler."""
    lines = [f"Aşağıdaki işlerde önce ilgili skill'i `{SKILL_TOOL}` aracıyla yükle ve yönergesine uy; yüklemeden "
             "içeriğini bildiğini varsayma. İşle ilgisi olmayan skill'i yükleme."]
    lines.extend(f"- {slug} ({name}): {' '.join(description.split())}" for slug, name, description in skills)
    return "\n".join(lines)


# Ses kanalı (SES S6, ADR-089): cevap seslendirilir; yazma araçları bu kanalda yok (policy)
VOICE_HINT = ("Bu görüşme sesli: cevabın seslendirilecek. Kısa yaz (bir iki cümle), konuşma dilinde; madde işareti, "
              "tablo, başlık, markdown, bağlantı ve emoji kullanma. Uzun bilgiyi parça parça ver, gerekirse "
              "\"devam edeyim mi?\" diye sor. Bu kanalda kayıt açma, gönderme gibi işlem yapamazsın; gerekiyorsa "
              "portaldan yapılabileceğini ya da seni bir yetkiliye aktarabileceğini söyle.")


def compose(harness: HarnessPrompt | None, tenant_instructions: str, assistant_prompt: str,
            env: PromptEnvironment, skills: tuple[tuple[str, str, str], ...] = (), *, sealed: bool = False) -> str:
    sections: list[tuple[str, str]] = []
    if harness is not None:
        platform = f"{harness.text}\n\n{harness.sealed}" if sealed and harness.sealed else harness.text
        sections.append((PLATFORM, platform))
    if tenant_instructions.strip():
        sections.append((TENANT, tenant_instructions.strip()))
    sections.append((ASSISTANT, assistant_prompt.strip()))
    if skills:
        sections.append((SKILLS, skills_text(skills)))
    sections.append((ENVIRONMENT, environment_text(env)))
    return "\n\n".join(f"# {title}\n{body}" for title, body in sections)
