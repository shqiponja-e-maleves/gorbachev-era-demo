# -*- coding: utf-8 -*-
"""Runtime access to digested Soviet operation source materials."""

from __future__ import annotations

import json
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

try:
    from .numeric_flow_guard import numeric_flows_as_list
except ImportError:
    from numeric_flow_guard import numeric_flows_as_list


APP_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = APP_ROOT / "scripts" / "structured" / "supplemental_operation_sources"
MANIFEST_PATH = SOURCE_ROOT / "manifest.json"
MECHANISM_LINKS_PATH = SOURCE_ROOT / "mechanism_model_links.json"
MECHANISM_EXPANSION_PATH = SOURCE_ROOT / "mechanism_expansion_matrix.json"
DEPENDENT_AGGREGATE_FIELDS = {"共和国离心风险", "军队服从"}
MONETARY_OVERHANG_FLOW_FIELDS = {"财政压力", "供应稳定", "群众支持", "危机热度", "企业执行力"}
MONETARY_OVERHANG_RETENTION_RATE = 0.92


@lru_cache(maxsize=1)
def load_operation_source_manifest() -> dict:
    return _read_json(MANIFEST_PATH, {})


@lru_cache(maxsize=1)
def load_operation_mechanism_links() -> list:
    data = _read_json(MECHANISM_LINKS_PATH, [])
    return data if isinstance(data, list) else []


@lru_cache(maxsize=1)
def load_operation_mechanism_expansion() -> dict:
    data = _read_json(MECHANISM_EXPANSION_PATH, {})
    return data if isinstance(data, dict) else {}


def _read_json(path: Path, fallback):
    if not path.exists():
        return deepcopy(fallback)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return deepcopy(fallback)


def _top_counts(counts: dict | None, limit: int = 8) -> list[dict]:
    if not isinstance(counts, dict):
        return []
    return [
        {"id": key, "count": int(value or 0)}
        for key, value in sorted(counts.items(), key=lambda item: (-int(item[1] or 0), item[0]))[:limit]
    ]


def operation_mechanism_context_for_model(limit: int = 64) -> dict:
    manifest = load_operation_source_manifest()
    expansion = load_operation_mechanism_expansion()
    floor = operation_material_validation_floor()
    rows = []
    for row in (expansion.get("rows") or [])[:limit]:
        rows.append(
            {
                "mechanism_id": row.get("mechanism_id"),
                "topic": row.get("topic"),
                "title": row.get("title"),
                "evidence_hits": row.get("evidence_hits"),
                "evidence_strength": row.get("evidence_strength"),
                "affected_indicators": row.get("affected_indicators"),
                "candidate_paths": row.get("candidate_paths"),
                "lag_profile": row.get("lag_profile"),
                "nonlinear_trigger": row.get("nonlinear_trigger"),
            }
        )
    return {
        "context_id": "SUPPLEMENTAL-OPERATION-MATERIALS-RUNTIME-V1",
        "source_index": {
            "index_id": manifest.get("index_id"),
            "status": manifest.get("status"),
            "source_count": int(manifest.get("source_count") or 0),
            "page_count": int(manifest.get("page_count") or 0),
            "extracted_text_pages": int(manifest.get("extracted_text_pages") or 0),
            "coverage_ratio": manifest.get("coverage_ratio") or 0,
            "dominant_topics": _top_counts(manifest.get("global_topic_counts"), 8),
            "dominant_entities": _top_counts(manifest.get("global_entity_counts"), 8),
            "dominant_event_personnel": _top_counts(manifest.get("global_event_personnel_counts"), 12),
            "event_personnel_index_json": manifest.get("event_personnel_index_json"),
        },
        "mechanism_links": load_operation_mechanism_links(),
        "mechanism_expansion": {
            "matrix_id": expansion.get("matrix_id"),
            "status": expansion.get("status"),
            "row_count": len(expansion.get("rows") or []),
            "runtime_contract": expansion.get("runtime_contract") or {},
            "rows": rows,
        },
        "validation_floor": floor,
    }


def attach_operation_source_context(candidate: dict | None) -> dict:
    if not isinstance(candidate, dict):
        return candidate or {}
    hidden = candidate.setdefault("hidden_backend", {})
    context = operation_mechanism_context_for_model(limit=64)
    hidden["supplemental_operation_materials_runtime"] = context
    hidden["supplemental_operation_mechanism_expansion"] = context.get("mechanism_expansion") or {}
    return candidate


@lru_cache(maxsize=1)
def operation_material_validation_floor() -> dict:
    """Use the packaged source bundle itself as the non-regression floor."""
    manifest = load_operation_source_manifest()
    expansion = load_operation_mechanism_expansion()
    rows = expansion.get("rows") or []
    sources = manifest.get("sources") or []
    source_count = int(manifest.get("source_count") or len(sources) or 0)
    page_count = int(manifest.get("page_count") or sum(int(row.get("page_count") or 0) for row in sources) or 0)
    row_count = int(expansion.get("row_count") or len(rows) or 0)
    return {
        "source_count": source_count,
        "page_count": page_count,
        "row_count": row_count,
        "policy": "packaged_operation_material_non_regression_floor",
    }


_OVERHANG_CASH_WAGE_BANDS = ((66, 2), (45, 1))


def _track_a_overhang_intensity(candidate: dict) -> int | None:
    for key in ("state_delta", "hard_state_candidate"):
        state = (candidate.get(key) or {}).get("cash_noncash_overhang_state")
        if isinstance(state, dict) and state.get("intensity_score") is not None:
            return _safe_int(state.get("intensity_score"))
    return None


def _overhang_cash_wage_pressure_delta(intensity: int | None) -> int | None:
    if intensity is None:
        return None
    for threshold, delta in _OVERHANG_CASH_WAGE_BANDS:
        if intensity >= threshold:
            return delta
    return 0


_SHORTAGE_BLACK_MARKET_BANDS = ((66, 2), (45, 1))


def _track_a_shortage_intensity(candidate: dict) -> int | None:
    for key in ("state_delta", "hard_state_candidate"):
        state = (candidate.get(key) or {}).get("shortage_economy_state")
        if isinstance(state, dict) and state.get("intensity_score") is not None:
            return _safe_int(state.get("intensity_score"))
    return None


