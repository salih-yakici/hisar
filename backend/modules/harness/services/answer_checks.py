"""Cevap denetimi (ADR-050): modelin cevabının kullanılabilirliği — boş cevap, geçersiz araç argümanı, üretilmemiş
dosyaya bağlantı, araç çağrısı olmadan onay istemek ya da yapılmamış yazmayı yapılmış saymak (YI); düzeltme ipuçları
ve kullanıcıya giden dürüst cevaplar. `HisarMiddleware` (`harness.py`) ve `run_resume.py` kullanır."""
from __future__ import annotations

import re
from collections.abc import Sequence

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage

from hisar_core.json_values import is_object
from modules.harness.services.approval_check import WRITE_INTERRUPTED

# İpucu kullanıcı iletisi biçiminde gider: model onu kullanıcının sözü sanıp özür diliyordu (ölçüm 2026-10-31)
HINT_NOTE = "[Sistem notu, kullanıcı yazmadı. Özür dileme, bu nottan söz etme; doğrudan cevap ver.] "
HINTS = {
    "empty": "Önceki cevabın boştu. Gerekiyorsa uygun aracı çağır; değilse kullanıcıya Türkçe, kısa bir cevap yaz.",
    "invalid_args": "Önceki araç çağrının argümanı geçerli bir JSON nesnesi değildi. Aracı şemasına uygun, geçerli "
                    "JSON argümanla yeniden çağır.",
    "empty_final": "Araç kullanma hakkın bitti. Elindeki bilgilerle kullanıcıya Türkçe, kısa bir cevap yaz; bilgi "
                   "yetmiyorsa bunu söyle.",
    "fabricated_approval": "Önceki cevabında kullanıcıdan onay istedin ama hiçbir yazma aracı çağırmadın; onay kartı "
                           "yalnızca araç çağrısıyla oluşur. Değişiklik gerekiyorsa uygun yazma aracını gerekli "
                           "argümanlarla şimdi çağır; gerekmiyorsa onay isteme, kullanıcıya kısa bir cevap yaz.",
    "fabricated_file": "Önceki cevabında dosya bağlantısı verdin ama bu konuşmada hiçbir dosya üretilmedi. Dosya ya da "
                       "hesap gerekiyorsa önce run_code ile işi yap ve dosyayı output/ klasörüne yaz; aracın yoksa "
                       "dosya verdiğini söyleme, sonucu metin olarak yaz.",
    "fabricated_write": "Önceki cevabında işlemi yaptığını yazdın ama hiçbir yazma aracı çağırmadın; değişiklik "
                        "yalnızca araç çağrısıyla ve kullanıcı onayıyla olur. Değişiklik gerekiyorsa uygun yazma "
                        "aracını gerekli argümanlarla şimdi çağır; gerekmiyorsa işlemi yapılmış gibi yazma.",
}
# SB: model aracı çağırmadan dosya "teslim ettiğini" yazarsa (yerel modelde görüldü, 2026-10-16) kullanıcıya sahte
# bağlantı gitmez. Teslim edilen dosyalar cevaptan bağımsız, koşu bitince indirme olarak sunulur (ADR-042).
# Tur sınırında model denemelere rağmen boş döndü (ölçüm 2026-10-31): kullanıcı boş ekran görmez
TURN_LIMIT_NOT_FINISHED = "Araç kullanma hakkım doldu ve işi tamamlayamadım. İsteği daraltıp yeniden deneyebilirsin."
FILE_NOT_PRODUCED = ("Dosyayı üretemedim: kod çalıştırma adımı tamamlanmadı, bu yüzden indirilecek bir dosya yok. "
                     "İsteğini tekrar gönderir misin?")
_FILE_LINK = re.compile(r"(?<!\w)output/"
                        r"|\]\((?!\s*https?://)[^)\s]*\.(?:xlsx|xls|csv|pdf|docx|pptx|png|jpe?g|zip|json|txt|md)\s*\)",
                        re.IGNORECASE)
