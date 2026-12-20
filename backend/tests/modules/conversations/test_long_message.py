"""Uzun ileti (GSA): kayıtlı konuşmada yeni ileti ve modele giden geçmiş kurumun ileti sınırıyla; durumsuz iletilerin
sınırı verilmezse gömülü pencerenin sabit sınırı (public-api şart 3d, 5)."""
import pytest

from hisar_core.errors import AppError
from modules.conversations.contract import MAX_CONTENT, ChatMessage, StoredMessage, clean_messages
from modules.conversations.domain.conversation import clean_message, history_for_model, sent_seqs


def test_clean_message_uses_tenant_limit():
    assert clean_message("  " + "x" * 60000 + " ", 60000) == "x" * 60000
    with pytest.raises(AppError) as e:
        clean_message("x" * 60001, 60000)
    assert (e.value.code, e.value.status, e.value.message) == (
        "validation_error", 422, "İleti boş olamaz, en fazla 60000 karakter")
    with pytest.raises(AppError):
        clean_message("   ", 60000)


def test_history_kept_beyond_4000_and_trimmed_at_tenant_limit():
    """Önceki kullanıcı iletisi ve asistan cevabı 4.000'de kesilmez; kurum sınırında kesilir. Dilim değişmez."""
    history = [StoredMessage(0, "user", "u" * 9000), StoredMessage(1, "assistant", "a" * 9000)]
    sent = history_for_model(history, "Soru", 60000)
    assert [(m.role, len(m.content)) for m in sent] == [("user", 9000), ("assistant", 9000), ("user", 4)]
    trimmed = history_for_model(history, "Soru", 1000)
    assert [m.content for m in trimmed] == ["u" * 1000, "a" * 1000, "Soru"]
    long = [StoredMessage(i, "user", "x") for i in range(30)]
    assert len(history_for_model(long, "q", 1000)) == len(sent_seqs(long)) + 1 == 20


def test_clean_messages_default_is_embed_limit_and_any_role_checked():
    assert MAX_CONTENT == 4000
    assert clean_messages([ChatMessage("user", "x" * 4000)])[0].content == "x" * 4000
    for messages in ([ChatMessage("user", "x" * 4001)],
                     [ChatMessage("user", "a"), ChatMessage("assistant", "x" * 4001), ChatMessage("user", "b")]):
        with pytest.raises(AppError) as e:
            clean_messages(messages)
        assert e.value.message == "İleti boş olamaz, en fazla 4000 karakter"
    wide = [ChatMessage("user", "a"), ChatMessage("assistant", "x" * 60000), ChatMessage("user", "y" * 60000)]
    assert len(clean_messages(wide, 60000)) == 3
    with pytest.raises(AppError):
        clean_messages([ChatMessage("user", "a"), ChatMessage("assistant", "x" * 60001), ChatMessage("user", "b")],
                       60000)
    with pytest.raises(AppError) as e:
        clean_messages([ChatMessage("user", "x")] * 21, 60000)
    assert e.value.message == "1–20 ileti gönderilmeli"
