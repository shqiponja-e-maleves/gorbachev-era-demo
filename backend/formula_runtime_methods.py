"""Formula-specific ValidationEngine runtime method wrappers.

This module is generated from scripts/structured/formula_registry.json.
Each FORM-* row gets a real, statically inspectable method name while
delegating the shared registry/activation checks to validation.py.
"""

_FORMULA_RUNTIME_DISPATCHER = None

def _call_formula_runtime(self, formula_id, candidate=None, *args, **kwargs):
    dispatcher = _FORMULA_RUNTIME_DISPATCHER
    if dispatcher is None:
        raise RuntimeError("formula runtime dispatcher is not installed")
    return dispatcher(self, formula_id=formula_id, candidate=candidate, *args, **kwargs)

def recompute_formula_FORM_UNION_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-UNION-001", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-001", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_002(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-002", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_003(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-003", candidate, *args, **kwargs)

def recompute_formula_FORM_WEST_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-WEST-001", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_004(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-004", candidate, *args, **kwargs)

def recompute_formula_FORM_NONLINEAR_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-NONLINEAR-001", candidate, *args, **kwargs)

def recompute_formula_FORM_DIRECTIVE_SEM_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-DIRECTIVE-SEM-001", candidate, *args, **kwargs)

def recompute_formula_FORM_ACTOR_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-ACTOR-001", candidate, *args, **kwargs)

def recompute_formula_FORM_POLITBURO_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-POLITBURO-001", candidate, *args, **kwargs)

def recompute_formula_FORM_POLITBURO_MEETING_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-POLITBURO-MEETING-001", candidate, *args, **kwargs)

def recompute_formula_FORM_PRE_POLITBURO_CONSULT_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-PRE-POLITBURO-CONSULT-001", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-001", candidate, *args, **kwargs)

def recompute_formula_FORM_MILITARY_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-MILITARY-001", candidate, *args, **kwargs)

def recompute_formula_FORM_COMPLEXITY_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-COMPLEXITY-001", candidate, *args, **kwargs)

def recompute_formula_FORM_CADRE_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-CADRE-001", candidate, *args, **kwargs)

def recompute_formula_FORM_ENDGAME_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-ENDGAME-001", candidate, *args, **kwargs)