# Yolsuz teslim iddiası (TB1, e2e 2026-10-20: "Bu verileri bir Excel dosyasına koydum. İşte Excel dosyası:" — yol
# yok, dosya yok). Birinci tekil geçmiş zamanla teslim ya da "işte / ekte … dosya"; öneri ("Excel'e koyabilirsin") ve
# yüklenen dosyayı anlatmak ("Excel dosyasında üç sayfa var") eşleşmez.
_DELIVERY = re.compile(
    r"\b(?:işte|ekte)\s+[^.\n]{0,30}\b(?:excel|pdf|word|csv|xlsx|docx|pptx|rapor|tablo|dosya)"
    r"|\b(?:excel|pdf|word|csv|xlsx|docx|pptx|rapor|tablo|dosya)\w*\s+(?:\w+\s+){0,3}?"
    r"(?:koydum|aktardım|kaydettim|hazırladım|oluşturdum|ürettim|yazdım|ekledim)\b"
    r"|\b(?:indirebilir(?:sin|siniz)|indirmek için)\b"
    r"|\bhere(?:'s| is) (?:the|your) [^.\n]{0,20}\b(?:file|report|spreadsheet|excel|pdf)\b"
    r"|\bi(?:'ve| have) (?:created|prepared|generated|saved|exported) [^.\n]{0,30}"
    r"\b(?:file|report|spreadsheet|excel|pdf)\b",
    re.IGNORECASE)
_FILE_TOOLS = frozenset({"run_code", "write_file"})
# Yazma işlemi onaya alınınca sistemin yazdığı cevap (engine); model geçmişten bunu kopyalayıp aracı çağırmadan
# "onay bekliyor" deyince kart oluşmuyordu (sunucu, Jira asistanı, 2026-10-18: 22 çıktı token = bu cümle)
AWAITING_APPROVAL = "Bu işlem için onayın gerekiyor; aşağıdaki karttan onayla ya da vazgeç."
APPROVAL_NOT_PROPOSED = ("İşlemi onaya sunamadım: yazma adımı oluşmadı, bu yüzden onaylanacak bir kart yok. "
                         "İsteğini tekrar yazar mısın?")
# Birinci şahıs istek ya da ikinci şahıs iyelik (YI): kaynağın edilgen cümlesi ("yöneticinin onayına sunulur") ve
# üçüncü kişinin onayı ("yöneticinin onayını beklemelisin") eşleşmez (retrieval, fact-seyahat-onay, 2026-12-03)
_APPROVAL_CLAIM = re.compile(r"aşağıdaki kart|karttan onayla|onay(?:ın|ınız) gerekiyor|onay(?:ını|ınızı) bekliyorum"
                             r"|onay(?:ına|ınıza) sun(?:uyorum|dum|acağım)", re.IGNORECASE)
# Yapılmış yazma iddiası (YI; sunucu, w03, 2026-12-03: kart yokken "Talebi oluşturdum: - Çalışan …"): yazma nesnesi
# ve en çok üç sözcük sonra birinci şahıs geçmiş, ya da ikinci şahıs iyelikli nesne ve edilgen tamamlama. Söz
# ("oluşturacağım"), soru ("oluşturmamı ister misin?"), yazma dışı nesne ("Tabloyu oluşturdum") ve okunan kaydın
# üçüncü şahıs anlatımı ("TCK-12 kaydı açıldı") eşleşmez.
_WRITE_OBJECT = r"(?:tale[pb]|kayıt|kayd|bilet|ticket|izi?n|iste[kğ]|kart|görev|yorum|başvuru)"
_WRITE_CLAIM = re.compile(
    rf"\b{_WRITE_OBJECT}\w*\s+(?:\S+\s+){{0,3}}?"
    r"(?:oluşturdum|açtım|kaydettim|gönderdim|ilettim|güncelledim|girdim|sildim)\b"
    rf"|\b{_WRITE_OBJECT}\w*?(?:iniz|ınız|unuz|ünüz|in|ın|un|ün)\s+(?:\S+\s+){{0,3}}?"
    r"(?:oluşturuldu|açıldı|iletildi)\b"
    r"|\bi(?:'ve| have) (?:created|submitted|opened) [^.\n]{0,30}\b(?:request|ticket)\b",
    re.IGNORECASE)
