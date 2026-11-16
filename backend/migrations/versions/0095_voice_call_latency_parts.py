"""Sesli görüşmede bekleme kırılımı (SES, gecikme analizi)

Revision ID: 0095
Revises: 0094

voice_calls.latency_parts: kullanıcı susunca ilk sese kadar geçen sürenin parçaları, cevap başına ortalama ms
(Pipecat `UserBotLatencyObserver` kırılımı: endpointing_wait, transcription, turn_detection, llm_inference,
sentence_aggregation, speech_synthesis, output_transport, pipeline). Parça kümesi Pipecat sürümüyle değişebileceği
için sütun değil nesne; eski görüşmelerde NULL.
"""
from alembic import op

revision = "0095"
down_revision = "0094"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""ALTER TABLE voice_calls ADD COLUMN latency_parts jsonb
                  CHECK (latency_parts IS NULL OR jsonb_typeof(latency_parts) = 'object')""")


def downgrade() -> None:
    op.execute("ALTER TABLE voice_calls DROP COLUMN latency_parts")