def recompute_formula_FORM_POLITBURO_002(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-POLITBURO-002", candidate, *args, **kwargs)

def recompute_formula_FORM_POLITBURO_003(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-POLITBURO-003", candidate, *args, **kwargs)

def recompute_formula_FORM_POLITBURO_004(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-POLITBURO-004", candidate, *args, **kwargs)

def recompute_formula_FORM_POLITBURO_005(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-POLITBURO-005", candidate, *args, **kwargs)

def recompute_formula_FORM_POLITBURO_006(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-POLITBURO-006", candidate, *args, **kwargs)

def recompute_formula_FORM_POLITBURO_007(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-POLITBURO-007", candidate, *args, **kwargs)

def recompute_formula_FORM_POLITBURO_008(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-POLITBURO-008", candidate, *args, **kwargs)

def recompute_formula_FORM_POLITBURO_009(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-POLITBURO-009", candidate, *args, **kwargs)

def recompute_formula_FORM_POLITBURO_010(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-POLITBURO-010", candidate, *args, **kwargs)

def recompute_formula_FORM_POLITBURO_011(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-POLITBURO-011", candidate, *args, **kwargs)

def recompute_formula_FORM_POLITBURO_012(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-POLITBURO-012", candidate, *args, **kwargs)

def recompute_formula_FORM_POLITBURO_013(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-POLITBURO-013", candidate, *args, **kwargs)

def recompute_formula_FORM_CADRE_004(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-CADRE-004", candidate, *args, **kwargs)

def recompute_formula_FORM_CADRE_005(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-CADRE-005", candidate, *args, **kwargs)

def recompute_formula_FORM_CADRE_006(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-CADRE-006", candidate, *args, **kwargs)

def recompute_formula_FORM_CADRE_007(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-CADRE-007", candidate, *args, **kwargs)

def recompute_formula_FORM_CADRE_008(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-CADRE-008", candidate, *args, **kwargs)

def recompute_formula_FORM_CADRE_009(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-CADRE-009", candidate, *args, **kwargs)

def recompute_formula_FORM_CADRE_010(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-CADRE-010", candidate, *args, **kwargs)

def recompute_formula_FORM_CADRE_011(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-CADRE-011", candidate, *args, **kwargs)

def recompute_formula_FORM_CADRE_012(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-CADRE-012", candidate, *args, **kwargs)

def recompute_formula_FORM_CADRE_013(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-CADRE-013", candidate, *args, **kwargs)

def recompute_formula_FORM_CADRE_014(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-CADRE-014", candidate, *args, **kwargs)

def recompute_formula_FORM_CADRE_015(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-CADRE-015", candidate, *args, **kwargs)

def recompute_formula_FORM_CADRE_016(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-CADRE-016", candidate, *args, **kwargs)

def recompute_formula_FORM_STATE_ORG_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-STATE-ORG-001", candidate, *args, **kwargs)

def recompute_formula_FORM_STATE_ORG_002(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-STATE-ORG-002", candidate, *args, **kwargs)

def recompute_formula_FORM_STATE_ORG_003(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-STATE-ORG-003", candidate, *args, **kwargs)

def recompute_formula_FORM_STATE_ORG_004(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-STATE-ORG-004", candidate, *args, **kwargs)

def recompute_formula_FORM_STATE_ORG_005(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-STATE-ORG-005", candidate, *args, **kwargs)

def recompute_formula_FORM_STATE_ORG_006(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-STATE-ORG-006", candidate, *args, **kwargs)

def recompute_formula_FORM_STATE_ORG_007(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-STATE-ORG-007", candidate, *args, **kwargs)

def recompute_formula_FORM_STATE_ORG_008(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-STATE-ORG-008", candidate, *args, **kwargs)

def recompute_formula_FORM_STATE_ORG_009(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-STATE-ORG-009", candidate, *args, **kwargs)

def recompute_formula_FORM_STATE_ORG_010(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-STATE-ORG-010", candidate, *args, **kwargs)

def recompute_formula_FORM_STATE_ORG_011(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-STATE-ORG-011", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_008(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-008", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_009(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-009", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_010(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-010", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_011(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-011", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_012(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-012", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_013(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-013", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_014(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-014", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_015(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-015", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_016(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-016", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_017(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-017", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_018(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-018", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_019(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-019", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_020(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-020", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_021(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-021", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_022(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-022", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_023(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-023", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_024(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-024", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_025(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-025", candidate, *args, **kwargs)

def recompute_formula_FORM_SUPPLY_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SUPPLY-001", candidate, *args, **kwargs)

def recompute_formula_FORM_SUPPLY_002(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SUPPLY-002", candidate, *args, **kwargs)

def recompute_formula_FORM_SUPPLY_003(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SUPPLY-003", candidate, *args, **kwargs)

def recompute_formula_FORM_SUPPLY_004(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SUPPLY-004", candidate, *args, **kwargs)

def recompute_formula_FORM_SUPPLY_005(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SUPPLY-005", candidate, *args, **kwargs)

def recompute_formula_FORM_SUPPLY_006(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SUPPLY-006", candidate, *args, **kwargs)

def recompute_formula_FORM_SUPPLY_007(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SUPPLY-007", candidate, *args, **kwargs)

def recompute_formula_FORM_SUPPLY_008(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SUPPLY-008", candidate, *args, **kwargs)

def recompute_formula_FORM_SUPPLY_009(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SUPPLY-009", candidate, *args, **kwargs)

def recompute_formula_FORM_SUPPLY_010(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SUPPLY-010", candidate, *args, **kwargs)

def recompute_formula_FORM_SUPPLY_011(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SUPPLY-011", candidate, *args, **kwargs)

def recompute_formula_FORM_SUPPLY_012(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SUPPLY-012", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_006(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-006", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_007(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-007", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_008(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-008", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_009(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-009", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_010(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-010", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_011(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-011", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_012(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-012", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_013(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-013", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_014(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-014", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_015(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-015", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_016(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-016", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_017(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-017", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_018(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-018", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_019(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-019", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_020(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-020", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_021(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-021", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_022(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-022", candidate, *args, **kwargs)

def recompute_formula_FORM_MILITARY_002(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-MILITARY-002", candidate, *args, **kwargs)

def recompute_formula_FORM_MILITARY_003(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-MILITARY-003", candidate, *args, **kwargs)

def recompute_formula_FORM_MILITARY_004(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-MILITARY-004", candidate, *args, **kwargs)

def recompute_formula_FORM_MILITARY_005(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-MILITARY-005", candidate, *args, **kwargs)

def recompute_formula_FORM_MILITARY_006(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-MILITARY-006", candidate, *args, **kwargs)

def recompute_formula_FORM_MILITARY_007(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-MILITARY-007", candidate, *args, **kwargs)

def recompute_formula_FORM_MILITARY_008(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-MILITARY-008", candidate, *args, **kwargs)

def recompute_formula_FORM_MILITARY_009(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-MILITARY-009", candidate, *args, **kwargs)

def recompute_formula_FORM_MILITARY_010(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-MILITARY-010", candidate, *args, **kwargs)

def recompute_formula_FORM_MILITARY_011(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-MILITARY-011", candidate, *args, **kwargs)

def recompute_formula_FORM_MILITARY_012(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-MILITARY-012", candidate, *args, **kwargs)

def recompute_formula_FORM_MILITARY_013(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-MILITARY-013", candidate, *args, **kwargs)

def recompute_formula_FORM_SECURITY_002(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SECURITY-002", candidate, *args, **kwargs)

def recompute_formula_FORM_SECURITY_003(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SECURITY-003", candidate, *args, **kwargs)

def recompute_formula_FORM_SECURITY_004(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SECURITY-004", candidate, *args, **kwargs)

def recompute_formula_FORM_SECURITY_005(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SECURITY-005", candidate, *args, **kwargs)

def recompute_formula_FORM_SECURITY_006(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SECURITY-006", candidate, *args, **kwargs)

def recompute_formula_FORM_SECURITY_007(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SECURITY-007", candidate, *args, **kwargs)

def recompute_formula_FORM_SECURITY_008(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SECURITY-008", candidate, *args, **kwargs)

def recompute_formula_FORM_SECURITY_009(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SECURITY-009", candidate, *args, **kwargs)

def recompute_formula_FORM_GLASNOST_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-GLASNOST-001", candidate, *args, **kwargs)

def recompute_formula_FORM_GLASNOST_002(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-GLASNOST-002", candidate, *args, **kwargs)

def recompute_formula_FORM_GLASNOST_003(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-GLASNOST-003", candidate, *args, **kwargs)

def recompute_formula_FORM_GLASNOST_004(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-GLASNOST-004", candidate, *args, **kwargs)

def recompute_formula_FORM_GLASNOST_005(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-GLASNOST-005", candidate, *args, **kwargs)

def recompute_formula_FORM_GLASNOST_006(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-GLASNOST-006", candidate, *args, **kwargs)

def recompute_formula_FORM_GLASNOST_007(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-GLASNOST-007", candidate, *args, **kwargs)

def recompute_formula_FORM_GLASNOST_008(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-GLASNOST-008", candidate, *args, **kwargs)

def recompute_formula_FORM_GLASNOST_009(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-GLASNOST-009", candidate, *args, **kwargs)

def recompute_formula_FORM_GLASNOST_010(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-GLASNOST-010", candidate, *args, **kwargs)

def recompute_formula_FORM_GLASNOST_011(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-GLASNOST-011", candidate, *args, **kwargs)

def recompute_formula_FORM_WEST_002(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-WEST-002", candidate, *args, **kwargs)

def recompute_formula_FORM_WEST_003(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-WEST-003", candidate, *args, **kwargs)

def recompute_formula_FORM_WEST_004(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-WEST-004", candidate, *args, **kwargs)

def recompute_formula_FORM_WEST_005(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-WEST-005", candidate, *args, **kwargs)

def recompute_formula_FORM_WEST_006(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-WEST-006", candidate, *args, **kwargs)

def recompute_formula_FORM_WEST_007(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-WEST-007", candidate, *args, **kwargs)

def recompute_formula_FORM_WEST_008(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-WEST-008", candidate, *args, **kwargs)

def recompute_formula_FORM_WEST_009(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-WEST-009", candidate, *args, **kwargs)

def recompute_formula_FORM_WEST_010(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-WEST-010", candidate, *args, **kwargs)

def recompute_formula_FORM_WEST_011(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-WEST-011", candidate, *args, **kwargs)

def recompute_formula_FORM_WEST_012(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-WEST-012", candidate, *args, **kwargs)

def recompute_formula_FORM_EASTEUROPE_002(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-EASTEUROPE-002", candidate, *args, **kwargs)

def recompute_formula_FORM_EASTEUROPE_003(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-EASTEUROPE-003", candidate, *args, **kwargs)

def recompute_formula_FORM_EASTEUROPE_004(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-EASTEUROPE-004", candidate, *args, **kwargs)

def recompute_formula_FORM_EASTEUROPE_005(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-EASTEUROPE-005", candidate, *args, **kwargs)

def recompute_formula_FORM_EASTEUROPE_006(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-EASTEUROPE-006", candidate, *args, **kwargs)

def recompute_formula_FORM_EASTEUROPE_007(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-EASTEUROPE-007", candidate, *args, **kwargs)

def recompute_formula_FORM_EASTEUROPE_008(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-EASTEUROPE-008", candidate, *args, **kwargs)

def recompute_formula_FORM_EASTEUROPE_009(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-EASTEUROPE-009", candidate, *args, **kwargs)

def recompute_formula_FORM_EASTEUROPE_010(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-EASTEUROPE-010", candidate, *args, **kwargs)

def recompute_formula_FORM_AFGHAN_002(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-AFGHAN-002", candidate, *args, **kwargs)

def recompute_formula_FORM_AFGHAN_003(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-AFGHAN-003", candidate, *args, **kwargs)

def recompute_formula_FORM_AFGHAN_004(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-AFGHAN-004", candidate, *args, **kwargs)

def recompute_formula_FORM_AFGHAN_005(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-AFGHAN-005", candidate, *args, **kwargs)

def recompute_formula_FORM_AFGHAN_006(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-AFGHAN-006", candidate, *args, **kwargs)

def recompute_formula_FORM_AFGHAN_007(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-AFGHAN-007", candidate, *args, **kwargs)

def recompute_formula_FORM_AFGHAN_008(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-AFGHAN-008", candidate, *args, **kwargs)

def recompute_formula_FORM_AFGHAN_009(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-AFGHAN-009", candidate, *args, **kwargs)

def recompute_formula_FORM_LABOR_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-LABOR-001", candidate, *args, **kwargs)

def recompute_formula_FORM_LABOR_002(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-LABOR-002", candidate, *args, **kwargs)

def recompute_formula_FORM_LABOR_003(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-LABOR-003", candidate, *args, **kwargs)

def recompute_formula_FORM_LABOR_004(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-LABOR-004", candidate, *args, **kwargs)

def recompute_formula_FORM_LABOR_005(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-LABOR-005", candidate, *args, **kwargs)

def recompute_formula_FORM_LABOR_006(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-LABOR-006", candidate, *args, **kwargs)

def recompute_formula_FORM_LABOR_007(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-LABOR-007", candidate, *args, **kwargs)

def recompute_formula_FORM_LABOR_008(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-LABOR-008", candidate, *args, **kwargs)

def recompute_formula_FORM_LABOR_009(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-LABOR-009", candidate, *args, **kwargs)

def recompute_formula_FORM_LABOR_010(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-LABOR-010", candidate, *args, **kwargs)

def recompute_formula_FORM_LABOR_011(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-LABOR-011", candidate, *args, **kwargs)

def recompute_formula_FORM_ENDGAME_002(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-ENDGAME-002", candidate, *args, **kwargs)

def recompute_formula_FORM_ENDGAME_003(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-ENDGAME-003", candidate, *args, **kwargs)

def recompute_formula_FORM_ENDGAME_004(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-ENDGAME-004", candidate, *args, **kwargs)

def recompute_formula_FORM_ENDGAME_005(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-ENDGAME-005", candidate, *args, **kwargs)

def recompute_formula_FORM_ENDGAME_006(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-ENDGAME-006", candidate, *args, **kwargs)

def recompute_formula_FORM_ENDGAME_007(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-ENDGAME-007", candidate, *args, **kwargs)

def recompute_formula_FORM_ENDGAME_008(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-ENDGAME-008", candidate, *args, **kwargs)

def recompute_formula_FORM_ENDGAME_009(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-ENDGAME-009", candidate, *args, **kwargs)

def recompute_formula_FORM_ENDGAME_010(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-ENDGAME-010", candidate, *args, **kwargs)

def recompute_formula_FORM_ENDGAME_011(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-ENDGAME-011", candidate, *args, **kwargs)

def recompute_formula_FORM_ENDGAME_012(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-ENDGAME-012", candidate, *args, **kwargs)

def recompute_formula_FORM_ENDGAME_013(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-ENDGAME-013", candidate, *args, **kwargs)

def recompute_formula_FORM_ENDGAME_014(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-ENDGAME-014", candidate, *args, **kwargs)

def recompute_formula_FORM_AFGHAN_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-AFGHAN-001", candidate, *args, **kwargs)

def recompute_formula_FORM_CADRE_002(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-CADRE-002", candidate, *args, **kwargs)

def recompute_formula_FORM_CADRE_003(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-CADRE-003", candidate, *args, **kwargs)

def recompute_formula_FORM_EASTEUROPE_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-EASTEUROPE-001", candidate, *args, **kwargs)

def recompute_formula_FORM_EXTERNAL_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-EXTERNAL-001", candidate, *args, **kwargs)

def recompute_formula_FORM_EXTERNAL_002(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-EXTERNAL-002", candidate, *args, **kwargs)

def recompute_formula_FORM_FACTION_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FACTION-001", candidate, *args, **kwargs)

def recompute_formula_FORM_POLICY_LAG_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-POLICY-LAG-001", candidate, *args, **kwargs)

def recompute_formula_FORM_REPORTING_DISTORTION_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPORTING-DISTORTION-001", candidate, *args, **kwargs)

def recompute_formula_FORM_POLICY_SPLIT_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-POLICY-SPLIT-001", candidate, *args, **kwargs)

def recompute_formula_FORM_SILENT_OPP_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SILENT-OPP-001", candidate, *args, **kwargs)

def recompute_formula_FORM_PROC_RECON_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-PROC-RECON-001", candidate, *args, **kwargs)

def recompute_formula_FORM_SHORTAGE_ECON_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SHORTAGE-ECON-001", candidate, *args, **kwargs)

def recompute_formula_FORM_FACTION_002(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FACTION-002", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_005(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-005", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_006(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-006", candidate, *args, **kwargs)

def recompute_formula_FORM_FISCAL_007(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-FISCAL-007", candidate, *args, **kwargs)

def recompute_formula_FORM_MECHANISM_AUDIT_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-MECHANISM-AUDIT-001", candidate, *args, **kwargs)

def recompute_formula_FORM_MOBILIZATION_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-MOBILIZATION-001", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_002(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-002", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_003(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-003", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_004(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-004", candidate, *args, **kwargs)

def recompute_formula_FORM_REPUBLIC_005(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-REPUBLIC-005", candidate, *args, **kwargs)

def recompute_formula_FORM_SECURITY_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SECURITY-001", candidate, *args, **kwargs)

def recompute_formula_FORM_STRIKE_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-STRIKE-001", candidate, *args, **kwargs)

def recompute_formula_FORM_SUMMARY_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-SUMMARY-001", candidate, *args, **kwargs)

def recompute_formula_FORM_CROSS_SYSTEM_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-CROSS-SYSTEM-001", candidate, *args, **kwargs)

def recompute_formula_FORM_AUTHORITY_LOCUS_001(self, candidate=None, *args, **kwargs):
    return _call_formula_runtime(self, "FORM-AUTHORITY-LOCUS-001", candidate, *args, **kwargs)

FORMULA_RUNTIME_METHODS = {
    "recompute_formula_FORM_UNION_001": recompute_formula_FORM_UNION_001,
    "recompute_formula_FORM_FISCAL_001": recompute_formula_FORM_FISCAL_001,
    "recompute_formula_FORM_FISCAL_002": recompute_formula_FORM_FISCAL_002,
    "recompute_formula_FORM_FISCAL_003": recompute_formula_FORM_FISCAL_003,
    "recompute_formula_FORM_WEST_001": recompute_formula_FORM_WEST_001,
    "recompute_formula_FORM_FISCAL_004": recompute_formula_FORM_FISCAL_004,
    "recompute_formula_FORM_NONLINEAR_001": recompute_formula_FORM_NONLINEAR_001,
    "recompute_formula_FORM_DIRECTIVE_SEM_001": recompute_formula_FORM_DIRECTIVE_SEM_001,
    "recompute_formula_FORM_ACTOR_001": recompute_formula_FORM_ACTOR_001,
    "recompute_formula_FORM_POLITBURO_001": recompute_formula_FORM_POLITBURO_001,
    "recompute_formula_FORM_POLITBURO_MEETING_001": recompute_formula_FORM_POLITBURO_MEETING_001,
    "recompute_formula_FORM_PRE_POLITBURO_CONSULT_001": recompute_formula_FORM_PRE_POLITBURO_CONSULT_001,
    "recompute_formula_FORM_REPUBLIC_001": recompute_formula_FORM_REPUBLIC_001,
    "recompute_formula_FORM_MILITARY_001": recompute_formula_FORM_MILITARY_001,
    "recompute_formula_FORM_COMPLEXITY_001": recompute_formula_FORM_COMPLEXITY_001,
    "recompute_formula_FORM_CADRE_001": recompute_formula_FORM_CADRE_001,
    "recompute_formula_FORM_ENDGAME_001": recompute_formula_FORM_ENDGAME_001,
    "recompute_formula_FORM_POLITBURO_002": recompute_formula_FORM_POLITBURO_002,
    "recompute_formula_FORM_POLITBURO_003": recompute_formula_FORM_POLITBURO_003,
    "recompute_formula_FORM_POLITBURO_004": recompute_formula_FORM_POLITBURO_004,
    "recompute_formula_FORM_POLITBURO_005": recompute_formula_FORM_POLITBURO_005,
    "recompute_formula_FORM_POLITBURO_006": recompute_formula_FORM_POLITBURO_006,
    "recompute_formula_FORM_POLITBURO_007": recompute_formula_FORM_POLITBURO_007,
    "recompute_formula_FORM_POLITBURO_008": recompute_formula_FORM_POLITBURO_008,
    "recompute_formula_FORM_POLITBURO_009": recompute_formula_FORM_POLITBURO_009,
    "recompute_formula_FORM_POLITBURO_010": recompute_formula_FORM_POLITBURO_010,
    "recompute_formula_FORM_POLITBURO_011": recompute_formula_FORM_POLITBURO_011,
    "recompute_formula_FORM_POLITBURO_012": recompute_formula_FORM_POLITBURO_012,
    "recompute_formula_FORM_POLITBURO_013": recompute_formula_FORM_POLITBURO_013,
    "recompute_formula_FORM_CADRE_004": recompute_formula_FORM_CADRE_004,
    "recompute_formula_FORM_CADRE_005": recompute_formula_FORM_CADRE_005,
    "recompute_formula_FORM_CADRE_006": recompute_formula_FORM_CADRE_006,
    "recompute_formula_FORM_CADRE_007": recompute_formula_FORM_CADRE_007,
    "recompute_formula_FORM_CADRE_008": recompute_formula_FORM_CADRE_008,
    "recompute_formula_FORM_CADRE_009": recompute_formula_FORM_CADRE_009,
    "recompute_formula_FORM_CADRE_010": recompute_formula_FORM_CADRE_010,
    "recompute_formula_FORM_CADRE_011": recompute_formula_FORM_CADRE_011,
    "recompute_formula_FORM_CADRE_012": recompute_formula_FORM_CADRE_012,
    "recompute_formula_FORM_CADRE_013": recompute_formula_FORM_CADRE_013,
    "recompute_formula_FORM_CADRE_014": recompute_formula_FORM_CADRE_014,
    "recompute_formula_FORM_CADRE_015": recompute_formula_FORM_CADRE_015,
    "recompute_formula_FORM_CADRE_016": recompute_formula_FORM_CADRE_016,
    "recompute_formula_FORM_STATE_ORG_001": recompute_formula_FORM_STATE_ORG_001,
    "recompute_formula_FORM_STATE_ORG_002": recompute_formula_FORM_STATE_ORG_002,
    "recompute_formula_FORM_STATE_ORG_003": recompute_formula_FORM_STATE_ORG_003,
    "recompute_formula_FORM_STATE_ORG_004": recompute_formula_FORM_STATE_ORG_004,
    "recompute_formula_FORM_STATE_ORG_005": recompute_formula_FORM_STATE_ORG_005,
    "recompute_formula_FORM_STATE_ORG_006": recompute_formula_FORM_STATE_ORG_006,
    "recompute_formula_FORM_STATE_ORG_007": recompute_formula_FORM_STATE_ORG_007,
    "recompute_formula_FORM_STATE_ORG_008": recompute_formula_FORM_STATE_ORG_008,
    "recompute_formula_FORM_STATE_ORG_009": recompute_formula_FORM_STATE_ORG_009,
    "recompute_formula_FORM_STATE_ORG_010": recompute_formula_FORM_STATE_ORG_010,
    "recompute_formula_FORM_STATE_ORG_011": recompute_formula_FORM_STATE_ORG_011,
    "recompute_formula_FORM_FISCAL_008": recompute_formula_FORM_FISCAL_008,
    "recompute_formula_FORM_FISCAL_009": recompute_formula_FORM_FISCAL_009,
    "recompute_formula_FORM_FISCAL_010": recompute_formula_FORM_FISCAL_010,
    "recompute_formula_FORM_FISCAL_011": recompute_formula_FORM_FISCAL_011,
    "recompute_formula_FORM_FISCAL_012": recompute_formula_FORM_FISCAL_012,
    "recompute_formula_FORM_FISCAL_013": recompute_formula_FORM_FISCAL_013,
    "recompute_formula_FORM_FISCAL_014": recompute_formula_FORM_FISCAL_014,
    "recompute_formula_FORM_FISCAL_015": recompute_formula_FORM_FISCAL_015,
    "recompute_formula_FORM_FISCAL_016": recompute_formula_FORM_FISCAL_016,
    "recompute_formula_FORM_FISCAL_017": recompute_formula_FORM_FISCAL_017,
    "recompute_formula_FORM_FISCAL_018": recompute_formula_FORM_FISCAL_018,
    "recompute_formula_FORM_FISCAL_019": recompute_formula_FORM_FISCAL_019,
    "recompute_formula_FORM_FISCAL_020": recompute_formula_FORM_FISCAL_020,
    "recompute_formula_FORM_FISCAL_021": recompute_formula_FORM_FISCAL_021,
    "recompute_formula_FORM_FISCAL_022": recompute_formula_FORM_FISCAL_022,
    "recompute_formula_FORM_FISCAL_023": recompute_formula_FORM_FISCAL_023,
    "recompute_formula_FORM_FISCAL_024": recompute_formula_FORM_FISCAL_024,
    "recompute_formula_FORM_FISCAL_025": recompute_formula_FORM_FISCAL_025,
    "recompute_formula_FORM_SUPPLY_001": recompute_formula_FORM_SUPPLY_001,
    "recompute_formula_FORM_SUPPLY_002": recompute_formula_FORM_SUPPLY_002,
    "recompute_formula_FORM_SUPPLY_003": recompute_formula_FORM_SUPPLY_003,
    "recompute_formula_FORM_SUPPLY_004": recompute_formula_FORM_SUPPLY_004,
    "recompute_formula_FORM_SUPPLY_005": recompute_formula_FORM_SUPPLY_005,
    "recompute_formula_FORM_SUPPLY_006": recompute_formula_FORM_SUPPLY_006,
    "recompute_formula_FORM_SUPPLY_007": recompute_formula_FORM_SUPPLY_007,
    "recompute_formula_FORM_SUPPLY_008": recompute_formula_FORM_SUPPLY_008,
    "recompute_formula_FORM_SUPPLY_009": recompute_formula_FORM_SUPPLY_009,
    "recompute_formula_FORM_SUPPLY_010": recompute_formula_FORM_SUPPLY_010,
    "recompute_formula_FORM_SUPPLY_011": recompute_formula_FORM_SUPPLY_011,
    "recompute_formula_FORM_SUPPLY_012": recompute_formula_FORM_SUPPLY_012,
    "recompute_formula_FORM_REPUBLIC_006": recompute_formula_FORM_REPUBLIC_006,
    "recompute_formula_FORM_REPUBLIC_007": recompute_formula_FORM_REPUBLIC_007,
    "recompute_formula_FORM_REPUBLIC_008": recompute_formula_FORM_REPUBLIC_008,
    "recompute_formula_FORM_REPUBLIC_009": recompute_formula_FORM_REPUBLIC_009,
    "recompute_formula_FORM_REPUBLIC_010": recompute_formula_FORM_REPUBLIC_010,
    "recompute_formula_FORM_REPUBLIC_011": recompute_formula_FORM_REPUBLIC_011,
    "recompute_formula_FORM_REPUBLIC_012": recompute_formula_FORM_REPUBLIC_012,
    "recompute_formula_FORM_REPUBLIC_013": recompute_formula_FORM_REPUBLIC_013,
    "recompute_formula_FORM_REPUBLIC_014": recompute_formula_FORM_REPUBLIC_014,
    "recompute_formula_FORM_REPUBLIC_015": recompute_formula_FORM_REPUBLIC_015,
    "recompute_formula_FORM_REPUBLIC_016": recompute_formula_FORM_REPUBLIC_016,
    "recompute_formula_FORM_REPUBLIC_017": recompute_formula_FORM_REPUBLIC_017,
    "recompute_formula_FORM_REPUBLIC_018": recompute_formula_FORM_REPUBLIC_018,
    "recompute_formula_FORM_REPUBLIC_019": recompute_formula_FORM_REPUBLIC_019,
    "recompute_formula_FORM_REPUBLIC_020": recompute_formula_FORM_REPUBLIC_020,
    "recompute_formula_FORM_REPUBLIC_021": recompute_formula_FORM_REPUBLIC_021,
    "recompute_formula_FORM_REPUBLIC_022": recompute_formula_FORM_REPUBLIC_022,
    "recompute_formula_FORM_MILITARY_002": recompute_formula_FORM_MILITARY_002,
    "recompute_formula_FORM_MILITARY_003": recompute_formula_FORM_MILITARY_003,
    "recompute_formula_FORM_MILITARY_004": recompute_formula_FORM_MILITARY_004,
    "recompute_formula_FORM_MILITARY_005": recompute_formula_FORM_MILITARY_005,
    "recompute_formula_FORM_MILITARY_006": recompute_formula_FORM_MILITARY_006,
    "recompute_formula_FORM_MILITARY_007": recompute_formula_FORM_MILITARY_007,
    "recompute_formula_FORM_MILITARY_008": recompute_formula_FORM_MILITARY_008,
    "recompute_formula_FORM_MILITARY_009": recompute_formula_FORM_MILITARY_009,
    "recompute_formula_FORM_MILITARY_010": recompute_formula_FORM_MILITARY_010,
    "recompute_formula_FORM_MILITARY_011": recompute_formula_FORM_MILITARY_011,
    "recompute_formula_FORM_MILITARY_012": recompute_formula_FORM_MILITARY_012,
    "recompute_formula_FORM_MILITARY_013": recompute_formula_FORM_MILITARY_013,
    "recompute_formula_FORM_SECURITY_002": recompute_formula_FORM_SECURITY_002,
    "recompute_formula_FORM_SECURITY_003": recompute_formula_FORM_SECURITY_003,
    "recompute_formula_FORM_SECURITY_004": recompute_formula_FORM_SECURITY_004,
    "recompute_formula_FORM_SECURITY_005": recompute_formula_FORM_SECURITY_005,
    "recompute_formula_FORM_SECURITY_006": recompute_formula_FORM_SECURITY_006,
    "recompute_formula_FORM_SECURITY_007": recompute_formula_FORM_SECURITY_007,
    "recompute_formula_FORM_SECURITY_008": recompute_formula_FORM_SECURITY_008,
    "recompute_formula_FORM_SECURITY_009": recompute_formula_FORM_SECURITY_009,
    "recompute_formula_FORM_GLASNOST_001": recompute_formula_FORM_GLASNOST_001,
    "recompute_formula_FORM_GLASNOST_002": recompute_formula_FORM_GLASNOST_002,
    "recompute_formula_FORM_GLASNOST_003": recompute_formula_FORM_GLASNOST_003,
    "recompute_formula_FORM_GLASNOST_004": recompute_formula_FORM_GLASNOST_004,
    "recompute_formula_FORM_GLASNOST_005": recompute_formula_FORM_GLASNOST_005,
    "recompute_formula_FORM_GLASNOST_006": recompute_formula_FORM_GLASNOST_006,
    "recompute_formula_FORM_GLASNOST_007": recompute_formula_FORM_GLASNOST_007,
    "recompute_formula_FORM_GLASNOST_008": recompute_formula_FORM_GLASNOST_008,
    "recompute_formula_FORM_GLASNOST_009": recompute_formula_FORM_GLASNOST_009,
    "recompute_formula_FORM_GLASNOST_010": recompute_formula_FORM_GLASNOST_010,
    "recompute_formula_FORM_GLASNOST_011": recompute_formula_FORM_GLASNOST_011,
    "recompute_formula_FORM_WEST_002": recompute_formula_FORM_WEST_002,
    "recompute_formula_FORM_WEST_003": recompute_formula_FORM_WEST_003,
    "recompute_formula_FORM_WEST_004": recompute_formula_FORM_WEST_004,
    "recompute_formula_FORM_WEST_005": recompute_formula_FORM_WEST_005,
    "recompute_formula_FORM_WEST_006": recompute_formula_FORM_WEST_006,
    "recompute_formula_FORM_WEST_007": recompute_formula_FORM_WEST_007,
    "recompute_formula_FORM_WEST_008": recompute_formula_FORM_WEST_008,
    "recompute_formula_FORM_WEST_009": recompute_formula_FORM_WEST_009,
    "recompute_formula_FORM_WEST_010": recompute_formula_FORM_WEST_010,
    "recompute_formula_FORM_WEST_011": recompute_formula_FORM_WEST_011,
    "recompute_formula_FORM_WEST_012": recompute_formula_FORM_WEST_012,
    "recompute_formula_FORM_EASTEUROPE_002": recompute_formula_FORM_EASTEUROPE_002,
    "recompute_formula_FORM_EASTEUROPE_003": recompute_formula_FORM_EASTEUROPE_003,
    "recompute_formula_FORM_EASTEUROPE_004": recompute_formula_FORM_EASTEUROPE_004,
    "recompute_formula_FORM_EASTEUROPE_005": recompute_formula_FORM_EASTEUROPE_005,
    "recompute_formula_FORM_EASTEUROPE_006": recompute_formula_FORM_EASTEUROPE_006,
    "recompute_formula_FORM_EASTEUROPE_007": recompute_formula_FORM_EASTEUROPE_007,
    "recompute_formula_FORM_EASTEUROPE_008": recompute_formula_FORM_EASTEUROPE_008,
    "recompute_formula_FORM_EASTEUROPE_009": recompute_formula_FORM_EASTEUROPE_009,
    "recompute_formula_FORM_EASTEUROPE_010": recompute_formula_FORM_EASTEUROPE_010,
    "recompute_formula_FORM_AFGHAN_002": recompute_formula_FORM_AFGHAN_002,
    "recompute_formula_FORM_AFGHAN_003": recompute_formula_FORM_AFGHAN_003,
    "recompute_formula_FORM_AFGHAN_004": recompute_formula_FORM_AFGHAN_004,
    "recompute_formula_FORM_AFGHAN_005": recompute_formula_FORM_AFGHAN_005,
    "recompute_formula_FORM_AFGHAN_006": recompute_formula_FORM_AFGHAN_006,
    "recompute_formula_FORM_AFGHAN_007": recompute_formula_FORM_AFGHAN_007,
    "recompute_formula_FORM_AFGHAN_008": recompute_formula_FORM_AFGHAN_008,
    "recompute_formula_FORM_AFGHAN_009": recompute_formula_FORM_AFGHAN_009,
    "recompute_formula_FORM_LABOR_001": recompute_formula_FORM_LABOR_001,
    "recompute_formula_FORM_LABOR_002": recompute_formula_FORM_LABOR_002,
    "recompute_formula_FORM_LABOR_003": recompute_formula_FORM_LABOR_003,
    "recompute_formula_FORM_LABOR_004": recompute_formula_FORM_LABOR_004,
    "recompute_formula_FORM_LABOR_005": recompute_formula_FORM_LABOR_005,
    "recompute_formula_FORM_LABOR_006": recompute_formula_FORM_LABOR_006,
    "recompute_formula_FORM_LABOR_007": recompute_formula_FORM_LABOR_007,
    "recompute_formula_FORM_LABOR_008": recompute_formula_FORM_LABOR_008,
    "recompute_formula_FORM_LABOR_009": recompute_formula_FORM_LABOR_009,
    "recompute_formula_FORM_LABOR_010": recompute_formula_FORM_LABOR_010,
    "recompute_formula_FORM_LABOR_011": recompute_formula_FORM_LABOR_011,
    "recompute_formula_FORM_ENDGAME_002": recompute_formula_FORM_ENDGAME_002,
    "recompute_formula_FORM_ENDGAME_003": recompute_formula_FORM_ENDGAME_003,
    "recompute_formula_FORM_ENDGAME_004": recompute_formula_FORM_ENDGAME_004,
    "recompute_formula_FORM_ENDGAME_005": recompute_formula_FORM_ENDGAME_005,
    "recompute_formula_FORM_ENDGAME_006": recompute_formula_FORM_ENDGAME_006,
    "recompute_formula_FORM_ENDGAME_007": recompute_formula_FORM_ENDGAME_007,
    "recompute_formula_FORM_ENDGAME_008": recompute_formula_FORM_ENDGAME_008,
    "recompute_formula_FORM_ENDGAME_009": recompute_formula_FORM_ENDGAME_009,
    "recompute_formula_FORM_ENDGAME_010": recompute_formula_FORM_ENDGAME_010,
    "recompute_formula_FORM_ENDGAME_011": recompute_formula_FORM_ENDGAME_011,
    "recompute_formula_FORM_ENDGAME_012": recompute_formula_FORM_ENDGAME_012,
    "recompute_formula_FORM_ENDGAME_013": recompute_formula_FORM_ENDGAME_013,
    "recompute_formula_FORM_ENDGAME_014": recompute_formula_FORM_ENDGAME_014,
    "recompute_formula_FORM_AFGHAN_001": recompute_formula_FORM_AFGHAN_001,
    "recompute_formula_FORM_CADRE_002": recompute_formula_FORM_CADRE_002,
    "recompute_formula_FORM_CADRE_003": recompute_formula_FORM_CADRE_003,
    "recompute_formula_FORM_EASTEUROPE_001": recompute_formula_FORM_EASTEUROPE_001,
    "recompute_formula_FORM_EXTERNAL_001": recompute_formula_FORM_EXTERNAL_001,
    "recompute_formula_FORM_EXTERNAL_002": recompute_formula_FORM_EXTERNAL_002,
    "recompute_formula_FORM_FACTION_001": recompute_formula_FORM_FACTION_001,
    "recompute_formula_FORM_POLICY_LAG_001": recompute_formula_FORM_POLICY_LAG_001,
    "recompute_formula_FORM_REPORTING_DISTORTION_001": recompute_formula_FORM_REPORTING_DISTORTION_001,
    "recompute_formula_FORM_POLICY_SPLIT_001": recompute_formula_FORM_POLICY_SPLIT_001,
    "recompute_formula_FORM_SILENT_OPP_001": recompute_formula_FORM_SILENT_OPP_001,
    "recompute_formula_FORM_PROC_RECON_001": recompute_formula_FORM_PROC_RECON_001,
    "recompute_formula_FORM_SHORTAGE_ECON_001": recompute_formula_FORM_SHORTAGE_ECON_001,
    "recompute_formula_FORM_FACTION_002": recompute_formula_FORM_FACTION_002,
    "recompute_formula_FORM_FISCAL_005": recompute_formula_FORM_FISCAL_005,
    "recompute_formula_FORM_FISCAL_006": recompute_formula_FORM_FISCAL_006,
    "recompute_formula_FORM_FISCAL_007": recompute_formula_FORM_FISCAL_007,
    "recompute_formula_FORM_MECHANISM_AUDIT_001": recompute_formula_FORM_MECHANISM_AUDIT_001,
    "recompute_formula_FORM_MOBILIZATION_001": recompute_formula_FORM_MOBILIZATION_001,
    "recompute_formula_FORM_REPUBLIC_002": recompute_formula_FORM_REPUBLIC_002,
    "recompute_formula_FORM_REPUBLIC_003": recompute_formula_FORM_REPUBLIC_003,
    "recompute_formula_FORM_REPUBLIC_004": recompute_formula_FORM_REPUBLIC_004,
    "recompute_formula_FORM_REPUBLIC_005": recompute_formula_FORM_REPUBLIC_005,
    "recompute_formula_FORM_SECURITY_001": recompute_formula_FORM_SECURITY_001,
    "recompute_formula_FORM_STRIKE_001": recompute_formula_FORM_STRIKE_001,
    "recompute_formula_FORM_SUMMARY_001": recompute_formula_FORM_SUMMARY_001,
    "recompute_formula_FORM_CROSS_SYSTEM_001": recompute_formula_FORM_CROSS_SYSTEM_001,
    "recompute_formula_FORM_AUTHORITY_LOCUS_001": recompute_formula_FORM_AUTHORITY_LOCUS_001,
}

FORMULA_RUNTIME_METHOD_BY_ID = {
    "FORM-UNION-001": "recompute_formula_FORM_UNION_001",
    "FORM-FISCAL-001": "recompute_formula_FORM_FISCAL_001",
    "FORM-FISCAL-002": "recompute_formula_FORM_FISCAL_002",
    "FORM-FISCAL-003": "recompute_formula_FORM_FISCAL_003",
    "FORM-WEST-001": "recompute_formula_FORM_WEST_001",
    "FORM-FISCAL-004": "recompute_formula_FORM_FISCAL_004",
    "FORM-NONLINEAR-001": "recompute_formula_FORM_NONLINEAR_001",
    "FORM-DIRECTIVE-SEM-001": "recompute_formula_FORM_DIRECTIVE_SEM_001",
    "FORM-ACTOR-001": "recompute_formula_FORM_ACTOR_001",
    "FORM-POLITBURO-001": "recompute_formula_FORM_POLITBURO_001",
    "FORM-POLITBURO-MEETING-001": "recompute_formula_FORM_POLITBURO_MEETING_001",
    "FORM-PRE-POLITBURO-CONSULT-001": "recompute_formula_FORM_PRE_POLITBURO_CONSULT_001",
    "FORM-REPUBLIC-001": "recompute_formula_FORM_REPUBLIC_001",
    "FORM-MILITARY-001": "recompute_formula_FORM_MILITARY_001",
    "FORM-COMPLEXITY-001": "recompute_formula_FORM_COMPLEXITY_001",
    "FORM-CADRE-001": "recompute_formula_FORM_CADRE_001",
    "FORM-ENDGAME-001": "recompute_formula_FORM_ENDGAME_001",
    "FORM-POLITBURO-002": "recompute_formula_FORM_POLITBURO_002",
    "FORM-POLITBURO-003": "recompute_formula_FORM_POLITBURO_003",
    "FORM-POLITBURO-004": "recompute_formula_FORM_POLITBURO_004",
    "FORM-POLITBURO-005": "recompute_formula_FORM_POLITBURO_005",
    "FORM-POLITBURO-006": "recompute_formula_FORM_POLITBURO_006",
    "FORM-POLITBURO-007": "recompute_formula_FORM_POLITBURO_007",
    "FORM-POLITBURO-008": "recompute_formula_FORM_POLITBURO_008",
    "FORM-POLITBURO-009": "recompute_formula_FORM_POLITBURO_009",
    "FORM-POLITBURO-010": "recompute_formula_FORM_POLITBURO_010",
    "FORM-POLITBURO-011": "recompute_formula_FORM_POLITBURO_011",
    "FORM-POLITBURO-012": "recompute_formula_FORM_POLITBURO_012",
    "FORM-POLITBURO-013": "recompute_formula_FORM_POLITBURO_013",
    "FORM-CADRE-004": "recompute_formula_FORM_CADRE_004",
    "FORM-CADRE-005": "recompute_formula_FORM_CADRE_005",
    "FORM-CADRE-006": "recompute_formula_FORM_CADRE_006",
    "FORM-CADRE-007": "recompute_formula_FORM_CADRE_007",
    "FORM-CADRE-008": "recompute_formula_FORM_CADRE_008",
    "FORM-CADRE-009": "recompute_formula_FORM_CADRE_009",
    "FORM-CADRE-010": "recompute_formula_FORM_CADRE_010",
    "FORM-CADRE-011": "recompute_formula_FORM_CADRE_011",
    "FORM-CADRE-012": "recompute_formula_FORM_CADRE_012",
    "FORM-CADRE-013": "recompute_formula_FORM_CADRE_013",
    "FORM-CADRE-014": "recompute_formula_FORM_CADRE_014",
    "FORM-CADRE-015": "recompute_formula_FORM_CADRE_015",
    "FORM-CADRE-016": "recompute_formula_FORM_CADRE_016",
    "FORM-STATE-ORG-001": "recompute_formula_FORM_STATE_ORG_001",
    "FORM-STATE-ORG-002": "recompute_formula_FORM_STATE_ORG_002",
    "FORM-STATE-ORG-003": "recompute_formula_FORM_STATE_ORG_003",
    "FORM-STATE-ORG-004": "recompute_formula_FORM_STATE_ORG_004",
    "FORM-STATE-ORG-005": "recompute_formula_FORM_STATE_ORG_005",
    "FORM-STATE-ORG-006": "recompute_formula_FORM_STATE_ORG_006",
    "FORM-STATE-ORG-007": "recompute_formula_FORM_STATE_ORG_007",
    "FORM-STATE-ORG-008": "recompute_formula_FORM_STATE_ORG_008",
    "FORM-STATE-ORG-009": "recompute_formula_FORM_STATE_ORG_009",
    "FORM-STATE-ORG-010": "recompute_formula_FORM_STATE_ORG_010",
    "FORM-STATE-ORG-011": "recompute_formula_FORM_STATE_ORG_011",
    "FORM-FISCAL-008": "recompute_formula_FORM_FISCAL_008",
    "FORM-FISCAL-009": "recompute_formula_FORM_FISCAL_009",
    "FORM-FISCAL-010": "recompute_formula_FORM_FISCAL_010",
    "FORM-FISCAL-011": "recompute_formula_FORM_FISCAL_011",
    "FORM-FISCAL-012": "recompute_formula_FORM_FISCAL_012",
    "FORM-FISCAL-013": "recompute_formula_FORM_FISCAL_013",
    "FORM-FISCAL-014": "recompute_formula_FORM_FISCAL_014",
    "FORM-FISCAL-015": "recompute_formula_FORM_FISCAL_015",
    "FORM-FISCAL-016": "recompute_formula_FORM_FISCAL_016",
    "FORM-FISCAL-017": "recompute_formula_FORM_FISCAL_017",
    "FORM-FISCAL-018": "recompute_formula_FORM_FISCAL_018",
    "FORM-FISCAL-019": "recompute_formula_FORM_FISCAL_019",
    "FORM-FISCAL-020": "recompute_formula_FORM_FISCAL_020",
    "FORM-FISCAL-021": "recompute_formula_FORM_FISCAL_021",
    "FORM-FISCAL-022": "recompute_formula_FORM_FISCAL_022",
    "FORM-FISCAL-023": "recompute_formula_FORM_FISCAL_023",
    "FORM-FISCAL-024": "recompute_formula_FORM_FISCAL_024",
    "FORM-FISCAL-025": "recompute_formula_FORM_FISCAL_025",
    "FORM-SUPPLY-001": "recompute_formula_FORM_SUPPLY_001",
    "FORM-SUPPLY-002": "recompute_formula_FORM_SUPPLY_002",
    "FORM-SUPPLY-003": "recompute_formula_FORM_SUPPLY_003",
    "FORM-SUPPLY-004": "recompute_formula_FORM_SUPPLY_004",
    "FORM-SUPPLY-005": "recompute_formula_FORM_SUPPLY_005",
    "FORM-SUPPLY-006": "recompute_formula_FORM_SUPPLY_006",
    "FORM-SUPPLY-007": "recompute_formula_FORM_SUPPLY_007",
    "FORM-SUPPLY-008": "recompute_formula_FORM_SUPPLY_008",
    "FORM-SUPPLY-009": "recompute_formula_FORM_SUPPLY_009",
    "FORM-SUPPLY-010": "recompute_formula_FORM_SUPPLY_010",
    "FORM-SUPPLY-011": "recompute_formula_FORM_SUPPLY_011",
    "FORM-SUPPLY-012": "recompute_formula_FORM_SUPPLY_012",
    "FORM-REPUBLIC-006": "recompute_formula_FORM_REPUBLIC_006",
    "FORM-REPUBLIC-007": "recompute_formula_FORM_REPUBLIC_007",
    "FORM-REPUBLIC-008": "recompute_formula_FORM_REPUBLIC_008",
    "FORM-REPUBLIC-009": "recompute_formula_FORM_REPUBLIC_009",
    "FORM-REPUBLIC-010": "recompute_formula_FORM_REPUBLIC_010",
    "FORM-REPUBLIC-011": "recompute_formula_FORM_REPUBLIC_011",
    "FORM-REPUBLIC-012": "recompute_formula_FORM_REPUBLIC_012",
    "FORM-REPUBLIC-013": "recompute_formula_FORM_REPUBLIC_013",
    "FORM-REPUBLIC-014": "recompute_formula_FORM_REPUBLIC_014",
    "FORM-REPUBLIC-015": "recompute_formula_FORM_REPUBLIC_015",
    "FORM-REPUBLIC-016": "recompute_formula_FORM_REPUBLIC_016",
    "FORM-REPUBLIC-017": "recompute_formula_FORM_REPUBLIC_017",
    "FORM-REPUBLIC-018": "recompute_formula_FORM_REPUBLIC_018",
    "FORM-REPUBLIC-019": "recompute_formula_FORM_REPUBLIC_019",
    "FORM-REPUBLIC-020": "recompute_formula_FORM_REPUBLIC_020",
    "FORM-REPUBLIC-021": "recompute_formula_FORM_REPUBLIC_021",
    "FORM-REPUBLIC-022": "recompute_formula_FORM_REPUBLIC_022",
    "FORM-MILITARY-002": "recompute_formula_FORM_MILITARY_002",
    "FORM-MILITARY-003": "recompute_formula_FORM_MILITARY_003",
    "FORM-MILITARY-004": "recompute_formula_FORM_MILITARY_004",
    "FORM-MILITARY-005": "recompute_formula_FORM_MILITARY_005",
    "FORM-MILITARY-006": "recompute_formula_FORM_MILITARY_006",
    "FORM-MILITARY-007": "recompute_formula_FORM_MILITARY_007",
    "FORM-MILITARY-008": "recompute_formula_FORM_MILITARY_008",
    "FORM-MILITARY-009": "recompute_formula_FORM_MILITARY_009",
    "FORM-MILITARY-010": "recompute_formula_FORM_MILITARY_010",
    "FORM-MILITARY-011": "recompute_formula_FORM_MILITARY_011",
    "FORM-MILITARY-012": "recompute_formula_FORM_MILITARY_012",
    "FORM-MILITARY-013": "recompute_formula_FORM_MILITARY_013",
    "FORM-SECURITY-002": "recompute_formula_FORM_SECURITY_002",
    "FORM-SECURITY-003": "recompute_formula_FORM_SECURITY_003",
    "FORM-SECURITY-004": "recompute_formula_FORM_SECURITY_004",
    "FORM-SECURITY-005": "recompute_formula_FORM_SECURITY_005",
    "FORM-SECURITY-006": "recompute_formula_FORM_SECURITY_006",
    "FORM-SECURITY-007": "recompute_formula_FORM_SECURITY_007",
    "FORM-SECURITY-008": "recompute_formula_FORM_SECURITY_008",
    "FORM-SECURITY-009": "recompute_formula_FORM_SECURITY_009",
    "FORM-GLASNOST-001": "recompute_formula_FORM_GLASNOST_001",
    "FORM-GLASNOST-002": "recompute_formula_FORM_GLASNOST_002",
    "FORM-GLASNOST-003": "recompute_formula_FORM_GLASNOST_003",
    "FORM-GLASNOST-004": "recompute_formula_FORM_GLASNOST_004",
    "FORM-GLASNOST-005": "recompute_formula_FORM_GLASNOST_005",
    "FORM-GLASNOST-006": "recompute_formula_FORM_GLASNOST_006",
    "FORM-GLASNOST-007": "recompute_formula_FORM_GLASNOST_007",
    "FORM-GLASNOST-008": "recompute_formula_FORM_GLASNOST_008",
    "FORM-GLASNOST-009": "recompute_formula_FORM_GLASNOST_009",
    "FORM-GLASNOST-010": "recompute_formula_FORM_GLASNOST_010",
    "FORM-GLASNOST-011": "recompute_formula_FORM_GLASNOST_011",
    "FORM-WEST-002": "recompute_formula_FORM_WEST_002",
    "FORM-WEST-003": "recompute_formula_FORM_WEST_003",
    "FORM-WEST-004": "recompute_formula_FORM_WEST_004",
    "FORM-WEST-005": "recompute_formula_FORM_WEST_005",
    "FORM-WEST-006": "recompute_formula_FORM_WEST_006",
    "FORM-WEST-007": "recompute_formula_FORM_WEST_007",
    "FORM-WEST-008": "recompute_formula_FORM_WEST_008",
    "FORM-WEST-009": "recompute_formula_FORM_WEST_009",
    "FORM-WEST-010": "recompute_formula_FORM_WEST_010",
    "FORM-WEST-011": "recompute_formula_FORM_WEST_011",
    "FORM-WEST-012": "recompute_formula_FORM_WEST_012",
    "FORM-EASTEUROPE-002": "recompute_formula_FORM_EASTEUROPE_002",
    "FORM-EASTEUROPE-003": "recompute_formula_FORM_EASTEUROPE_003",
    "FORM-EASTEUROPE-004": "recompute_formula_FORM_EASTEUROPE_004",
    "FORM-EASTEUROPE-005": "recompute_formula_FORM_EASTEUROPE_005",
    "FORM-EASTEUROPE-006": "recompute_formula_FORM_EASTEUROPE_006",
    "FORM-EASTEUROPE-007": "recompute_formula_FORM_EASTEUROPE_007",
    "FORM-EASTEUROPE-008": "recompute_formula_FORM_EASTEUROPE_008",
    "FORM-EASTEUROPE-009": "recompute_formula_FORM_EASTEUROPE_009",
    "FORM-EASTEUROPE-010": "recompute_formula_FORM_EASTEUROPE_010",
    "FORM-AFGHAN-002": "recompute_formula_FORM_AFGHAN_002",
    "FORM-AFGHAN-003": "recompute_formula_FORM_AFGHAN_003",
    "FORM-AFGHAN-004": "recompute_formula_FORM_AFGHAN_004",
    "FORM-AFGHAN-005": "recompute_formula_FORM_AFGHAN_005",
    "FORM-AFGHAN-006": "recompute_formula_FORM_AFGHAN_006",
    "FORM-AFGHAN-007": "recompute_formula_FORM_AFGHAN_007",
    "FORM-AFGHAN-008": "recompute_formula_FORM_AFGHAN_008",
    "FORM-AFGHAN-009": "recompute_formula_FORM_AFGHAN_009",
    "FORM-LABOR-001": "recompute_formula_FORM_LABOR_001",
    "FORM-LABOR-002": "recompute_formula_FORM_LABOR_002",
    "FORM-LABOR-003": "recompute_formula_FORM_LABOR_003",
    "FORM-LABOR-004": "recompute_formula_FORM_LABOR_004",
    "FORM-LABOR-005": "recompute_formula_FORM_LABOR_005",
    "FORM-LABOR-006": "recompute_formula_FORM_LABOR_006",
    "FORM-LABOR-007": "recompute_formula_FORM_LABOR_007",
    "FORM-LABOR-008": "recompute_formula_FORM_LABOR_008",
    "FORM-LABOR-009": "recompute_formula_FORM_LABOR_009",
    "FORM-LABOR-010": "recompute_formula_FORM_LABOR_010",
    "FORM-LABOR-011": "recompute_formula_FORM_LABOR_011",
    "FORM-ENDGAME-002": "recompute_formula_FORM_ENDGAME_002",
    "FORM-ENDGAME-003": "recompute_formula_FORM_ENDGAME_003",
    "FORM-ENDGAME-004": "recompute_formula_FORM_ENDGAME_004",
    "FORM-ENDGAME-005": "recompute_formula_FORM_ENDGAME_005",
    "FORM-ENDGAME-006": "recompute_formula_FORM_ENDGAME_006",
    "FORM-ENDGAME-007": "recompute_formula_FORM_ENDGAME_007",
    "FORM-ENDGAME-008": "recompute_formula_FORM_ENDGAME_008",
    "FORM-ENDGAME-009": "recompute_formula_FORM_ENDGAME_009",
    "FORM-ENDGAME-010": "recompute_formula_FORM_ENDGAME_010",
    "FORM-ENDGAME-011": "recompute_formula_FORM_ENDGAME_011",
    "FORM-ENDGAME-012": "recompute_formula_FORM_ENDGAME_012",
    "FORM-ENDGAME-013": "recompute_formula_FORM_ENDGAME_013",
    "FORM-ENDGAME-014": "recompute_formula_FORM_ENDGAME_014",
    "FORM-AFGHAN-001": "recompute_formula_FORM_AFGHAN_001",
    "FORM-CADRE-002": "recompute_formula_FORM_CADRE_002",
    "FORM-CADRE-003": "recompute_formula_FORM_CADRE_003",
    "FORM-EASTEUROPE-001": "recompute_formula_FORM_EASTEUROPE_001",
    "FORM-EXTERNAL-001": "recompute_formula_FORM_EXTERNAL_001",
    "FORM-EXTERNAL-002": "recompute_formula_FORM_EXTERNAL_002",
    "FORM-FACTION-001": "recompute_formula_FORM_FACTION_001",
    "FORM-POLICY-LAG-001": "recompute_formula_FORM_POLICY_LAG_001",
    "FORM-REPORTING-DISTORTION-001": "recompute_formula_FORM_REPORTING_DISTORTION_001",
    "FORM-POLICY-SPLIT-001": "recompute_formula_FORM_POLICY_SPLIT_001",
    "FORM-SILENT-OPP-001": "recompute_formula_FORM_SILENT_OPP_001",
    "FORM-PROC-RECON-001": "recompute_formula_FORM_PROC_RECON_001",
    "FORM-SHORTAGE-ECON-001": "recompute_formula_FORM_SHORTAGE_ECON_001",
    "FORM-FACTION-002": "recompute_formula_FORM_FACTION_002",
    "FORM-FISCAL-005": "recompute_formula_FORM_FISCAL_005",
    "FORM-FISCAL-006": "recompute_formula_FORM_FISCAL_006",
    "FORM-FISCAL-007": "recompute_formula_FORM_FISCAL_007",
    "FORM-MECHANISM-AUDIT-001": "recompute_formula_FORM_MECHANISM_AUDIT_001",
    "FORM-MOBILIZATION-001": "recompute_formula_FORM_MOBILIZATION_001",
    "FORM-REPUBLIC-002": "recompute_formula_FORM_REPUBLIC_002",
    "FORM-REPUBLIC-003": "recompute_formula_FORM_REPUBLIC_003",
    "FORM-REPUBLIC-004": "recompute_formula_FORM_REPUBLIC_004",
    "FORM-REPUBLIC-005": "recompute_formula_FORM_REPUBLIC_005",
    "FORM-SECURITY-001": "recompute_formula_FORM_SECURITY_001",
    "FORM-STRIKE-001": "recompute_formula_FORM_STRIKE_001",
    "FORM-SUMMARY-001": "recompute_formula_FORM_SUMMARY_001",
    "FORM-CROSS-SYSTEM-001": "recompute_formula_FORM_CROSS_SYSTEM_001",
    "FORM-AUTHORITY-LOCUS-001": "recompute_formula_FORM_AUTHORITY_LOCUS_001",
}

def install_formula_runtime_methods(validation_engine_cls, dispatcher):
    global _FORMULA_RUNTIME_DISPATCHER
    _FORMULA_RUNTIME_DISPATCHER = dispatcher
    for name, method in FORMULA_RUNTIME_METHODS.items():
        setattr(validation_engine_cls, name, method)
    return dict(FORMULA_RUNTIME_METHODS)
