"""evaluation sözleşmesi (H19, ADR-058): öteki modüller ve süreçler yalnızca bunu kullanır (B2).

- `Evaluations`: değerlendirme işlemleri (set, koşu, kayıt, okuma) — portal router'ı.
- `EvalRecords`: çağıranın açık transaction'ında okuma / ekleme (studio yayın kapısı, içgörü, geri bildirim adayı,
  bağımlılık uyarısı). `AuditLogFor` deseni (platform): kayıt işlemle birlikte yazılır ya da geri alınır.
- Yayın kapısının eşik karşılaştırması studio'dadır; burası yalnızca sonucu (`LastEval`) verir.
- İş akışı adları: koşu DBOS'ta yalnızca kimlikle (§2).
- Araç argümanı örüntüleri (`patterns.py`): connections kurum kuralı da kullanır.

Sözleşme paketi (knowledge, studio gibi; 400 satır sınırı): alt dosyalar aynı kurala tabidir.
"""
from modules.evaluation.contract.core import (  # noqa: F401
    ACTIVE,
    BEHAVIORS,
    EVAL_CLASS,
    EVAL_QUEUE,
    EVAL_WORKFLOW,
    EVENTS_CLASS,
    ON_ASSISTANT_DELETED,
    TARGETS,
    WORKFLOW_CLASSES,
    AssistantFacts,
    AssistantProbe,
    CaseResult,
    EvalAssistant,
    EvalCase,
    EvalRecords,
    EvalRecordsFor,
    EvalRun,
    EvalTarget,
    Evaluations,
    LastEval,
    MockSpec,
    ProbeReply,
    Recording,
    RunActor,
    RunDetail,
    RunStatus,
    ToolExpectation,
    Verdict,
)
from modules.evaluation.contract.patterns import (  # noqa: F401
    PATTERN_MAX,
    PATTERN_VALUE_MAX,
    TYPE_PREFIXES,
    args_match,
    pattern_check,
    pattern_matches,
    pattern_text,
    step_matches,
    tool_matches,
)
