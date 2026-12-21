from dataclasses import dataclass
from typing import Any, Mapping, Optional, Sequence


JsonMapping = Mapping[str, Any]


@dataclass(frozen=True)
class MonthTurnPersistence:
    session_id: str
    month_id: str
    year_month: str
    turn_id: str
    committed: bool
    candidate: JsonMapping
    report: JsonMapping
    projection: JsonMapping
    model_call: JsonMapping
    hard_state: JsonMapping
    state_delta: JsonMapping
    event_ledger: Sequence[JsonMapping]
    document_ledger: Sequence[JsonMapping]
    directive_ledger: Sequence[JsonMapping]
    numeric_flows: Sequence[JsonMapping]
    mechanism_invocation_ledger: Sequence[JsonMapping]
    republic_union_alignment_audit: JsonMapping
    frontend_commit_audit: JsonMapping
    turn_closure_audit: JsonMapping
    next_month_ordinal: Optional[int] = None