# Denemeler tükenince; yanlış alarmda da doğru kalır ("bu cevapta")
WRITE_NOT_DONE = ("Bu işlemi yapmadım: yazma adımı oluşmadı, bu cevapta bağlı sistemde değişiklik yapılmadı. "
                  "Yapılmasını istiyorsan isteğini tekrar yazar mısın?")
# Yürütülmüş yazma iletisinin işareti (`additional_kwargs`; YI): iç, modele gitmez, dış thread dökümünden ayıklanır
EXECUTED_WRITE = "hisar_executed_write"
# Sonucu bilinmeyen yazmanın iletisi (CY): yürütülmüş sayılmaz, "yapmadım" da denmez; aynı kuralla iç
UNKNOWN_WRITE = "hisar_unknown_write"
WRITE_MARKS = frozenset({EXECUTED_WRITE, UNKNOWN_WRITE})
# Plan aracının cevaba eklenen notu, kendi iletisinde: kurtarılan koşu aynı notu ekler (CY); aynı kuralla iç
PLAN_NOTICE = "hisar_plan_notice"
INNER_KEYS = WRITE_MARKS | {PLAN_NOTICE}

HONEST = {"fabricated_file": FILE_NOT_PRODUCED, "fabricated_approval": APPROVAL_NOT_PROPOSED,
          "fabricated_write": WRITE_NOT_DONE, "empty_final": TURN_LIMIT_NOT_FINISHED}
WRITE_CLAIMS = frozenset({"fabricated_write", "fabricated_approval"})


def honest_answer(problem: str | None, *, unknown: bool) -> str | None:
    """Denemeler tükenince sorunlu cevabın yerine giden ileti (yoksa None). Sonucu bilinmeyen yazmadan sonraki yazma ya
    da onay iddiasında "yapmadım" denmez: aynı uyarı (CY)."""
    return f"{WRITE_INTERRUPTED}." if unknown and problem in WRITE_CLAIMS else HONEST.get(problem or "")


def claims_file(text: str) -> bool:
    """Cevap bir dosya teslimi iddia ediyor mu: teslim klasörü `output/` (bağlantıda, kodda ya da metinde — aracı
    çağırmadan kodu cevaba yazmak da görüldü, 2026-10-16), göreli dosya uzantılı markdown bağlantısı ya da yolsuz
    teslim cümlesi ("İşte Excel dosyası:", "PDF'i hazırladım", "indirebilirsin")."""
    return bool(_FILE_LINK.search(text) or _DELIVERY.search(text))


def claims_approval(text: str) -> bool:
    """Cevap kullanıcıdan onay istiyor mu (sistemin onay cümlesinin kopyası ya da benzeri). Gerçek öneride model
    metin yazmaz: koşu araç adımında durur, cümleyi sistem ekler; onaydan sonraki "oluşturuldu" cevabı eşleşmez."""
    return bool(_APPROVAL_CLAIM.search(text))


def claims_write(text: str) -> bool:
    """Cevap bağlı sistemde bir yazmanın yapıldığını söylüyor mu ("Talebi oluşturdum", "Kaydı açtım", "İzin
    talebiniz oluşturuldu", "I've submitted the leave request")."""
    return bool(_WRITE_CLAIM.search(text))


def produced_file(messages: Sequence[BaseMessage]) -> bool:
    """Bu koşuda dosya üretebilecek başarılı bir adım var mı (kod çalıştırma ya da dosya yazma)."""
    return any(isinstance(m, ToolMessage) and m.name in _FILE_TOOLS and m.status != "error" for m in messages)


