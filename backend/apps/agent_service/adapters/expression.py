"""calculate aracının ifade değerlendiricisi: simpleeval (isim, öznitelik, içe aktarma yok; yalnızca izin verilen
fonksiyonlar). Kurallar ve sonuç biçimi domain'de (`domain/calculator.py`)."""
from __future__ import annotations

from simpleeval import EvalWithCompoundTypes, InvalidExpression

from apps.agent_service.domain.calculator import FUNCTIONS, HELP, CalculationError, check_expression, format_result


class SimpleEvalCalculator:
    def calculate(self, expression: str) -> str:
        check_expression(expression)
        evaluator = EvalWithCompoundTypes(functions=FUNCTIONS, names={})
        try:
            result = evaluator.eval(expression)
        except (InvalidExpression, SyntaxError, TypeError, ValueError, ZeroDivisionError, OverflowError) as exc:
            raise CalculationError(f"Hesaplanamadı: {type(exc).__name__}. {HELP}") from None
        return format_result(result)