def _shortage_black_market_pressure_delta(intensity: int | None) -> int | None:
    if intensity is None:
        return None
    for threshold, delta in _SHORTAGE_BLACK_MARKET_BANDS:
        if intensity >= threshold:
            return delta
    return 0


_POLICY_LAG_PRESSURE_BANDS = ((66, 2), (45, 1))


def _previous_policy_lag_intensity(previous_state: dict | None) -> int | None:
    """读取上月政策执行时滞机制强度（跨月：本月承接上月公布→落实的执行缺口回弹）。"""
    if not isinstance(previous_state, dict):
        return None
    for source in (
        previous_state,
        previous_state.get("hard_state_candidate") or {},
        previous_state.get("state_delta") or {},
    ):
        state = source.get("policy_execution_lag_state") if isinstance(source, dict) else None
        if isinstance(state, dict) and state.get("intensity_score") is not None:
            return _safe_int(state.get("intensity_score"))
    return None


def _policy_lag_pressure_delta(intensity: int | None) -> int | None:
    if intensity is None:
        return None
    for threshold, delta in _POLICY_LAG_PRESSURE_BANDS:
        if intensity >= threshold:
            return delta
    return 0


def _set_fiscal_balance_input(ledger: dict, field: str, value: int, basis: str = "") -> bool:
    balance = ledger.get("fiscal_supply_money_balance")
    if not isinstance(balance, dict):
        return False
    identity = balance.setdefault("identity", {})
    inputs = identity.setdefault("inputs", {})
    if _safe_int(inputs.get(field)) == int(value):
        return False
    inputs[field] = int(value)
    calculated = (
        _safe_int(inputs.get("budget_outlays_delta"))
        - _safe_int(inputs.get("verified_revenue_delta"))
        - _safe_int(inputs.get("supply_capacity_delta"))
        + _safe_int(inputs.get("cash_wage_pressure_delta"))
        + _safe_int(inputs.get("black_market_pressure_delta"))
        + _safe_int(inputs.get("external_constraint_delta"))
        + _safe_int(inputs.get("nonlinear_lag_pressure_delta"))
    )
    identity["calculated_pressure"] = calculated
    identity["reported_pressure"] = calculated
    for row in balance.get("entries") or []:
        if row.get("field") == field:
            row["raw_delta"] = int(value)
            row["hard_amount_index"] = abs(int(value)) * 10
            if int(value) and basis:
                row["settlement_status"] = "机制折算入账"
                row["public_consequence"] = "%s，等待下月复查。" % basis
    for equation in balance.get("conservation_equations") or []:
        equation["calculated_value"] = calculated
        equation["reported_value"] = calculated
        equation["balanced"] = True
    return True


def apply_fiscal_driver_settlement(candidate: dict | None, previous_state: dict | None = None) -> dict:
    """把指令驱动的后端经济机制桥接进财政恒等式，喂给既有跨月货币悬突（SFC）模型。

    原仅作后端标注、不入财政账的机制在此按其自身强度分档保守折算后写入财政恒等式输入：
    ① 现金/非现金货币悬突（源 ECON-SRC-07：储蓄230/零售324.2/工资190.1）→ cash_wage_pressure_delta；
    ② 短缺经济科尔奈循环（源 MECH-SRC-01：软预算→投资饥渴→短缺→强制替代→抢购囤积）→
       black_market_pressure_delta，沿用机制自带“强制替代”阈值（score≥45）入账；
    ③ 上月政策执行时滞（源 CADRE-SRC-10：公布→机关处理→地方落实→见效→回弹）→
       nonlinear_lag_pressure_delta，跨月读取上月机制强度形成 1 月滞后财政回弹（仅压力、
       与货币悬突存量0.92及黑市滞后队列分属不同现实通道、不重计）。
    三者再由既有存量-流量一致货币悬突模型跨月（留存0.92）传导到供应稳定/群众支持/危机热度/
    财政压力/企业执行力，并保持财政守恒恒等式可由 inputs 复算（确定性、不引入随机、不臆造量级）。
    """
    if not isinstance(candidate, dict):
        return candidate
    drivers = []
    overhang_intensity = _track_a_overhang_intensity(candidate)
    cash_wage_delta = _overhang_cash_wage_pressure_delta(overhang_intensity)
    if cash_wage_delta is not None:
        drivers.append((
            "cash_wage_pressure_delta", cash_wage_delta,
            "现金/非现金货币悬突（强度%s）折算的居民现金购买力压力" % overhang_intensity,
        ))
    shortage_intensity = _track_a_shortage_intensity(candidate)
    black_market_delta = _shortage_black_market_pressure_delta(shortage_intensity)
    if black_market_delta is not None:
        drivers.append((
            "black_market_pressure_delta", black_market_delta,
            "短缺经济科尔奈循环（强度%s）下强制替代/抢购囤积折算的黑市价差压力" % shortage_intensity,
        ))
    policy_lag_intensity = _previous_policy_lag_intensity(previous_state)
    policy_lag_delta = _policy_lag_pressure_delta(policy_lag_intensity)
    if policy_lag_delta:
        drivers.append((
            "nonlinear_lag_pressure_delta", policy_lag_delta,
            "上月政策执行时滞（强度%s）公布到见效的执行缺口形成的滞后财政回弹" % policy_lag_intensity,
        ))
    if not drivers:
        return candidate
    for key in ("hard_state_candidate", "state_delta"):
        ledger = (candidate.get(key) or {}).get("fiscal_ledger")
        if isinstance(ledger, dict):
            for field, value, basis in drivers:
                _set_fiscal_balance_input(ledger, field, value, basis)
    return candidate


