"""studio: genel sohbetin düşünme seviyesi (RE adım 4, ADR-026 eki)

- `tenant_general_assistant.reasoning_effort`: kurumun genel sohbette seçtiği düşünme seviyesi (`ReasoningEffort`
  değerleri: OpenAI / vLLM sözlüğü). Boş (NULL) → modele gönderilmez, sunucu varsayılanı uygulanır (Qwen4: kapalı).
  Varsayılan yok: mevcut satırlar boş kalır, genel sohbetin davranışı değişmez. Satırı olmayan kurum da boş görür
  (`GeneralAssistantSettings`). Seviyenin modelin listesinde olması kayıtta denetlenir (studio, 422).

Revision ID: 0125
Revises: 0124
"""
from alembic import op

revision = "0125"
down_revision = "0124"
branch_labels = None
depends_on = None

# Göç anındaki değer kümesi (kod sabitine bağlanmaz: göç geçmişi değişmesin)
_LEVELS = "'none', 'minimal', 'low', 'medium', 'high', 'xhigh', 'max'"


def upgrade() -> None:
    op.execute(f"""ALTER TABLE tenant_general_assistant
                     ADD COLUMN reasoning_effort text
                     CONSTRAINT tenant_general_assistant_reasoning_effort_check
                     CHECK (reasoning_effort IN ({_LEVELS}))""")


def downgrade() -> None:
    op.execute("ALTER TABLE tenant_general_assistant DROP COLUMN reasoning_effort")
