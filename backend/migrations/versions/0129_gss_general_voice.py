"""studio: genel sohbet görüşmesinin sesi (GSS adım 3, ADR-037 GY eki)

- `tenant_general_assistant.voice`: kurumun genel sohbet görüşmesi için seçtiği ses kimliği (hazır ses adı ya da kurum
  sesinin UUID'si); boş → görüşme sesi (`CALL_VOICE`, Duru). Uygunluk kaydetmede ve bilette voice sözleşmesiyle
  (`VoiceAccess.unfit_for_general`); modüller arası FK yok (ANAYASA §2), silinen / kısıtlanan ses bilette görüşme
  sesine düşer. Mevcut tabloya sütun; RLS ve FORCE göç 0028'den, yeni tablo ya da yetki yok (`hisar_ro` değişmez).
Satırı olmayan kurum aynı varsayılanı kodda görür (`GeneralAssistantSettings.voice = None`).

Geri alma: sütun düşer (seçim kaybolur, görüşme sesine dönülür).

Revision ID: 0129
Revises: 0128
"""
from alembic import op

revision = "0129"
down_revision = "0128"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""ALTER TABLE tenant_general_assistant ADD COLUMN voice text NULL
                  CONSTRAINT tenant_general_assistant_voice_len CHECK (length(voice) BETWEEN 1 AND 40)""")


def downgrade() -> None:
    op.execute("ALTER TABLE tenant_general_assistant DROP COLUMN voice")