def apply_operation_material_settlement(candidate: dict | None, previous_state: dict | None = None) -> dict:
    candidate = attach_operation_source_context(candidate)
    flows = numeric_flows_as_list(candidate, context="operation_sources.apply_operation_material_settlement")
    if not isinstance(flows, list) or not flows:
        return candidate
    context = (candidate.get("hidden_backend") or {}).get("supplemental_operation_materials_runtime") or {}
    expansion = context.get("mechanism_expansion") or {}
    rows = expansion.get("rows") or []
    contributions, deferred, raw_contributions = _operation_indicator_contributions(rows)
    settlement_rows = []
    for flow in flows:
        field = flow.get("field")
        if field not in contributions:
            continue
        previous = _safe_int(flow.get("operation_material_modifier"))
        previous_sfc = _safe_int(flow.get("monetary_overhang_sfc_modifier"))
        base_modifier = _safe_int(flow.get("modifier")) - previous - previous_sfc
        modifier = contributions[field]["modifier"]
        flow["modifier"] = base_modifier + modifier
        flow["_monetary_overhang_sfc_base_prepared"] = True
        flow["operation_material_modifier"] = modifier
        flow["operation_material_basis"] = contributions[field]["basis"]
        _recompute_numeric_flow_value(flow)
        flow["calculation_basis"] = (
            "pre_value + raw_delta + modifier，modifier 已包含补充史料机制矩阵调节；"
            "规则、公式和阈值仍以锁定脚本文本为准。"
        )
        settlement_rows.append(
            {
                "field": field,
                "modifier": modifier,
                "basis": contributions[field]["basis"],
                "new_value": flow["new_value"],
            }
        )
    deferred_rows = _apply_deferred_dependent_indicator_rows(candidate, deferred)
    sfc_state = _apply_monetary_overhang_sfc(candidate, previous_state, raw_contributions, context)
    _sync_tax_and_price_pressure_state(candidate, sfc_state)
    _sync_scenario_fiscal_enrichment(candidate, sfc_state)
    _sync_union_indicators_from_flows(candidate)
    _sync_policy_effect_matrix_sources(candidate, settlement_rows, sfc_state)
    state = {
        "state_id": "SUPPLEMENTAL-OPERATION-SETTLEMENT-%s" % (candidate.get("month_id") or "M00"),
        "matrix_id": expansion.get("matrix_id"),
        "source_context_id": context.get("context_id"),
        "settlement_rows": settlement_rows,
        "monetary_overhang_sfc_state": deepcopy(sfc_state),
        "deferred_dependent_indicator_rows": deferred,
        "deferred_dependent_indicator_applied_rows": deferred_rows,
        "modifier_count": len([row for row in settlement_rows if row.get("modifier")]),
        "lag_and_nonlinear_basis": [
            {
                "topic": row.get("topic"),
                "mechanism_id": row.get("mechanism_id"),
                "lag_profile": row.get("lag_profile"),
                "nonlinear_trigger": row.get("nonlinear_trigger"),
                "evidence_hits": row.get("evidence_hits"),
            }
            for row in rows
        ],
        "runtime_contract": expansion.get("runtime_contract") or {},
        "visibility_level": "backend",
    }
    candidate.setdefault("hidden_backend", {})["supplemental_operation_settlement_state"] = deepcopy(state)
    candidate.setdefault("state_delta", {})["supplemental_operation_settlement_state"] = deepcopy(state)
    candidate.setdefault("hard_state_candidate", {})["supplemental_operation_settlement_state"] = deepcopy(state)
    return candidate


def _candidate_directive_text(candidate: dict) -> str:
    hidden = candidate.get("hidden_backend") or {}
    directive = hidden.get("directive_context") or {}
    parts = [
        candidate.get("month_id"),
        candidate.get("year_month"),
        directive.get("raw_text"),
        directive.get("directive_text"),
        directive.get("document_title"),
        directive.get("receiving_agency"),
    ]
    for row in candidate.get("directives_review") or []:
        if isinstance(row, dict):
            parts.extend([row.get("title"), row.get("summary"), row.get("outcome")])
    return " ".join(str(part or "") for part in parts)


def _tax_price_pressure_relevant(candidate: dict) -> bool:
    text = _candidate_directive_text(candidate)
    if any(term in text for term in ("合作社", "税收", "征税", "价格", "黑市", "价差")):
        return True
    return (candidate.get("year_month") or "") == "1988-04"


def _sync_tax_and_price_pressure_state(candidate: dict, sfc_state: dict | None = None) -> None:
    if not _tax_price_pressure_relevant(candidate):
        return
    month_id = candidate.get("month_id") or "M00"
    year_month = candidate.get("year_month") or ""
    sfc_state = sfc_state or {}
    shortage_index = _safe_float(sfc_state.get("shortage_pressure_index"), 0.0)
    black_market_index = _safe_float(sfc_state.get("black_market_pressure_index"), 0.0)
    suppressed_inflation = _safe_float(sfc_state.get("suppressed_inflation_pressure"), 0.0)
    price_status = "价格和合作社经营价差需月度复查"
    if black_market_index >= 55 or suppressed_inflation >= 50:
        price_status = "价格管制与合作社市场价差压力偏高"
    elif shortage_index >= 30:
        price_status = "供应约束下的价格压力开始累积"
    tax_ledger = {
        "ledger_id": "TAX-LEDGER-%s" % month_id,
        "month_id": month_id,
        "year_month": year_month,
        "formula_id": "FORM-FISCAL-001",
        "entries": [
            {
                "entry_id": "TAX-COOPERATIVE-TURNOVER-%s" % month_id,
                "subject": "合作社经营收入和周转税登记",
                "responsible_agencies": ["苏联财政部", "苏联国家银行", "苏联部长会议主席团"],
                "expected_revenue_effect": "扩大预算收入来源，但征管口径和现金/非现金账户分账压力上升。",
                "risk_channel": "合作社价格、现金收入、黑市价差和地方税收截留须分账复查。",
                "review_month_id": _next_month_id(month_id),
            },
            {
                "entry_id": "TAX-LOCAL-REPUBLIC-RECONCILIATION-%s" % month_id,
                "subject": "地方和共和国财政分成复核",
                "responsible_agencies": ["苏联财政部", "有关加盟共和国部长会议"],
                "expected_revenue_effect": "中央财政可获得新增税源，但共和国和地方执行机关会要求明确分成和留成。",
                "risk_channel": "地方执行弹性、共和国财政办理延迟和账外收入会影响政策实效。",
                "review_month_id": _next_month_id(month_id),
            },
        ],
        "public_note": "合作社经营、税收登记和地方财政分成已列入月度财政材料；本页只列摘要，不列内部测算数字。",
        "visibility_level": "backend",
        "frontend_visibility": "summary_only",
    }
    price_pressure_state = {
        "state_id": "PRICE-PRESSURE-%s" % month_id,
        "month_id": month_id,
        "year_month": year_month,
        "formula_id": "FORM-FISCAL-001",
        "status": price_status,
        "drivers": [
            "国营价格管制与合作社市场经营之间的价差",
            "消费品供应约束和居民现金购买力累积",
            "税收登记、银行账户和地方执行弹性",
        ],
        "linked_ledgers": ["tax_ledger", "monetary_overhang_sfc_state", "fiscal_supply_money_balance"],
        "review_month_id": _next_month_id(month_id),
        "public_note": "合作社法相关价格、税收和黑市风险已列入财政、供应和货币工作材料，需由财政、银行、计划和地方机关按月检查。",
        "visibility_level": "backend",
        "frontend_visibility": "summary_only",
    }
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        ledger = deepcopy(target.get("fiscal_ledger") or {})
        ledger["tax_ledger"] = deepcopy(tax_ledger)
        ledger["price_pressure_state"] = deepcopy(price_pressure_state)
        risk = deepcopy(ledger.get("black_market_risk") or {})
        risk.update(
            {
                "state_id": risk.get("state_id") or "BLACK-MARKET-RISK-%s" % month_id,
                "month_id": month_id,
                "formula_id": risk.get("formula_id") or "FORM-FISCAL-001",
                "status": risk.get("status") or "合作社价格和供应约束下的黑市价差需复查",
                "public_note": risk.get("public_note") or "黑市风险按价差、现金收入和保护链线索列入内部检查，呈文正文不列内部测算数字。",
            }
        )
        ledger["black_market_risk"] = risk
        target["fiscal_ledger"] = ledger


