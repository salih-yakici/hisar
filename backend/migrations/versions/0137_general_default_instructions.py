"""studio: genel asistanın boş talimatına varsayılan metin yazılır (AHD2 adım 5, Ek C 1; ADR-111 Ek 1)

"Uydurma" kuralı koddaki sabit talimattan kurumun düzenlediği talimat alanına taşındı. Satırı olmayan kurum metni
kodun varsayılanından alır (`GeneralAssistantSettings.instructions`), satırı olup talimatı boş olan kurum buradan. Kendi
talimatını yazmış kuruma dokunulmaz, satırı olmayana satır açılmaz. `changed_by` ve `changed_at` değişmez: değişikliği
bir kişi yapmadı.

Metin burada harfiyen durur, koddan içe aktarılmaz: varsayılan ileride değişirse bu göçün ve geri almanın anlamı
kaymasın (göç anındaki eşitliği test denetler). FORCE RLS altında bağlamsız göç satır görmez: `NO FORCE` → güncelleme →
`FORCE`, aynı işlemde.

Geri alma yalnızca bu metinle aynı olan talimatı boşaltır; metni bilerek aynen kaydetmiş kurum ayırt edilemez. Geri
alınıp yeniden yükseltilirse, arada alanı bilerek boşaltmış kuruma metin yeniden yazılır.

Revision ID: 0137
Revises: 0136
"""
from alembic import op
from sqlalchemy import text

revision = "0137"
down_revision = "0136"
branch_labels = None
depends_on = None

_DEFAULT = "Kullanıcının dilinde, kısa ve net cevap ver. Bilmediğin bilgiyi uydurma; emin olmadığın yerde bunu söyle."


def _replace(old: str, new: str) -> None:
    op.execute("ALTER TABLE tenant_general_assistant NO FORCE ROW LEVEL SECURITY")      # bütün kurumlarda
    op.execute(text("UPDATE tenant_general_assistant SET instructions = :new WHERE instructions = :old")
               .bindparams(new=new, old=old))
    op.execute("ALTER TABLE tenant_general_assistant FORCE ROW LEVEL SECURITY")


def upgrade() -> None:
    _replace("", _DEFAULT)


def downgrade() -> None:
    _replace(_DEFAULT, "")
