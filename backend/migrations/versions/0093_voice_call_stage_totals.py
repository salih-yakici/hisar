"""Sesli görüşmede aşama toplamları (SES, analitik ayrıntısı)

Revision ID: 0093
Revises: 0092

voice_calls'a STT, LLM ve TTS aşamalarının görüşme boyunca toplam süresi (ms): voice-agent ortalama ve en yüksek
değerin yanında toplamı da gönderir. Analitik › Sesli görüşmeler görüşme başına ortalama toplamı, görüşme detayı o
görüşmenin toplamını gösterir. Eski görüşmelerde NULL (bilinmiyor).
"""
from alembic import op

revision = "0093"
down_revision = "0092"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    ALTER TABLE voice_calls
      ADD COLUMN stt_total_ms integer CHECK (stt_total_ms >= 0),
      ADD COLUMN llm_total_ms integer CHECK (llm_total_ms >= 0),
      ADD COLUMN tts_total_ms integer CHECK (tts_total_ms >= 0)
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE voice_calls DROP COLUMN stt_total_ms, DROP COLUMN llm_total_ms, DROP COLUMN tts_total_ms")