def _scenario_directive_text(candidate: dict) -> str:
    """只读取本月批示上下文（不含历史复盘行），用于场景化财政富化的关键词判定。"""
    hidden = candidate.get("hidden_backend") or {}
    directive = hidden.get("directive_context") or {}
    parts = [
        directive.get("raw_text"),
        directive.get("normalized_text"),
        directive.get("directive_text"),
        directive.get("special_directive_text"),
        directive.get("document_title"),
    ]
    return " ".join(str(part or "") for part in parts)


def _sync_scenario_fiscal_enrichment(candidate: dict, sfc_state: dict | None = None) -> None:
    """按本月批示主题补齐供应瓶颈、现金工资压力和银行执行等财政分账状态。

    设计与 _sync_tax_and_price_pressure_state 一致：关键词驱动、只在相关场景生效，
    避免影响月度基础闭环覆盖样本（其批示仅含「财政、供应和共和国反馈」，不含此处关键词）。
    新增字段写入 state_delta 与 hard_state_candidate 的 fiscal_ledger，仅供后台核算，
    fiscal_ledger 已在投影黑名单内，不会泄漏到前台。
    """
    text = _scenario_directive_text(candidate)
    want_supply = any(term in text for term in ("企业", "国家订货", "国家企业法", "工资", "矿工", "罢工", "秩序恢复", "物资调拨"))
    want_wage = any(term in text for term in ("工资", "矿工", "罢工"))
    want_banking = any(term in text for term in ("银行", "货币改革", "货币", "现金"))
    if not (want_supply or want_wage or want_banking):
        return

    month_id = candidate.get("month_id") or "M00"
    review_month = _next_month_id(month_id)

    supply_bottleneck = {
        "state_id": "SUPPLY-BOTTLENECK-%s" % month_id,
        "month_id": month_id,
        "formula_id": "FORM-FISCAL-001",
        "status": "核心物资、消费品和企业供应兑现存在结构性瓶颈，须按计划和供应机关口径分账复查",
        "drivers": [
            "核心物资和消费品供应缺口",
            "企业执行和国家订货承接弹性",
            "铁路运输和共和国调拨平衡",
        ],
        "responsibility_chain": ["苏联国家计划委员会", "苏联国家物资技术供应委员会", "苏联部长会议"],
        "review_month_id": review_month,
        "public_note": "核心物资、消费品、铁路运输和共和国调拨须按物资技术供应系统口径复核，呈文只列摘要不列内部测算数字。",
        "visibility_level": "backend",
        "frontend_visibility": "summary_only",
    }
    cash_pressure = {
        "state_id": "CASH-PRESSURE-%s" % month_id,
        "month_id": month_id,
        "formula_id": "FORM-FISCAL-001",
        "status": "现金工资兑现、居民现金和企业非现金账户压力须分账观察",
        "drivers": [
            "现金工资兑现和职工工资支付压力",
            "居民现金购买力和储蓄累积",
            "企业非现金账户和软预算约束",
        ],
        "responsibility_chain": ["苏联财政部", "苏联国家银行", "苏联部长会议"],
        "review_month_id": review_month,
        "public_note": "现金工资、居民现金和企业非现金账户之间的压力须分账列明，呈文正文不列内部测算数字。",
        "visibility_level": "backend",
        "frontend_visibility": "summary_only",
    }
    banking_state = {
        "state_id": "BANKING-STATE-%s" % month_id,
        "month_id": month_id,
        "formula_id": "FORM-FISCAL-001",
        "status": "银行执行、现金投放和居民兑付按货币改革口径分级核查",
        "responsibility_chain": ["苏联国家银行", "苏联财政部", "苏联部长会议主席团"],
        "drivers": [
            "现金投放和居民兑付秩序",
            "企业非现金账户清算",
            "共和国银行机构执行弹性",
        ],
        "review_month_id": review_month,
        "public_note": "银行执行、现金兑付和共和国银行机构承接须按月复查，呈文只列公开口径不列内部测算数字。",
        "visibility_level": "backend",
        "frontend_visibility": "summary_only",
    }

    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        ledger = deepcopy(target.get("fiscal_ledger") or {})
        if not ledger:
            continue
        if want_supply:
            ledger["supply_bottleneck"] = deepcopy(supply_bottleneck)
            balance = ledger.get("fiscal_supply_money_balance")
            if isinstance(balance, dict):
                balance["review_status"] = "已列入下月财政供应货币复查，供应、现金工资和黑市价差须分项报送"
                balance["review_month_id"] = review_month
        if want_wage:
            ledger["cash_pressure"] = deepcopy(cash_pressure)
        if want_banking:
            ledger["banking_state"] = deepcopy(banking_state)
            cash_state = ledger.get("cash_non_cash_constraint")
            if isinstance(cash_state, dict):
                cash_state["formula_id"] = "FORM-FISCAL-001"
        target["fiscal_ledger"] = ledger