def marked_message(content: str, *, tool_call_id: str, name: str, executed: bool, unknown: bool) -> ToolMessage:
    """Alt koşusunun yazmasını köke taşıyan araç iletisi (`ask_assistant`, `sub_task`, plan): yürütülmüş (YI) ve
    sonucu bilinmeyen (CY) yazmanın işaretleri; yazma yoksa işaretsiz."""
    marks = {**({EXECUTED_WRITE: True} if executed else {}), **({UNKNOWN_WRITE: True} if unknown else {})}
    return ToolMessage(content=content, tool_call_id=tool_call_id, name=name, additional_kwargs=marks)


def executed_write(messages: Sequence[BaseMessage]) -> bool:
    """Konuşmada gerçekten yürütülmüş bir yazma var mı (`WriteGate`'in yürütme satırının işareti; ret, not, kural
    reddi ve kuru çalıştırma işaretsiz). Pencere konuşmanın tamamı (K5)."""
    return any(isinstance(m, ToolMessage) and m.additional_kwargs.get(EXECUTED_WRITE) and m.status != "error"
               for m in messages)


def unknown_write(messages: Sequence[BaseMessage]) -> bool:
    """Bu koşunun (son kullanıcı iletisinden sonrası) son yazmasının sonucu bilinmiyor mu (CY). Aynı turda biri
    yürütülmüş, biri bilinmeyen iki yazmada evet: "açtım" sözü hangisi için belli olmaz. Sonraki turda yürütülen yazma
    bilinmeyeni kapatır; kullanıcı sonradan kontrol ettirirse yeni koşunun cevabı uyarıyla değişmez."""
    marks: set[str] = set()
    for m in reversed(messages):
        if isinstance(m, ToolMessage):
            marks |= WRITE_MARKS & m.additional_kwargs.keys()
        elif marks or isinstance(m, HumanMessage):
            break
    return UNKNOWN_WRITE in marks


def attempted_write(messages: Sequence[BaseMessage]) -> bool:
    """Konuşmada yürütülmüş ya da sonucu bilinmeyen yazma var mı: sonraki koşunun yazma sözü iddia sayılmaz (CY)."""
    return executed_write(messages) or any(isinstance(m, ToolMessage) and UNKNOWN_WRITE in m.additional_kwargs
                                           for m in messages)


def response_problem(message: AIMessage | None, *, limited: bool, file_made: bool = True, write_path: bool = False,
                     wrote: bool = False) -> str | None:
    """Modelin cevabı kullanılabilir mi: boş (metin yok, araç çağrısı yok), geçersiz araç argümanı, üretilmemiş
    dosyaya bağlantı (`file_made`: bu koşuda dosya üreten başarılı adım var mı), kartsız onay isteği ya da yapılmamış
    yazma iddiası. İkisi yalnızca yazma yolu olan koşuda (`write_path`) ve yazma önerilmemiş / yürütülmemişken
    (`wrote`) denetlenir."""
    if message is None:
        return "empty"
    text = _text(message)
    fabricated = not message.tool_calls and not file_made and claims_file(text)
    unbacked = write_path and not wrote
    if limited:                                        # sınırda araç çağrıları atılır: yalnızca metin sayılır
        if fabricated:
            return "fabricated_file"
        if unbacked and claims_write(text):
            return "fabricated_write"
        return None if text.strip() else "empty_final"
    if message.invalid_tool_calls:
        return "invalid_args"
    if fabricated:
        return "fabricated_file"
    if unbacked and not message.tool_calls:
        if claims_approval(text):
            return "fabricated_approval"
        if claims_write(text):
            return "fabricated_write"
    return None if text.strip() or message.tool_calls else "empty"


def _text(message: AIMessage) -> str:
    return message.content if isinstance(message.content, str) else "".join(
        str(p.get("text", "")) if is_object(p) else str(p) for p in message.content)
