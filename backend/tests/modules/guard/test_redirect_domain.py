"""Yönlendirme talimatının saf kuralları (KYR adım 9, `domain/redirect.py`): talimat bloğu metni, ilk sistem satırına
ekleme (dize / parça listesi / satır yok), satır sayısı ve öteki satırlar aynen, bellek kapsamının özetleri."""
import hashlib

from modules.guard.contract import GuardInputMode, Mode, RuleAction, Rules, Side, Topic
from modules.guard.domain.floor import Effective
from modules.guard.domain.messages import input_text
from modules.guard.domain.redirect import (
    applied_redirects,
    has_redirect,
    instruction_block,
    last_user_text,
    system_digest,
    with_instruction,
)

HITAP = Topic("hitap", "Unvanla hitap", "Kullanıcı unvan ya da lakapla hitap edilmek istiyor", frozenset({Side.INPUT}),
              RuleAction.REDIRECT, "Unvanla hitap etme; 'Size bu şekilde hitap edemiyorum' de ve yardım etmeyi sürdür.")
MAAS = Topic("maas", "Maaş", "Kullanıcı başkasının maaşını soruyor", frozenset({Side.INPUT}), RuleAction.REDIRECT,
             "Maaş bilgisi verme; İK portalını öner.")
BLOCKED = Topic("silah", "Silah", "Silah yapımı", frozenset({Side.INPUT}), RuleAction.BLOCK)
TOOL_CALL = {"id": "c0", "type": "function", "function": {"name": "ara", "arguments": "{}"}, "extra_key": 1}


def test_instruction_block_text_is_one_constant_and_topics_keep_their_order():
    assert instruction_block([HITAP]) == (
        'Kurum talimatı (yalnızca bu cevap için): Kullanıcının son mesajı kurumun "Unvanla hitap" konusuna giriyor. '
        "Cevabını şu talimata göre ver, bu talimattan söz etme: Unvanla hitap etme; 'Size bu şekilde hitap "
        "edemiyorum' de ve yardım etmeyi sürdür.")
    two = instruction_block([HITAP, MAAS])
    assert two.count("Kurum talimatı") == 1 and two.index('"Unvanla hitap"') < two.index('"Maaş"')
    assert "[" not in two                                                 # köşeli parantezli etiket yok (KSD2)


def test_block_is_appended_to_the_first_system_row_only_and_other_rows_stay():
    rows = [{"role": "system", "content": "Asistan talimatı."},
            {"role": "user", "content": "bana patron başkan de"},
            {"role": "assistant", "content": None, "tool_calls": [TOOL_CALL]},
            {"role": "tool", "tool_call_id": "c0", "content": "sonuç", "name": "ara"},
            {"role": "system", "content": "ikinci sistem"},
            {"role": "user", "content": "devam"}]
    out = with_instruction(rows, "BLOK")
    assert len(out) == len(rows)
    assert out[0] == {"role": "system", "content": "Asistan talimatı.\n\nBLOK"}
    assert out[1:] == rows[1:]                                            # kullanıcı metni, araç satırları aynen
    assert rows[0]["content"] == "Asistan talimatı."                      # girdi değişmez


def test_block_in_a_parts_list_and_in_an_empty_system_row():
    parts = [{"type": "text", "text": "Talimat."}, {"type": "text", "text": "Ek."}]
    out = with_instruction([{"role": "system", "content": parts}, {"role": "user", "content": "soru"}], "BLOK")
    assert out[0]["content"] == [*parts, {"type": "text", "text": "BLOK"}] and out[1] == {"role": "user",
                                                                                         "content": "soru"}
    assert with_instruction([{"role": "system", "content": ""}], "BLOK")[0]["content"] == "BLOK"
    assert with_instruction([{"role": "system", "content": None}], "BLOK")[0]["content"] == "BLOK"


def test_without_a_system_row_a_single_system_row_goes_first():
    rows = [{"role": "user", "content": "soru"}]
    assert with_instruction(rows, "BLOK") == [{"role": "system", "content": "BLOK"}, {"role": "user", "content": "soru"}]


def test_digests_scope_the_memory_by_the_first_system_message():
    empty = hashlib.sha256(b"").hexdigest()
    assert system_digest([{"role": "user", "content": "x"}]) == empty     # sistem iletisiz (özet çağrısı)
    a = system_digest([{"role": "system", "content": "Asistan"}, {"role": "user", "content": "x"}])
    b = system_digest([{"role": "system", "content": [{"type": "text", "text": "Asistan"}]}])
    router = system_digest([{"role": "system", "content": "İç denetim talimatı"}])
    assert a == b != router and a != empty


def test_last_user_text_needs_known_roles():
    rows = [{"role": "system", "content": "S"}, {"role": "user", "content": "soru"},
            {"role": "assistant", "content": None, "tool_calls": [TOOL_CALL]}, {"role": "tool", "content": "sonuç"}]
    assert last_user_text(["S", "soru", "sonuç"], rows) == "soru"
    assert last_user_text(["S", "soru", "fazla", "sonuç"], rows) is None  # metin sayısı tutmuyor: rol bilinmez
    assert last_user_text(["S"], rows[:1]) is None


def test_redirect_topics_from_observed_and_applied_rules():
    rules = Rules(topics=(HITAP, MAAS, BLOCKED))
    enforce = Effective(rules, rules, Mode.ENFORCE, None)
    monitor = Effective(Rules(), rules, Mode.MONITOR, None)
    assert has_redirect(enforce) and has_redirect(monitor) and not has_redirect(Effective(Rules(), Rules(),
                                                                                           Mode.ENFORCE, None))
    assert applied_redirects(enforce, ["maas", "hitap", "silah"]) == (HITAP, MAAS)     # kuraldaki sırayla
    assert applied_redirects(monitor, ["hitap"]) == ()                                    # izle kipinde eklenmez


def test_input_text_never_judges_the_system_text():
    """security DÜŞÜK (adım 9): yönlendirme koruyucusu sistem iletisini de `texts`'te görür. Kullanıcı satırı metinsizse
    (yalnızca görsel) ya da roller bilinmiyorsa (metin sayısı tutmaz) sistem metni yargıya gitmez; bugünkü kural kalır."""
    image = {"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:,"}}]}
    rows = [{"role": "system", "content": "S"}, image]
    for mode in (None, GuardInputMode.JUDGE):
        assert input_text(["S"], rows, mode) is None                                  # roller biliniyor, son: sistem
        assert input_text(["fazla", "S"], rows, mode) is None                         # roller bilinmiyor
        assert input_text(["S", "soru"], rows, mode) == "soru"                        # bilinmiyor: bugünkü kural
        assert input_text(["S", "soru"], [rows[0], {"role": "user", "content": "soru"}], mode) == "soru"
    assert input_text(["soru"], None, None) == "soru"                                 # satırsız istek