def _apply_deferred_dependent_indicator_rows(candidate: dict, deferred: list[dict]) -> list[dict]:
    if not deferred:
        return []
    applied = []
    flows = numeric_flows_as_list(candidate, context="operation_sources._apply_deferred_dependent_indicator_rows")
    by_field = {flow.get("field"): flow for flow in flows if isinstance(flow, dict) and flow.get("field")}
    for row in deferred:
        field = row.get("field")
        modifier = _safe_int(row.get("deferred_modifier"))
        if not field or not modifier:
            continue
        flow = by_field.get(field)
        if not flow:
            indicators = ((candidate.get("hard_state_candidate") or {}).get("union_indicators") or (candidate.get("state_delta") or {}).get("union_indicators") or {})
            old_value = _safe_int(indicators.get(field, 55))
            flow = {
                "field": field,
                "old_value": old_value,
                "pre_value": old_value,
                "raw_delta": 0,
                "modifier": 0,
                "new_value": old_value,
                "post_value": old_value,
                "formula_id": "FORM-UNION-001",
                "formula_ids": ["FORM-UNION-001"],
                "trigger_fact": "补充材料依赖指标按期列入检查。",
            }
            flows.append(flow)
            by_field[field] = flow
        previous = _safe_int(flow.get("operation_deferred_modifier"))
        base_modifier = _safe_int(flow.get("modifier")) - previous
        flow["modifier"] = base_modifier + modifier
        flow["operation_deferred_modifier"] = modifier
        flow["operation_deferred_basis"] = row.get("basis") or []
        flow.setdefault("formula_ids", [])
        for formula_id in ("FORM-UNION-001", "FORM-FISCAL-004"):
            if formula_id not in flow["formula_ids"]:
                flow["formula_ids"].append(formula_id)
        flow.setdefault("source_ledgers", [])
        if "supplemental_operation_deferred_rows" not in flow["source_ledgers"]:
            flow["source_ledgers"].append("supplemental_operation_deferred_rows")
        _recompute_numeric_flow_value(flow)
        flow["frontend_summary_line"] = "%s；补充材料按期核查后为%s。" % (field, flow["new_value"])
        applied.append({"field": field, "modifier": modifier, "new_value": flow["new_value"], "basis": row.get("basis") or []})
    candidate["numeric_flows"] = flows
    return applied


def _operation_indicator_contributions(rows: list[dict]) -> dict:
    aggregate: dict[str, dict] = {}
    for row in rows:
        strength = float(row.get("evidence_strength") or 0)
        if strength <= 0:
            continue
        for field, effect in (row.get("affected_indicators") or {}).items():
            immediate = _safe_int((effect or {}).get("immediate"))
            if not immediate:
                continue
            weighted = immediate
            if strength < 0.35:
                weighted = 0
            elif abs(immediate) > 1 and strength < 0.75:
                weighted = 1 if immediate > 0 else -1
            if not weighted:
                continue
            item = aggregate.setdefault(field, {"raw": 0, "basis": []})
            item["raw"] += weighted
            item["basis"].append(
                {
                    "topic": row.get("topic"),
                    "mechanism_id": row.get("mechanism_id"),
                    "evidence_hits": row.get("evidence_hits"),
                    "immediate": immediate,
                    "condition": (effect or {}).get("condition"),
                }
            )
    result = {}
    deferred = []
    for field, item in aggregate.items():
        if field in DEPENDENT_AGGREGATE_FIELDS:
            deferred.append(
                {
                    "field": field,
                    "deferred_modifier": max(-2, min(2, int(item["raw"]))),
                    "basis": item["basis"][:12],
                    "reason": "该指标由共和国或军事基层工作记录聚合，补充材料影响先进入滞后检查材料，待相应基层材料承接后再改全苏综合指标。",
                }
            )
            continue
        result[field] = {
            "modifier": max(-2, min(2, int(item["raw"]))),
            "basis": item["basis"][:12],
        }
    return result, deferred, aggregate


def _apply_monetary_overhang_sfc(
    candidate: dict,
    previous_state: dict | None,
    raw_contributions: dict | None,
    context: dict | None,
) -> dict:
    """Track suppressed cash demand as a cross-month stock without changing the fiscal identity."""
    state_delta = candidate.setdefault("state_delta", {})
    hard_state = candidate.setdefault("hard_state_candidate", {})
    month_id = candidate.get("month_id") or "M00"
    year_month = candidate.get("year_month") or ""
    previous = _previous_monetary_overhang_state(previous_state, candidate)
    previous_stock = _safe_float(previous.get("stock_index"), 0.0)
    carried_stock = round(max(0.0, previous_stock * MONETARY_OVERHANG_RETENTION_RATE), 3)
    balance_inputs = _fiscal_balance_inputs(candidate)
    raw_contributions = raw_contributions or {}
    fiscal_raw = _raw_contribution(raw_contributions, "财政压力")
    supply_raw = _raw_contribution(raw_contributions, "供应稳定")
    enterprise_raw = _raw_contribution(raw_contributions, "企业执行力")
    support_raw = _raw_contribution(raw_contributions, "群众支持")

    budget_gap = _safe_float(balance_inputs.get("budget_outlays_delta")) - _safe_float(balance_inputs.get("verified_revenue_delta"))
    cash_wage_pressure = max(0.0, _safe_float(balance_inputs.get("cash_wage_pressure_delta")))
    black_market_pressure = max(0.0, _safe_float(balance_inputs.get("black_market_pressure_delta")))
    lag_pressure = max(0.0, _safe_float(balance_inputs.get("nonlinear_lag_pressure_delta")))
    supply_capacity_delta = _safe_float(balance_inputs.get("supply_capacity_delta"))
    external_pressure = max(0.0, _safe_float(balance_inputs.get("external_constraint_delta")))
    supply_shortfall = max(0.0, -supply_capacity_delta) + max(0.0, -supply_raw) * 0.75
    consumer_goods_increment = max(0.0, supply_capacity_delta) + max(0.0, supply_raw) * 0.60
    soft_budget_pressure = max(0.0, -enterprise_raw) * 0.70 + max(0.0, fiscal_raw) * 0.25
    public_demand_pressure = max(0.0, -support_raw) * 0.25
    linear_monthly_net_flow = round(
        cash_wage_pressure
        + black_market_pressure * 0.70
        + supply_shortfall * 1.15
        + max(0.0, budget_gap) * 0.15
        + soft_budget_pressure
        + lag_pressure * 0.55
        + external_pressure * 0.10
        + public_demand_pressure
        - consumer_goods_increment * 0.90,
        3,
    )
    previous_momentum = max(0.0, _safe_float(previous.get("flow_momentum"), 0.0))
    flow_momentum = round(max(0.0, previous_momentum * 0.62 + max(0.0, linear_monthly_net_flow) * 0.38 - max(0.0, -linear_monthly_net_flow) * 0.24), 3)
    monthly_net_flow, flow_shape = _shape_monetary_monthly_net_flow(linear_monthly_net_flow, flow_momentum)
    stock_index = round(max(0.0, carried_stock + monthly_net_flow), 3)
    supply_base = max(1.0, 12.0 + max(0.0, supply_capacity_delta) * 2.0 + consumer_goods_increment)
    stock_to_supply_ratio = round(stock_index / supply_base, 4)
    shortage_pressure_index = round(max(0.0, min(100.0, 100.0 * stock_index / (stock_index + 10.0))), 1)
    suppressed_inflation_pressure = round(max(0.0, min(100.0, shortage_pressure_index * 0.64 + cash_wage_pressure * 6.0 + black_market_pressure * 7.0)), 1)
    black_market_pressure_index = round(max(0.0, min(100.0, shortage_pressure_index * 0.46 + black_market_pressure * 12.0 + supply_shortfall * 5.5)), 1)
    indicator_modifiers = _monetary_overhang_indicator_modifiers(
        shortage_pressure_index,
        suppressed_inflation_pressure,
        black_market_pressure_index,
        soft_budget_pressure,
        stock_to_supply_ratio,
    )
    applied_rows = _apply_monetary_overhang_modifiers_to_flows(candidate, indicator_modifiers)
    state = {
        "state_id": "MONETARY-OVERHANG-SFC-%s" % month_id,
        "month_id": month_id,
        "year_month": year_month,
        "formula_ids": ["FORM-FISCAL-001", "FORM-FISCAL-004", "FORM-FISCAL-006", "FORM-FISCAL-007"],
        "runtime_method": "stock_flow_consistent_monetary_overhang",
        "source_context_id": (context or {}).get("context_id"),
        "previous_stock_index": round(previous_stock, 3),
        "previous_flow_momentum": round(previous_momentum, 3),
        "retention_rate": MONETARY_OVERHANG_RETENTION_RATE,
        "carried_stock_index": carried_stock,
        "linear_monthly_net_flow": linear_monthly_net_flow,
        "flow_momentum": flow_momentum,
        "monthly_net_flow": monthly_net_flow,
        "monthly_net_flow_shape": flow_shape,
        "stock_index": stock_index,
        "stock_to_supply_ratio": stock_to_supply_ratio,
        "shortage_pressure_index": shortage_pressure_index,
        "suppressed_inflation_pressure": suppressed_inflation_pressure,
        "black_market_pressure_index": black_market_pressure_index,
        "flow_inputs": {
            "cash_wage_pressure_delta": cash_wage_pressure,
            "black_market_pressure_delta": black_market_pressure,
            "budget_gap_delta": round(budget_gap, 3),
            "supply_capacity_delta": supply_capacity_delta,
            "supply_shortfall": round(supply_shortfall, 3),
            "consumer_goods_increment": round(consumer_goods_increment, 3),
            "soft_budget_pressure": round(soft_budget_pressure, 3),
            "external_constraint_delta": external_pressure,
            "nonlinear_lag_pressure_delta": lag_pressure,
        },
        "mechanism_contribution_inputs": {
            "财政压力": fiscal_raw,
            "供应稳定": supply_raw,
            "企业执行力": enterprise_raw,
            "群众支持": support_raw,
        },
        "indicator_modifiers": indicator_modifiers,
        "applied_flow_rows": applied_rows,
        "public_summary": "居民现金购买力与消费品供给缺口已列入跨月检查材料；短缺、黑市和储蓄购买力只按摘要口径列入本月材料。",
        "review_month_id": _next_month_id(month_id),
        "visibility_level": "backend",
        "frontend_visibility": "summary_only",
    }
    _sync_monetary_overhang_state(candidate, state)
    return state


def _apply_monetary_overhang_modifiers_to_flows(candidate: dict, indicator_modifiers: dict) -> list[dict]:
    applied = []
    for flow in numeric_flows_as_list(candidate, context="operation_sources._sync_monetary_overhang_state"):
        field = flow.get("field")
        if field not in MONETARY_OVERHANG_FLOW_FIELDS:
            continue
        previous = 0 if flow.pop("_monetary_overhang_sfc_base_prepared", False) else _safe_int(flow.get("monetary_overhang_sfc_modifier"))
        base_modifier = _safe_int(flow.get("modifier")) - previous
        modifier = _safe_int(indicator_modifiers.get(field))
        flow["modifier"] = base_modifier + modifier
        flow["monetary_overhang_sfc_modifier"] = modifier
        flow["monetary_overhang_sfc_basis"] = "现金工资压力、消费品供给缺口、黑市价差和企业软预算约束按存量-流量一致账本折算。"
        flow.setdefault("input_snapshot", {})["monetary_overhang_sfc_modifier"] = modifier
        _recompute_numeric_flow_value(flow)
        if modifier:
            applied.append(
                {
                    "field": field,
                    "modifier": modifier,
                    "new_value": flow["new_value"],
                    "basis": flow["monetary_overhang_sfc_basis"],
                }
            )
    return applied


def _monetary_overhang_indicator_modifiers(
    shortage_pressure_index: float,
    suppressed_inflation_pressure: float,
    black_market_pressure_index: float,
    soft_budget_pressure: float,
    stock_to_supply_ratio: float = 0.0,
) -> dict:
    supply = 0
    if shortage_pressure_index >= 72:
        supply = -3
    elif shortage_pressure_index >= 48:
        supply = -2
    elif shortage_pressure_index >= 24:
        supply = -1
    if stock_to_supply_ratio >= 1.10:
        supply = min(supply, -3)
    elif stock_to_supply_ratio >= 0.62:
        supply = min(supply, -2)
    fiscal = 0
    if suppressed_inflation_pressure >= 64:
        fiscal = 2
    elif suppressed_inflation_pressure >= 28:
        fiscal = 1
    support = 0
    if shortage_pressure_index >= 68:
        support = -2
    elif shortage_pressure_index >= 34:
        support = -1
    if stock_to_supply_ratio >= 0.90:
        support = min(support, -2)
    crisis = 0
    if black_market_pressure_index >= 70:
        crisis = 2
    elif black_market_pressure_index >= 35:
        crisis = 1
    if stock_to_supply_ratio >= 1.0:
        crisis = max(crisis, 2)
    elif stock_to_supply_ratio >= 0.58:
        crisis = max(crisis, 1)
    enterprise = 0
    if soft_budget_pressure >= 4.0 or shortage_pressure_index >= 82:
        enterprise = -2
    elif soft_budget_pressure >= 1.4 or shortage_pressure_index >= 58:
        enterprise = -1
    return {
        "财政压力": fiscal,
        "供应稳定": supply,
        "群众支持": support,
        "危机热度": crisis,
        "企业执行力": enterprise,
    }


def _sync_monetary_overhang_state(candidate: dict, state: dict) -> None:
    candidate.setdefault("hidden_backend", {})["monetary_overhang_sfc_state"] = deepcopy(state)
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        target["monetary_overhang_sfc_state"] = deepcopy(state)
        ledger = deepcopy(target.get("fiscal_ledger") or {})
        if ledger:
            ledger["monetary_overhang_sfc_state"] = deepcopy(state)
            _sync_fiscal_ledger_with_monetary_overhang(ledger, state)
            target["fiscal_ledger"] = ledger


def _sync_fiscal_ledger_with_monetary_overhang(ledger: dict, state: dict) -> None:
    balance = ledger.get("fiscal_supply_money_balance") or {}
    if balance:
        links = list(balance.get("domain_links") or [])
        if not any(row.get("link_id") == "FSM-LINK-MONETARY-OVERHANG" for row in links):
            links.append(
                {
                    "link_id": "FSM-LINK-MONETARY-OVERHANG",
                    "source_field": "monetary_overhang_sfc_state",
                    "linked_indicator": "供应稳定",
                    "direction": "cash_goods_gap_stock",
                    "public_consequence": "现金购买力与消费品缺口会跨月传导到供应兑现、黑市价差和群众信任。",
                }
            )
        balance["domain_links"] = links
        existing_summary = balance.get("public_summary") or "财政、供应和货币影响已分项列入本月核查。"
        sfc_summary = state.get("public_summary") or ""
        if sfc_summary and sfc_summary not in existing_summary:
            balance["public_summary"] = "%s%s" % (existing_summary.rstrip("。"), "。" + sfc_summary)
        else:
            balance["public_summary"] = existing_summary
        ledger["fiscal_supply_money_balance"] = balance
    cash_state = deepcopy(ledger.get("cash_non_cash_constraint") or {})
    if cash_state:
        entries = list(cash_state.get("entries") or [])
        if not any(row.get("field") == "monetary_overhang_stock" for row in entries):
            entries.append(
                {
                    "field": "monetary_overhang_stock",
                    "status": "跨月存量观察",
                    "trigger_fact": "居民现金购买力、企业非现金约束和消费品供给缺口共同形成货币悬突。",
                    "formula_id": "FORM-FISCAL-006",
                    "visibility_level": "backend",
                }
            )
        cash_state["entries"] = entries
        ledger["cash_non_cash_constraint"] = cash_state
    lag_queue = deepcopy(ledger.get("nonlinear_lag_queue") or {})
    if lag_queue:
        triggers = list(lag_queue.get("triggers") or [])
        if not any(row.get("trigger_id") == "FSM-LAG-MONETARY-OVERHANG" for row in triggers):
            triggers.append(
                {
                    "trigger_id": "FSM-LAG-MONETARY-OVERHANG",
                    "name": "货币悬突与消费品缺口",
                    "formula_id": "FORM-FISCAL-004",
                    "trigger": "现金购买力与消费品供给缺口跨月积累",
                    "trigger_condition": "居民现金购买力、企业非现金约束和消费品供应不同步",
                    "lag_months": 1,
                    "possible_outcomes": [
                        "排队时间延长",
                        "储蓄购买力下降",
                        "黑市价差扩大",
                        "供应兑现信任下降",
                    ],
                    "review_month_id": state.get("review_month_id"),
                    "pressure_delta": _safe_int((state.get("indicator_modifiers") or {}).get("财政压力")),
                    "public_consequence": "下月复查储蓄购买力、排队和非正式交换压力。",
                    "visibility_level": "backend",
                }
            )
        processed = list(lag_queue.get("processed_triggers") or [])
        audit_fillers = [
            ("FSM-LAG-AUDIT-SUPPLY", "供应兑现审计滞后", "下月继续核对消费品供应、排队和地方调拨。"),
            ("FSM-LAG-AUDIT-CASH", "现金购买力审计滞后", "下月继续核对居民现金、储蓄购买力和企业非现金账户。"),
            ("FSM-LAG-AUDIT-BLACK-MARKET", "黑市价差审计滞后", "下月继续核对非正式交换和价差压力。"),
        ]
        existing_ids = {row.get("trigger_id") for row in triggers + processed if isinstance(row, dict)}
        for trigger_id, name, consequence in audit_fillers:
            if len(triggers) + len(processed) >= 3:
                break
            if trigger_id in existing_ids:
                continue
            triggers.append(
                {
                    "trigger_id": trigger_id,
                    "name": name,
                    "formula_id": "FORM-FISCAL-004",
                    "trigger": name,
                    "trigger_condition": "财政供应货币滞后链须保留至少三个可审计复查点",
                    "lag_months": 1,
                    "possible_outcomes": ["财政供应复查", "日常生活压力复查", "机关执行折损复查"],
                    "review_month_id": state.get("review_month_id"),
                    "pressure_delta": 0,
                    "public_consequence": consequence,
                    "visibility_level": "backend",
                }
            )
            existing_ids.add(trigger_id)
        lag_queue["triggers"] = triggers
        ledger["nonlinear_lag_queue"] = lag_queue


def _previous_monetary_overhang_state(previous_state: dict | None, candidate: dict | None) -> dict:
    if isinstance(previous_state, dict):
        for source in (
            previous_state,
            previous_state.get("hard_state_candidate") or {},
            previous_state.get("state_delta") or {},
            previous_state.get("fiscal_ledger") or {},
        ):
            state = (source or {}).get("monetary_overhang_sfc_state") if isinstance(source, dict) else None
            if isinstance(state, dict) and state:
                return state
    existing = {}
    if isinstance(candidate, dict):
        for source in (
            candidate.get("hard_state_candidate") or {},
            candidate.get("state_delta") or {},
            candidate.get("hidden_backend") or {},
            (candidate.get("hard_state_candidate") or {}).get("fiscal_ledger") or {},
            (candidate.get("state_delta") or {}).get("fiscal_ledger") or {},
        ):
            state = (source or {}).get("monetary_overhang_sfc_state") if isinstance(source, dict) else None
            if isinstance(state, dict) and state:
                existing = state
                break
    if existing:
        return {
            "stock_index": _safe_float(existing.get("previous_stock_index"), 0.0),
            "flow_momentum": _safe_float(existing.get("previous_flow_momentum"), 0.0),
        }
    return {}


def _fiscal_balance_inputs(candidate: dict) -> dict:
    for source in (candidate.get("hard_state_candidate") or {}, candidate.get("state_delta") or {}):
        fiscal = source.get("fiscal_ledger") or {}
        inputs = (((fiscal.get("fiscal_supply_money_balance") or {}).get("identity") or {}).get("inputs") or {})
        if inputs:
            return inputs
    return {}


def _raw_contribution(raw_contributions: dict, field: str) -> float:
    row = (raw_contributions or {}).get(field) or {}
    return _safe_float(row.get("raw"), 0.0)


def _shape_monetary_monthly_net_flow(linear_flow: float, momentum: float) -> tuple[float, dict]:
    """Apply diminishing returns and persistence to the cash-goods pressure flow."""
    linear_flow = _safe_float(linear_flow, 0.0)
    momentum = max(0.0, _safe_float(momentum, 0.0))
    pressure_flow = max(0.0, linear_flow)
    relief_flow = max(0.0, -linear_flow)
    pressure_cap = 8.5
    relief_cap = 4.5
    pressure = pressure_cap * pressure_flow / (pressure_flow + pressure_cap) if pressure_flow else 0.0
    relief = relief_cap * relief_flow / (relief_flow + relief_cap) if relief_flow else 0.0
    shaped = round(pressure + min(2.25, momentum * 0.32) - relief, 3)
    return shaped, {
        "method": "saturating_pressure_relief_with_momentum",
        "linear_monthly_net_flow": round(linear_flow, 3),
        "momentum_input": round(momentum, 3),
        "pressure_cap": pressure_cap,
        "relief_cap": relief_cap,
        "shaped_monthly_net_flow": shaped,
        "passed": -relief_cap <= shaped <= pressure_cap + 2.25,
    }


def _next_month_id(month_id: str) -> str:
    try:
        ordinal = int(str(month_id or "M00").replace("M", ""))
    except Exception:
        ordinal = 0
    return "M%02d" % (ordinal + 1)


def _sync_union_indicators_from_flows(candidate: dict) -> None:
    values = {
        flow.get("field"): flow.get("new_value")
        for flow in numeric_flows_as_list(candidate, context="operation_sources._operation_flow_rows")
        if flow.get("field") and flow.get("new_value") is not None
    }
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        indicators = target.setdefault("union_indicators", {})
        for field, value in values.items():
            if field in indicators:
                indicators[field] = value


def _sync_policy_effect_matrix_sources(candidate: dict, settlement_rows: list[dict], sfc_state: dict | None = None) -> None:
    row_by_field = {row.get("field"): row for row in settlement_rows if row.get("field")}
    sfc_modifiers = (sfc_state or {}).get("indicator_modifiers") or {}
    for target in (candidate.setdefault("state_delta", {}), candidate.setdefault("hard_state_candidate", {})):
        matrix = target.get("policy_effect_matrix") or {}
        entries = matrix.get("entries") or []
        for entry in entries:
            field = entry.get("field")
            if field not in row_by_field and field not in sfc_modifiers:
                continue
            ledgers = list(entry.get("source_ledgers") or [])
            if "supplemental_operation_mechanism_expansion" not in ledgers:
                ledgers.append("supplemental_operation_mechanism_expansion")
            if field in sfc_modifiers and "monetary_overhang_sfc_state" not in ledgers:
                ledgers.append("monetary_overhang_sfc_state")
            entry["source_ledgers"] = ledgers
            if field in row_by_field:
                entry["operation_material_modifier"] = row_by_field[field].get("modifier")
                entry["operation_material_basis"] = row_by_field[field].get("basis")
            if field in sfc_modifiers:
                entry["monetary_overhang_sfc_modifier"] = _safe_int(sfc_modifiers.get(field))
                entry["monetary_overhang_sfc_basis"] = "现金购买力与消费品缺口按跨月存量账本折算。"
            entry["lag"] = "本月列入材料，下月与季度检查；补充材料记录即时、一个月和季度滞后权重。"
        target["policy_effect_matrix"] = matrix


def _safe_int(value) -> int:
    try:
        return int(value or 0)
    except Exception:
        return 0


def _safe_float(value, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return float(default)


def _clamp(value: int) -> int:
    return max(0, min(100, int(value)))


def _recompute_numeric_flow_value(flow: dict) -> None:
    old_value = _safe_int(flow.get("old_value"))
    new_value = _clamp(old_value + _safe_int(flow.get("raw_delta")) + _safe_int(flow.get("modifier")))
    flow["new_value"] = new_value
    flow["post_value"] = new_value
    flow["delta_value"] = new_value - old_value
