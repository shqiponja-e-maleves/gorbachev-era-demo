"""Deterministic mechanism-extension catalog and audit helpers.

This module is deliberately local and structural: it registers domains,
mechanism clusters, positive/negative arms, cross-domain edges, evidence
routing, and replay hooks. It does not generate numeric flows and does not
authorize exact settlement for unregistered indicators.
"""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from pathlib import Path


APP_ROOT = Path(__file__).resolve().parents[1]


UNION_INDICES = {
    "全党团结",
    "总书记权威",
    "机关执行率",
    "财政压力",
    "供应稳定",
    "企业执行力",
    "群众支持",
    "保守派压力",
    "共和国离心风险",
    "军队服从",
    "公开性压力",
    "国际环境",
    "危机热度",
}

CATALOG_PHASES = ("Phase A", "Phase B", "Phase C", "Phase D", "Phase E", "Phase F")
ADMISSIBLE_STATUSES = {"draft", "safe_draft", "auto_validated", "approved", "rejected"}
FORBIDDEN_LLM_OUTPUTS = {
    "MonthlyCandidateJSON",
    "numeric_flows",
    "index_delta_record",
    "hard_state",
    "hidden_backend",
    "committed_state",
    "old_value",
    "new_value",
    "delta",
    "validation_result",
}

CYCLE_RESOLUTION_ORDER = (
    "hard_resource",
    "legal_procedure",
    "military_logistics",
    "fiscal_budget",
    "social_feedback",
    "media_propagation",
    "residual_effect",
)

SETTLEMENT_GATE_CHAIN = (
    "MechanismValidator",
    "RuleRegistryGate",
    "IndicatorRegistryGate",
    "ConservationGate",
    "EngineFlowBuilder",
    "RuntimeAuditPacket",
)

LOCAL_SOURCE_MATERIAL_REGISTRY = [
    {"source_id": "LOCKED-SCRIPT-DOCX", "path": "scripts/长期剧情推演游戏_历史关系分级闭环八十三轮修订版.docx", "source_kind": "locked_script", "settlement_role": "rule_and_formula_basis"},
    {"source_id": "SOURCE-BOUNDARY-POLICY", "path": "scripts/structured/source_boundary_policy.json", "source_kind": "boundary_policy", "settlement_role": "source_boundary_gate"},
    {"source_id": "MECHANISM-SOURCE-INDEX", "path": "scripts/structured/mechanism_source_index.json", "source_kind": "mechanism_index", "settlement_role": "mechanism_basis"},
    {"source_id": "ECONOMIC-STAT-SOURCE-INDEX", "path": "scripts/structured/economic_stat_source_index.json", "source_kind": "economic_index", "settlement_role": "economic_baseline_basis"},
    {"source_id": "CADRE-SOURCE-INDEX", "path": "scripts/structured/cadre_source_index.json", "source_kind": "cadre_index", "settlement_role": "personnel_and_institution_basis"},
    {"source_id": "MONTHLY-EVENT-CALENDAR", "path": "scripts/structured/monthly_event_calendar.json", "source_kind": "event_calendar", "settlement_role": "historical_pressure_source"},
    {"source_id": "SUPPLEMENTAL-OPERATION-MANIFEST", "path": "scripts/structured/supplemental_operation_sources/manifest.json", "source_kind": "supplemental_operation_manifest", "settlement_role": "operation_material_basis"},
    {"source_id": "SUPPLEMENTAL-MECHANISM-MATRIX", "path": "scripts/structured/supplemental_operation_sources/mechanism_expansion_matrix.json", "source_kind": "supplemental_mechanism_matrix", "settlement_role": "operation_mechanism_candidate_basis"},
    {"source_id": "FORMULA-REGISTRY", "path": "scripts/structured/formula_registry.json", "source_kind": "formula_registry", "settlement_role": "formula_gate"},
    {"source_id": "RULE-TABLE", "path": "scripts/structured/rule_table.json", "source_kind": "rule_registry", "settlement_role": "rule_gate"},
    {"source_id": "MECHANISM-SRC-PLAN-ECONOMY", "path": "scripts/mechanism_sources/1980-1991苏联计划经济运行机制说明.docx", "source_kind": "mechanism_source_docx", "settlement_role": "planned_economy_mechanism_basis"},
    {"source_id": "MECHANISM-SRC-CC-FACTIONS", "path": "scripts/mechanism_sources/1985-1991苏共中央与全苏中央机关派系斗争机制研究.docx", "source_kind": "mechanism_source_docx", "settlement_role": "central_organs_faction_basis"},
    {"source_id": "MECHANISM-SRC-POLITBURO-FACTIONS", "path": "scripts/mechanism_sources/1985-1991苏共中央政治局权力斗争与派系机制研究.docx", "source_kind": "mechanism_source_docx", "settlement_role": "politburo_faction_basis"},
    {"source_id": "EVENT-CHRONOLOGY-1000", "path": "scripts/event_sources/1985-1992苏联全联盟影响事件1000条年表_俄语开放资料检索版.docx", "source_kind": "event_source_docx", "settlement_role": "pressure_source_calendar_basis"},
    {"source_id": "ECONOMIC-BASELINE-VALUES", "path": "scripts/structured/economic_baseline_values.json", "source_kind": "economic_baseline", "settlement_role": "baseline_value_basis"},
    {"source_id": "REPUBLIC-ECONOMIC-BASELINE", "path": "scripts/structured/republic_economic_baseline_1985.json", "source_kind": "republic_baseline", "settlement_role": "republic_economic_basis"},
    {"source_id": "FACTION-ACTOR-MATRIX", "path": "scripts/structured/faction_actor_matrix.json", "source_kind": "actor_matrix", "settlement_role": "political_actor_basis"},
    {"source_id": "OPERATION-CHERNYAEV-POLITBURO", "path": "scripts/operation_sources/chernyaev_politburo_ts_kpss_1985_1991.pdf", "source_kind": "operation_pdf", "settlement_role": "politburo_process_basis"},
    {"source_id": "OPERATION-GORBACHEV-MEMOIRS", "path": "scripts/operation_sources/gorbachev_memoirs_zh_complete.pdf", "source_kind": "operation_pdf", "settlement_role": "leadership_process_basis"},
    {"source_id": "OPERATION-AFGHAN-WAR", "path": "scripts/operation_sources/soviet_archival_documents_v32_afghanistan_war.pdf", "source_kind": "operation_pdf", "settlement_role": "military_security_basis"},
    {"source_id": "OPERATION-NATIONALITIES", "path": "scripts/operation_sources/soviet_archival_documents_v30_nationalities_left_aid_afghanistan_late_diplomacy.pdf", "source_kind": "operation_pdf", "settlement_role": "nationalities_and_external_basis"},
    {"source_id": "OPERATION-INTELLIGENTSIA", "path": "scripts/operation_sources/soviet_archival_documents_v31_intelligentsia_prague_solidarity_vietnam.pdf", "source_kind": "operation_pdf", "settlement_role": "intelligentsia_media_basis"},
    {"source_id": "OPERATION-WARSAW-PACT", "path": "scripts/operation_sources/soviet_archival_documents_v33_late_brezhnev_external_poland_warsaw_pact.pdf", "source_kind": "operation_pdf", "settlement_role": "warsaw_pact_external_basis"},
    {"source_id": "ECONOMIC-PDF-NARHOZ-1985", "path": "scripts/economic_sources/narodnoe_hozyaystvo_sssr_v_1985g.pdf", "source_kind": "economic_pdf", "settlement_role": "official_statistical_basis"},
    {"source_id": "ECONOMIC-PDF-KAPSTROY", "path": "scripts/economic_sources/narhoz_sssr_1987_kapstroy.pdf", "source_kind": "economic_pdf", "settlement_role": "construction_infrastructure_basis"},
    {"source_id": "TERMINOLOGY-RU-ZH", "path": "scripts/structured/terminology/ru_zh_terminology.json", "source_kind": "terminology", "settlement_role": "frontstage_language_basis"},
]

PRIMARY_REQUIRED_DOMAINS = [
    "经济发展规律",
    "政治发展规律",
    "社会发展规律",
    "文化发展规律",
    "军事发展规律",
    "苏联社会主义政治体制运行规律",
    "苏联人事组织程序",
    "苏联和苏共最高决策流程",
    "从预研到制定政策",
    "总书记批示",
    "政治局投票",
    "具体部门执行",
    "新设部门与旧有部门的机构和职责衔接",
    "后台衔接",
    "加盟共和国的共产党中央委员会与加盟共和国部长会议和最高苏维埃的制衡",
    "基础设施",
    "道路",
    "桥梁",
    "铁路建设",
    "基础设施和道路桥梁和铁路建设与经济发展和社会治安的关系",
    "产业布局",
    "产业调整",
    "住房供应",
    "就业岗位供应",
    "税收",
    "工业化",
    "城镇化",
    "人口流动",
    "军队征兵",
    "军队复员",
    "境外和国内的军事调动和行动",
    "军队各种规模演习",
    "军兵种训练",
    "党对军队的领导",
    "军队国家化",
    "武装力量政治情绪",
    "武装力量态度",
    "武装力量调动",
    "公文流转",
    "办文",
    "巡视或检查或督导或指导或工作组",
    "干部培训",
    "规范化和标准化",
    "信息化和自动化",
    "产业结构",
    "外资和合资和国营等",
    "所有权形式",
    "基本分配制度",
    "美国和西方意识形态渗透",
    "美国和西方文化渗透",
    "基层党组织",
    "基层政权",
    "入党动机",
    "参军动机",
    "大学生意识形态教育",
    "信仰教育",
    "高等教育普及率",
    "青年问题",
    "国民经济计划编制",
    "国民经济计划执行",
    "跨地区物资调动",
    "跨共和国物资调动",
    "党政分离",
    "例如石油工业部拆分为政府职能石油局和企业职能石油总公司",
    "大部制改革",
    "党政机制改革",
    "军队机制改革",
    "长期政治路线约束",
    "党的中央全会约束",
    "华约",
    "经互会",
    "宪法修改",
    "总统制",
    "多党制",
    "持不同政见者",
    "党领导一切原则",
    "西化派",
    "民族主义",
    "地方主义",
    "文化创新",
    "政治创新",
    "理论创新",
    "科学共产主义",
    "马克思列宁主义哲学",
    "马克思列宁主义政治经济学",
    "斯大林问题",
    "肃反运动及其扩大化",
    "中国改革问题",
    "美西方对苏联特工渗透和破坏",
    "科学研究成果对生产力促进",
    "理论发展成果对改革促进",
    "意见领袖",
    "著名学者",
    "电视媒体",
    "互联网及传媒学应用",
    "民族问题",
    "国际问题",
    "联合国",
    "国际货币基金组织",
    "世界银行",
    "国际共运",
    "国际工人运动",
    "社区问题",
    "农村发展",
    "农业问题",
    "进出口",
    "国际贸易",
    "物流运输",
    "海关",
    "干部队伍政治教育",
    "宏观经济",
    "微观经济",
    "群众生活",
]


SUPPLEMENTAL_MECHANISM_GROUPS = [
    ("SUP-SECOND-ECONOMY", "第二经济、黑市、倒卖、关系网络和非正式交换", ["second_economy", "black_market", "blat_network", "informal_distribution", "corruption_in_procurement"]),
    ("SUP-ELITE-DISTRIBUTION", "特供体系、等级消费和精英合法性", ["special_distribution_system", "nomenklatura_privilege", "closed_supply_channels", "elite_consumer_gap"]),
    ("SUP-COOPERATIVE-LEASE-SELF-FINANCING", "合作社、承包租赁、自负盈亏、价格套利和税收登记", ["cooperative_legalization", "lease_contracting", "self_financing_enterprise", "price_arbitrage", "tax_registration_gap", "private_service_labor_absorption"]),
    ("SUP-COOPERATIVE-URBAN-SERVICE-LICENSE-QUALITY", "城市合作社服务许可、摊位租金、质量投诉、价格公示和税务登记", ["urban_service_cooperative_license", "market_stall_rent", "service_quality_complaint", "posted_price_compliance", "cooperative_tax_receipt", "municipal_inspection_queue"]),
    ("SUP-STATE-ACCEPTANCE-SOFT-BUDGET", "国家验收、软预算约束、企业囤积和供货合同纪律", ["state_acceptance_quality", "soft_budget_constraint", "enterprise_input_hoarding", "supply_contract_discipline", "loss_making_enterprise_bailout", "working_capital_shortage"]),
    ("SUP-CADRE-NOMENKLATURA-SUCCESSION", "干部任免、职务名录、老干部退休、接班梯队和派系网络", ["nomenklatura_appointment", "cadre_retirement_pressure", "succession_bench_depth", "regional_patronage_network", "cadre_veto_power", "youth_cadre_promotion"]),
    ("SUP-CENTRAL-COMMITTEE-PLENUM-PARTY-CONGRESS", "中央全会、党代会、路线授权、党章程序、代表名额和议题表决纪律", ["central_committee_plenum_mandate", "party_congress_delegate_quota", "party_program_revision", "statute_procedure_guard", "agenda_vote_discipline", "line_resolution_binding"]),
    ("SUP-PRICE-MONEY", "价格体系、价格改革、隐性通胀和货币悬空", ["administered_price_distortion", "price_reform_pressure", "monetary_overhang", "hidden_inflation", "savings_overhang"]),
    ("SUP-GOSBANK-CASH-CREDIT", "国家银行、现金非现金分割、工资基金、居民储蓄和企业结算纪律", ["gosbank_credit_quota", "cash_noncash_split", "wage_fund_control", "household_savings_overhang", "enterprise_settlement_arrears", "credit_plan_discipline"]),
    ("SUP-TAX-BUDGET-REVENUE-SHARING", "税收稽核、企业利润上缴、预算留成、地方非正式收费和财政拖欠", ["turnover_tax_collection", "enterprise_profit_remittance", "republic_revenue_retention", "informal_local_fee_audit", "budget_arrears_rollover", "tax_inspector_capacity"]),
    ("SUP-RETAIL-RATIONING-CONSUMER", "零售商业网点、配给票证、消费队列、单位福利和家庭替代消费", ["retail_outlet_capacity", "ration_coupon_distribution", "consumer_queue_length", "workplace_welfare_distribution", "household_substitution_consumption", "commercial_inventory_shortfall"]),
    ("SUP-HOUSING-CONSTRUCTION-MATERIAL", "住房建设、建筑材料、未完工程、施工质量、维修队列和分配公平", ["housing_completion_rate", "construction_material_shortage", "unfinished_project_stock", "construction_quality_defect", "housing_repair_queue", "allocation_fairness_dispute"]),
    ("SUP-PENSION-PHARMACY-SOCIAL-CARE", "养老金、药品供应、基层门诊、老人照护和医疗排队", ["pension_payment_reliability", "pharmacy_drug_shortage", "polyclinic_queue_pressure", "elderly_care_burden", "invalid_status_benefit", "medical_referral_bottleneck"]),
    ("SUP-CONSUMER-DURABLE-REPAIR", "耐用消费品、家电汽车排队、维修网点、备件和身份消费", ["consumer_durable_waitlist", "appliance_repair_capacity", "auto_purchase_queue", "spare_part_black_market", "status_consumption_pressure", "warranty_service_gap"]),
    ("SUP-MONOTOWN-ENTERPRISE-SOCIAL", "单一工业城市、厂办社会、企业福利、区域就业和产业锁定", ["monotown_dependency", "enterprise_social_service_burden", "regional_employment_lockin", "industrial_mono_profile", "enterprise_housing_clinic_school", "local_budget_enterprise_tie"]),
    ("SUP-COMPLAINT-PROCURACY-ARBITRATION", "群众来信、申诉、检察监督、仲裁和行政纠错", ["citizen_letter_volume", "petition_queue_pressure", "procuracy_review_channel", "state_arbitration_dispute", "administrative_correction_order", "retaliation_risk_for_complainant"]),
    ("SUP-HEALTH-WELFARE", "养老金、社会保障、医疗卫生和人口健康", ["pension_burden", "public_health_capacity", "life_expectancy_pressure", "occupational_health", "alcohol_mortality", "rural_health_gap"]),
    ("SUP-FAMILY-DEMOGRAPHY", "家庭、妇女、托幼、出生率和人口结构", ["family_policy", "women_labor_participation", "childcare_capacity", "fertility_trend", "demographic_aging", "divorce_family_stress"]),
    ("SUP-WOMEN-CHILDCARE-FAMILY-LABOR", "妇女劳动参与、托幼名额、产假家庭政策、离婚压力和生育趋势", ["women_shift_work_burden", "kindergarten_slot_shortage", "maternity_leave_policy", "family_support_transfer", "divorce_stress_indicator", "fertility_policy_response"]),
    ("SUP-LABOR-UNION-COLLECTIVE", "劳动集体、工会、工资拖欠、矿工行动和企业福利负担", ["labor_collective_power", "trade_union_mediation", "miner_strike_risk", "wage_arrears_visibility", "workplace_safety_grievance", "enterprise_social_benefit_burden"]),
    ("SUP-LEGAL-ORDER", "治安、刑事犯罪、经济犯罪与内务部压力", ["public_order", "economic_crime", "organized_illicit_trade", "mvd_capacity", "legal_overload"]),
    ("SUP-PARTY-DISCIPLINE-CORRUPTION", "党纪监察、反腐案件、干部特权、审计巡查和报复性整肃", ["party_control_commission_case", "anti_corruption_campaign", "cadre_privilege_audit", "inspection_team_pressure", "selective_purge_risk", "asset_declaration_gap"]),
    ("SUP-INDUSTRIAL-WORKPLACE-SAFETY-INSPECTION", "工业劳动安全、工伤补偿、事故检查、停产整改和工资基金挤压", ["workplace_safety_inspection", "industrial_injury_compensation", "accident_shutdown_order", "safety_equipment_shortage", "shopfloor_grievance_channel", "wage_fund_safety_deduction"]),
    ("SUP-MVD-ECONOMIC-CRIME-PUBLIC-ORDER", "内务部治安、经济犯罪侦办、社会主义财产盗窃、检察批准和法院队列", ["mvd_public_order_patrol", "obkhss_economic_crime_case", "socialist_property_theft", "procuracy_sanction_review", "court_queue_capacity", "detention_overcrowding_risk"]),
    ("SUP-RELIGION", "宗教、教会、伊斯兰网络与民间信仰", ["russian_orthodox_church_revival", "islamic_networks", "religious_policy_opening", "underground_religious_activity", "national_religious_identity"]),
    ("SUP-AFGHAN", "阿富汗战争、老兵、伤亡、军队士气和社会记忆", ["afghan_war_burden", "veteran_reintegration", "casualty_visibility", "military_morale", "anti_war_sentiment", "invalids_and_family_support"]),
    ("SUP-DEFENSE-INDUSTRY", "国防工业复合体、军转民和军工城市", ["defense_industrial_complex", "military_to_civilian_conversion", "closed_cities", "defense_enterprise_labor", "dual_use_technology"]),
    ("SUP-DEFENSE-CONVERSION-PROCUREMENT-CLOSED-CITY", "军工订货、军转民采购、闭城福利、标准转化、军代表验收和就业安置", ["defense_procurement_order", "conversion_procurement_plan", "military_representative_acceptance", "civilian_standard_conversion", "closed_city_employment_buffer", "dual_use_quality_gap"]),
    ("SUP-ENERGY", "能源体系、石油天然气、煤炭、电力、管道", ["oil_export_revenue", "gas_pipeline_diplomacy", "coal_supply", "electricity_grid_stability", "energy_price_shock", "pipeline_capacity"]),
    ("SUP-OIL-GAS-MINISTRY-PIPELINE-MAINTENANCE", "石油天然气部委、油田递减、管道维修、共和国资源租金和硬通货收入", ["oil_gas_ministry_quota", "field_depletion_rate", "pipeline_maintenance_backlog", "republic_resource_rent_claim", "hard_currency_energy_account", "winter_fuel_priority"]),
    ("SUP-ECOLOGY", "环境污染、生态抗议和工业安全", ["environmental_pollution", "ecological_movement", "industrial_safety", "nuclear_safety", "disaster_response", "pollution_health_effect"]),
    ("SUP-EMERGENCY", "灾害治理、民防、应急体系和事故善后", ["civil_defense", "emergency_management", "accident_investigation", "rescue_capacity", "compensation_policy", "information_delay"]),
    ("SUP-SOCIALIST-LEGALITY", "法院、检察院、仲裁、行政法和法制改革", ["procuracy_supervision", "court_independence_pressure", "state_arbitration", "administrative_law_reform", "legal_rights_claims", "socialist_legality"]),
    ("SUP-ADMINISTRATIVE-LAW-COURT-ENFORCEMENT", "行政法申诉、法院立案、检察抗诉、判决执行、国家赔偿和地方机关抵触", ["administrative_case_filing", "court_docket_delay", "procuracy_protest_review", "judgment_enforcement_gap", "state_compensation_claim", "local_authority_resistance"]),
    ("SUP-PROPISKA", "护照、户籍、居住许可和人口控制", ["propiska_system", "internal_passport_control", "rural_to_urban_registration", "urban_service_entitlement", "illegal_residence_pressure"]),
    ("SUP-CENSUS-MIGRATION-LABOR-BALANCE-STATISTICS", "人口普查、迁移登记、劳动平衡表、共和国人口报表、城市服务统计和抽样偏差", ["population_census_operation", "migration_registration_backlog", "labor_balance_table", "republic_demographic_report", "urban_service_statistics", "sample_bias_correction"]),
    ("SUP-BORDER", "边境、少数民族跨境网络和国家安全边界", ["border_security", "cross_border_ethnic_networks", "border_trade_security", "religious_border_flow", "smuggling_security_link"]),
    ("SUP-HISTORY-MEMORY", "档案开放、党史重估和历史记忆政治", ["archive_opening", "party_history_reassessment", "repression_memory", "rehabilitation_policy", "historical_legitimacy_shock"]),
    ("SUP-DISSIDENT-PSYCHIATRY-EMIGRATION-RIGHTS", "持不同政见者、精神病院滥用复查、出境签证、人权监督和克格勃侦控边界", ["dissident_public_statement", "psychiatric_abuse_review", "exit_visa_petition", "human_rights_monitoring_signal", "refusenik_case_queue", "kgb_surveillance_boundary"]),
    ("SUP-SECURITY-OVERLAP", "克格勃、格鲁、内务部、边防、检察机关之间的职责冲突", ["security_agency_overlap", "kgb_mvd_rivalry", "gru_information_channel", "border_guard_authority", "procuracy_constraint_on_security", "surveillance_overreach"]),
    ("SUP-CLOSED-CITY", "闭城、保密城市和战略科研基地", ["closed_city_governance", "strategic_research_secrecy", "elite_scientist_welfare", "information_leak_risk", "local_supply_privilege"]),
    ("SUP-CREATIVE-UNION-CENSORSHIP-SAMIZDAT", "作协影协剧协、编辑审查、出版配额、地下出版、知识界声望和禁演撤稿", ["writers_union_line_vote", "editorial_censorship_queue", "publishing_quota_allocation", "samizdat_tamizdat_flow", "intelligentsia_reputation", "performance_ban_withdrawal"]),
    ("SUP-HIGH-TECH-TRANSPORT", "航天、核工业、航空、造船、海运、内河运输", ["space_program_legitimacy", "nuclear_industry_complex", "aviation_industry_capacity", "shipbuilding_capacity", "maritime_transport", "inland_waterway_transport"]),
    ("SUP-EXPORT-CONTROL-TECH-EMBARGO", "出口管制、技术封锁、非法采购、进口替代和备件认证", ["cocom_export_control", "technology_embargo_pressure", "illegal_procurement_channel", "import_substitution_program", "dual_use_license_delay", "spare_part_certification_gap"]),
    ("SUP-RAIL-FREIGHT-DISPATCH-ROLLING-STOCK", "铁路货运调度、车皮周转、机车维修、燃料配给和跨区装车优先权", ["rail_freight_dispatch_priority", "rolling_stock_turnover", "locomotive_repair_backlog", "coal_fuel_allocation_for_rail", "interrepublic_loading_quota", "freight_yard_congestion"]),
    ("SUP-SPORTS-SOFTPOWER", "体育、国际声望、民族团结和软实力", ["sports_legitimacy", "olympic_prestige", "international_cultural_exchange", "symbolic_national_unity", "doping_or_scandal_risk"]),
    ("SUP-SPORTS-DOPING-SCANDAL-PRESTIGE", "竞技体育、奥运声望、禁药丑闻、民族团结和财政投入", ["elite_sport_funding", "olympic_medal_expectation", "doping_scandal_risk", "sports_infrastructure_cost", "mass_sport_participation", "symbolic_unity_backlash"]),
    ("SUP-TOURISM-CONTACT", "旅游、对外人员流动和外部接触", ["foreign_tourism", "soviet_citizen_travel_restriction", "elite_foreign_contact", "cultural_exchange_channel", "defection_risk"]),
    ("SUP-INTERNATIONAL-FINANCE-DEBT", "国际金融接触、外债展期、信用条件和主权焦虑", ["imf_contact_channel", "world_bank_technical_mission", "external_debt_rollover", "credit_condition_pressure", "convertibility_debate", "sovereignty_anxiety"]),
    ("SUP-MEDIA-RUMOR-CREDIBILITY", "媒体可信度、谣言替代、事实核验和基层解释", ["official_media_credibility", "rumor_substitution", "fact_check_capacity", "grassroots_explanation_network", "broadcast_queue_control", "public_expectation_spiral"]),
    ("SUP-COPIER-FAX-MAGNETIC-MEDIA-DIFFUSION", "复印机、传真、磁带录像、计算机文件、编辑部转抄和非正式信息扩散", ["copier_access_control", "fax_transmission_channel", "magnetic_tape_video_flow", "computer_file_exchange", "editorial_retyping_network", "informal_media_diffusion"]),
    ("SUP-LANGUAGE", "语言政策、教育语言、共和国文化主体性", ["language_policy", "russian_language_role", "republican_language_rights", "school_language_conflict", "cultural_autonomy"]),
    ("SUP-SCHOOL-TEXTBOOK-IDEOLOGY-LANGUAGE", "中小学教材、俄语与共和国本族语课程、思想政治课、教师培训和家长社区反馈", ["school_textbook_revision", "russian_republic_language_hours", "civic_ideology_lesson", "teacher_retraining_capacity", "parent_community_feedback", "school_history_memory_conflict"]),
    ("SUP-MIGRATION-ETHNIC", "人口迁移中的民族构成、俄罗斯族定居和城市民族关系", ["russian_settler_question", "urban_ethnic_mix", "republic_demographic_balance", "migration_ethnic_tension", "local_hiring_preference"]),
    ("SUP-UNION-TREATY-SOVEREIGNTY-FISCAL", "联盟条约、主权宣言、共和国财政留成和联盟财产权属", ["union_treaty_negotiation", "sovereignty_declaration", "republic_budget_remittance", "all_union_property_dispute", "union_law_supremacy_conflict", "exit_procedure_ambiguity"]),
    ("SUP-BORDER-ETHNIC-RELIGIOUS-DIASPORA", "跨境民族亲缘、宗教网络、侨民舆论、边防许可、跨境婚姻和地方安全化", ["cross_border_kinship_network", "religious_diaspora_contact", "diaspora_public_opinion", "border_permit_regime", "cross_border_marriage_link", "local_security_securitization"]),
    ("SUP-GRASSROOTS-PARTY-KOMSOMOL-RECRUITMENT", "基层党支部、共青团推荐、入党参军动机、工厂农村苏维埃服务和干部学习", ["party_cell_meeting_quality", "komsomol_recommendation_channel", "workplace_party_admission", "rural_soviet_service_capacity", "military_recruitment_motive", "cadre_political_study_attendance"]),
    ("SUP-PRIVATE-PLOT-AGRO-INPUTS", "私人小块地、集体农庄激励、农机维修、化肥燃料和季节劳力", ["private_plot_output", "kolkhoz_sovkhoz_incentive", "machine_repair_station_capacity", "fertilizer_fuel_allocation", "seasonal_labor_bottleneck", "rural_road_market_access"]),
    ("SUP-IRRIGATION-LAND-MELIORATION-SOIL-WATER", "农田水利、土地改良、排盐排水、灌溉泵站、土壤退化和共和国水权", ["irrigation_pump_station", "land_melioration_plan", "soil_salinity_drainage", "water_rights_between_republics", "canal_maintenance_backlog", "crop_yield_water_stress"]),
    ("SUP-POLITICAL-CLUB-FRONT-MOVEMENT", "政治俱乐部、人民阵线、非正式协会、社会运动和议程竞争", ["political_club_activity", "popular_front_mobilization", "informal_association_registration", "civic_committee_network", "strike_committee_linkage", "agenda_competition_pressure"]),
    ("SUP-DEMOBILIZATION-VETERAN-HOUSING", "复员军人、军官住房、军属安置、驻外集群撤回和预备役网络", ["demobilized_veteran_reintegration", "officer_housing_queue", "military_family_support", "withdrawn_garrison_resettlement", "rank_status_transition", "reservist_social_network"]),
    ("SUP-CONSCRIPTION-DRAFT-EVASION-RESERVE-MEDICAL", "征兵配额、逃避兵役、学生缓征、体检委员会、预备役动员和军营欺凌", ["conscription_quota_plan", "draft_evasion_signal", "student_deferment_policy", "medical_board_exemption", "reserve_mobilization_register", "dedovshchina_hazing_grievance"]),
    ("SUP-MILITARY-TRAINING-LOGISTICS-ACCIDENT", "军队演习训练、后勤消耗、事故善后、军地协调和战备折损", ["exercise_logistics_consumption", "training_accident_rate", "readiness_degradation_risk", "civil_military_coordination", "munitions_fuel_drawdown", "accident_compensation_burden"]),
    ("SUP-HIGHER-ED-YOUTH-ASSIGNMENT", "高校扩招、毕业分配、共青团网络、青年住房和意识形态教育", ["higher_education_expansion", "graduate_job_assignment", "komsomol_network_capacity", "student_housing_pressure", "youth_ideology_curriculum", "campus_public_discussion"]),
    ("SUP-MINISTRY-CORPORATION-SPLIT-REGULATORY", "部委拆分、监管局与总公司、资产移交、干部岗位转隶、预算接口和旧部委抵触", ["ministry_function_split", "regulatory_bureau_mandate", "state_corporation_balance_sheet", "asset_transfer_protocol", "cadre_post_reassignment", "legacy_ministry_resistance"]),
    ("SUP-CUSTOMS-BORDER-TRADE-SMUGGLING", "海关、边贸、走私、口岸能力和边境共和国财政", ["customs_capacity", "border_trade_channel", "smuggling_rent_network", "port_clearance_bottleneck", "border_republic_revenue_claim", "foreign_goods_arbitrage"]),
    ("SUP-CONGRESS-ELECTION-SOVIET-DEPUTY", "人民代表选举、最高苏维埃议程、代表问责、党内名单协调和法权竞争", ["people_deputy_election_competition", "supreme_soviet_agenda_control", "deputy_accountability_session", "party_list_coordination", "campaign_publicity_pressure", "legislative_veto_risk"]),
    ("SUP-COUNTERINTELLIGENCE-SABOTAGE-PENETRATION", "反间防破坏、证据归因、军工保密、内部结构原因闸和安全化过载", ["counterintelligence_case_review", "sabotage_attribution_evidence", "defense_plant_security_gap", "foreign_penetration_signal", "internal_cause_gate_score", "security_overreach_backlash"]),
    ("SUP-MUNICIPAL-UTILITY-SERVICE", "城市供热、水电、公共交通、维修积压和地方服务财政", ["district_heating_reliability", "water_power_outage", "public_transport_capacity", "municipal_repair_backlog", "utility_tariff_pressure", "local_service_budget_gap"]),
    ("SUP-CIVIL-DEFENSE-EMERGENCY-INDUSTRIAL-ACCIDENT", "民防演练、应急指挥、危险工厂检查、救援储备、事故补偿和地方公开", ["civil_defense_drill_compliance", "local_emergency_command_post", "hazardous_plant_inspection", "rescue_reserve_stockpile", "accident_compensation_board", "local_disaster_disclosure"]),
    ("SUP-INTERNATIONAL-LABOR-LEFT-PARTY", "国际工人运动、外国共产党、工会联系和欧洲共产主义分歧", ["international_labor_solidarity", "foreign_communist_party_line", "eurocommunist_divergence", "trade_union_exchange", "left_party_credibility", "solidarity_aid_budget"]),
    ("SUP-CMEA-WARSAW-SPECIALIZATION-SETTLEMENT", "经互会专业化分工、转账卢布结算、东欧供货、华约义务和能源换设备", ["cmea_specialization_quota", "transferable_ruble_settlement", "east_europe_supply_commitment", "warsaw_pact_obligation_cost", "energy_for_equipment_swap", "socialist_market_comparison"]),
    ("SUP-CHINA-REFORM-COMPARATIVE-LEARNING", "中国改革比较、使馆报告、政策试点观察、意识形态争论和社会主义路径解释", ["china_reform_embassy_report", "comparative_policy_trial", "household_responsibility_observation", "special_zone_information", "ideological_line_dispute", "socialist_path_explanation"]),
    ("SUP-JOINT-VENTURE-FOREIGN-CAPITAL-LICENSE", "合资企业、外资合同、硬通货账户、技术许可、工资差距和主权审查", ["joint_venture_approval", "foreign_capital_contract", "hard_currency_accounting", "technology_license_clause", "wage_gap_in_joint_venture", "sovereignty_review_board"]),
    ("SUP-SCIENCE-CONTRACT-TRANSFER", "科研合同、试制中试、专利激励、技术转让和企业吸收能力", ["research_contracting", "pilot_production_capacity", "inventor_patent_incentive", "technology_transfer_office", "enterprise_absorptive_capacity", "procurement_spec_mismatch"]),
    ("SUP-FOOD-CHILD", "食品安全、营养、儿童福利和学校供餐", ["food_quality", "child_welfare", "school_meal_supply", "nutrition_gap", "maternal_child_health"]),
    ("SUP-QUALITY-REPAIR", "标准化、质量控制、维修体系和备件供应", ["industrial_quality_control", "spare_parts_supply", "repair_capacity", "standardization", "product_reliability"]),
    ("SUP-STORAGE-COLDCHAIN", "供应链库存、仓储、冷链和损耗", ["inventory_management", "warehouse_capacity", "cold_chain", "spoilage_loss", "agricultural_storage"]),
    ("SUP-TELECOM-DATA", "通信、电话、电报、计算机化办公与行政效率", ["telecommunication_capacity", "telephone_network", "telex_telegraph", "computerization_of_planning", "administrative_data_latency"]),
    ("SUP-LOCAL-FISCAL", "地方预算、非正式收费和财政分权风险", ["local_budget_autonomy", "informal_local_fee", "fiscal_decentralization", "republic_tax_claim", "municipal_service_funding"]),
    ("SUP-KNOWLEDGE-PRODUCTION", "学术机构、党校、科学院和政策知识生产", ["academy_policy_advice", "party_school_curriculum", "think_tank_emergence", "expert_authority", "scholar_public_influence"]),
    ("SUP-PARTY-SCHOOL-THEORY-CURRICULUM", "党校课程、科学共产主义、马列哲学、政治经济学、理论创新和干部解释能力", ["party_school_theory_curriculum", "scientific_communism_module", "marxist_leninist_philosophy_class", "political_economy_reform_debate", "theory_innovation_draft", "cadre_explanation_capacity"]),
    ("SUP-SOCIOLOGICAL-PUBLIC-OPINION-FEEDBACK", "社会学调查、民意样本、编辑部来信、专家座谈、群众情绪测量和反馈失真", ["sociological_survey_sample", "public_opinion_panel", "editorial_letter_analysis", "expert_roundtable_signal", "popular_mood_measurement", "feedback_distortion_risk"]),
    ("SUP-WAGE-TARIFF-NORM-BONUS-LABOR-BOOK", "工资等级表、劳动定额、奖金基金、劳动手册、隐性失业和企业留人", ["wage_tariff_grid", "labor_norm_revision", "bonus_fund_distribution", "labor_book_record", "hidden_unemployment_buffer", "enterprise_labor_hoarding"]),
    ("SUP-VOCATIONAL-RETRAINING-LABOR-REALLOCATION", "职业技术教育、再培训、岗位再分配、青年技校、企业培训和地区就业转移", ["vocational_school_capacity", "worker_retraining_program", "job_reallocation_queue", "youth_technical_school_track", "enterprise_training_slot", "regional_employment_transfer"]),
    ("SUP-WHOLESALE-TRADE-SUPPLY-BASE-CONTRACT", "批发商业基地、供销合同、商业部配货、仓库拨付、共和国留货和零售断档", ["wholesale_base_allocation", "supply_contract_backlog", "trade_ministry_dispatch", "warehouse_release_order", "republic_goods_retention", "retail_stockout_risk"]),
    ("SUP-TV-BROADCAST-EDITORIAL-RELAY-AUDIENCE", "电视广播排播、直播延迟、地方转播、编辑口径、观众来信和舆论峰值", ["tv_schedule_priority", "live_broadcast_delay", "regional_relay_capacity", "editorial_line_instruction", "audience_letter_spike", "public_attention_peak"]),
    ("SUP-TELEPHONE-TELEX-POSTAL-SWITCHBOARD", "电话交换机、电报电传、邮政投递、长途线路、机关总机和通信排队", ["telephone_exchange_capacity", "telex_queue_delay", "postal_delivery_backlog", "long_distance_line_access", "agency_switchboard_bottleneck", "communication_queue_priority"]),
    ("SUP-NEWSPRINT-PUBLISHING-PRINTING-DISTRIBUTION", "新闻纸供应、印刷厂排产、报刊发行、审读返工、地区投递和纸张外汇", ["newsprint_supply_quota", "printing_house_schedule", "newspaper_distribution_route", "censor_review_rework", "regional_delivery_delay", "paper_import_forex_cost"]),
    ("SUP-MATERIAL-BALANCE-GOSSNAB-NOMENCLATURE", "物资平衡表、国家供应委员会、品种目录、优先级配给、行业部申报和共和国留货", ["material_balance_table", "gossnab_allocation_order", "nomenclature_supply_list", "priority_supply_class", "branch_ministry_bid", "republic_stock_retention"]),
    ("SUP-CAPITAL-CONSTRUCTION-TRUST-SUBCONTRACT-SNIP", "基本建设投资、建筑信托、分包队、SNiP规范、竣工验收和未完工程转结", ["capital_construction_limit", "construction_trust_capacity", "subcontract_brigade_queue", "snip_standard_compliance", "completion_acceptance_delay", "unfinished_construction_rollover"]),
    ("SUP-SBERBANK-HOUSEHOLD-SAVINGS-CONSUMER-CREDIT", "居民储蓄银行、消费信贷、耐用品存款凭证、工资现金兑现、购买力悬空和挤兑预期", ["sberbank_savings_deposit", "consumer_credit_quota", "durable_goods_deposit_certificate", "wage_cash_redemption", "household_purchasing_power_overhang", "bank_run_expectation_signal"]),
    ("SUP-SANEPID-VACCINATION-DISEASE-SURVEILLANCE", "卫生防疫站、疫苗接种、传染病监测、冷链药品、农村卫生员和疫情谣言", ["sanepid_station_capacity", "vaccination_campaign_coverage", "infectious_disease_surveillance", "vaccine_cold_chain_gap", "rural_sanitary_worker_network", "epidemic_rumor_signal"]),
    ("SUP-LOCAL-SOVIET-COMMUNAL-BUDGET-PETITION", "地方苏维埃、公用服务预算、街区维修、居民委员会、来信承办和共和国地方拨款", ["local_soviet_service_mandate", "communal_service_budget", "neighborhood_repair_brigade", "residents_committee_feedback", "petition_assignment_queue", "republic_local_grant"]),
    ("SUP-ENTERPRISE-PROCUREMENT-CONTRACT-ARBITRATION", "企业采购申请、供货合同仲裁、违约罚款、计划外替代采购、流动资金和供货纪律复查", ["enterprise_procurement_request", "supply_contract_arbitration", "contract_penalty_assessment", "off_plan_substitute_purchase", "working_capital_lockup", "delivery_discipline_review"]),
    ("SUP-ROAD-BRIDGE-MAINTENANCE-LOCAL-FUND", "公路桥梁养护、地方道路基金、冬季抢修、客货绕行和交通民警疏导", ["road_bridge_maintenance_backlog", "local_road_fund_allocation", "winter_road_repair_capacity", "bus_truck_detour_cost", "traffic_militia_control", "bridge_closure_petition"]),
    ("SUP-PORT-MARITIME-SHIPPING-STEVEDORE-CONTAINER", "港口海运、装卸队、集装箱短缺、外贸船期、港口共和国收费和滞港损失", ["port_berth_capacity", "stevedore_shift_allocation", "container_shortage", "foreign_trade_sailing_schedule", "port_republic_fee_claim", "demurrage_loss_account"]),
    ("SUP-CIVIL-AVIATION-AEROFLOT-REGIONAL-AIRPORT", "民航总局、地区机场、机队维修、航班排队、票价补贴和安全检查", ["aeroflot_route_priority", "regional_airport_capacity", "aircraft_maintenance_backlog", "flight_delay_queue", "airfare_subsidy_burden", "aviation_safety_inspection"]),
    ("SUP-INLAND-WATERWAY-RIVER-FLEET-LOCK-ICE", "内河航运、河港船队、船闸通行、冰期停航、粮木煤运输和疏浚能力", ["river_fleet_availability", "waterway_lock_queue", "seasonal_ice_navigation_gap", "bulk_cargo_barge_allocation", "dredging_capacity", "river_port_storage_limit"]),
    ("SUP-URBAN-PUBLIC-TRANSPORT-TRAM-BUS-DEPOT", "城市公共交通、有轨电车、公交车场、燃料配给、通勤拥挤和票价纪律", ["urban_transit_vehicle_availability", "tram_trolleybus_power_supply", "bus_depot_repair_queue", "transit_fuel_allocation", "commuter_crowding_index", "fare_control_compliance"]),
    ("SUP-UTILITY-MAINTENANCE-DISPATCH-HEAT-WATER-POWER", "供热水电维修调度、管网漏损、冬季抢修、备件队列、用户来信和区级责任", ["utility_dispatch_queue", "district_heat_pipe_loss", "water_power_repair_backlog", "winter_emergency_crew", "utility_spare_part_queue", "district_utility_responsibility"]),
    ("SUP-MICROELECTRONICS-COMPUTER-HARDWARE-IMPORT", "微电子制造、计算机硬件、半导体设备进口、微处理器标准和军民元件优先级", ["microelectronics_fabrication_yield", "semiconductor_equipment_import", "computer_hardware_shortage", "microprocessor_standard_gap", "defense_civil_component_priority", "electronics_repair_ecosystem"]),
    ("SUP-ASU-OGAS-PLANNING-DATA-STANDARD", "自动化管理系统、OGAS遗产方案、部门数据标准、计划计算中心、保密审批和干部计算机素养", ["asu_enterprise_data_input", "ogas_legacy_design_claim", "departmental_data_standard", "planning_computer_center_capacity", "data_secrecy_clearance_delay", "management_staff_computer_literacy"]),
    ("SUP-MACHINE-TOOL-CNC-METROLOGY-AUTOMATION", "数控机床、工业自动化、计量校准、GOST/ISO差距、精密轴承和维修技工", ["cnc_machine_tool_capacity", "industrial_robot_cell", "metrology_calibration_queue", "gost_iso_standard_gap", "precision_bearing_supply", "automation_maintenance_worker"]),
    ("SUP-VNESHECONOMBANK-FOREX-SETTLEMENT-IMPORT-LICENSE", "外经银行硬通货账户、进口许可证、信用证延迟、清算货币错配、企业外汇留成和主权信用档案", ["vnesheconombank_hard_currency_account", "import_license_queue", "letter_of_credit_delay", "clearing_currency_mismatch", "enterprise_forex_retention_claim", "sovereign_credit_file"]),
    ("SUP-UN-DIPLOMACY-HUMAN-RIGHTS-DISARMAMENT", "联合国外交、人权报告压力、裁军核查谈判、专门机构渠道、国际法咨询和外交声誉平衡", ["un_general_assembly_diplomacy", "human_rights_reporting_pressure", "disarmament_verification_negotiation", "unesco_ilo_channel", "international_law_advisory_note", "diplomatic_reputation_balance"]),
    ("SUP-FOREIGN-BROADCAST-JAMMING-CORRESPONDENT-CULTURE", "境外短波广播、干扰台、外国记者证、录像带文化流入、文化交流筛查和媒体接触监控", ["shortwave_broadcast_jamming", "foreign_correspondent_accreditation", "western_video_cassette_flow", "cultural_exchange_screening", "ideological_counterpropaganda_slot", "kgb_media_contact_monitoring"]),
    ("SUP-CONSTITUTION-ARTICLE6-AMENDMENT-COMMISSION", "宪法修订委员会、第六条条文、最高苏维埃票数、共和国宪法兼容、党领导原则和公开解释", ["constitutional_amendment_commission", "article6_revision_docket", "supreme_soviet_vote_count", "republic_constitution_compatibility", "party_leadership_principle_clause", "constitutional_public_explanation"]),
    ("SUP-PRESIDENCY-APPARATUS-DECREE-PROTOCOL", "总统机关编制、总统令登记、部长会议重叠、书记处接口、国家礼宾日程和行政令复查", ["presidential_apparatus_staffing", "decree_registry_control", "president_council_of_ministers_overlap", "secretariat_presidency_interface", "state_protocol_schedule", "executive_order_review_queue"]),
    ("SUP-SUPREME-SOVIET-COMMITTEE-LEGISLATIVE-QUEUE", "最高苏维埃委员会、法律草案修正、专家听证、代表豁免、立法日程和行政兼容审查", ["supreme_soviet_committee_agenda", "draft_law_amendment_queue", "committee_expert_hearing", "deputy_immunity_claim", "legislative_timetable_slippage", "executive_legal_compatibility"]),
    ("SUP-PARTY-REGISTRATION-MOJ-ELECTORAL-FINANCE", "政党登记、司法部章程审查、地区支部认证、竞选经费公开、选举委员会准入和党报版面", ["political_party_registration_docket", "justice_ministry_charter_review", "regional_branch_certification", "campaign_finance_disclosure", "electoral_commission_ballot_access", "party_press_access_quota"]),
    ("SUP-CPSU-PROPERTY-DUES-APPARATUS-BUDGET", "苏共党产清册、党费收缴、党报出版社账户、机关工资预算、楼堂馆所移交和群众组织财务", ["cpsu_property_inventory", "party_dues_collection", "party_publishing_house_account", "apparatus_payroll_budget", "party_building_transfer_claim", "mass_organization_finance_link"]),
    ("SUP-ENTERPRISE-PARTY-CELL-MANAGEMENT-BOUNDARY", "企业党组织权限、厂长党委书记边界、劳动集体会议、生产会议政治口径、工厂共青团和去政治化争议", ["enterprise_party_cell_authority", "director_party_secretary_boundary", "labor_collective_meeting_pressure", "production_meeting_party_line", "factory_komsomol_activation", "enterprise_depoliticization_dispute"]),
    ("SUP-PLAN-REPORT-PRIPISKI-BONUS-AUDIT", "计划完成报表、虚报冒报、验收证明、奖金审计、统计抽查和检察复核", ["plan_fulfillment_report", "pripiski_overstatement_signal", "acceptance_certificate_recheck", "bonus_audit_trigger", "goskomstat_cross_check", "procuracy_statistics_review"]),
    ("SUP-ARCHIVE-REHABILITATION-PARTY-HISTORY-COMMISSION", "档案调阅、平反复查、党史委员会、家属来信、克格勃卷宗和历史社团", ["archive_access_request", "rehabilitation_case_review", "party_history_commission_docket", "family_petition_memory", "kgb_file_declassification_queue", "historical_society_mobilization"]),
    ("SUP-MVD-CORRECTION-AMNESTY-RECIDIVISM-LABOR", "内务部劳改设施、赦免假释、再犯率、刑满就业、看守所拥挤和社区治安", ["mvd_correction_facility_capacity", "amnesty_parole_docket", "recidivism_monitoring", "ex_prisoner_job_assignment", "detention_overcrowding_index", "community_order_followup"]),
    ("SUP-CINEMA-VIDEO-SALON-FILM-DISTRIBUTION-YOUTH", "国家电影委员会、影片审查、录像厅、青年观影、外片配额和道德恐慌", ["goskino_approval_queue", "film_distribution_plan", "video_salon_spread", "youth_audience_shift", "foreign_film_quota", "moral_panic_signal"]),
    ("SUP-TRADE-UNION-SANATORIUM-VOUCHER-ELITE-ACCESS", "工会疗养券、职工休假、企业福利基金、干部优先、医疗疗养和公平感", ["trade_union_sanatorium_voucher", "worker_vacation_queue", "enterprise_welfare_fund", "nomenklatura_resort_access", "medical_rest_capacity", "fairness_grievance_signal"]),
    ("SUP-NORTHERN-SHIFT-LABOR-RESOURCE-INDIGENOUS-SUPPLY", "北方轮班劳动、地区津贴、资源开发、补给航线、原住民社区和生态压力", ["northern_shift_labor_rotation", "regional_wage_coefficient", "resource_extraction_camp", "supply_air_route_dependency", "indigenous_community_impact", "arctic_ecology_pressure"]),
    ("SUP-GOSSTRAKH-INSURANCE-CROP-PROPERTY-COMPENSATION", "国家保险、农作物灾损、财产保险、事故赔付、道德风险和财政再保险", ["gosstrakh_premium_collection", "crop_loss_assessment", "property_insurance_claim", "accident_compensation_payout", "insurance_moral_hazard", "fiscal_reinsurance_buffer"]),
    ("SUP-BERYOZKA-HARD-CURRENCY-RETAIL-CERTIFICATE", "白桦商店、外汇券、海员外交人员消费、侨汇包裹、特供不平等和黑市汇率", ["beryozka_hard_currency_store", "foreign_currency_certificate", "seafarer_diplomat_purchase", "remittance_parcel_flow", "privileged_consumer_gap", "black_market_exchange_premium"]),
    ("SUP-LIBRARY-ZNANIE-LECTURE-BOOK-QUEUE", "图书馆阅览室、知识协会讲座、书刊排队、禁书目录、读者会和地方文化馆", ["library_reading_room_capacity", "znanie_society_lecture_plan", "book_queue_shortage", "restricted_book_catalog", "reader_circle_activity", "local_house_of_culture_program"]),
    ("SUP-ZAGS-NOTARY-CIVIL-REGISTRY-HOUSING", "民事登记、公证处、婚姻离婚、继承证明、住房登记和户籍材料衔接", ["zags_civil_status_registry", "notary_office_queue", "marriage_divorce_record", "inheritance_certificate_delay", "housing_registration_document", "passport_office_coordination"]),
    ("SUP-COAL-MINE-SAFETY-GEOLOGY-METHANE-STRIKE", "煤矿安全、地质勘探、瓦斯事故、矿山设备、工会检查和矿工罢工风险", ["coal_mine_safety_inspection", "geological_survey_quality", "methane_accident_risk", "mining_equipment_wear", "union_mine_safety_visit", "miner_strike_escalation"]),
    ("SUP-ARAL-COTTON-WATER-CHEMICAL-HEALTH", "咸海水量、棉花单一种植、农药化肥、饮水健康、渔业损失和共和国水权", ["aral_sea_water_decline", "cotton_mono_crop_quota", "agrochemical_runoff_load", "drinking_water_health_risk", "fishery_livelihood_loss", "republic_water_right_claim"]),
    ("SUP-CONSUMER-SERVICE-BATH-LAUNDRY-REPAIR", "生活服务业、澡堂、洗衣修鞋、理发、家电小修和服务合作社", ["consumer_service_combine_capacity", "public_bathhouse_queue", "laundry_dry_cleaning_slot", "shoe_repair_workshop", "barber_service_wait", "small_appliance_repair_kiosk"]),
    ("SUP-PUBLIC-CATERING-CANTEEN-HYGIENE-SUBSIDY", "公共食堂、工厂餐厅、学校供餐、卫生检查、价格补贴和副食短缺", ["public_catering_seat_capacity", "factory_canteen_supply", "school_meal_menu_quality", "sanitary_inspection_score", "canteen_price_subsidy", "meat_dairy_shortage_substitution"]),
    ("SUP-HOUSING-COOP-DACHA-GARAGE-GARDEN-PLOT", "住房合作社、别墅菜园、车库排队、建材配给、准私产争议和地方审批", ["housing_cooperative_share", "dacha_garden_plot_allocation", "garage_queue_permit", "building_material_private_channel", "quasi_property_dispute", "local_land_approval"]),
    ("SUP-POSTAL-SAVINGS-STATE-BOND-LOTTERY", "邮政储蓄、国债认购、彩票销售、汇款队列、家庭现金回笼和财政信用", ["postal_savings_window", "state_bond_subscription", "lottery_ticket_sale", "money_transfer_queue", "household_cash_absorption", "fiscal_credit_confidence"]),
    ("SUP-FIRE-AMBULANCE-DISPATCH-URBAN-EMERGENCY", "消防队、急救站、调度电话、医院接收、危险建筑、城市事故和地方应急", ["fire_brigade_response_time", "ambulance_station_coverage", "emergency_dispatch_call_queue", "hospital_intake_bottleneck", "hazardous_building_registry", "urban_accident_cluster"]),
    ("SUP-FORESTRY-TIMBER-PULP-PAPER-EXPORT-ECOLOGY", "林业采伐、木材漂流、纸浆造纸、森林火灾、出口材和生态复育", ["forestry_cutting_quota", "timber_float_transport", "pulp_paper_capacity", "forest_fire_risk", "export_timber_allocation", "reforestation_backlog"]),
    ("SUP-VETERINARY-LIVESTOCK-MEAT-EPIZOOTIC", "兽医站、畜牧防疫、肉品检疫、集体农庄牲畜损耗和人畜共患病", ["veterinary_station_capacity", "livestock_vaccination_coverage", "meat_inspection_queue", "kolkhoz_livestock_loss", "zoonotic_disease_signal", "slaughterhouse_sanitary_control"]),
    ("SUP-FISHERY-FLEET-COLDCHAIN-CANNERY-PROTEIN", "远洋渔业、渔船维修、冷链港储、罐头厂、居民蛋白供应和共和国渔业配额", ["fishery_fleet_availability", "trawler_repair_backlog", "fish_coldchain_port_storage", "cannery_capacity", "household_protein_supply", "republic_fishing_quota_claim"]),
    ("SUP-HYDROMET-WEATHER-FLOOD-DROUGHT-NAVIGATION", "水文气象、洪水预警、旱情预报、冰情航行、农业气象服务和灾害保险", ["hydromet_forecast_accuracy", "flood_warning_lead_time", "drought_forecast_signal", "ice_navigation_advisory", "agrometeorology_service", "weather_disaster_insurance_link"]),
    ("SUP-SECONDARY-RAW-MATERIAL-RECYCLING-PACKAGING", "二次原料回收、废纸废金属玻璃、包装短缺、居民回收网点和生态节约", ["secondary_raw_material_collection", "waste_paper_recovery", "scrap_metal_glass_return", "packaging_material_shortage", "recycling_station_queue", "ecological_saving_campaign"]),
    ("SUP-LAB-INSTRUMENT-REAGENT-PILOT-BASE", "实验室仪器、试剂耗材、计量校准、中试基地、进口科研设备和维修技师", ["laboratory_instrument_availability", "reagent_consumable_shortage", "measurement_calibration_service", "pilot_base_experiment_slot", "imported_scientific_equipment", "scientific_technician_repair_capacity"]),
    ("SUP-CONSUMER-GOODS-QUALITY-WARRANTY-TRADE-INSPECTION", "消费品质量、保修承诺、商检抽查、退换货队列、产品召回和群众投诉", ["consumer_goods_defect_rate", "warranty_claim_queue", "trade_inspection_sampling", "return_exchange_backlog", "product_recall_notice", "quality_complaint_letter"]),
    ("SUP-BLOOD-TRANSFUSION-STERILIZATION-HOSPITAL-INFECTION", "血站献血、输血筛查、医院灭菌、一次性针具、院内感染和手术延误", ["blood_bank_donor_queue", "transfusion_screening_capacity", "hospital_sterilization_cycle", "disposable_syringe_shortage", "nosocomial_infection_signal", "surgical_delay_queue"]),
    ("SUP-DISABILITY-PROSTHETIC-INVALID-LABOR-ACCESS", "残障等级评定、假肢工坊、无障碍改造、残疾劳动安置、伤残军人和养老金申诉", ["invalid_status_assessment", "prosthetic_workshop_capacity", "workplace_access_adaptation", "disabled_labor_assignment", "veteran_invalid_support", "disability_pension_appeal"]),
    ("SUP-RATIONALIZER-INVENTOR-CERTIFICATE-PATENT-ROYALTY", "合理化建议、发明证书、专利报酬、企业采用、技术小组和创新署名争议", ["rationalizer_proposal_queue", "inventor_certificate_award", "patent_royalty_payment", "briz_implementation_capacity", "enterprise_adoption_delay", "innovation_credit_dispute"]),
    ("SUP-MUSEUM-HERITAGE-MEMORIAL-LOCAL-IDENTITY", "博物馆展陈、文物修复、纪念碑仪式、考古许可、共和国历史记忆和地方旅游", ["museum_exhibition_queue", "heritage_restoration_backlog", "war_memorial_ritual", "archaeology_permit_review", "republic_memory_claim", "local_identity_tourism_signal"]),
    ("SUP-ADVERTISEMENT-PACKAGING-DESIGN-CONSUMER-EXPECTATION", "苏式广告、包装标签、工业设计、橱窗陈列、消费者信息和短缺预期", ["reklama_advertising_slot", "industrial_design_bureau", "package_label_quality", "store_display_compliance", "consumer_information_gap", "shortage_expectation_spiral"]),
    ("SUP-SCHOOL-COMPUTER-PIONEER-PROGRAMMING-LITERACY", "学校计算机教室、少年宫编程小组、教师再培训、计算器短缺和青年技术创造", ["school_computer_classroom", "pioneer_programming_circle", "teacher_retraining_slot", "calculator_shortage", "youth_technical_creativity", "computer_ideology_curriculum"]),
    ("SUP-LIGHT-INDUSTRY-TEXTILE-GARMENT-FOOTWEAR", "轻工业纺织、布匹染整、服装尺码、鞋类号型、百货配货和裁缝合作社", ["textile_mill_yarn_supply", "dyeing_finishing_capacity", "garment_size_assortment", "footwear_size_mix", "department_store_allocation", "tailor_cooperative_queue"]),
    ("SUP-FURNITURE-WOODWORK-HOUSEHOLD-GOODS", "家具联合企业、刨花板木材、住房配套家具、排队提货、质量投诉和地方木作", ["furniture_combine_capacity", "particleboard_timber_supply", "apartment_furnishing_queue", "delivery_pickup_delay", "furniture_quality_complaint", "local_carpentry_workshop"]),
    ("SUP-CEMENT-BRICK-GLASS-PREFAB-PANEL", "水泥窑、砖厂、平板玻璃、预制板厂、建材调拨、燃料电力和未完工程", ["cement_kiln_output", "brick_factory_capacity", "sheet_glass_supply", "prefab_panel_plant", "construction_material_allocation", "fuel_power_for_materials"]),
    ("SUP-GEODESY-CARTOGRAPHY-CADASTRE-URBAN-PLAN", "测绘队、地籍台账、城市总规、保密地图审批、边界图件和地下管线图", ["geodetic_survey_team_capacity", "land_cadastre_register", "city_master_plan_queue", "secret_map_clearance", "republic_boundary_map_dispute", "utility_map_accuracy"]),
    ("SUP-NURSING-HOSPITAL-LINEN-SHIFT-SANITATION", "护士编制、医院被服洗涤、病区卫生、夜班疲劳、护理质量和感染复查", ["nurse_staffing_ratio", "hospital_linen_laundry_capacity", "ward_sanitation_round", "night_shift_fatigue", "bedside_care_quality", "infection_review_case"]),
    ("SUP-SCHOOL-BOARDING-DORM-TEACHER-HOUSING", "寄宿学校、学生宿舍、农村教师住房、校舍维修、供暖食堂和家长来信", ["boarding_school_capacity", "student_dormitory_bed", "rural_teacher_housing_queue", "school_building_repair", "school_heating_canteen", "parent_school_petition"]),
    ("SUP-PHARMACEUTICAL-PRODUCTION-ANTIBIOTIC-VIAL", "制药厂、抗生素发酵、疫苗批签发、玻璃安瓿、药品质量和冷链批号", ["pharmaceutical_plant_batch_output", "antibiotic_fermentation_capacity", "vaccine_batch_release", "glass_ampoule_supply", "drug_quality_recall", "cold_chain_batch_trace"]),
    ("SUP-HOUSEHOLD-CHEMICAL-SOAP-DETERGENT-HYGIENE", "家用化工、肥皂洗衣粉、牙膏火柴、包装瓶盖、卫生习惯和排队替代", ["household_chemical_output", "soap_supply", "detergent_powder_allocation", "toothpaste_match_shortage", "bottle_cap_packaging_gap", "hygiene_substitution_behavior"]),
    ("SUP-SEWERAGE-WASTE-WATER-TREATMENT-SANITATION", "城市污水管网、垃圾清运、水处理站、环卫班组、居民楼化粪池和河道污染", ["sewer_network_backlog", "solid_waste_collection_shift", "water_treatment_capacity", "sanitation_worker_brigade", "apartment_septic_overflow", "urban_river_pollution"]),
    ("SUP-PASSENGER-RAIL-TICKET-HOLIDAY-MOBILITY", "客运铁路、卧铺票、暑期探亲、车站排队、行李寄存和跨共和国人员流动", ["passenger_rail_seat_quota", "sleeper_ticket_queue", "holiday_family_visit_flow", "station_ticket_counter_queue", "luggage_storage_capacity", "interrepublic_passenger_mobility"]),
    ("SUP-DENTAL-OPTICAL-HEARING-PRIMARY-CARE", "牙科诊所、假牙材料、眼镜验光、助听器、基层专科排队和工会福利券", ["dental_clinic_queue", "denture_material_supply", "optical_exam_capacity", "eyeglass_lens_shortage", "hearing_aid_allocation", "specialist_referral_coupon"]),
    ("SUP-FUNERAL-CEMETERY-MORTUARY-RITUAL-SERVICE", "殡仪馆、墓地分配、火化土葬选择、死亡登记、宗教仪式和地方服务预算", ["funeral_home_capacity", "cemetery_plot_allocation", "cremation_burial_choice", "death_registry_queue", "religious_ritual_request", "local_funeral_budget"]),
    ("SUP-APARTMENT-ELEVATOR-STAIRWELL-GARBAGE-CHUTE", "居民楼电梯、楼梯间照明、垃圾道、门禁值班、屋顶漏水和房管所维修", ["apartment_elevator_repair_queue", "stairwell_lighting_outage", "garbage_chute_blockage", "building_attendant_shift", "roof_leak_repair", "housing_office_work_order"]),
    ("SUP-DOMESTIC-GAS-STOVE-CYLINDER-SAFETY", "家用燃气、煤气灶具、液化气瓶、入户检修、通风安全和爆炸事故", ["domestic_gas_supply_pressure", "gas_stove_repair_queue", "cylinder_distribution_slot", "apartment_gas_inspection", "ventilation_safety_defect", "gas_explosion_accident_signal"]),
    ("SUP-BAKERY-FLOUR-MILL-BREAD-DAILY-SUPPLY", "面粉磨坊、面包厂、酵母短缺、晨间配送、面包价格补贴和排队替代", ["flour_mill_output", "bakery_oven_capacity", "yeast_shortage", "morning_bread_delivery", "bread_price_subsidy", "bread_queue_substitution"]),
    ("SUP-DAIRY-MILK-COLLECTION-PASTEURIZATION-CHILD-NUTRITION", "乳品收购、奶站冷藏、巴氏杀菌、儿童奶供应、玻璃瓶回收和乳品掺水", ["milk_collection_route", "dairy_cold_storage", "pasteurization_capacity", "child_milk_supply", "glass_bottle_return", "milk_adulteration_signal"]),
    ("SUP-PIONEER-CAMP-SUMMER-CHILD-YOUTH-LEISURE", "少先队夏令营、工会子女疗养、营地食堂、交通名额、意识形态活动和干部子女优先", ["pioneer_camp_capacity", "trade_union_child_voucher", "camp_canteen_supply", "camp_transport_quota", "youth_ideology_activity", "cadre_child_priority_signal"]),
    ("SUP-RURAL-CONSUMER-COOP-PARCEL-CATALOG-ORDER", "农村消费合作社、村店配货、邮包目录订货、农机小配件、供销社信用和偏远地区价格", ["rural_consumer_coop_stock", "village_store_delivery", "parcel_catalog_order", "small_farm_tool_sparepart", "coop_credit_account", "remote_area_price_gap"]),
    ("SUP-COURTYARD-PLAYGROUND-GREEN-SUBBOTNIK", "居民院落、儿童游乐场、绿化管护、义务劳动、居民委员会和伤害责任", ["courtyard_playground_condition", "green_space_maintenance", "subbotnik_participation", "residents_committee_yard_budget", "child_injury_liability", "yard_noise_conflict"]),
    ("SUP-TV-RADIO-ANTENNA-REPAIR-AMATEUR-CLUB", "电视收音机维修、集体天线、无线电业余小组、电子管备件、境外信号接收和青年技术", ["tv_repair_workshop_queue", "collective_antenna_maintenance", "radio_amateur_club_license", "vacuum_tube_sparepart_shortage", "foreign_signal_reception", "youth_radio_technical_circle"]),
    ("SUP-PHOTO-STUDIO-DOCUMENT-FAMILY-ARCHIVE", "照相馆、证件照、胶卷冲洗、家庭相册、档案照片和护照户籍材料", ["photo_studio_queue", "passport_photo_requirement", "film_developing_chemical", "family_album_memory", "archive_photo_copy", "identity_document_delay"]),
    ("SUP-BICYCLE-MOTORCYCLE-SPAREPART-PERSONAL-MOBILITY", "自行车摩托车、备件维修、交警登记、通勤替代、青年身份消费和事故纠纷", ["bicycle_supply_queue", "motorcycle_registration", "two_wheel_sparepart_shortage", "cooperative_bike_repair", "commute_substitution_mobility", "traffic_accident_dispute"]),
    ("SUP-CONSUMER-RENTAL-PROKAT-WEDDING-SPORT-TOOLS", "消费品租赁处、婚礼服装、工具器材、体育用品、押金损坏和短缺替代", ["consumer_rental_point_capacity", "wedding_clothing_rental", "tool_equipment_rental", "sports_equipment_prokat", "deposit_damage_dispute", "shortage_substitution_rental"]),
    ("SUP-WAREHOUSE-INVENTORY-WEIGHING-SHRINKAGE-AUDIT", "仓库盘点、衡器校准、自然损耗、社会主义财产盗窃、报损审批和账实不符", ["warehouse_inventory_count", "weighing_scale_calibration", "natural_shrinkage_writeoff", "socialist_property_theft_signal", "loss_report_approval", "stock_account_mismatch"]),
    ("SUP-TAXI-FUEL-STATION-AUTO-SERVICE-PRIVATE-CAR", "出租车调度、加油站队列、私车维修、驾驶执照、备胎电瓶和交通民警", ["taxi_dispatch_queue", "gasoline_station_queue", "private_car_service_station", "driver_license_exam_slot", "tire_battery_shortage", "traffic_militia_auto_case"]),
    ("SUP-MATERNITY-WOMENS-CONSULTATION-ABORTION-CLINIC", "妇女咨询所、产科床位、流产手术、避孕用品、围产期登记和单位产假", ["womens_consultation_queue", "maternity_bed_capacity", "abortion_clinic_slot", "contraceptive_supply_gap", "perinatal_registry", "workplace_maternity_leave_record"]),
    ("SUP-KINDERGARTEN-TOY-SANITATION-PARENT-FEE", "托儿所幼儿园、玩具供应、卫生消毒、家长收费、儿童午睡床和园长责任", ["kindergarten_group_capacity", "toy_supply_shortage", "toy_sanitation_cycle", "parent_fee_collection", "nap_bed_shortage", "director_responsibility_case"]),
    ("SUP-WORKWEAR-PPE-LAUNDRY-ISSUE-SAFETY", "劳动防护服、手套口罩、工作服洗涤、领用台账、尺码短缺和安全罚款", ["workwear_issue_register", "ppe_glove_mask_supply", "industrial_laundry_cycle", "protective_size_shortage", "safety_fine_case", "shopfloor_ppe_compliance"]),
    ("SUP-SOYUZPECHAT-KIOSK-PERIODICAL-SUBSCRIPTION", "联盟报刊亭、期刊订阅、报纸包裹、邮政投递、地方版面和抢购退订", ["soyuzpechat_kiosk_stock", "periodical_subscription_queue", "newspaper_bundle_delivery", "postal_press_route", "local_press_quota", "subscription_cancellation_signal"]),
    ("SUP-NARCOLOGY-DISPENSARY-ALCOHOL-TREATMENT-WORKPLACE", "戒酒门诊、酒精中毒登记、单位劝诫、强制治疗、家庭压力和劳动纪律", ["narcology_dispensary_capacity", "alcoholism_registry_case", "workplace_sobriety_warning", "compulsory_treatment_order", "family_alcohol_stress", "labor_discipline_absenteeism"]),
    ("SUP-POLICY-IMPACT-LEGAL-FISCAL-CONCURRENCE", "政策影响评估、法律审查、财政说明、部门会签、试点令和督办销号", ["policy_impact_assessment_note", "legal_review_conclusion", "fiscal_explanatory_note", "interdepartmental_concurrence_sheet", "pilot_decree_registry", "implementation_checklist_closeout"]),
    ("SUP-GOSPLAN-CONTROL-FIGURES-BALANCE-REVISION", "国家计委控制数字、物资平衡修订、投资限额、行业申报、共和国修正和年中调整", ["gosplan_control_figure", "material_balance_revision", "capital_investment_limit", "branch_ministry_plan_bid", "republic_plan_amendment", "midyear_plan_correction"]),
    ("SUP-INFRA-PROJECT-DESIGN-TRUST-EXPROPRIATION-SEASON", "基建项目设计院、施工信托、征地拨地、季节窗口、工地补给和竣工验收", ["design_institute_queue", "project_construction_trust_capacity", "land_allotment_expropriation", "seasonal_construction_window", "site_supply_camp", "completion_acceptance_protocol"]),
    ("SUP-INDUSTRIAL-SITING-MONOTOWN-MIGRATION-REPUBLIC-QUOTA", "产业选址委员会、单一工业城市、劳动力招募、住房宿舍、共和国配额和运输支线", ["industrial_siting_commission", "monotown_labor_recruitment", "worker_dormitory_housing", "republic_industrial_quota", "rail_spur_connection", "sanitary_environmental_siting_note"]),
    ("SUP-MILITARY-POLITICAL-DEPARTMENT-OATH-OFFICER-COUNCIL", "总政治部、军队党组织、军人宣誓、军官会议、军事检察和军队国家化争议", ["main_political_directorate_report", "unit_party_organization_work", "military_oath_line_discipline", "officer_council_mood", "military_procuracy_review", "army_nationalization_dispute"]),
    ("SUP-MILITARY-TRANSPORT-RAIL-MOBILIZATION-ECHELON", "军运铁路、动员梯队、军区调动令、燃油仓库、军地站场和民用车皮挤出", ["military_rail_echelon_plan", "mobilization_deployment_order", "military_district_movement", "fuel_depot_drawdown", "station_commandant_coordination", "civilian_freight_displacement"]),
    ("SUP-UNIVERSITY-PARTY-COMMITTEE-MARXISM-CHAIR-STUDENT-CLUB", "大学党委、马列教研室、学生科学社团、宿舍政治会、非正式俱乐部和毕业分配委员会", ["university_party_committee_line", "marxism_leninism_chair_capacity", "student_scientific_society", "dormitory_political_meeting", "informal_student_club_signal", "graduate_assignment_committee"]),
    ("SUP-EXPERT-OPINION-LEADER-EDITORIAL-ADVISORY", "科学院专家呈文、意见领袖讲座、编辑部咨询、学术委员会、社会学反馈和政策顾问组", ["academy_expert_policy_note", "public_intellectual_lecture", "editorial_board_consultation", "academic_council_position", "sociological_feedback_panel", "policy_advisory_commission"]),
    ("SUP-CONSTITUTIONAL-SUPERVISION-UNION-REPUBLIC-LAW", "宪法监督委员会、联盟法优先、共和国法规复核、公民权利申诉、主席团解释和法制公开", ["constitutional_supervision_committee", "union_law_supremacy_review", "republic_law_compatibility_docket", "citizen_rights_petition_channel", "supreme_soviet_presidium_interpretation", "legal_public_explanation_note"]),
    ("SUP-TITULAR-CADRE-BILINGUAL-OFFICE-LANGUAGE-LAW", "主体民族干部、双语办文、语言法执行、俄语学校通道、共和国编制和跨民族招聘", ["titular_cadre_quota_signal", "bilingual_office_workload", "language_law_implementation_cost", "russian_school_access_queue", "republic_staffing_table_claim", "interethnic_hiring_grievance"]),
    ("SUP-GRAIN-PROCUREMENT-ELEVATOR-STORAGE-LOSS", "粮食国家采购、谷物电梯、粮库水分损耗、面粉调拨、集体农庄结算和粮食车皮", ["state_grain_procurement_quota", "grain_elevator_capacity", "storage_moisture_loss", "flour_allocation_order", "kolkhoz_procurement_payment", "grain_rail_wagon_priority"]),
    ("SUP-FOREIGN-TRADE-CONTRACT-MISSION-QUALITY-ARBITRATION", "外贸联合公司、贸易代表处、合同履约、出口商检、船货保险、硬通货罚款和仲裁", ["foreign_trade_association_contract", "trade_mission_cable", "export_quality_inspection", "shipping_insurance_claim", "hard_currency_penalty_clause", "foreign_trade_arbitration_case"]),
    ("SUP-NEIGHBORHOOD-DRUZHINA-JUVENILE-MILITIA", "自愿人民纠察队、居民委员会治安、青少年室、轻罪调解、夜间巡逻和基层民警", ["voluntary_peoples_druzhina_patrol", "residents_committee_order_watch", "juvenile_room_case_load", "minor_offense_mediation", "night_patrol_shift", "district_militia_responsiveness"]),
    ("SUP-SOLDIER-FAMILY-MAIL-LEAVE-GARRISON-SUPPLY", "士兵家信、军邮投递、探亲假、驻军商店、兵营供给、军属来信和部队食堂", ["soldier_family_letter_flow", "military_post_delivery_delay", "home_leave_quota", "garrison_shop_supply", "barracks_daily_supply", "unit_canteen_quality_signal"]),
    ("SUP-PALACE-CULTURE-RED-CORNER-LECTURE-AMATEUR", "文化宫、工厂红角、政治讲座、业余文艺队、地方宣传预算和群众文化馆", ["palace_of_culture_program", "factory_red_corner_attendance", "political_lecture_schedule", "amateur_art_brigade", "local_propaganda_budget", "house_of_culture_maintenance"]),
    ("SUP-PRICE-INSPECTION-RETAIL-TAG-RATION-AUDIT", "国家价格检查、商店价签、票证稽查、柜台短斤、商业经理责任和投机倒把举报", ["state_price_inspection_visit", "retail_price_tag_compliance", "ration_coupon_audit", "counter_weight_shortfall", "store_manager_liability_case", "speculation_tipoff_signal"]),
    ("SUP-ENTERPRISE-INSOLVENCY-ARBITRATION-LIQUIDATION", "企业资不抵债、国家仲裁、债权队列、资产处置、职工再安置和地方保厂", ["enterprise_insolvency_signal", "state_arbitration_liability_case", "creditor_queue_priority", "asset_disposal_protocol", "worker_reassignment_liability", "local_rescue_pressure"]),
    ("SUP-LEGAL-CONSULTATION-ADVOCACY-COURT-EXECUTION", "法律咨询处、律师协会、人民陪审员、判决执行员、公民法律教育和案卷收费", ["legal_consultation_office_queue", "advocates_collegium_capacity", "people_assessor_availability", "judgment_bailiff_execution", "citizen_legal_education_session", "case_file_fee_burden"]),
    ("SUP-OVIR-PASSPORT-INVITATION-EXIT-TRAVEL", "出入境签证处、外国邀请函、普通出境旅行、外汇额度、回国登记和拒签复查", ["ovir_exit_permit_queue", "foreign_invitation_verification", "ordinary_foreign_travel_request", "travel_currency_quota", "return_registration_control", "exit_refusal_review"]),
    ("SUP-SOLDIERS-MOTHERS-CASUALTY-NOTIFICATION-MEDICAL", "军人母亲来信、伤亡通知、失踪复查、军医院病历、征兵申诉和军属公开", ["soldiers_mothers_letter_channel", "casualty_notification_delay", "missing_serviceman_review", "military_hospital_record_access", "draft_grievance_petition", "family_publicity_pressure"]),
    ("SUP-STUDENT-CONSTRUCTION-BRIGADE-KOMSOMOL-LABOR", "学生建设队、共青团劳动派遣、暑期工地、宿舍食堂、工资结算和事故责任", ["student_construction_brigade_quota", "komsomol_labor_dispatch", "summer_site_assignment", "student_brigade_canteen_dorm", "brigade_wage_settlement", "student_work_accident_liability"]),
    ("SUP-RELIGIOUS-AFFAIRS-COUNCIL-REGISTRATION-PROPERTY", "宗教事务委员会、教会清真寺登记、宗教建筑返还、神职培训、宗教出版和朝觐申请", ["religious_affairs_council_docket", "church_mosque_registration", "religious_property_return_claim", "clergy_training_slot", "religious_publishing_quota", "pilgrimage_application_queue"]),
    ("SUP-SEISMOLOGY-GEOLOGICAL-HAZARD-RELOCATION", "地震台网、滑坡泥石流、矿区沉陷、抗震校舍、住房搬迁和地质灾害保险", ["seismic_station_network", "landslide_mudflow_warning", "mining_subsidence_case", "seismic_school_retrofit", "hazard_relocation_housing", "geological_disaster_insurance"]),
    ("SUP-HOUSEHOLD-BUDGET-SURVEY-CONSUMER-BASKET", "家庭预算调查、消费篮子、地区价格观察、排队时间账、隐性通胀感知和统计抽样", ["household_budget_survey_panel", "consumer_basket_revision", "regional_price_observation", "queue_time_accounting", "hidden_inflation_perception", "statistics_sample_reweighting"]),
    ("SUP-ENTERPRISE-ARREARS-CLEARING-OFFSET", "企业间欠款、相互抵消、国家银行结算中心、支付纪律、供货信用和工资外溢", ["interenterprise_arrears_chain", "mutual_offset_clearing", "payment_discipline_notice", "gosbank_settlement_center", "supplier_credit_limit", "arrears_wage_spillover"]),
    ("SUP-TOLKACH-SUPPLY-EXPEDITER-PLAN-OFF", "采购特派员、计划外采购、区党委电话协调、仓库私下协议、礼品交换和短缺优先绕行", ["tolkach_expediter_network", "plan_off_procurement_trip", "raikom_phone_request", "warehouse_side_agreement", "bribe_gift_exchange_signal", "shortage_priority_bypass"]),
    ("SUP-HOUSEHOLD-TELEPHONE-INSTALLATION-SUBSCRIBER-LINE", "家庭电话装机、用户线短缺、住宅布线队、干部优先电话、公用电话亭和维修回访", ["household_phone_install_queue", "subscriber_line_shortage", "apartment_wiring_crew", "party_priority_phone_signal", "payphone_booth_availability", "repair_call_backlog"]),
    ("SUP-PRIMARY-PARTY-MEETING-CRITICISM-DISCIPLINE", "基层党小组会、批评与自我批评、党内处分、民主集中制到会、党费欠缴和党员评议", ["primary_party_meeting_minutes", "criticism_self_criticism_session", "party_reprimand_case", "democratic_centralism_quorum", "membership_dues_arrears", "party_member_review_signal"]),
    ("SUP-CADRE-DOSSIER-ATTESTATION-ARCHIVE-CHECK", "干部个人档案、考察鉴定、黑材料、档案转递、任前审查和平反记录更新", ["cadre_personal_file_access", "attestation_commission_review", "negative_material_note", "cadre_archive_transfer_delay", "appointment_background_check", "rehabilitation_record_update"]),
    ("SUP-CADRE-TRANSFER-SECONDMENT-ROTATION-HOUSING", "干部调动、借调下派、异地任职、未入名册干部自然流动、家属随迁、住房转接、组织部调令和任前谈话", ["cadre_transfer_order", "cadre_secondment_assignment", "out_of_region_posting", "non_roster_cadre_natural_flow", "family_relocation_support", "cadre_housing_transfer", "pre_appointment_talk_record"]),
    ("SUP-OFFICER-ACADEMY-PROMOTION-PENSION-RESERVE", "军校名额、军官晋升委员会、军衔资历、退役金计算、预备役复训和军官家庭身份", ["officer_academy_slot", "promotion_board_docket", "military_rank_seniority", "retirement_pension_calculation", "reserve_training_cycle", "officer_family_status_claim"]),
    ("SUP-ADULT-EVENING-CORRESPONDENCE-EDUCATION", "成人夜校、函授学院、工人大学、扫盲补课、企业学习假和文凭晋升预期", ["evening_school_enrollment", "correspondence_institute_slot", "worker_university_track", "adult_literacy_remediation", "enterprise_study_leave", "credential_promotion_expectation"]),
    ("SUP-RURAL-CREDIT-SAVINGS-LOAN-COOP", "农村储蓄所、集体农庄信贷、私人小块地贷款、牲畜购置信用、还款拖欠和合作社账簿", ["rural_savings_office_capacity", "kolkhoz_credit_line", "private_plot_input_loan", "livestock_purchase_credit", "loan_repayment_arrears", "coop_account_bookkeeping"]),
    ("SUP-UTILITY-METER-READING-ARREARS-TARIFF", "水电热抄表、住户欠费、计量误差、分户账单、断供威胁和地方补贴", ["utility_meter_reader_route", "household_utility_arrears", "meter_error_dispute", "apartment_bill_split", "service_cutoff_warning", "local_tariff_subsidy_claim"]),
    ("SUP-SICK-LEAVE-VTEK-TEMPORARY-DISABILITY", "病假证明、医疗劳动专家委员会、临时伤残津贴、企业出勤核验、假病假疑点和工会申诉", ["sick_leave_certificate_queue", "vtek_medical_labor_review", "temporary_disability_benefit", "enterprise_absenteeism_check", "sick_note_fraud_signal", "union_sick_leave_appeal"]),
    ("SUP-POSTAL-PARCEL-REGISTERED-MONEY-ORDER", "挂号信、邮政包裹、汇兑单、农村邮局、丢失赔偿和通信检查延迟", ["registered_letter_receipt", "postal_parcel_queue", "money_order_remittance_slip", "rural_post_office_window", "lost_parcel_compensation", "postal_inspection_delay"]),
    ("SUP-PEOPLES-CONTROL-COMMITTEE-INSPECTION-RAID", "人民监督委员会、群众检查员、商店突查、企业整改建议、处分移送和地方报复风险", ["peoples_control_committee_case", "public_inspector_roster", "store_spot_check_visit", "enterprise_correction_recommendation", "sanction_referral_note", "local_retaliation_risk"]),
    ("SUP-ARCHIVE-READING-ROOM-DECLASSIFICATION-REQUEST", "档案阅览室、阅档许可、解密申请、个人案卷复制、机关转介和家属平反请求", ["archive_reading_room_slot", "file_access_permit", "declassification_request_docket", "personal_case_copy_order", "security_archive_referral", "family_rehabilitation_request"]),
    ("SUP-ENTERPRISE-DORMITORY-HOSTEL-BED-ROTATION", "企业宿舍、宿舍管理员、床位轮换、青年工人入住、卫生巡查和家属探访限制", ["enterprise_hostel_bed_quota", "dormitory_commandant_shift", "bed_rotation_waitlist", "young_worker_checkin", "hostel_sanitation_inspection", "family_visit_restriction"]),
    ("SUP-VETERINARY-PHARMACY-VACCINE-RURAL-SUPPLY", "兽医药房、牲畜疫苗冷箱、消毒药械、饲料添加剂、巡回兽医路线和药品倒流", ["veterinary_pharmacy_stock", "livestock_vaccine_coldbox", "disinfectant_supply_kit", "feed_additive_allocation", "mobile_vet_route", "vet_drug_diversion_signal"]),
    ("SUP-STATISTICAL-FORM-DEADLINE-REPORTING-BURDEN", "统计表报、催报期限、企业统计员、修正电报、抽查复核和报表负担", ["statistical_form_deadline", "late_report_telegram", "enterprise_statistician_workload", "correction_wire_notice", "sampling_audit_recheck", "reporting_burden_signal"]),
    ("SUP-HOUSING-EXCHANGE-PROPISKA-SWAP-BUREAU", "住房互换局、连环换房、户籍迁移章、离婚分房、非正式补价和住房委员会复核", ["housing_exchange_bureau_case", "mutual_apartment_swap_chain", "propiska_transfer_stamp", "divorce_housing_split", "informal_exchange_payment_signal", "local_housing_committee_review"]),
    ("SUP-INTERNAL-PASSPORT-ADDRESS-HOTEL-REGISTRATION", "内部护照补发、地址局证明、旅馆登记、临时居住章、民警罚款和证件遗失队列", ["internal_passport_reissue", "address_bureau_certificate", "hotel_registration_log", "temporary_residence_stamp", "militia_passport_fine", "lost_document_queue"]),
    ("SUP-LABOR-DISPUTE-COMMISSION-DISMISSAL-BOOK", "劳动争议委员会、劳动手册辞退条款、复职令、工会法律援助、旷工处分和离职补偿", ["labor_dispute_commission_case", "dismissal_article_record", "reinstatement_order", "union_legal_assistance", "absenteeism_disciplinary_note", "severance_calculation"]),
    ("SUP-COMRADE-COURT-PUBLIC-CENSURE-WORKPLACE", "同志审判会、公开谴责、劳动集体会议、轻微违法转介、家庭纠纷调解和民警回访", ["comrade_court_hearing", "public_censure_resolution", "workplace_collective_meeting", "minor_offense_referral", "family_conflict_mediation", "militia_followup_note"]),
    ("SUP-DOSAAF-PRECONSCRIPTION-DRIVING-RADIO-SHOOTING", "DOSAAF驾驶学校、射击场、跳伞俱乐部、预征技能证书、青年无线电课程和兵役机关推荐", ["dosaaf_driving_school_slot", "shooting_range_training", "parachute_club_quota", "preconscription_skill_certificate", "youth_radio_course", "military_commissariat_referral"]),
    ("SUP-CONSUMER-COMPLAINT-BOOK-RETURN-WARRANTY", "消费者意见簿、商店主任书面答复、退换货队列、保修券索赔、商检跟进和短缺替代", ["complaint_book_entry", "shop_director_written_reply", "refund_exchange_queue", "warranty_coupon_claim", "trade_inspection_followup", "shortage_substitution_offer"]),
    ("SUP-SOCIALIST-COMPETITION-HONOR-BOARD-WALL-NEWSPAPER", "社会主义竞赛承诺、班组积分榜、荣誉榜提名、工厂墙报、讽刺海报和超额定额压力", ["socialist_competition_pledge", "brigade_scoreboard_update", "honor_board_nomination", "factory_wall_newspaper_issue", "satire_poster_criticism", "norm_overfulfillment_pressure"]),
    ("SUP-WIRED-RADIO-LOUDSPEAKER-VILLAGE-ANNOUNCEMENT", "有线广播节点、村庄喇叭、地方编辑录音、应急公告线路、广播费欠缴和谣言反制广播", ["wired_radio_node_repair", "village_loudspeaker_schedule", "local_editorial_tape", "emergency_announcement_line", "radiofication_fee_arrears", "rumor_counter_broadcast"]),
    ("SUP-KOMANDIROVKA-TRAVEL-ORDER-PERDIEM-HOTEL", "公务出差令、差旅介绍信、旅费日补、旅馆名额、返程票据和报销审查", ["komandirovka_travel_order", "travel_letter_of_introduction", "per_diem_allowance_claim", "hotel_quota_request", "return_ticket_receipt", "travel_expense_audit"]),
    ("SUP-CASH-ADVANCE-EXPENSE-REPORT-AUDIT", "出纳备用金、预支款、报销单、发票缺口、审计扣款和部门经费冻结", ["cash_desk_petty_fund", "accountable_advance_issue", "expense_report_packet", "missing_receipt_gap", "audit_deduction_order", "department_budget_freeze"]),
    ("SUP-MATERIAL-GATE-PASS-GUARD-WAREHOUSE", "材料出门证、厂门卫、仓库领料单、车皮装卸票、社会主义财产盗窃和保卫科复核", ["material_gate_pass", "plant_guard_checkpoint", "warehouse_issue_slip", "rail_loading_ticket", "gate_pass_theft_signal", "security_department_review"]),
    ("SUP-TYPING-POOL-STENO-CARBON-COPY-FILE", "机关打字室、速记员、复写纸、文件编号、清样校对和案卷装订", ["typing_pool_queue", "stenographer_assignment", "carbon_paper_shortage", "document_number_registry", "proofreading_clean_copy", "file_binding_backlog"]),
    ("SUP-TRANSLATION-INTERPRETER-FOREIGN-CABLE", "翻译处、口译员排班、外文电报、合同术语误译、外交照会校核和外语干部培训", ["translation_bureau_queue", "interpreter_shift_roster", "foreign_language_cable", "contract_term_mistranslation", "diplomatic_note_check", "foreign_language_cadre_training"]),
    ("SUP-AUTHOR-CONTRACT-ROYALTY-PRINT-RUN", "作者合同、稿酬支付、印数核定、编辑退稿、版权出境授权和出版社纸张限额", ["author_contract_registry", "royalty_payment_due", "print_run_approval", "editorial_rejection_note", "foreign_rights_permission", "publisher_paper_quota"]),
    ("SUP-KOLKHOZ-MACHINE-REPAIR-HARVEST-DEADLINE", "集体农庄农机抢修、拖拉机备件、收割期限、燃油票、机务队调度和雨季损失", ["kolkhoz_machine_repair_slot", "tractor_sparepart_request", "harvest_deadline_window", "fuel_coupon_for_machinery", "machine_brigade_dispatch", "rain_delay_crop_loss"]),
    ("SUP-ALIMONY-WAGE-DEDUCTION-BAILIFF-FAMILY", "抚养费扣划、工资代扣、判决执行员、家庭来信、离婚子女登记和单位会计协办", ["alimony_wage_deduction", "payroll_withholding_order", "bailiff_family_case", "family_support_letter", "divorce_child_registry", "enterprise_accountant_assistance"]),
    ("SUP-PARTY-CANDIDATE-MEMBER-RECOMMENDATION-CARD", "候补党员考察、推荐人审查、党证发放、党费稽核、退党申诉和区委发展名额", ["party_candidate_probation_record", "rekomendatsiya_sponsor_check", "party_card_issue", "membership_dues_audit", "expulsion_appeal_docket", "raikom_membership_quota"]),
    ("SUP-INSTITUTION-SEAL-ARCHIVE-ASSET-LEGAL-SUCCESSION", "机构印章交接、法律继承令、编制转隶、资产负债拆分、档案移交和预算账户重开", ["ministry_seal_handover", "legal_successor_order", "staffing_table_transfer", "asset_balance_sheet_split", "archive_file_transfer_act", "budget_account_reopening"]),
    ("SUP-SUPREME-SOVIET-ROLLCALL-QUORUM-AMENDMENT", "最高苏维埃点名表决、法定人数核验、修正案文本合并、代表资格复核、委员会结论和主席团公布", ["supreme_soviet_rollcall_sheet", "quorum_verification", "amendment_text_reconciliation", "deputy_mandate_check", "committee_conclusion_packet", "presidium_promulgation_queue"]),
    ("SUP-CUSTOMS-CARGO-ORIGIN-QUARANTINE-CLEARANCE", "海关货物申报、原产地证明、过境舱单、边境兽医检疫、保税仓位和关税减免复核", ["customs_cargo_declaration", "certificate_of_origin_check", "transit_manifest_control", "border_veterinary_quarantine", "bonded_warehouse_slot", "tariff_exemption_review"]),
    ("SUP-RESEARCH-PILOT-BATCH-MINISTRY-ADOPTION", "科研中试批、部委采用令、院所企业合同、专利实施奖金、计量国家试验和量产放行", ["research_pilot_batch_order", "ministry_adoption_act", "institute_enterprise_contract", "patent_implementation_bonus", "metrology_state_test", "production_series_release"]),
    ("SUP-UNIVERSITY-ASSIGNMENT-MILITARY-CHAIR-DORM", "大学毕业分配、军事教研室训练、宿舍名额、共青团学生推荐、意识形态考试和返乡服务义务", ["university_state_assignment_slot", "military_chair_training_plan", "dormitory_place_allocation", "komsomol_student_recommendation", "ideological_exam_record", "graduate_return_obligation"]),
    ("SUP-MILITARY-RANGE-AMMUNITION-FUEL-AAR", "部队靶场时段、弹药领用卡、野外油料定额、演训复盘、事故安全委员会和预备役运送", ["training_range_slot", "ammunition_draw_card", "field_fuel_norm", "after_action_critique", "safety_violation_board", "reservist_callup_transport"]),
    ("SUP-TV-LIVE-BROADCAST-VIEWER-LETTER-RETRACTION", "电视直播时段、观众来信分拣、编辑事实核验、地方转播延迟、记者证风险和播出更正", ["tv_live_broadcast_slot", "viewer_letter_triage", "editorial_fact_check_file", "regional_relay_delay", "correspondent_accreditation_risk", "broadcast_retraction_notice"]),
    ("SUP-GOSPLAN-LIMIT-FONDY-SUPPLY-ORDER", "国家计委限额证明、基金拨付簿、国家订货供应令、优先类别章、部际调拨电报和季度计划修正", ["plan_limit_certificate", "fondy_allocation_book", "state_order_supply_naryad", "priority_category_stamp", "interministerial_reallocation_wire", "quarterly_plan_amendment_protocol"]),
    ("SUP-LOCAL-SOVIET-ISPOLKOM-AGENDA-PETITION", "地方苏维埃执行委员会会议记录、议程项、代表指示、来信承办卡、市政预算修正和街区工单销号", ["ispolkom_session_protocol", "local_soviet_agenda_item", "deputy_instruction_register", "petition_assignment_card", "municipal_budget_correction", "neighborhood_work_order_closeout"]),
    ("SUP-UTILITY-WINTER-READINESS-PASSPORT-FUEL", "冬季准备护照、区锅炉房检查、热网压力试验、煤炭燃料到货、抢修队名册和居民供热投诉", ["winter_readiness_passport", "district_boiler_inspection", "heat_network_pressure_test", "coal_fuel_delivery_slot", "emergency_repair_brigade_roster", "apartment_complaint_heat_log"]),
    ("SUP-SBERBANK-CASH-WAGE-BOND-LOTTERY", "储蓄银行取款排队、工资现金兑现日、国债认购记录、彩票配额、家庭存款续存和现金计划缺口", ["sberbank_withdrawal_queue", "wage_cash_redemption_day", "state_bond_subscription_record", "lottery_ticket_quota", "household_deposit_rollover", "cash_plan_shortfall_signal"]),
    ("SUP-GOSSTRAKH-CLAIM-ADJUSTER-CROP-PROPERTY", "国家保险理赔员、农作物灾损现场单、财产损害清册、保费收缴路线、赔付队列和道德风险复核", ["gosstrakh_claim_adjuster", "crop_loss_field_act", "property_damage_inventory", "premium_collection_route", "compensation_payout_queue", "moral_hazard_review"]),
    ("SUP-TECHNICAL-SCHOOL-PRACTICUM-ENTERPRISE-MENTOR", "中等技校实习分配、企业师傅名额、车间安全交底、学生助学金、就业承诺和共青团劳动队报告", ["technical_school_practicum_assignment", "enterprise_mentor_slot", "shopfloor_training_safety_brief", "student_stipend_payment", "job_placement_commitment", "komsomol_work_brigade_report"]),
    ("SUP-SANITARY-MARKET-FOOD-LAB-CERTIFICATE", "集市卫生检查、食品化验合格证、肉乳兽医章、食堂留样、污染批次召回和摊贩处罚", ["sanitary_market_inspection", "food_lab_certificate", "meat_dairy_vet_stamp", "canteen_sample_retention", "contaminated_batch_recall", "market_vendor_penalty"]),
    ("SUP-VEHICLE-INSPECTION-TRAFFIC-MILITIA-GARAGE", "车辆技术年检、交通民警登记、驾驶员体检证明、车库许可证队列、备胎电瓶配给和事故责任书", ["vehicle_technical_inspection", "traffic_militia_registration", "driver_medical_certificate", "garage_permit_queue", "spare_tire_battery_allocation", "accident_fault_protocol"]),
]


CLUSTER_BLUEPRINTS = [
    {
        "mechanism_id": "MECHX-ECONOMIC-PLAN-PRICE",
        "title": "计划、价格、财政、企业与短缺经济机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "经济发展规律",
            "产业布局",
            "产业调整",
            "产业结构",
            "税收",
            "工业化",
            "外资和合资和国营等",
            "所有权形式",
            "基本分配制度",
            "国民经济计划编制",
            "国民经济计划执行",
            "跨地区物资调动",
            "跨共和国物资调动",
            "宏观经济",
            "微观经济",
        ],
        "supplemental_groups": ["SUP-PRICE-MONEY", "SUP-SECOND-ECONOMY", "SUP-ELITE-DISTRIBUTION", "SUP-LOCAL-FISCAL"],
        "edge_seed": ("财政压力", "供应稳定", "财政-物资-消费品传导", -0.72, 1),
        "conservation_scope": "财政补贴、工资基金、物资调拨、外汇和价格补贴不得双重计数",
    },
    {
        "mechanism_id": "MECHX-INFORMAL-ECONOMY-QUEUES-ENFORCEMENT",
        "title": "第二经济、消费队列、关系网络和选择性执法机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "第二经济",
            "黑市倒卖",
            "关系网络",
            "消费队列",
            "选择性执法",
            "特供公平感",
        ],
        "supplemental_groups": ["SUP-SECOND-ECONOMY", "SUP-ELITE-DISTRIBUTION", "SUP-LEGAL-ORDER", "SUP-PRICE-MONEY"],
        "edge_seed": ("供应稳定", "群众支持", "非正式供给-公平感-强力整顿传导", -0.53, 1),
        "conservation_scope": "消费品短缺缓冲、关系网络、特供渠道、价格预期和内务部执法能力不得重复占用同一社会承接账本",
    },
    {
        "mechanism_id": "MECHX-GOSBANK-CASH-NONCASH-WAGE-FUND-CREDIT",
        "title": "国家银行、现金非现金分割、工资基金和居民储蓄悬空机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "国家银行信贷配额",
            "现金非现金分割",
            "工资基金控制",
            "居民储蓄悬空",
            "企业结算拖欠",
            "信贷计划纪律",
        ],
        "supplemental_groups": ["SUP-GOSBANK-CASH-CREDIT", "SUP-PRICE-MONEY", "SUP-STATE-ACCEPTANCE-SOFT-BUDGET", "SUP-LABOR-UNION-COLLECTIVE"],
        "edge_seed": ("财政压力", "供应稳定", "国家银行-现金非现金-工资基金传导", -0.52, 2),
        "conservation_scope": "国家银行信贷配额、现金投放、非现金结算、工资基金、居民储蓄和企业拖欠不得重复占用同一货币金融账本",
    },
    {
        "mechanism_id": "MECHX-TAX-BUDGET-REVENUE-SHARING-ARREARS",
        "title": "税收稽核、企业利润上缴、预算留成和财政拖欠机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["流转税征收", "企业利润上缴", "共和国收入留成", "地方非正式收费稽核", "预算拖欠滚转", "税务稽核能力"],
        "supplemental_groups": ["SUP-TAX-BUDGET-REVENUE-SHARING", "SUP-GOSBANK-CASH-CREDIT", "SUP-LOCAL-FISCAL", "SUP-PRICE-MONEY"],
        "edge_seed": ("财政压力", "共和国离心风险", "税收预算-利润上缴-共和国留成传导", 0.46, 2),
        "conservation_scope": "流转税、利润上缴、共和国留成、地方收费、预算拖欠和银行结算不得重复占用同一财政收入账本",
    },
    {
        "mechanism_id": "MECHX-RETAIL-RATIONING-QUEUE-CONSUMER-SUBSTITUTION",
        "title": "零售商业网点、配给票证、消费队列和家庭替代消费机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "零售商业网点",
            "配给票证",
            "消费队列",
            "商业库存短缺",
            "单位福利分配",
            "家庭替代消费",
        ],
        "supplemental_groups": ["SUP-RETAIL-RATIONING-CONSUMER", "SUP-SECOND-ECONOMY", "SUP-PRICE-MONEY", "SUP-MUNICIPAL-UTILITY-SERVICE"],
        "edge_seed": ("供应稳定", "群众支持", "零售配给-消费队列-家庭替代传导", 0.48, 1),
        "conservation_scope": "零售网点、配给票证、单位福利、家庭替代消费、商业库存和黑市缓冲不得重复占用同一消费品分配账本",
    },
    {
        "mechanism_id": "MECHX-CONSUMER-DURABLE-REPAIR-WAITLIST-SPAREPARTS",
        "title": "耐用消费品、家电汽车排队、维修网点和备件黑市机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "耐用消费品排队",
            "家电维修能力",
            "汽车购买队列",
            "备件黑市",
            "身份消费压力",
            "保修服务缺口",
        ],
        "supplemental_groups": ["SUP-CONSUMER-DURABLE-REPAIR", "SUP-QUALITY-REPAIR", "SUP-SECOND-ECONOMY", "SUP-RETAIL-RATIONING-CONSUMER"],
        "edge_seed": ("供应稳定", "群众支持", "耐用品排队-维修备件-身份消费传导", 0.44, 2),
        "conservation_scope": "耐用品产能、维修网点、备件供应、黑市替代、保修服务和身份消费压力不得重复占用同一耐用品服务账本",
    },
    {
        "mechanism_id": "MECHX-COOPERATIVE-LEASE-SELF-FINANCING-ARBITRAGE",
        "title": "合作社、承包租赁、自负盈亏和价格套利机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "合作社合法化",
            "承包租赁",
            "自负盈亏",
            "服务业就业吸纳",
            "价格套利",
            "税收登记缺口",
        ],
        "supplemental_groups": ["SUP-COOPERATIVE-LEASE-SELF-FINANCING", "SUP-PRICE-MONEY", "SUP-SECOND-ECONOMY", "SUP-LEGAL-ORDER"],
        "edge_seed": ("企业执行力", "财政压力", "合作社-承包租赁-价格套利-税收登记传导", -0.47, 2),
        "conservation_scope": "合作社税基、承包租赁、服务业就业、价格套利、执法登记和消费品供应不得重复占用同一准市场化账本",
    },
    {
        "mechanism_id": "MECHX-COOPERATIVE-URBAN-SERVICE-LICENSE-QUALITY-PRICE",
        "title": "城市合作社服务许可、摊位租金、质量投诉和价格公示机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["城市服务合作社许可", "市场摊位租金", "服务质量投诉", "价格公示合规", "合作社税票", "市政检查队列"],
        "supplemental_groups": ["SUP-COOPERATIVE-URBAN-SERVICE-LICENSE-QUALITY", "SUP-COOPERATIVE-LEASE-SELF-FINANCING", "SUP-MUNICIPAL-UTILITY-SERVICE", "SUP-MVD-ECONOMIC-CRIME-PUBLIC-ORDER"],
        "edge_seed": ("企业执行力", "群众支持", "城市合作社-服务许可-质量价格传导", 0.41, 2),
        "conservation_scope": "合作社许可、摊位租金、税票登记、价格公示、质量投诉和市政检查不得重复占用同一城市服务监管账本",
    },
    {
        "mechanism_id": "MECHX-INFRA-LOGISTICS-ENERGY",
        "title": "基础设施、运输、能源、仓储和通信能力机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["基础设施", "道路", "桥梁", "铁路建设", "基础设施和道路桥梁和铁路建设与经济发展和社会治安的关系", "物流运输", "规范化和标准化"],
        "supplemental_groups": ["SUP-ENERGY", "SUP-STORAGE-COLDCHAIN", "SUP-TELECOM-DATA", "SUP-QUALITY-REPAIR"],
        "edge_seed": ("供应稳定", "企业执行力", "运输能源瓶颈与计划反馈", 0.62, 2),
        "conservation_scope": "铁路、道路、桥梁、能源、仓储、冷链和通信投资能力使用同一建设能力池",
    },
    {
        "mechanism_id": "MECHX-RAIL-FREIGHT-DISPATCH-ROLLING-STOCK-PRIORITY",
        "title": "铁路货运调度、车皮周转、机车维修和跨区装车优先权机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["铁路货运调度优先权", "车皮周转", "机车维修积压", "铁路燃料配给", "跨共和国装车配额", "货场拥堵"],
        "supplemental_groups": ["SUP-RAIL-FREIGHT-DISPATCH-ROLLING-STOCK", "SUP-HIGH-TECH-TRANSPORT", "SUP-ENERGY", "SUP-STORAGE-COLDCHAIN"],
        "edge_seed": ("供应稳定", "企业执行力", "铁路调度-车皮周转-跨区调拨传导", 0.54, 2),
        "conservation_scope": "铁路车皮、机车维修、燃料配给、货场装卸、冷链仓储和跨区调拨不得重复占用同一铁路运力账本",
    },
    {
        "mechanism_id": "MECHX-ENERGY-EXPORT-FOREX-IMPORT-DEPENDENCY",
        "title": "能源出口、外汇约束、进口设备依赖和经互会结算机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "能源出口",
            "外汇约束",
            "进口设备依赖",
            "管道能力",
            "经互会结算",
            "油气价格冲击",
        ],
        "supplemental_groups": ["SUP-ENERGY", "SUP-PRICE-MONEY", "SUP-QUALITY-REPAIR", "SUP-LOCAL-FISCAL"],
        "edge_seed": ("国际环境", "财政压力", "能源出口-外汇-进口设备约束传导", -0.58, 3),
        "conservation_scope": "能源出口收入、外汇、进口设备、备件、经互会结算和管道建设能力不得重复占用同一外部约束账本",
    },
    {
        "mechanism_id": "MECHX-OIL-GAS-MINISTRY-PIPELINE-MAINTENANCE-RESOURCE-RENT",
        "title": "石油天然气部委、油田递减、管道维修和共和国资源租金机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["油气部委配额", "油田递减率", "管道维修积压", "共和国资源租金诉求", "能源硬通货账户", "冬季燃料优先权"],
        "supplemental_groups": ["SUP-OIL-GAS-MINISTRY-PIPELINE-MAINTENANCE", "SUP-ENERGY", "SUP-UNION-TREATY-SOVEREIGNTY-FISCAL", "SUP-QUALITY-REPAIR"],
        "edge_seed": ("国际环境", "财政压力", "油气部委-管道维修-资源租金传导", -0.50, 3),
        "conservation_scope": "油气出口收入、管道维修、共和国资源租金、冬季燃料、硬通货账户和备件采购不得重复占用同一能源财政账本",
    },
    {
        "mechanism_id": "MECHX-STATE-ACCEPTANCE-QUALITY-SOFT-BUDGET",
        "title": "国家验收、质量控制、软预算约束和企业囤积机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "国家验收",
            "质量控制",
            "软预算约束",
            "企业囤积",
            "供货合同纪律",
            "亏损企业兜底",
        ],
        "supplemental_groups": ["SUP-STATE-ACCEPTANCE-SOFT-BUDGET", "SUP-QUALITY-REPAIR", "SUP-PRICE-MONEY", "SUP-STORAGE-COLDCHAIN"],
        "edge_seed": ("机关执行率", "企业执行力", "国家验收-质量控制-软预算约束传导", 0.50, 2),
        "conservation_scope": "国家验收人员、维修备件、流动资金、亏损兜底、仓储库存和供货合同纪律不得重复占用同一企业治理账本",
    },
    {
        "mechanism_id": "MECHX-SOCIAL-LIFE-DEMOGRAPHY",
        "title": "住房、就业、人口、家庭、卫生和群众生活机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["社会发展规律", "住房供应", "就业岗位供应", "城镇化", "人口流动", "高等教育普及率", "青年问题", "社区问题", "群众生活"],
        "supplemental_groups": ["SUP-HEALTH-WELFARE", "SUP-FAMILY-DEMOGRAPHY", "SUP-PROPISKA", "SUP-FOOD-CHILD"],
        "edge_seed": ("供应稳定", "群众支持", "住房-就业-家庭-生活稳定传导", 0.66, 2),
        "conservation_scope": "住房、托幼、医疗、学校供餐、就业安置和城市服务不得重复消耗同一地方服务能力",
    },
    {
        "mechanism_id": "MECHX-WOMEN-CHILDCARE-FAMILY-LABOR-FERTILITY",
        "title": "妇女劳动参与、托幼名额、产假家庭政策和生育趋势机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["妇女轮班负担", "托幼名额短缺", "产假家庭政策", "家庭支持转移", "离婚压力指标", "生育政策反应"],
        "supplemental_groups": ["SUP-WOMEN-CHILDCARE-FAMILY-LABOR", "SUP-FAMILY-DEMOGRAPHY", "SUP-HEALTH-WELFARE", "SUP-MUNICIPAL-UTILITY-SERVICE"],
        "edge_seed": ("供应稳定", "群众支持", "妇女劳动-托幼名额-家庭生育传导", 0.43, 3),
        "conservation_scope": "托幼名额、产假待遇、妇女就业、家庭补助、基层医疗和城市服务不得重复占用同一家庭劳动账本",
    },
    {
        "mechanism_id": "MECHX-HOUSING-CONSTRUCTION-MATERIAL-QUALITY-ALLOCATION",
        "title": "住房建设、建筑材料、未完工程、施工质量和分配公平机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "住房竣工率",
            "建筑材料短缺",
            "未完工程存量",
            "施工质量缺陷",
            "住房维修队列",
            "住房分配公平争议",
        ],
        "supplemental_groups": ["SUP-HOUSING-CONSTRUCTION-MATERIAL", "SUP-QUALITY-REPAIR", "SUP-MUNICIPAL-UTILITY-SERVICE", "SUP-LOCAL-FISCAL"],
        "edge_seed": ("供应稳定", "群众支持", "住房建设-材料质量-分配公平传导", 0.55, 3),
        "conservation_scope": "建筑材料、施工队伍、维修备件、地方财政、住房分配名额和城市服务能力不得重复占用同一住房建设账本",
    },
    {
        "mechanism_id": "MECHX-PROPISKA-URBAN-SERVICES-MIGRATION-CONTROL",
        "title": "户籍居住许可、城市服务、非法居住和人口控制机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "户籍居住许可",
            "城市服务资格",
            "非法居住",
            "人口控制",
            "地方财政承接",
            "城市供应压力",
        ],
        "supplemental_groups": ["SUP-PROPISKA", "SUP-FAMILY-DEMOGRAPHY", "SUP-LOCAL-FISCAL", "SUP-LEGAL-ORDER"],
        "edge_seed": ("供应稳定", "群众支持", "居住许可-城市服务-非法居住压力传导", 0.44, 2),
        "conservation_scope": "住房指标、城市服务、居住许可、地方财政和基层执法能力不得重复占用同一城市承接账本",
    },
    {
        "mechanism_id": "MECHX-CENSUS-MIGRATION-LABOR-BALANCE-STATISTICS",
        "title": "人口普查、迁移登记、劳动平衡表和城市服务统计机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["人口普查作业", "迁移登记积压", "劳动平衡表", "共和国人口报表", "城市服务统计", "抽样偏差校正"],
        "supplemental_groups": ["SUP-CENSUS-MIGRATION-LABOR-BALANCE-STATISTICS", "SUP-PROPISKA", "SUP-TELECOM-DATA", "SUP-LOCAL-FISCAL"],
        "edge_seed": ("公开性压力", "供应稳定", "人口普查-迁移登记-劳动平衡传导", 0.42, 3),
        "conservation_scope": "人口普查、迁移登记、劳动平衡表、共和国报表、城市服务统计和抽样校正不得重复占用同一人口统计账本",
    },
    {
        "mechanism_id": "MECHX-MUNICIPAL-UTILITY-HEATING-TRANSPORT-SERVICE",
        "title": "城市供热、水电、公共交通、维修积压和地方服务财政机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "城市供热",
            "水电中断",
            "公共交通能力",
            "维修积压",
            "公用事业收费",
            "地方服务财政",
        ],
        "supplemental_groups": ["SUP-MUNICIPAL-UTILITY-SERVICE", "SUP-LOCAL-FISCAL", "SUP-QUALITY-REPAIR", "SUP-LEGAL-ORDER"],
        "edge_seed": ("供应稳定", "危机热度", "城市供热-水电交通-维修积压传导", -0.50, 2),
        "conservation_scope": "供热水电、公交运力、维修备件、地方服务财政、公用事业收费和基层治安不得重复占用同一城市服务账本",
    },
    {
        "mechanism_id": "MECHX-PUBLIC-HEALTH-ALCOHOL-LABOR-FISCAL",
        "title": "公共卫生、反酗酒、劳动纪律和财政收入机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "反酗酒",
            "公共卫生",
            "劳动出勤",
            "酒类财政收入",
            "非法酿酒",
            "基层执法过载",
        ],
        "supplemental_groups": ["SUP-HEALTH-WELFARE", "SUP-FAMILY-DEMOGRAPHY", "SUP-PRICE-MONEY", "SUP-LEGAL-ORDER"],
        "edge_seed": ("财政压力", "企业执行力", "反酗酒-公共卫生-劳动出勤-预算收入传导", -0.49, 2),
        "conservation_scope": "酒类财政收入、医疗卫生能力、劳动纪律检查、家庭压力和基层执法能力不得重复占用同一社会治理账本",
    },
    {
        "mechanism_id": "MECHX-PENSION-PHARMACY-POLYCLINIC-ELDERLY-CARE",
        "title": "养老金、药品供应、基层门诊、老人照护和医疗排队机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "养老金支付可靠性",
            "药品供应短缺",
            "基层门诊排队",
            "老人照护负担",
            "伤残待遇资格",
            "转诊瓶颈",
        ],
        "supplemental_groups": ["SUP-PENSION-PHARMACY-SOCIAL-CARE", "SUP-HEALTH-WELFARE", "SUP-DEMOBILIZATION-VETERAN-HOUSING", "SUP-RETAIL-RATIONING-CONSUMER"],
        "edge_seed": ("财政压力", "群众支持", "养老金-药品供应-基层门诊传导", 0.42, 2),
        "conservation_scope": "养老金、药品库存、基层门诊、老人照护、伤残待遇和转诊能力不得重复占用同一社会保障账本",
    },
    {
        "mechanism_id": "MECHX-LABOR-COLLECTIVE-UNION-MINER-ACTION",
        "title": "劳动集体、工会调停、工资拖欠和矿工行动机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "劳动集体",
            "工会调停",
            "工资拖欠",
            "矿工行动",
            "工作安全诉求",
            "企业福利负担",
        ],
        "supplemental_groups": ["SUP-LABOR-UNION-COLLECTIVE", "SUP-HEALTH-WELFARE", "SUP-SECOND-ECONOMY", "SUP-LEGAL-ORDER"],
        "edge_seed": ("企业执行力", "危机热度", "劳动集体-工资拖欠-工会调停-矿工行动传导", -0.56, 2),
        "conservation_scope": "工资基金、企业福利、工会调停、矿区供应、劳动安全整改和基层治安能力不得重复占用同一劳动承接账本",
    },
    {
        "mechanism_id": "MECHX-INDUSTRIAL-WORKPLACE-SAFETY-INSPECTION-ACCIDENT",
        "title": "工业劳动安全、事故检查、工伤补偿和停产整改机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["劳动安全检查", "工伤补偿", "事故停产令", "安全设备短缺", "车间申诉渠道", "工资基金安全扣减"],
        "supplemental_groups": ["SUP-INDUSTRIAL-WORKPLACE-SAFETY-INSPECTION", "SUP-LABOR-UNION-COLLECTIVE", "SUP-ECOLOGY", "SUP-QUALITY-REPAIR"],
        "edge_seed": ("企业执行力", "危机热度", "劳动安全-事故检查-停产整改传导", -0.48, 2),
        "conservation_scope": "安全设备、停产整改、工伤补偿、工资基金、质量维修和工会申诉不得重复占用同一劳动安全账本",
    },
    {
        "mechanism_id": "MECHX-MONOTOWN-ENTERPRISE-SOCIAL-SERVICE-LOCKIN",
        "title": "单一工业城市、厂办社会、企业福利和区域就业锁定机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "单一工业城市依赖",
            "厂办社会负担",
            "区域就业锁定",
            "产业单一化",
            "企业住房诊所学校",
            "地方预算企业绑定",
        ],
        "supplemental_groups": ["SUP-MONOTOWN-ENTERPRISE-SOCIAL", "SUP-LABOR-UNION-COLLECTIVE", "SUP-HOUSING-CONSTRUCTION-MATERIAL", "SUP-LOCAL-FISCAL"],
        "edge_seed": ("企业执行力", "群众支持", "单一工业城市-厂办社会-就业锁定传导", 0.47, 3),
        "conservation_scope": "企业福利、地方预算、住房诊所学校、区域就业、产业转型和工会承接不得重复占用同一单一城市账本",
    },
    {
        "mechanism_id": "MECHX-RURAL-AGRICULTURE-FOOD",
        "title": "农村、农业、食品供给和采购补贴机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["农村发展", "农业问题"],
        "supplemental_groups": ["SUP-STORAGE-COLDCHAIN", "SUP-FOOD-CHILD"],
        "edge_seed": ("财政压力", "群众支持", "农业采购价-食品供应-城市稳定传导", 0.58, 2),
        "conservation_scope": "农业采购补贴、粮食进口、仓储损耗和城市供应补贴使用同一食品供给账本",
    },
    {
        "mechanism_id": "MECHX-RURAL-PRIVATE-PLOT-INPUTS-PROCUREMENT",
        "title": "私人小块地、集体农庄激励、农资燃料和采购履约机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "私人小块地",
            "集体农庄激励",
            "农机维修",
            "化肥燃料分配",
            "季节劳力瓶颈",
            "农村道路市场接入",
        ],
        "supplemental_groups": ["SUP-PRIVATE-PLOT-AGRO-INPUTS", "SUP-STORAGE-COLDCHAIN", "SUP-FOOD-CHILD", "SUP-QUALITY-REPAIR"],
        "edge_seed": ("供应稳定", "群众支持", "私人小块地-农资燃料-采购履约传导", 0.46, 2),
        "conservation_scope": "私人小块地供给、集体农庄激励、农机维修、化肥燃料、季节劳力和农村道路运力不得重复占用同一农业承接账本",
    },
    {
        "mechanism_id": "MECHX-IRRIGATION-LAND-MELIORATION-SOIL-WATER-RIGHTS",
        "title": "农田水利、土地改良、排盐排水和共和国水权机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["灌溉泵站", "土地改良计划", "土壤盐碱排水", "共和国水权", "渠道维修积压", "作物水分胁迫"],
        "supplemental_groups": ["SUP-IRRIGATION-LAND-MELIORATION-SOIL-WATER", "SUP-PRIVATE-PLOT-AGRO-INPUTS", "SUP-ECOLOGY", "SUP-LOCAL-FISCAL"],
        "edge_seed": ("供应稳定", "共和国离心风险", "农田水利-土地改良-共和国水权传导", -0.42, 3),
        "conservation_scope": "灌溉泵站、土地改良、排盐排水、渠道维修、水权协调、化肥燃料和地方财政不得重复占用同一农业水利账本",
    },
    {
        "mechanism_id": "MECHX-POLITICAL-SYSTEM-LEGALITY",
        "title": "苏联政治体制、党政关系、宪制和法制改革机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "政治发展规律",
            "苏联社会主义政治体制运行规律",
            "党政分离",
            "党政机制改革",
            "长期政治路线约束",
            "党的中央全会约束",
            "宪法修改",
            "总统制",
            "多党制",
            "持不同政见者",
            "党领导一切原则",
            "西化派",
            "政治创新",
        ],
        "supplemental_groups": ["SUP-SOCIALIST-LEGALITY", "SUP-HISTORY-MEMORY"],
        "edge_seed": ("全党团结", "保守派压力", "党政分离-干部怨气-执行折扣传导", -0.63, 1),
        "conservation_scope": "党、苏维埃、部长会议、法院、检察机关和共和国权限不得在同一事项上重复授权",
    },
    {
        "mechanism_id": "MECHX-CENTRAL-COMMITTEE-PLENUM-PARTY-CONGRESS-LINE-MANDATE",
        "title": "中央全会、党代会、路线授权、党章程序和议题表决纪律机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["中央全会授权", "党代会代表名额", "党纲修订", "党章程序守门", "议题表决纪律", "路线决议约束"],
        "supplemental_groups": ["SUP-CENTRAL-COMMITTEE-PLENUM-PARTY-CONGRESS", "SUP-CADRE-NOMENKLATURA-SUCCESSION", "SUP-SOCIALIST-LEGALITY", "SUP-PARTY-DISCIPLINE-CORRUPTION"],
        "edge_seed": ("全党团结", "总书记权威", "中央全会-党代会-路线授权传导", 0.53, 2),
        "conservation_scope": "中央全会授权、党代会代表名额、党章程序、路线决议、干部任免和纪律处分不得重复占用同一党内授权账本",
    },
    {
        "mechanism_id": "MECHX-CONGRESS-ELECTION-SOVIET-DEPUTY-PARTY-LIST",
        "title": "人民代表选举、最高苏维埃议程、代表问责和党内名单协调机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["人民代表选举竞争", "最高苏维埃议程控制", "代表问责会议", "党内名单协调", "竞选公开压力", "立法否决风险"],
        "supplemental_groups": ["SUP-CONGRESS-ELECTION-SOVIET-DEPUTY", "SUP-POLITICAL-CLUB-FRONT-MOVEMENT", "SUP-SOCIALIST-LEGALITY", "SUP-MEDIA-RUMOR-CREDIBILITY"],
        "edge_seed": ("公开性压力", "全党团结", "人民代表选举-最高苏维埃-党内路线传导", 0.47, 1),
        "conservation_scope": "选举组织、代表问责、最高苏维埃议程、党内名单协调、媒体版面和立法审查不得重复占用同一政治程序账本",
    },
    {
        "mechanism_id": "MECHX-DISSIDENT-PSYCHIATRY-EMIGRATION-RIGHTS-REVIEW",
        "title": "持不同政见者、精神病院滥用复查、出境签证和人权监督机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["异见公开声明", "精神病院滥用复查", "出境签证申诉", "人权监督信号", "拒签案件队列", "克格勃侦控边界"],
        "supplemental_groups": ["SUP-DISSIDENT-PSYCHIATRY-EMIGRATION-RIGHTS", "SUP-SOCIALIST-LEGALITY", "SUP-SECURITY-OVERLAP", "SUP-TOURISM-CONTACT"],
        "edge_seed": ("公开性压力", "国际环境", "异见权利-出境申诉-侦控边界传导", 0.45, 1),
        "conservation_scope": "异见案件、精神病院复查、出境签证、人权监督、克格勃侦控和司法救济不得重复占用同一权利治理账本",
    },
    {
        "mechanism_id": "MECHX-POLITICAL-CLUB-FRONT-MOVEMENT-AGENDA",
        "title": "政治俱乐部、人民阵线、非正式协会和议程竞争机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "政治俱乐部",
            "人民阵线",
            "非正式协会",
            "公民委员会",
            "罢工委员会连接",
            "议程竞争",
        ],
        "supplemental_groups": ["SUP-POLITICAL-CLUB-FRONT-MOVEMENT", "SUP-MEDIA-RUMOR-CREDIBILITY", "SUP-SOCIALIST-LEGALITY", "SUP-HISTORY-MEMORY"],
        "edge_seed": ("公开性压力", "全党团结", "政治俱乐部-人民阵线-议程竞争传导", -0.50, 1),
        "conservation_scope": "政治俱乐部登记、人民阵线动员、媒体版面、法制吸收、基层解释和罢工委员会连接不得重复占用同一社会组织账本",
    },
    {
        "mechanism_id": "MECHX-DECISION-PROCESS-DOCUMENT",
        "title": "预研、批示、政治局审议、办文和部门执行机制簇",
        "status": "approved",
        "evidence_grade": "B",
        "domains": ["苏联人事组织程序", "苏联和苏共最高决策流程", "从预研到制定政策", "总书记批示", "政治局投票", "具体部门执行", "公文流转", "办文", "巡视或检查或督导或指导或工作组", "后台衔接"],
        "supplemental_groups": [],
        "edge_seed": ("总书记权威", "机关执行率", "政治局会议-修正意见-文件正文-执行复查传导", 0.68, 1),
        "conservation_scope": "会前沟通、正式会议、文件正文、承办机关、下月复查必须引用同一文件链",
    },
    {
        "mechanism_id": "MECHX-CADRE-NOMENKLATURA-RETIREMENT-SUCCESSION",
        "title": "干部任免、职务名录、老干部退休和接班梯队机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "职务名录任免",
            "老干部退休",
            "接班梯队",
            "地方庇护网络",
            "干部否决权",
            "青年干部提拔",
        ],
        "supplemental_groups": ["SUP-CADRE-NOMENKLATURA-SUCCESSION", "SUP-ELITE-DISTRIBUTION", "SUP-KNOWLEDGE-PRODUCTION"],
        "edge_seed": ("总书记权威", "机关执行率", "干部任免-老干部退休-接班梯队传导", 0.52, 1),
        "conservation_scope": "职务名录、退休安置、接班梯队、地方庇护网络、干部培训和特供福利不得重复占用同一人事组织账本",
    },
    {
        "mechanism_id": "MECHX-STATISTICAL-TRUTH-INFORMATION-SYSTEM",
        "title": "统计真实性、信息系统、上报失真和计划质量机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "统计真实性",
            "上报失真",
            "行政信息时滞",
            "计划质量",
            "计算机化办公核验",
            "统计核验能力",
        ],
        "supplemental_groups": ["SUP-TELECOM-DATA", "SUP-KNOWLEDGE-PRODUCTION", "SUP-QUALITY-REPAIR"],
        "edge_seed": ("公开性压力", "机关执行率", "统计真实性-信息时滞-计划质量传导", 0.57, 2),
        "conservation_scope": "统计调查、计算机化办公、电话电报网络、计划数据、媒体公开和承办复查使用同一信息处理与核验能力池",
    },
    {
        "mechanism_id": "MECHX-INSTITUTIONAL-REFORM-RESPONSIBILITY",
        "title": "机构撤并、新设部门、职责划分和大部制改革机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["新设部门与旧有部门的机构和职责衔接", "例如石油工业部拆分为政府职能石油局和企业职能石油总公司", "大部制改革"],
        "supplemental_groups": [],
        "edge_seed": ("机关执行率", "企业执行力", "机构职责衔接-承办折扣传导", 0.56, 2),
        "conservation_scope": "同一职能不得同时由旧部委、新局、总公司和共和国机关重复结算",
    },
    {
        "mechanism_id": "MECHX-MINISTRY-CORPORATION-SPLIT-REGULATORY-ASSET-TRANSFER",
        "title": "部委拆分、监管局与总公司、资产移交和干部转隶机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["部委职能拆分", "监管局授权", "国家总公司资产负债表", "资产移交协议", "干部岗位转隶", "旧部委抵触"],
        "supplemental_groups": ["SUP-MINISTRY-CORPORATION-SPLIT-REGULATORY", "SUP-STATE-ACCEPTANCE-SOFT-BUDGET", "SUP-CADRE-NOMENKLATURA-SUCCESSION", "SUP-LOCAL-FISCAL"],
        "edge_seed": ("机关执行率", "企业执行力", "部委拆分-监管局总公司-资产移交传导", 0.50, 2),
        "conservation_scope": "监管授权、总公司资产、干部岗位、预算接口、旧部委职权和共和国承接不得重复占用同一机构改组账本",
    },
    {
        "mechanism_id": "MECHX-MILITARY-SECURITY-COMMAND",
        "title": "军队、党对军队领导、军队国家化、训练动员和安全边界机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["军事发展规律", "军队征兵", "军队复员", "境外和国内的军事调动和行动", "军队各种规模演习", "军兵种训练", "党对军队的领导", "军队国家化", "武装力量政治情绪", "武装力量态度", "武装力量调动", "军队机制改革", "美西方对苏联特工渗透和破坏"],
        "supplemental_groups": ["SUP-AFGHAN", "SUP-DEFENSE-INDUSTRY", "SUP-SECURITY-OVERLAP", "SUP-BORDER"],
        "edge_seed": ("财政压力", "军队服从", "军费-军队态度-财政挤出传导", -0.64, 2),
        "conservation_scope": "军费、军转民、复员安置、征兵、演习和驻外集群使用同一国防与人力账本",
    },
    {
        "mechanism_id": "MECHX-CONSCRIPTION-DRAFT-EVASION-RESERVE-MEDICAL-BOARD",
        "title": "征兵配额、逃避兵役、学生缓征、体检委员会和预备役登记机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["征兵配额计划", "逃避兵役信号", "学生缓征政策", "体检委员会豁免", "预备役动员登记", "军营欺凌申诉"],
        "supplemental_groups": ["SUP-CONSCRIPTION-DRAFT-EVASION-RESERVE-MEDICAL", "SUP-MILITARY-TRAINING-LOGISTICS-ACCIDENT", "SUP-HIGHER-ED-YOUTH-ASSIGNMENT", "SUP-DEMOBILIZATION-VETERAN-HOUSING"],
        "edge_seed": ("军队服从", "群众支持", "征兵配额-缓征体检-预备役登记传导", 0.40, 2),
        "conservation_scope": "征兵配额、学生缓征、体检豁免、预备役登记、军营申诉和军属安置不得重复占用同一军事人力账本",
    },
    {
        "mechanism_id": "MECHX-MILITARY-TRAINING-LOGISTICS-ACCIDENT-READINESS",
        "title": "军队演习训练、后勤消耗、事故善后和战备折损机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["演习后勤消耗", "训练事故率", "战备折损风险", "军地协调", "弹药燃油消耗", "事故补偿负担"],
        "supplemental_groups": ["SUP-MILITARY-TRAINING-LOGISTICS-ACCIDENT", "SUP-AFGHAN", "SUP-DEFENSE-INDUSTRY", "SUP-EMERGENCY"],
        "edge_seed": ("财政压力", "军队服从", "军训演习-后勤消耗-事故善后传导", -0.47, 2),
        "conservation_scope": "演习训练、弹药燃油、后勤维修、事故补偿、军地协调和战备储备不得重复占用同一军事后勤账本",
    },
    {
        "mechanism_id": "MECHX-DEMOBILIZATION-VETERAN-HOUSING-EMPLOYMENT",
        "title": "复员军人、军官住房、军属安置和驻外集群撤回机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "复员军人再融入",
            "军官住房队列",
            "军属安置",
            "驻外集群撤回",
            "军衔身份转接",
            "预备役社会网络",
        ],
        "supplemental_groups": ["SUP-DEMOBILIZATION-VETERAN-HOUSING", "SUP-AFGHAN", "SUP-HEALTH-WELFARE", "SUP-PROPISKA"],
        "edge_seed": ("军队服从", "群众支持", "复员军人-住房就业-军属安置传导", 0.43, 3),
        "conservation_scope": "复员安置、军官住房、军属保障、撤回驻军、医疗救助、就业岗位和地方户籍服务不得重复占用同一军转社会账本",
    },
    {
        "mechanism_id": "MECHX-SECURITY-ORG-OVERLAP-PROCURACY-BORDER",
        "title": "强力机关职责重叠、检察约束、情报通道和边防机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "克格勃内务部重叠",
            "格鲁情报通道",
            "检察监督约束",
            "边防权限",
            "安全化过载",
            "部门竞争",
        ],
        "supplemental_groups": ["SUP-SECURITY-OVERLAP", "SUP-SOCIALIST-LEGALITY", "SUP-BORDER", "SUP-LEGAL-ORDER"],
        "edge_seed": ("保守派压力", "机关执行率", "强力机关重叠-检察约束-信息通道传导", -0.51, 1),
        "conservation_scope": "克格勃、内务部、格鲁、边防、检察监督和地方党委不得重复申报同一安全处置与情报能力",
    },
    {
        "mechanism_id": "MECHX-COUNTERINTELLIGENCE-SABOTAGE-PENETRATION-ATTRIBUTION",
        "title": "反间防破坏、证据归因、军工保密和安全化过载机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["反间案件复核", "破坏归因证据", "军工厂保密缺口", "外部渗透信号", "内部结构原因闸", "安全化过载反噬"],
        "supplemental_groups": ["SUP-COUNTERINTELLIGENCE-SABOTAGE-PENETRATION", "SUP-SECURITY-OVERLAP", "SUP-CLOSED-CITY", "SUP-MEDIA-RUMOR-CREDIBILITY"],
        "edge_seed": ("国际环境", "机关执行率", "反间防破坏-归因审查-安全化传导", 0.41, 1),
        "conservation_scope": "反间侦查、证据核验、军工保密、媒体澄清、内部原因审查和强力处置不得重复占用同一安全归因账本",
    },
    {
        "mechanism_id": "MECHX-GRASSROOTS-CADRE-MOTIVE",
        "title": "基层党组织、基层政权、入党参军动机和干部政治教育机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "基层党组织",
            "基层政权",
            "入党动机",
            "参军动机",
            "干部队伍政治教育",
            "干部培训",
            "基层党支部会议质量",
            "基层苏维埃服务能力",
            "共青团推荐通道",
            "干部政治学习出勤",
        ],
        "supplemental_groups": ["SUP-GRASSROOTS-PARTY-KOMSOMOL-RECRUITMENT", "SUP-HIGHER-ED-YOUTH-ASSIGNMENT", "SUP-PARTY-DISCIPLINE-CORRUPTION", "SUP-MUNICIPAL-UTILITY-SERVICE"],
        "edge_seed": ("群众支持", "全党团结", "基层党支部-共青团推荐-入党参军动机传导", 0.48, 2),
        "conservation_scope": "基层干部、党支部会议、共青团推荐、军队政治机关、地方苏维埃服务和干部学习时间不得重复申报同一组织动员能力",
    },
    {
        "mechanism_id": "MECHX-PARTY-DISCIPLINE-CORRUPTION-INSPECTION",
        "title": "党纪监察、反腐案件、干部特权审计和选择性整肃机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["党纪监察案件", "反腐运动", "干部特权审计", "巡查组压力", "选择性整肃风险", "财产申报缺口"],
        "supplemental_groups": ["SUP-PARTY-DISCIPLINE-CORRUPTION", "SUP-CADRE-NOMENKLATURA-SUCCESSION", "SUP-ELITE-DISTRIBUTION", "SUP-COMPLAINT-PROCURACY-ARBITRATION"],
        "edge_seed": ("公开性压力", "全党团结", "党纪监察-反腐审计-干部整肃传导", 0.45, 1),
        "conservation_scope": "党纪案件、巡查组、干部审计、财产申报、群众举报和组织处理不得重复占用同一党内监督账本",
    },
    {
        "mechanism_id": "MECHX-CULTURE-IDEOLOGY-MEDIA",
        "title": "文化、意识形态、传媒、青年、理论和历史记忆机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "文化发展规律",
            "美国和西方意识形态渗透",
            "美国和西方文化渗透",
            "大学生意识形态教育",
            "信仰教育",
            "文化创新",
            "理论创新",
            "科学共产主义",
            "马克思列宁主义哲学",
            "马克思列宁主义政治经济学",
            "斯大林问题",
            "肃反运动及其扩大化",
            "意见领袖",
            "著名学者",
            "电视媒体",
            "互联网及传媒学应用",
        ],
        "supplemental_groups": ["SUP-RELIGION", "SUP-HISTORY-MEMORY", "SUP-SPORTS-SOFTPOWER", "SUP-KNOWLEDGE-PRODUCTION"],
        "edge_seed": ("公开性压力", "群众支持", "公开性-历史记忆-理论解释传导", 0.52, 2),
        "conservation_scope": "媒体公开、理论创新、党史重估、宗教开放和青年教育共享同一合法性冲击账本",
    },
    {
        "mechanism_id": "MECHX-CREATIVE-UNION-CENSORSHIP-SAMIZDAT-INTELLIGENTSIA",
        "title": "作协影协剧协、编辑审查、地下出版和知识界声望机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["作协路线表决", "编辑审查队列", "出版配额分配", "地下与境外出版流", "知识界声望", "禁演撤稿"],
        "supplemental_groups": ["SUP-CREATIVE-UNION-CENSORSHIP-SAMIZDAT", "SUP-MEDIA-RUMOR-CREDIBILITY", "SUP-HISTORY-MEMORY", "SUP-KNOWLEDGE-PRODUCTION"],
        "edge_seed": ("公开性压力", "群众支持", "创作协会-审查队列-地下出版传导", 0.42, 1),
        "conservation_scope": "创作协会名额、出版配额、审查队列、媒体版面、地下传播处置和知识界座谈不得重复占用同一文化表达账本",
    },
    {
        "mechanism_id": "MECHX-PARTY-SCHOOL-THEORY-CURRICULUM-LEGITIMACY",
        "title": "党校课程、科学共产主义、马列哲学、政治经济学和理论创新机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["党校理论课程", "科学共产主义模块", "马克思列宁主义哲学课", "政治经济学改革争论", "理论创新草案", "干部解释能力"],
        "supplemental_groups": ["SUP-PARTY-SCHOOL-THEORY-CURRICULUM", "SUP-KNOWLEDGE-PRODUCTION", "SUP-CENTRAL-COMMITTEE-PLENUM-PARTY-CONGRESS", "SUP-GRASSROOTS-PARTY-KOMSOMOL-RECRUITMENT"],
        "edge_seed": ("全党团结", "保守派压力", "党校理论-政治经济学争论-干部解释传导", -0.44, 2),
        "conservation_scope": "党校课时、理论权威、干部学习、宣传解释、党内路线授权和基层动员不得重复占用同一理论解释账本",
    },
    {
        "mechanism_id": "MECHX-HIGHER-EDUCATION-YOUTH-ASSIGNMENT-IDEOLOGY",
        "title": "高校扩招、毕业分配、共青团网络和青年意识形态机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "高校扩招",
            "毕业分配",
            "共青团网络",
            "学生住房",
            "青年意识形态课程",
            "校园公开讨论",
        ],
        "supplemental_groups": ["SUP-HIGHER-ED-YOUTH-ASSIGNMENT", "SUP-KNOWLEDGE-PRODUCTION", "SUP-MEDIA-RUMOR-CREDIBILITY", "SUP-PROPISKA"],
        "edge_seed": ("公开性压力", "群众支持", "高校青年-毕业分配-意识形态承接传导", 0.45, 2),
        "conservation_scope": "高校名额、毕业分配岗位、学生住房、共青团动员、思想课程和校园公开讨论不得重复占用同一青年教育账本",
    },
    {
        "mechanism_id": "MECHX-SCHOOL-TEXTBOOK-IDEOLOGY-LANGUAGE-CURRICULUM",
        "title": "中小学教材、语言课程、思想政治课和家长社区反馈机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["教材修订", "俄语与共和国本族语课时", "思想政治课", "教师再培训", "家长社区反馈", "学校历史记忆冲突"],
        "supplemental_groups": ["SUP-SCHOOL-TEXTBOOK-IDEOLOGY-LANGUAGE", "SUP-LANGUAGE", "SUP-HIGHER-ED-YOUTH-ASSIGNMENT", "SUP-HISTORY-MEMORY"],
        "edge_seed": ("公开性压力", "群众支持", "教材语言-思想课程-青年预期传导", 0.40, 3),
        "conservation_scope": "教材修订、教师培训、语言课时、思想课程、家长反馈和共和国教育资源不得重复占用同一学校教育账本",
    },
    {
        "mechanism_id": "MECHX-MEDIA-RUMOR-CREDIBILITY-FACT-CHECK",
        "title": "媒体可信度、谣言替代、事实核验和基层解释机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "媒体可信度",
            "谣言替代",
            "事实核验",
            "基层解释网络",
            "公开节奏",
            "群众预期螺旋",
        ],
        "supplemental_groups": ["SUP-MEDIA-RUMOR-CREDIBILITY", "SUP-TELECOM-DATA", "SUP-RELIGION", "SUP-HISTORY-MEMORY"],
        "edge_seed": ("公开性压力", "危机热度", "媒体可信度-谣言替代-事实核验传导", -0.46, 1),
        "conservation_scope": "电视版面、事实核验、基层解释、通信能力、宗教社区渠道和党史公开资源不得重复占用同一信息可信度账本",
    },
    {
        "mechanism_id": "MECHX-COPIER-FAX-MAGNETIC-MEDIA-INFORMAL-DIFFUSION",
        "title": "复印传真、磁带录像、计算机文件和非正式信息扩散机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["复印机访问控制", "传真传输渠道", "磁带录像流通", "计算机文件交换", "编辑部转抄网络", "非正式媒体扩散"],
        "supplemental_groups": ["SUP-COPIER-FAX-MAGNETIC-MEDIA-DIFFUSION", "SUP-TELECOM-DATA", "SUP-MEDIA-RUMOR-CREDIBILITY", "SUP-SECURITY-OVERLAP"],
        "edge_seed": ("公开性压力", "危机热度", "复印传真-磁带文件-非正式扩散传导", 0.43, 1),
        "conservation_scope": "复印传真、磁带录像、计算机文件、编辑转抄、事实核验和安全审查不得重复占用同一媒介扩散账本",
    },
    {
        "mechanism_id": "MECHX-SOCIOLOGICAL-PUBLIC-OPINION-FEEDBACK-AGENDA",
        "title": "社会学调查、民意样本、编辑部来信、专家座谈和反馈失真机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["社会学调查样本", "民意样本面板", "编辑部来信分析", "专家座谈信号", "群众情绪测量", "反馈失真风险"],
        "supplemental_groups": ["SUP-SOCIOLOGICAL-PUBLIC-OPINION-FEEDBACK", "SUP-MEDIA-RUMOR-CREDIBILITY", "SUP-COMPLAINT-PROCURACY-ARBITRATION", "SUP-KNOWLEDGE-PRODUCTION"],
        "edge_seed": ("公开性压力", "机关执行率", "社会调查-民意反馈-议程校准传导", 0.43, 2),
        "conservation_scope": "民意样本、编辑部来信、专家座谈、群众情绪测量、检察申诉和政策议程不得重复占用同一社会反馈账本",
    },
    {
        "mechanism_id": "MECHX-RELIGION-COMMUNITY-NATIONAL-IDENTITY",
        "title": "宗教开放、社区承接、民间信仰和民族身份机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "宗教开放",
            "民间信仰",
            "伊斯兰网络",
            "东正教复兴",
            "社区承接",
            "民族身份叠加",
        ],
        "supplemental_groups": ["SUP-RELIGION", "SUP-HISTORY-MEMORY", "SUP-MIGRATION-ETHNIC", "SUP-BORDER"],
        "edge_seed": ("公开性压力", "共和国离心风险", "宗教空间-社区承接-民族身份叠加传导", 0.47, 2),
        "conservation_scope": "宗教场所开放、社区调停、民族教育、边境安全和宣传解释能力不得重复占用同一地方治理账本",
    },
    {
        "mechanism_id": "MECHX-BORDER-ETHNIC-RELIGIOUS-DIASPORA-SECURITIZATION",
        "title": "跨境民族亲缘、宗教侨民网络、边防许可和地方安全化机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["跨境民族亲缘网络", "宗教侨民联系", "侨民舆论", "边防许可制度", "跨境婚姻联系", "地方安全化"],
        "supplemental_groups": ["SUP-BORDER-ETHNIC-RELIGIOUS-DIASPORA", "SUP-BORDER", "SUP-RELIGION", "SUP-MIGRATION-ETHNIC"],
        "edge_seed": ("共和国离心风险", "危机热度", "跨境亲缘宗教-边防许可-地方安全化传导", 0.44, 2),
        "conservation_scope": "边防许可、宗教侨民联系、跨境婚姻、地方调停、安全审查和共和国文化政策不得重复占用同一跨境治理账本",
    },
    {
        "mechanism_id": "MECHX-NATIONALITIES-REPUBLIC-LANGUAGE",
        "title": "民族、共和国、语言、地方主义和跨境网络机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["加盟共和国的共产党中央委员会与加盟共和国部长会议和最高苏维埃的制衡", "民族主义", "地方主义", "民族问题"],
        "supplemental_groups": ["SUP-LANGUAGE", "SUP-MIGRATION-ETHNIC", "SUP-BORDER", "SUP-RELIGION"],
        "edge_seed": ("共和国离心风险", "供应稳定", "共和国法权-财政留成-物资调拨传导", -0.61, 2),
        "conservation_scope": "共和国财政留成、语言权利、民族就业、边贸和中央物资调拨不得重复记入离心风险",
    },
    {
        "mechanism_id": "MECHX-UNION-TREATY-SOVEREIGNTY-FISCAL-FEDERALISM",
        "title": "联盟条约、主权宣言、共和国财政留成和联盟财产权属机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "联盟条约谈判",
            "主权宣言",
            "共和国财政留成",
            "联盟财产权属",
            "联盟法优先冲突",
            "退出程序歧义",
        ],
        "supplemental_groups": ["SUP-UNION-TREATY-SOVEREIGNTY-FISCAL", "SUP-LANGUAGE", "SUP-LOCAL-FISCAL", "SUP-BORDER"],
        "edge_seed": ("共和国离心风险", "财政压力", "联盟条约-主权宣言-财政留成传导", 0.57, 2),
        "conservation_scope": "联盟条约谈判、共和国财政留成、联盟财产权属、边境管辖、语言政策和退出程序不得重复占用同一联盟法权账本",
    },
    {
        "mechanism_id": "MECHX-LANGUAGE-SCHOOL-CADRE-REPUBLIC-MOBILITY",
        "title": "语言政策、学校语言、文化自治和共和国干部晋升机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "语言政策",
            "学校语言",
            "文化自治",
            "共和国干部晋升",
            "俄语地位",
            "本地招聘偏好",
        ],
        "supplemental_groups": ["SUP-LANGUAGE", "SUP-MIGRATION-ETHNIC", "SUP-KNOWLEDGE-PRODUCTION", "SUP-RELIGION"],
        "edge_seed": ("共和国离心风险", "全党团结", "语言教育-干部晋升-共和国流动性传导", -0.48, 2),
        "conservation_scope": "学校语言名额、干部晋升通道、共和国文化自治、俄语教育和地方招聘偏好不得重复占用同一民族政策账本",
    },
    {
        "mechanism_id": "MECHX-INTERNATIONAL-EXTERNAL-ORGS",
        "title": "国际环境、华约经互会、国际组织、贸易海关和社会主义比较机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["华约", "经互会", "中国改革问题", "国际问题", "联合国", "国际货币基金组织", "世界银行", "国际共运", "国际工人运动", "进出口", "国际贸易", "海关"],
        "supplemental_groups": ["SUP-TOURISM-CONTACT"],
        "edge_seed": ("国际环境", "财政压力", "外部信用-贸易条件-主权焦虑传导", 0.54, 3),
        "conservation_scope": "外汇、进出口、海关、IMF/世界银行接触、经互会结算和华约义务共享外部约束账本",
    },
    {
        "mechanism_id": "MECHX-CMEA-WARSAW-SPECIALIZATION-SETTLEMENT-OBLIGATION",
        "title": "经互会专业化分工、转账卢布结算、东欧供货和华约义务机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["经互会专业化配额", "转账卢布结算", "东欧供货承诺", "华约义务成本", "能源换设备", "社会主义市场比较"],
        "supplemental_groups": ["SUP-CMEA-WARSAW-SPECIALIZATION-SETTLEMENT", "SUP-INTERNATIONAL-LABOR-LEFT-PARTY", "SUP-ENERGY", "SUP-JOINT-VENTURE-FOREIGN-CAPITAL-LICENSE"],
        "edge_seed": ("国际环境", "财政压力", "经互会分工-转账卢布-华约义务传导", 0.47, 3),
        "conservation_scope": "经互会专业化配额、转账卢布、东欧供货、能源换设备、华约义务和外贸外汇不得重复占用同一社会主义外部账本",
    },
    {
        "mechanism_id": "MECHX-CHINA-REFORM-COMPARATIVE-LEARNING-SOCIALIST-PATH",
        "title": "中国改革比较、使馆报告、政策试点观察和社会主义路径解释机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["中国改革使馆报告", "比较政策试点", "家庭联产承包观察", "特区信息", "意识形态路线争论", "社会主义路径解释"],
        "supplemental_groups": ["SUP-CHINA-REFORM-COMPARATIVE-LEARNING", "SUP-PARTY-SCHOOL-THEORY-CURRICULUM", "SUP-INTERNATIONAL-FINANCE-DEBT", "SUP-KNOWLEDGE-PRODUCTION"],
        "edge_seed": ("国际环境", "全党团结", "中国改革比较-政策试点观察-路线解释传导", 0.39, 3),
        "conservation_scope": "使馆报告、比较试点、理论解释、外部信用、干部学习和政策试验名额不得重复占用同一社会主义比较账本",
    },
    {
        "mechanism_id": "MECHX-CUSTOMS-BORDER-TRADE-SMUGGLING-PORTS",
        "title": "海关、边贸、走私租金、口岸瓶颈和边境共和国财政机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "海关能力",
            "边贸渠道",
            "走私租金网络",
            "口岸清关瓶颈",
            "边境共和国财政诉求",
            "外国商品套利",
        ],
        "supplemental_groups": ["SUP-CUSTOMS-BORDER-TRADE-SMUGGLING", "SUP-BORDER", "SUP-LOCAL-FISCAL", "SUP-SECURITY-OVERLAP"],
        "edge_seed": ("国际环境", "财政压力", "海关边贸-走私租金-边境财政传导", -0.44, 2),
        "conservation_scope": "海关稽查、边贸收益、走私租金、口岸能力、边防力量和边境共和国财政诉求不得重复占用同一边境贸易账本",
    },
    {
        "mechanism_id": "MECHX-INTERNATIONAL-LABOR-LEFT-PARTY-SOLIDARITY",
        "title": "国际工人运动、外国共产党、工会联系和欧洲共产主义分歧机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "国际工人运动联系",
            "外国共产党路线",
            "欧洲共产主义分歧",
            "工会交流",
            "左翼政党信誉",
            "团结援助预算",
        ],
        "supplemental_groups": ["SUP-INTERNATIONAL-LABOR-LEFT-PARTY", "SUP-TOURISM-CONTACT", "SUP-LABOR-UNION-COLLECTIVE", "SUP-KNOWLEDGE-PRODUCTION"],
        "edge_seed": ("国际环境", "全党团结", "国际工人运动-外国共产党路线-党内解释传导", 0.42, 3),
        "conservation_scope": "国际工运联系、外国共产党路线沟通、工会交流、团结援助预算、对外接触和理论解释资源不得重复占用同一国际共运账本",
    },
    {
        "mechanism_id": "MECHX-INTERNATIONAL-FINANCE-DEBT-CONDITIONALITY",
        "title": "国际金融接触、外债展期、技术任务团和条件化压力机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "国际金融接触",
            "外债展期",
            "技术任务团",
            "信用条件",
            "可兑换性争论",
            "主权焦虑",
        ],
        "supplemental_groups": ["SUP-INTERNATIONAL-FINANCE-DEBT", "SUP-TOURISM-CONTACT", "SUP-PRICE-MONEY", "SUP-LOCAL-FISCAL"],
        "edge_seed": ("国际环境", "财政压力", "国际金融接触-外债展期-条件化压力传导", 0.51, 3),
        "conservation_scope": "外债展期、国际金融技术建议、信用条件、外汇储备、可兑换性讨论和共和国财政诉求不得重复占用同一外部信用账本",
    },
    {
        "mechanism_id": "MECHX-JOINT-VENTURE-FOREIGN-CAPITAL-LICENSE-SOVEREIGNTY",
        "title": "合资企业、外资合同、硬通货账户、技术许可和主权审查机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["合资企业批准", "外资合同", "硬通货账户", "技术许可条款", "合资工资差距", "主权审查委员会"],
        "supplemental_groups": ["SUP-JOINT-VENTURE-FOREIGN-CAPITAL-LICENSE", "SUP-INTERNATIONAL-FINANCE-DEBT", "SUP-EXPORT-CONTROL-TECH-EMBARGO", "SUP-LOCAL-FISCAL"],
        "edge_seed": ("国际环境", "企业执行力", "合资外资-硬通货账户-技术许可传导", 0.46, 3),
        "conservation_scope": "合资批准、硬通货账户、技术许可、外资合同、工资差距补偿和主权审查不得重复占用同一外部资本账本",
    },
    {
        "mechanism_id": "MECHX-FOREIGN-CONTACT-TOURISM-DEFECTION-CULTURAL-EXCHANGE",
        "title": "对外人员流动、旅游接触、文化交流和叛逃风险机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "对外人员流动",
            "旅游接触",
            "文化交流",
            "精英外部联系",
            "叛逃风险",
            "出境限制",
        ],
        "supplemental_groups": ["SUP-TOURISM-CONTACT", "SUP-SPORTS-SOFTPOWER", "SUP-SECURITY-OVERLAP", "SUP-HISTORY-MEMORY"],
        "edge_seed": ("国际环境", "公开性压力", "旅游接触-文化交流-叛逃风险传导", 0.44, 1),
        "conservation_scope": "旅游审批、文化交流、体育外访、安全审查、外部联系和叛逃处置不得重复占用同一对外接触账本",
    },
    {
        "mechanism_id": "MECHX-SPORTS-SOFTPOWER-DOPING-SCANDAL-FUNDING",
        "title": "竞技体育、奥运声望、禁药丑闻、民族团结和财政投入机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["竞技体育投入", "奥运奖牌预期", "禁药丑闻风险", "体育设施成本", "大众体育参与", "象征团结反噬"],
        "supplemental_groups": ["SUP-SPORTS-DOPING-SCANDAL-PRESTIGE", "SUP-SPORTS-SOFTPOWER", "SUP-TOURISM-CONTACT", "SUP-HEALTH-WELFARE"],
        "edge_seed": ("国际环境", "群众支持", "体育软实力-禁药丑闻-财政投入传导", 0.38, 2),
        "conservation_scope": "竞技体育经费、群众体育设施、国际赛事外访、医疗支持、禁药处置和民族团结叙事不得重复占用同一体育声望账本",
    },
    {
        "mechanism_id": "MECHX-SCIENCE-PRODUCTIVITY-KNOWLEDGE",
        "title": "科学研究、政策知识生产、计算机化、军民两用和生产力转化机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["科学研究成果对生产力促进", "理论发展成果对改革促进", "信息化和自动化"],
        "supplemental_groups": ["SUP-KNOWLEDGE-PRODUCTION", "SUP-CLOSED-CITY", "SUP-HIGH-TECH-TRANSPORT", "SUP-TELECOM-DATA"],
        "edge_seed": ("企业执行力", "国际环境", "科研开放-技术吸收-保密风险传导", 0.50, 3),
        "conservation_scope": "科研经费、保密城市、军民两用转化、进口设备、备件和计算机化能力不得双重计数",
    },
    {
        "mechanism_id": "MECHX-EXPORT-CONTROL-TECH-EMBARGO-IMPORT-SUBSTITUTION",
        "title": "出口管制、技术封锁、非法采购和进口替代机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["CoCom出口管制", "技术封锁压力", "非法采购通道", "进口替代计划", "军民两用许可延迟", "备件认证缺口"],
        "supplemental_groups": ["SUP-EXPORT-CONTROL-TECH-EMBARGO", "SUP-HIGH-TECH-TRANSPORT", "SUP-SECURITY-OVERLAP", "SUP-INTERNATIONAL-FINANCE-DEBT"],
        "edge_seed": ("国际环境", "企业执行力", "出口管制-技术封锁-进口替代传导", -0.49, 3),
        "conservation_scope": "进口设备、非法采购、军民两用许可、备件认证、技术替代和安全审查不得重复占用同一技术封锁账本",
    },
    {
        "mechanism_id": "MECHX-SCIENCE-CONTRACT-PILOT-PRODUCTION-TRANSFER",
        "title": "科研合同、试制中试、专利激励、技术转让和企业吸收机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "科研合同",
            "试制中试能力",
            "发明专利激励",
            "技术转让办公室",
            "企业吸收能力",
            "采购规格错配",
        ],
        "supplemental_groups": ["SUP-SCIENCE-CONTRACT-TRANSFER", "SUP-KNOWLEDGE-PRODUCTION", "SUP-QUALITY-REPAIR", "SUP-STATE-ACCEPTANCE-SOFT-BUDGET"],
        "edge_seed": ("企业执行力", "财政压力", "科研合同-中试转化-企业吸收传导", -0.46, 3),
        "conservation_scope": "科研合同、试制中试、专利激励、技术转让、企业吸收能力和采购规格调整不得重复占用同一科研转化账本",
    },
    {
        "mechanism_id": "MECHX-CLOSED-CITY-DEFENSE-CONVERSION-SECRECY",
        "title": "闭城、军工城市、军民转化、保密福利和技术泄露机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "闭城治理",
            "军工城市福利",
            "军民转化",
            "战略科研保密",
            "进口技术吸收",
            "技术泄露风险",
        ],
        "supplemental_groups": ["SUP-CLOSED-CITY", "SUP-DEFENSE-INDUSTRY", "SUP-HIGH-TECH-TRANSPORT", "SUP-ELITE-DISTRIBUTION"],
        "edge_seed": ("企业执行力", "国际环境", "闭城福利-军民转化-保密泄露传导", 0.45, 3),
        "conservation_scope": "闭城福利、军工投资、科研经费、进口设备、保密审查和军民转化产能不得重复占用同一高技术账本",
    },
    {
        "mechanism_id": "MECHX-DEFENSE-CONVERSION-PROCUREMENT-CLOSED-CITY-STANDARDS",
        "title": "军工订货、军转民采购、闭城就业、军代表验收和标准转化机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["军工订货", "军转民采购计划", "军代表验收", "民品标准转化", "闭城就业缓冲", "军民两用质量缺口"],
        "supplemental_groups": ["SUP-DEFENSE-CONVERSION-PROCUREMENT-CLOSED-CITY", "SUP-DEFENSE-INDUSTRY", "SUP-CLOSED-CITY", "SUP-QUALITY-REPAIR"],
        "edge_seed": ("财政压力", "企业执行力", "军工订货-军转民采购-标准转化传导", -0.44, 3),
        "conservation_scope": "军工订货、军代表验收、闭城就业、标准化、民品采购和军转民产能不得重复占用同一国防工业账本",
    },
    {
        "mechanism_id": "MECHX-LEGAL-ORDER-CRIME",
        "title": "治安、经济犯罪、内务部、检察监督和法制程序机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["内务部治安巡逻", "经济犯罪侦办", "社会主义财产盗窃", "检察批准复核", "法院队列能力", "拘押过载风险"],
        "supplemental_groups": ["SUP-MVD-ECONOMIC-CRIME-PUBLIC-ORDER", "SUP-LEGAL-ORDER", "SUP-SOCIALIST-LEGALITY", "SUP-SECOND-ECONOMY"],
        "edge_seed": ("危机热度", "机关执行率", "治安经济犯罪-检察批准-法院队列传导", -0.45, 1),
        "conservation_scope": "内务部巡逻、经济犯罪侦办、检察批准、法院审理、拘押能力和黑市整顿不得重复申报同一执法能力",
    },
    {
        "mechanism_id": "MECHX-ADMINISTRATIVE-LAW-COURT-ENFORCEMENT-COMPENSATION",
        "title": "行政法申诉、法院立案、检察抗诉、判决执行和国家赔偿机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["行政案件立案", "法院案卷延迟", "检察抗诉复查", "判决执行缺口", "国家赔偿请求", "地方机关抵触"],
        "supplemental_groups": ["SUP-ADMINISTRATIVE-LAW-COURT-ENFORCEMENT", "SUP-SOCIALIST-LEGALITY", "SUP-COMPLAINT-PROCURACY-ARBITRATION", "SUP-MVD-ECONOMIC-CRIME-PUBLIC-ORDER"],
        "edge_seed": ("公开性压力", "机关执行率", "行政法申诉-法院立案-判决执行传导", 0.44, 2),
        "conservation_scope": "行政案件、法院案卷、检察抗诉、判决执行、国家赔偿和地方机关承办不得重复占用同一行政法制账本",
    },
    {
        "mechanism_id": "MECHX-CITIZEN-LETTERS-PROCURACY-ARBITRATION-CORRECTION",
        "title": "群众来信、申诉、检察监督、仲裁和行政纠错机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "群众来信量",
            "申诉队列压力",
            "检察复查渠道",
            "国家仲裁争议",
            "行政纠错命令",
            "申诉人报复风险",
        ],
        "supplemental_groups": ["SUP-COMPLAINT-PROCURACY-ARBITRATION", "SUP-SOCIALIST-LEGALITY", "SUP-LEGAL-ORDER", "SUP-MEDIA-RUMOR-CREDIBILITY"],
        "edge_seed": ("公开性压力", "机关执行率", "群众来信-检察复查-行政纠错传导", 0.46, 1),
        "conservation_scope": "群众来信、检察复查、国家仲裁、行政纠错、媒体公开和报复防护不得重复占用同一法制纠错账本",
    },
    {
        "mechanism_id": "MECHX-ECOLOGICAL-MOVEMENT-POLLUTION-COMPENSATION",
        "title": "生态抗议、污染补偿、公共健康风险和生产停限产机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": [
            "生态抗议",
            "污染补偿",
            "工业排放",
            "公共健康风险",
            "地方环境公开",
            "生产停限产",
        ],
        "supplemental_groups": ["SUP-ECOLOGY", "SUP-EMERGENCY", "SUP-HEALTH-WELFARE", "SUP-MEDIA-RUMOR-CREDIBILITY"],
        "edge_seed": ("公开性压力", "危机热度", "生态公开-污染补偿-生产停限产传导", 0.46, 2),
        "conservation_scope": "污染补偿、公共健康、工业停限产、生态抗议处置、环境公开和应急救援不得重复占用同一生态治理账本",
    },
    {
        "mechanism_id": "MECHX-ECOLOGY-EMERGENCY-INDUSTRIAL-SAFETY",
        "title": "环境污染、工业安全、核安全、灾害治理和民防机制簇",
        "status": "safe_draft",
        "evidence_grade": "C",
        "domains": ["民防演练合规", "地方应急指挥", "危险工厂检查", "救援储备库存", "事故补偿委员会", "地方灾害公开"],
        "supplemental_groups": ["SUP-CIVIL-DEFENSE-EMERGENCY-INDUSTRIAL-ACCIDENT", "SUP-ECOLOGY", "SUP-EMERGENCY", "SUP-INDUSTRIAL-WORKPLACE-SAFETY-INSPECTION"],
        "edge_seed": ("公开性压力", "危机热度", "民防应急-工业事故-地方公开传导", 0.49, 1),
        "conservation_scope": "事故处置、民防演练、救援储备、补偿委员会、工业安全检查和地方信息公开使用同一应急能力账本",
    },
    {
        "mechanism_id": "MECHX-WAGE-TARIFF-NORM-BONUS-LABOR-BOOK-HOARDING",
        "title": "工资等级表、劳动定额、奖金基金、劳动手册和隐性失业机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["工资等级表", "劳动定额修订", "奖金基金分配", "劳动手册记录", "隐性失业缓冲", "企业留人"],
        "supplemental_groups": ["SUP-WAGE-TARIFF-NORM-BONUS-LABOR-BOOK", "SUP-GOSBANK-CASH-CREDIT", "SUP-LABOR-UNION-COLLECTIVE", "SUP-STATE-ACCEPTANCE-SOFT-BUDGET"],
        "edge_seed": ("财政压力", "企业执行力", "工资等级-劳动定额-奖金基金传导", -0.43, 2),
        "conservation_scope": "工资基金、奖金基金、劳动定额、劳动手册、企业留人和工会调停不得重复占用同一劳动工资账本",
    },
    {
        "mechanism_id": "MECHX-VOCATIONAL-RETRAINING-LABOR-REALLOCATION-YOUTH",
        "title": "职业技术教育、再培训、岗位再分配和地区就业转移机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["职业技校容量", "工人再培训计划", "岗位再分配队列", "青年技校路径", "企业培训名额", "地区就业转移"],
        "supplemental_groups": ["SUP-VOCATIONAL-RETRAINING-LABOR-REALLOCATION", "SUP-HIGHER-ED-YOUTH-ASSIGNMENT", "SUP-MONOTOWN-ENTERPRISE-SOCIAL", "SUP-PROPISKA"],
        "edge_seed": ("企业执行力", "群众支持", "职业再培训-岗位再分配-地区就业传导", 0.42, 3),
        "conservation_scope": "技校名额、再培训经费、岗位再分配、企业培训、户籍服务和地区就业转移不得重复占用同一人力再配置账本",
    },
    {
        "mechanism_id": "MECHX-WHOLESALE-TRADE-SUPPLY-BASE-CONTRACT-RETAIL-STOCKOUT",
        "title": "批发商业基地、供销合同、仓库拨付和零售断档机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["批发基地分配", "供销合同积压", "商业部配货", "仓库拨付令", "共和国留货", "零售断档风险"],
        "supplemental_groups": ["SUP-WHOLESALE-TRADE-SUPPLY-BASE-CONTRACT", "SUP-RETAIL-RATIONING-CONSUMER", "SUP-STORAGE-COLDCHAIN", "SUP-UNION-TREATY-SOVEREIGNTY-FISCAL"],
        "edge_seed": ("供应稳定", "群众支持", "批发供销-仓库拨付-零售断档传导", 0.46, 2),
        "conservation_scope": "批发库存、供销合同、商业部配货、仓库拨付、共和国留货和零售网点不得重复占用同一商业供应账本",
    },
    {
        "mechanism_id": "MECHX-TV-BROADCAST-EDITORIAL-RELAY-AUDIENCE-PEAK",
        "title": "电视广播排播、直播延迟、地方转播、编辑口径和观众来信机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["电视排播优先级", "直播延迟", "地方转播能力", "编辑口径指令", "观众来信峰值", "舆论关注峰值"],
        "supplemental_groups": ["SUP-TV-BROADCAST-EDITORIAL-RELAY-AUDIENCE", "SUP-MEDIA-RUMOR-CREDIBILITY", "SUP-COPIER-FAX-MAGNETIC-MEDIA-DIFFUSION", "SUP-PARTY-SCHOOL-THEORY-CURRICULUM"],
        "edge_seed": ("公开性压力", "群众支持", "电视广播-编辑口径-观众来信传导", 0.44, 1),
        "conservation_scope": "电视排播、直播线路、地方转播、编辑口径、观众来信处理和事实核验不得重复占用同一广播舆论账本",
    },
    {
        "mechanism_id": "MECHX-TELEPHONE-TELEX-POSTAL-SWITCHBOARD-QUEUE",
        "title": "电话交换机、电报电传、邮政投递、长途线路和机关总机机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["电话交换机容量", "电传排队延迟", "邮政投递积压", "长途线路接入", "机关总机瓶颈", "通信排队优先级"],
        "supplemental_groups": ["SUP-TELEPHONE-TELEX-POSTAL-SWITCHBOARD", "SUP-TELECOM-DATA", "SUP-MEDIA-RUMOR-CREDIBILITY", "SUP-SECURITY-OVERLAP"],
        "edge_seed": ("机关执行率", "公开性压力", "电话电传-邮政投递-机关总机传导", 0.40, 1),
        "conservation_scope": "电话交换机、电传队列、邮政投递、长途线路、机关总机和安全监听不得重复占用同一通信承接账本",
    },
    {
        "mechanism_id": "MECHX-NEWSPRINT-PUBLISHING-PRINTING-DISTRIBUTION-REWORK",
        "title": "新闻纸供应、印刷排产、报刊发行、审读返工和地区投递机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["新闻纸供应配额", "印刷厂排产", "报刊发行路线", "审读返工", "地区投递延迟", "纸张进口外汇成本"],
        "supplemental_groups": ["SUP-NEWSPRINT-PUBLISHING-PRINTING-DISTRIBUTION", "SUP-CREATIVE-UNION-CENSORSHIP-SAMIZDAT", "SUP-MEDIA-RUMOR-CREDIBILITY", "SUP-INTERNATIONAL-FINANCE-DEBT"],
        "edge_seed": ("公开性压力", "财政压力", "新闻纸印刷-审读返工-地区投递传导", 0.37, 2),
        "conservation_scope": "新闻纸、印刷排产、审读返工、报刊发行、地区投递和纸张进口外汇不得重复占用同一出版发行账本",
    },
    {
        "mechanism_id": "MECHX-MATERIAL-BALANCE-GOSSNAB-NOMENCLATURE-PRIORITY",
        "title": "物资平衡表、国家供应委员会、品种目录和优先级配给机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["物资平衡表", "国家供应委员会拨付令", "品种目录供应", "优先级配给", "行业部申报", "共和国留货"],
        "supplemental_groups": ["SUP-MATERIAL-BALANCE-GOSSNAB-NOMENCLATURE", "SUP-STATE-ACCEPTANCE-SOFT-BUDGET", "SUP-RAIL-FREIGHT-DISPATCH-ROLLING-STOCK", "SUP-STORAGE-COLDCHAIN"],
        "edge_seed": ("机关执行率", "供应稳定", "物资平衡-Gossnab-优先级配给传导", 0.52, 2),
        "conservation_scope": "物资平衡表、国家供应委员会拨付、品种目录、铁路运力、仓储库存和共和国留货不得重复占用同一物资分配账本",
    },
    {
        "mechanism_id": "MECHX-CAPITAL-CONSTRUCTION-TRUST-SUBCONTRACT-SNIP-DELAY",
        "title": "基本建设投资、建筑信托、分包队、SNiP规范和竣工验收机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["基本建设投资限额", "建筑信托能力", "分包队队列", "SNiP规范合规", "竣工验收延迟", "未完工程转结"],
        "supplemental_groups": ["SUP-CAPITAL-CONSTRUCTION-TRUST-SUBCONTRACT-SNIP", "SUP-HOUSING-CONSTRUCTION-MATERIAL", "SUP-QUALITY-REPAIR", "SUP-LOCAL-FISCAL"],
        "edge_seed": ("财政压力", "供应稳定", "基本建设-建筑信托-竣工验收传导", -0.45, 3),
        "conservation_scope": "基本建设投资、建筑材料、分包队、SNiP验收、地方财政和未完工程不得重复占用同一建设能力账本",
    },
    {
        "mechanism_id": "MECHX-SBERBANK-HOUSEHOLD-SAVINGS-CONSUMER-CREDIT-OVERHANG",
        "title": "居民储蓄银行、消费信贷、耐用品存款凭证和购买力悬空机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["居民储蓄存款", "消费信贷配额", "耐用品存款凭证", "工资现金兑现", "家庭购买力悬空", "挤兑预期信号"],
        "supplemental_groups": ["SUP-SBERBANK-HOUSEHOLD-SAVINGS-CONSUMER-CREDIT", "SUP-GOSBANK-CASH-CREDIT", "SUP-RETAIL-RATIONING-CONSUMER", "SUP-PRICE-MONEY"],
        "edge_seed": ("财政压力", "群众支持", "居民储蓄-消费信贷-购买力悬空传导", -0.41, 2),
        "conservation_scope": "居民储蓄、消费信贷、现金兑现、耐用品凭证、商业库存和价格补贴不得重复占用同一居民金融账本",
    },
    {
        "mechanism_id": "MECHX-SANEPID-VACCINATION-DISEASE-SURVEILLANCE-RURAL-URBAN",
        "title": "卫生防疫站、疫苗接种、传染病监测和城乡公共卫生机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["卫生防疫站能力", "疫苗接种覆盖", "传染病监测", "疫苗冷链缺口", "农村卫生员网络", "疫情谣言信号"],
        "supplemental_groups": ["SUP-SANEPID-VACCINATION-DISEASE-SURVEILLANCE", "SUP-HEALTH-WELFARE", "SUP-MUNICIPAL-UTILITY-SERVICE", "SUP-CENSUS-MIGRATION-LABOR-BALANCE-STATISTICS"],
        "edge_seed": ("供应稳定", "群众支持", "防疫站-疫苗接种-公共卫生承接传导", 0.39, 2),
        "conservation_scope": "防疫站人员、疫苗冷链、基层门诊、农村卫生员、城市服务统计和疫情公开不得重复占用同一公共卫生账本",
    },
    {
        "mechanism_id": "MECHX-LOCAL-SOVIET-COMMUNAL-BUDGET-PETITION-SERVICE",
        "title": "地方苏维埃、公用服务预算、街区维修和来信承办机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["地方苏维埃服务授权", "公用服务预算", "街区维修队", "居民委员会反馈", "来信承办队列", "共和国地方拨款"],
        "supplemental_groups": ["SUP-LOCAL-SOVIET-COMMUNAL-BUDGET-PETITION", "SUP-MUNICIPAL-UTILITY-SERVICE", "SUP-COMPLAINT-PROCURACY-ARBITRATION", "SUP-LOCAL-FISCAL"],
        "edge_seed": ("机关执行率", "群众支持", "地方苏维埃-公用服务-来信承办传导", 0.42, 1),
        "conservation_scope": "地方苏维埃预算、公用服务、街区维修、居民委员会、来信承办和共和国拨款不得重复占用同一基层服务账本",
    },
    {
        "mechanism_id": "MECHX-ENTERPRISE-PROCUREMENT-CONTRACT-ARBITRATION-PENALTY",
        "title": "企业采购申请、供货合同仲裁、违约罚款和计划外替代采购机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["企业采购申请", "供货合同仲裁", "违约罚款核定", "计划外替代采购", "流动资金占压", "供货纪律复查"],
        "supplemental_groups": ["SUP-ENTERPRISE-PROCUREMENT-CONTRACT-ARBITRATION", "SUP-MATERIAL-BALANCE-GOSSNAB-NOMENCLATURE", "SUP-STATE-ACCEPTANCE-SOFT-BUDGET", "SUP-COMPLAINT-PROCURACY-ARBITRATION"],
        "edge_seed": ("企业执行力", "供应稳定", "企业采购-合同仲裁-违约处罚传导", 0.44, 2),
        "conservation_scope": "企业采购申请、供货合同、违约罚款、替代采购、流动资金和仲裁复查不得重复占用同一企业履约账本",
    },
    {
        "mechanism_id": "MECHX-ROAD-BRIDGE-MAINTENANCE-LOCAL-FUND-WINTER-REPAIR",
        "title": "公路桥梁养护、地方道路基金、冬季抢修和客货绕行机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["基础设施道路桥梁养护", "地方道路基金", "冬季抢修能力", "客货绕行成本", "交通民警疏导", "桥梁封闭来信"],
        "supplemental_groups": ["SUP-ROAD-BRIDGE-MAINTENANCE-LOCAL-FUND", "SUP-MUNICIPAL-UTILITY-SERVICE", "SUP-LOCAL-FISCAL", "SUP-CAPITAL-CONSTRUCTION-TRUST-SUBCONTRACT-SNIP"],
        "edge_seed": ("供应稳定", "群众支持", "道路桥梁养护-地方基金-冬季抢修传导", 0.43, 2),
        "conservation_scope": "道路基金、桥梁养护、冬季抢修、公交车场、交通疏导和街区维修不得重复占用同一地方交通维护账本",
    },
    {
        "mechanism_id": "MECHX-PORT-MARITIME-SHIPPING-FOREIGN-TRADE-BOTTLENECK",
        "title": "港口海运、装卸队、集装箱短缺和外贸船期机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["基础设施港口海运", "泊位能力", "装卸班组分配", "集装箱短缺", "外贸船期", "港口共和国收费"],
        "supplemental_groups": ["SUP-PORT-MARITIME-SHIPPING-STEVEDORE-CONTAINER", "SUP-HIGH-TECH-TRANSPORT", "SUP-CUSTOMS-BORDER-TRADE-SMUGGLING", "SUP-INTERNATIONAL-FINANCE-DEBT"],
        "edge_seed": ("国际环境", "财政压力", "港口海运-外贸船期-滞港损失传导", -0.42, 3),
        "conservation_scope": "泊位、装卸队、集装箱、海关口岸、外贸船期和硬通货收入不得重复占用同一港口海运账本",
    },
    {
        "mechanism_id": "MECHX-CIVIL-AVIATION-AEROFLOT-REGIONAL-AIRPORT-QUEUE",
        "title": "民航总局、地区机场、机队维修和航班排队机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["基础设施民航", "民航航线优先级", "地区机场容量", "机队维修积压", "航班延误队列", "票价补贴负担"],
        "supplemental_groups": ["SUP-CIVIL-AVIATION-AEROFLOT-REGIONAL-AIRPORT", "SUP-HIGH-TECH-TRANSPORT", "SUP-QUALITY-REPAIR", "SUP-TOURISM-CONTACT"],
        "edge_seed": ("供应稳定", "群众支持", "民航机场-机队维修-航班排队传导", 0.35, 2),
        "conservation_scope": "机场容量、机队维修、票价补贴、安全检查、旅游接触和进口备件不得重复占用同一民航承接账本",
    },
    {
        "mechanism_id": "MECHX-INLAND-WATERWAY-RIVER-FLEET-LOCK-ICE-SEASON",
        "title": "内河航运、河港船队、船闸队列和冰期停航机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["基础设施内河航运", "河港船队可用率", "船闸通行队列", "冰期停航缺口", "散货驳船分配", "疏浚能力"],
        "supplemental_groups": ["SUP-INLAND-WATERWAY-RIVER-FLEET-LOCK-ICE", "SUP-STORAGE-COLDCHAIN", "SUP-PRIVATE-PLOT-AGRO-INPUTS", "SUP-ENERGY"],
        "edge_seed": ("供应稳定", "企业执行力", "内河航运-船闸冰期-散货调拨传导", 0.38, 3),
        "conservation_scope": "河港船队、船闸队列、疏浚能力、粮木煤散货、冷链仓储和铁路替代运力不得重复占用同一内河运输账本",
    },
    {
        "mechanism_id": "MECHX-URBAN-PUBLIC-TRANSPORT-TRAM-BUS-DEPOT-CROWDING",
        "title": "城市公共交通、电车供电、公交车场和通勤拥挤机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["基础设施城市公共交通", "公交车辆可用率", "有轨电车供电", "公交车场维修队列", "通勤拥挤指数", "票价纪律"],
        "supplemental_groups": ["SUP-URBAN-PUBLIC-TRANSPORT-TRAM-BUS-DEPOT", "SUP-MUNICIPAL-UTILITY-SERVICE", "SUP-LOCAL-SOVIET-COMMUNAL-BUDGET-PETITION", "SUP-GOSBANK-CASH-CREDIT"],
        "edge_seed": ("供应稳定", "群众支持", "城市公交-车场维修-通勤拥挤传导", 0.41, 1),
        "conservation_scope": "公交车辆、电车供电、燃料配给、车场维修、票价补贴和城市公用预算不得重复占用同一城市通勤账本",
    },
    {
        "mechanism_id": "MECHX-UTILITY-MAINTENANCE-DISPATCH-HEAT-WATER-POWER-QUEUE",
        "title": "供热水电维修调度、管网漏损、冬季抢修和用户来信机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["基础设施公用事业维修", "维修调度队列", "供热管网漏损", "水电维修积压", "冬季抢修班组", "区级责任承接"],
        "supplemental_groups": ["SUP-UTILITY-MAINTENANCE-DISPATCH-HEAT-WATER-POWER", "SUP-MUNICIPAL-UTILITY-SERVICE", "SUP-LOCAL-SOVIET-COMMUNAL-BUDGET-PETITION", "SUP-CIVIL-DEFENSE-EMERGENCY-INDUSTRIAL-ACCIDENT"],
        "edge_seed": ("机关执行率", "群众支持", "公用维修-冬季抢修-区级责任传导", 0.44, 1),
        "conservation_scope": "维修调度、供热管网、水电抢修、备件队列、用户来信和区级预算不得重复占用同一公用事业维护账本",
    },
    {
        "mechanism_id": "MECHX-MICROELECTRONICS-COMPUTER-HARDWARE-IMPORT-SUBSTITUTION",
        "title": "微电子制造、计算机硬件、半导体设备进口和军民元件优先级机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["微电子制造良率", "半导体设备进口", "计算机硬件短缺", "微处理器标准差距", "军民元件优先级", "电子维修生态"],
        "supplemental_groups": ["SUP-MICROELECTRONICS-COMPUTER-HARDWARE-IMPORT", "SUP-EXPORT-CONTROL-TECH-EMBARGO", "SUP-CLOSED-CITY", "SUP-TELECOM-DATA"],
        "edge_seed": ("企业执行力", "国际环境", "微电子硬件-进口设备-军民优先级传导", 0.43, 3),
        "conservation_scope": "半导体设备、进口许可证、军民元件、闭城科研、计算机硬件和维修备件不得重复占用同一微电子能力账本",
    },
    {
        "mechanism_id": "MECHX-ASU-OGAS-PLANNING-DATA-STANDARD-SECRECY",
        "title": "自动化管理系统、OGAS遗产方案、部门数据标准和保密审批机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["企业ASU数据录入", "OGAS遗产方案", "部门数据标准", "计划计算中心容量", "保密审批延迟", "管理干部计算机素养"],
        "supplemental_groups": ["SUP-ASU-OGAS-PLANNING-DATA-STANDARD", "SUP-CENSUS-MIGRATION-LABOR-BALANCE-STATISTICS", "SUP-TELECOM-DATA", "SUP-KNOWLEDGE-PRODUCTION"],
        "edge_seed": ("公开性压力", "机关执行率", "ASU数据标准-计划计算中心-保密审批传导", 0.45, 2),
        "conservation_scope": "计算中心容量、部门数据标准、保密审批、统计核验、电话电报线路和干部培训不得重复占用同一计划信息化账本",
    },
    {
        "mechanism_id": "MECHX-MACHINE-TOOL-CNC-METROLOGY-QUALITY-UPGRADE",
        "title": "数控机床、工业自动化、计量校准和质量升级机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["数控机床能力", "工业机器人单元", "计量校准队列", "GOST与ISO差距", "精密轴承供应", "自动化维修技工"],
        "supplemental_groups": ["SUP-MACHINE-TOOL-CNC-METROLOGY-AUTOMATION", "SUP-QUALITY-REPAIR", "SUP-SCIENCE-CONTRACT-TRANSFER", "SUP-EXPORT-CONTROL-TECH-EMBARGO"],
        "edge_seed": ("企业执行力", "财政压力", "数控机床-计量校准-质量升级传导", -0.39, 3),
        "conservation_scope": "数控机床、工业自动化、计量校准、精密轴承、进口设备和维修技工不得重复占用同一质量升级账本",
    },
    {
        "mechanism_id": "MECHX-VNESHECONOMBANK-FOREX-SETTLEMENT-IMPORT-LICENSE",
        "title": "外经银行硬通货账户、进口许可证、信用证延迟和外汇留成机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["外经银行硬通货账户", "进口许可证队列", "信用证延迟", "清算货币错配", "企业外汇留成诉求", "主权信用档案"],
        "supplemental_groups": ["SUP-VNESHECONOMBANK-FOREX-SETTLEMENT-IMPORT-LICENSE", "SUP-INTERNATIONAL-FINANCE-DEBT", "SUP-JOINT-VENTURE-FOREIGN-CAPITAL-LICENSE", "SUP-CUSTOMS-BORDER-TRADE-SMUGGLING"],
        "edge_seed": ("国际环境", "财政压力", "外经银行-外汇结算-进口许可证传导", 0.47, 2),
        "conservation_scope": "硬通货账户、信用证、进口许可证、外汇留成、清算货币和主权信用档案不得重复占用同一外汇结算账本",
    },
    {
        "mechanism_id": "MECHX-UN-DIPLOMACY-HUMAN-RIGHTS-DISARMAMENT-REPORTING",
        "title": "联合国外交、人权报告、裁军核查谈判和外交声誉机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["联合国大会外交", "人权报告压力", "裁军核查谈判", "UNESCO与ILO渠道", "国际法咨询", "外交声誉平衡"],
        "supplemental_groups": ["SUP-UN-DIPLOMACY-HUMAN-RIGHTS-DISARMAMENT", "SUP-INTERNATIONAL-FINANCE-DEBT", "SUP-DISSIDENT-PSYCHIATRY-EMIGRATION-RIGHTS", "SUP-CMEA-WARSAW-SPECIALIZATION-SETTLEMENT"],
        "edge_seed": ("国际环境", "公开性压力", "联合国外交-人权报告-裁军核查传导", 0.40, 2),
        "conservation_scope": "联合国议程、人权报告、裁军核查、专门机构渠道、外交干部和国际法咨询不得重复占用同一国际组织账本",
    },
    {
        "mechanism_id": "MECHX-FOREIGN-BROADCAST-JAMMING-CORRESPONDENT-CULTURAL-PENETRATION",
        "title": "境外广播干扰、外国记者证、录像带文化流入和媒体接触监控机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["境外短波广播干扰", "外国记者证", "西方录像带流入", "文化交流筛查", "意识形态反宣传时段", "克格勃媒体接触监控"],
        "supplemental_groups": ["SUP-FOREIGN-BROADCAST-JAMMING-CORRESPONDENT-CULTURE", "SUP-MEDIA-RUMOR-CREDIBILITY", "SUP-SECURITY-OVERLAP", "SUP-TOURISM-CONTACT"],
        "edge_seed": ("公开性压力", "保守派压力", "境外广播-记者接触-文化流入传导", 0.46, 1),
        "conservation_scope": "短波干扰台、记者审批、文化交流名额、反宣传时段、安全监控和事实核验不得重复占用同一外部传媒账本",
    },
    {
        "mechanism_id": "MECHX-CONSTITUTION-ARTICLE6-AMENDMENT-COMMISSION",
        "title": "宪法修订委员会、第六条条文、最高苏维埃票数和共和国兼容机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["宪法修订委员会", "第六条条文修订", "最高苏维埃票数", "共和国宪法兼容", "党领导原则条款", "宪法公开解释"],
        "supplemental_groups": ["SUP-CONSTITUTION-ARTICLE6-AMENDMENT-COMMISSION", "SUP-SOCIALIST-LEGALITY", "SUP-CENTRAL-COMMITTEE-PLENUM-PARTY-CONGRESS", "SUP-UNION-TREATY-SOVEREIGNTY-FISCAL"],
        "edge_seed": ("全党团结", "保守派压力", "宪法修订-第六条-共和国兼容传导", -0.50, 2),
        "conservation_scope": "宪法委员会席位、最高苏维埃票数、党内路线授权、共和国宪法兼容和公开解释资源不得重复占用同一宪制程序账本",
    },
    {
        "mechanism_id": "MECHX-PRESIDENCY-APPARATUS-DECREE-PROTOCOL-INTERFACE",
        "title": "总统机关编制、总统令登记、部长会议重叠和书记处接口机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["总统机关编制", "总统令登记控制", "部长会议职能重叠", "书记处总统机关接口", "国家礼宾日程", "行政令复查队列"],
        "supplemental_groups": ["SUP-PRESIDENCY-APPARATUS-DECREE-PROTOCOL", "SUP-MINISTRY-CORPORATION-SPLIT-REGULATORY", "SUP-CENTRAL-COMMITTEE-PLENUM-PARTY-CONGRESS", "SUP-CADRE-NOMENKLATURA-SUCCESSION"],
        "edge_seed": ("总书记权威", "机关执行率", "总统机关-总统令-部长会议接口传导", 0.46, 1),
        "conservation_scope": "总统机关编制、总统令登记、部长会议承办、书记处接口、礼宾日程和行政复查不得重复占用同一最高执行接口账本",
    },
    {
        "mechanism_id": "MECHX-SUPREME-SOVIET-COMMITTEE-LEGISLATIVE-QUEUE",
        "title": "最高苏维埃委员会、法律草案修正、专家听证和立法日程机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["最高苏维埃委员会日程", "法律草案修正队列", "委员会专家听证", "代表豁免诉求", "立法日程滑移", "行政兼容审查"],
        "supplemental_groups": ["SUP-SUPREME-SOVIET-COMMITTEE-LEGISLATIVE-QUEUE", "SUP-CONGRESS-ELECTION-SOVIET-DEPUTY", "SUP-ADMINISTRATIVE-LAW-COURT-ENFORCEMENT", "SUP-SOCIALIST-LEGALITY"],
        "edge_seed": ("公开性压力", "机关执行率", "最高苏维埃委员会-法律草案-行政兼容传导", 0.41, 2),
        "conservation_scope": "委员会日程、法律草案、专家听证、代表豁免、行政兼容审查和法院检察资源不得重复占用同一立法队列账本",
    },
    {
        "mechanism_id": "MECHX-PARTY-REGISTRATION-MOJ-ELECTORAL-FINANCE-BALLOT",
        "title": "政党登记、司法部章程审查、地区支部认证和竞选经费机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["政党登记案卷", "司法部章程审查", "地区支部认证", "竞选经费公开", "选举委员会准入", "党报版面配额"],
        "supplemental_groups": ["SUP-PARTY-REGISTRATION-MOJ-ELECTORAL-FINANCE", "SUP-POLITICAL-CLUB-FRONT-MOVEMENT", "SUP-CONGRESS-ELECTION-SOVIET-DEPUTY", "SUP-MEDIA-RUMOR-CREDIBILITY"],
        "edge_seed": ("公开性压力", "全党团结", "政党登记-选举委员会-党报版面传导", -0.45, 1),
        "conservation_scope": "司法部审查、政党登记、地区支部认证、竞选经费、选举委员会名额和媒体版面不得重复占用同一多党程序账本",
    },
    {
        "mechanism_id": "MECHX-CPSU-PROPERTY-DUES-APPARATUS-BUDGET-TRANSFER",
        "title": "苏共党产清册、党费收缴、党报出版社账户和机关工资预算机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["苏共党产清册", "党费收缴", "党报出版社账户", "机关工资预算", "党机关楼堂馆所移交", "群众组织财务连接"],
        "supplemental_groups": ["SUP-CPSU-PROPERTY-DUES-APPARATUS-BUDGET", "SUP-PARTY-DISCIPLINE-CORRUPTION", "SUP-ELITE-DISTRIBUTION", "SUP-LOCAL-FISCAL"],
        "edge_seed": ("财政压力", "全党团结", "党产清册-党费收缴-机关预算传导", -0.42, 2),
        "conservation_scope": "党产、党费、党报账户、机关工资、楼堂馆所移交、群众组织财务和地方预算不得重复占用同一党务资产账本",
    },
    {
        "mechanism_id": "MECHX-ENTERPRISE-PARTY-CELL-MANAGEMENT-BOUNDARY",
        "title": "企业党组织权限、厂长党委书记边界、劳动集体会议和生产会议政治口径机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["企业党组织权限", "厂长党委书记边界", "劳动集体会议压力", "生产会议政治口径", "工厂共青团激活", "企业去政治化争议"],
        "supplemental_groups": ["SUP-ENTERPRISE-PARTY-CELL-MANAGEMENT-BOUNDARY", "SUP-GRASSROOTS-PARTY-KOMSOMOL-RECRUITMENT", "SUP-LABOR-UNION-COLLECTIVE", "SUP-STATE-ACCEPTANCE-SOFT-BUDGET"],
        "edge_seed": ("全党团结", "企业执行力", "企业党委-厂长边界-劳动集体传导", 0.43, 2),
        "conservation_scope": "企业党委时间、厂长授权、劳动集体会议、工厂共青团、生产会议和国家验收不得重复占用同一企业组织账本",
    },
    {
        "mechanism_id": "MECHX-PLAN-REPORT-PRIPISKI-BONUS-AUDIT",
        "title": "计划完成报表、虚报冒报、验收证明和奖金审计机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["计划完成报表", "虚报冒报信号", "验收证明复核", "奖金审计触发", "国家统计抽查", "检察统计复核"],
        "supplemental_groups": ["SUP-PLAN-REPORT-PRIPISKI-BONUS-AUDIT", "SUP-STATE-ACCEPTANCE-SOFT-BUDGET", "SUP-CENSUS-MIGRATION-LABOR-BALANCE-STATISTICS", "SUP-COMPLAINT-PROCURACY-ARBITRATION"],
        "edge_seed": ("企业执行力", "机关执行率", "计划报表-验收证明-奖金审计传导", 0.44, 1),
        "conservation_scope": "计划完成报表、国家验收、奖金基金、统计抽查、检察复核和群众来信不得重复占用同一报表真实性账本",
    },
    {
        "mechanism_id": "MECHX-ARCHIVE-REHABILITATION-PARTY-HISTORY-COMMISSION",
        "title": "档案调阅、平反复查、党史委员会和克格勃卷宗机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["档案调阅申请", "平反复查案卷", "党史委员会日程", "家属来信记忆", "克格勃卷宗解密队列", "历史社团动员"],
        "supplemental_groups": ["SUP-ARCHIVE-REHABILITATION-PARTY-HISTORY-COMMISSION", "SUP-HISTORY-MEMORY", "SUP-DISSIDENT-PSYCHIATRY-EMIGRATION-RIGHTS", "SUP-PARTY-SCHOOL-THEORY-CURRICULUM"],
        "edge_seed": ("公开性压力", "保守派压力", "档案平反-党史委员会-历史社团传导", 0.48, 2),
        "conservation_scope": "档案调阅、平反复查、党史委员会、克格勃卷宗、家属来信和宣传解释不得重复占用同一历史记忆账本",
    },
    {
        "mechanism_id": "MECHX-MVD-CORRECTION-AMNESTY-RECIDIVISM-LABOR",
        "title": "内务部劳改设施、赦免假释、再犯监测和刑满就业机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["内务部劳改设施容量", "赦免假释案卷", "再犯监测", "刑满就业分配", "看守所拥挤指数", "社区治安跟踪"],
        "supplemental_groups": ["SUP-MVD-CORRECTION-AMNESTY-RECIDIVISM-LABOR", "SUP-MVD-ECONOMIC-CRIME-PUBLIC-ORDER", "SUP-LEGAL-ORDER", "SUP-VOCATIONAL-RETRAINING-LABOR-REALLOCATION"],
        "edge_seed": ("危机热度", "群众支持", "劳改赦免-再犯监测-刑满就业传导", -0.40, 2),
        "conservation_scope": "劳改设施、看守所容量、赦免假释、再就业岗位、社区治安和职业再培训不得重复占用同一刑事矫正账本",
    },
    {
        "mechanism_id": "MECHX-CINEMA-VIDEO-SALON-FILM-DISTRIBUTION-YOUTH",
        "title": "国家电影委员会、影片审查、录像厅和青年观影机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["国家电影委员会审批", "影片发行计划", "录像厅扩散", "青年观影转移", "外片配额", "道德恐慌信号"],
        "supplemental_groups": ["SUP-CINEMA-VIDEO-SALON-FILM-DISTRIBUTION-YOUTH", "SUP-CREATIVE-UNION-CENSORSHIP-SAMIZDAT", "SUP-FOREIGN-BROADCAST-JAMMING-CORRESPONDENT-CULTURE", "SUP-HIGHER-ED-YOUTH-ASSIGNMENT"],
        "edge_seed": ("公开性压力", "群众支持", "电影录像-青年观影-道德恐慌传导", 0.39, 1),
        "conservation_scope": "电影审查、发行拷贝、录像厅监管、外片配额、青年教育和文化交流不得重复占用同一影视传播账本",
    },
    {
        "mechanism_id": "MECHX-TRADE-UNION-SANATORIUM-VOUCHER-ELITE-ACCESS",
        "title": "工会疗养券、职工休假、企业福利基金和干部优先机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["工会疗养券", "职工休假队列", "企业福利基金", "干部疗养优先", "医疗疗养容量", "福利公平感来信"],
        "supplemental_groups": ["SUP-TRADE-UNION-SANATORIUM-VOUCHER-ELITE-ACCESS", "SUP-LABOR-UNION-COLLECTIVE", "SUP-ELITE-DISTRIBUTION", "SUP-PENSION-PHARMACY-SOCIAL-CARE"],
        "edge_seed": ("企业执行力", "群众支持", "工会疗养-企业福利-公平感传导", 0.37, 2),
        "conservation_scope": "工会疗养券、企业福利基金、医疗疗养床位、干部优先、养老金药品和职工休假不得重复占用同一福利合法性账本",
    },
    {
        "mechanism_id": "MECHX-NORTHERN-SHIFT-LABOR-RESOURCE-INDIGENOUS-SUPPLY",
        "title": "北方轮班劳动、地区津贴、资源开发和原住民社区影响机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["北方轮班劳动", "地区工资系数", "资源开发营地", "补给航线依赖", "原住民社区影响", "北极生态压力"],
        "supplemental_groups": ["SUP-NORTHERN-SHIFT-LABOR-RESOURCE-INDIGENOUS-SUPPLY", "SUP-OIL-GAS-MINISTRY-PIPELINE-MAINTENANCE", "SUP-BORDER-ETHNIC-RELIGIOUS-DIASPORA", "SUP-ECOLOGY"],
        "edge_seed": ("供应稳定", "财政压力", "北方轮班-资源营地-补给航线传导", -0.41, 3),
        "conservation_scope": "北方津贴、轮班劳动力、补给航线、资源营地、原住民社区补偿和生态治理不得重复占用同一北方开发账本",
    },
    {
        "mechanism_id": "MECHX-GOSSTRAKH-INSURANCE-CROP-PROPERTY-COMPENSATION",
        "title": "国家保险、农作物灾损、财产保险和事故赔付机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["国家保险保费收缴", "农作物灾损评估", "财产保险理赔", "事故赔付支出", "保险道德风险", "财政再保险缓冲"],
        "supplemental_groups": ["SUP-GOSSTRAKH-INSURANCE-CROP-PROPERTY-COMPENSATION", "SUP-PRIVATE-PLOT-AGRO-INPUTS", "SUP-EMERGENCY", "SUP-LOCAL-FISCAL"],
        "edge_seed": ("财政压力", "群众支持", "国家保险-灾损评估-事故赔付传导", 0.36, 2),
        "conservation_scope": "保险保费、灾损赔付、地方财政、农业补贴、事故补偿和救灾物资不得重复占用同一风险赔付账本",
    },
    {
        "mechanism_id": "MECHX-BERYOZKA-HARD-CURRENCY-RETAIL-CERTIFICATE",
        "title": "白桦商店、外汇券、侨汇包裹和特供消费不平等机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["白桦硬通货商店", "外汇券流通", "海员外交人员消费", "侨汇包裹流入", "特供消费差距", "黑市汇率溢价"],
        "supplemental_groups": ["SUP-BERYOZKA-HARD-CURRENCY-RETAIL-CERTIFICATE", "SUP-ELITE-DISTRIBUTION", "SUP-VNESHECONOMBANK-FOREX-SETTLEMENT-IMPORT-LICENSE", "SUP-SECOND-ECONOMY"],
        "edge_seed": ("国际环境", "群众支持", "白桦商店-外汇券-消费不平等传导", -0.38, 1),
        "conservation_scope": "硬通货商品、外汇券、侨汇包裹、进口配额、特供渠道和黑市汇率不得重复占用同一硬通货消费账本",
    },
    {
        "mechanism_id": "MECHX-LIBRARY-ZNANIE-LECTURE-BOOK-QUEUE",
        "title": "图书馆阅览室、知识协会讲座、书刊排队和地方文化馆机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["图书馆阅览室容量", "知识协会讲座计划", "书刊排队短缺", "禁书目录", "读者会活动", "地方文化馆节目"],
        "supplemental_groups": ["SUP-LIBRARY-ZNANIE-LECTURE-BOOK-QUEUE", "SUP-NEWSPRINT-PUBLISHING-PRINTING-DISTRIBUTION", "SUP-KNOWLEDGE-PRODUCTION", "SUP-CREATIVE-UNION-CENSORSHIP-SAMIZDAT"],
        "edge_seed": ("公开性压力", "全党团结", "图书馆讲座-书刊排队-地方文化馆传导", 0.35, 2),
        "conservation_scope": "图书馆座位、讲座名额、书刊纸张、审读队列、读者会和地方文化馆经费不得重复占用同一公共文化账本",
    },
    {
        "mechanism_id": "MECHX-ZAGS-NOTARY-CIVIL-REGISTRY-HOUSING-DOCUMENT",
        "title": "民事登记、公证处、婚姻离婚、继承证明和住房登记机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["民事状态登记", "公证处队列", "婚姻离婚记录", "继承证明延迟", "住房登记材料", "护照办公室衔接"],
        "supplemental_groups": ["SUP-ZAGS-NOTARY-CIVIL-REGISTRY-HOUSING", "SUP-FAMILY-DEMOGRAPHY", "SUP-PROPISKA", "SUP-HOUSING-CONSTRUCTION-MATERIAL"],
        "edge_seed": ("机关执行率", "群众支持", "民事登记-公证住房-户籍材料传导", 0.34, 1),
        "conservation_scope": "民事登记、公证队列、护照办公室、住房登记、继承证明和家庭福利不得重复占用同一民事文书账本",
    },
    {
        "mechanism_id": "MECHX-COAL-MINE-SAFETY-GEOLOGY-METHANE-STRIKE",
        "title": "煤矿安全、地质勘探、瓦斯事故、设备磨损和矿工罢工机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["煤矿安全检查", "地质勘探质量", "瓦斯事故风险", "矿山设备磨损", "工会矿山安全巡查", "矿工罢工升级"],
        "supplemental_groups": ["SUP-COAL-MINE-SAFETY-GEOLOGY-METHANE-STRIKE", "SUP-LABOR-UNION-COLLECTIVE", "SUP-INDUSTRIAL-WORKPLACE-SAFETY-INSPECTION", "SUP-ENERGY"],
        "edge_seed": ("供应稳定", "危机热度", "煤矿安全-瓦斯事故-矿工行动传导", -0.49, 1),
        "conservation_scope": "煤炭产量、安全设备、地质勘探、工会检查、事故赔付、铁路运煤和矿工工资不得重复占用同一煤矿安全账本",
    },
    {
        "mechanism_id": "MECHX-ARAL-COTTON-WATER-CHEMICAL-HEALTH",
        "title": "咸海水量、棉花单一种植、农药化肥、饮水健康和共和国水权机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["咸海水量下降", "棉花单一种植配额", "农药化肥径流", "饮水健康风险", "渔业生计损失", "共和国水权诉求"],
        "supplemental_groups": ["SUP-ARAL-COTTON-WATER-CHEMICAL-HEALTH", "SUP-IRRIGATION-LAND-MELIORATION-SOIL-WATER", "SUP-ECOLOGY", "SUP-HEALTH-WELFARE"],
        "edge_seed": ("供应稳定", "共和国离心风险", "咸海棉花-水权健康-共和国诉求传导", -0.46, 3),
        "conservation_scope": "棉花计划、水利泵站、共和国水权、农药化肥、饮水健康、渔业补偿和生态治理不得重复占用同一水生态账本",
    },
    {
        "mechanism_id": "MECHX-CONSUMER-SERVICE-BATH-LAUNDRY-REPAIR",
        "title": "生活服务业、澡堂洗衣修鞋、理发和家电小修机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["生活服务联合体容量", "公共澡堂排队", "洗衣干洗名额", "修鞋作坊", "理发服务等待", "小家电维修摊点"],
        "supplemental_groups": ["SUP-CONSUMER-SERVICE-BATH-LAUNDRY-REPAIR", "SUP-COOPERATIVE-URBAN-SERVICE-LICENSE-QUALITY", "SUP-CONSUMER-DURABLE-REPAIR", "SUP-MUNICIPAL-UTILITY-SERVICE"],
        "edge_seed": ("供应稳定", "群众支持", "生活服务-澡堂洗衣-小修排队传导", 0.36, 1),
        "conservation_scope": "服务合作社、澡堂水热、洗衣干洗、修鞋理发、小家电备件和地方服务预算不得重复占用同一生活服务账本",
    },
    {
        "mechanism_id": "MECHX-PUBLIC-CATERING-CANTEEN-HYGIENE-SUBSIDY",
        "title": "公共食堂、工厂餐厅、学校供餐、卫生检查和价格补贴机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["公共食堂座位容量", "工厂餐厅供应", "学校供餐质量", "卫生检查评分", "食堂价格补贴", "肉奶副食替代"],
        "supplemental_groups": ["SUP-PUBLIC-CATERING-CANTEEN-HYGIENE-SUBSIDY", "SUP-FOOD-CHILD", "SUP-RETAIL-RATIONING-CONSUMER", "SUP-SANEPID-VACCINATION-DISEASE-SURVEILLANCE"],
        "edge_seed": ("供应稳定", "企业执行力", "公共食堂-卫生检查-工厂餐厅传导", 0.38, 1),
        "conservation_scope": "食堂副食、价格补贴、学校供餐、卫生检查、工厂餐厅和零售配给不得重复占用同一公共餐饮账本",
    },
    {
        "mechanism_id": "MECHX-HOUSING-COOP-DACHA-GARAGE-GARDEN-PLOT",
        "title": "住房合作社、别墅菜园、车库排队和准私产争议机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["住房合作社份额", "别墅菜园分配", "车库许可排队", "私人建材渠道", "准私产争议", "地方土地审批"],
        "supplemental_groups": ["SUP-HOUSING-COOP-DACHA-GARAGE-GARDEN-PLOT", "SUP-HOUSING-CONSTRUCTION-MATERIAL", "SUP-PRIVATE-PLOT-AGRO-INPUTS", "SUP-LOCAL-SOVIET-COMMUNAL-BUDGET-PETITION"],
        "edge_seed": ("群众支持", "财政压力", "住房合作社-菜园车库-准私产传导", -0.35, 2),
        "conservation_scope": "住房合作社、菜园地块、车库许可、建材配给、地方土地审批和住房维修不得重复占用同一准私产账本",
    },
    {
        "mechanism_id": "MECHX-POSTAL-SAVINGS-STATE-BOND-LOTTERY",
        "title": "邮政储蓄、国债认购、彩票销售、汇款队列和财政信用机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["邮政储蓄窗口", "国债认购", "彩票销售", "汇款队列", "家庭现金回笼", "财政信用信心"],
        "supplemental_groups": ["SUP-POSTAL-SAVINGS-STATE-BOND-LOTTERY", "SUP-SBERBANK-HOUSEHOLD-SAVINGS-CONSUMER-CREDIT", "SUP-GOSBANK-CASH-CREDIT", "SUP-TELEPHONE-TELEX-POSTAL-SWITCHBOARD"],
        "edge_seed": ("财政压力", "群众支持", "邮政储蓄-国债彩票-现金回笼传导", 0.33, 2),
        "conservation_scope": "邮政窗口、居民储蓄、国债认购、彩票收入、汇款队列和工资现金兑现不得重复占用同一家庭金融账本",
    },
    {
        "mechanism_id": "MECHX-FIRE-AMBULANCE-DISPATCH-URBAN-EMERGENCY",
        "title": "消防队、急救站、调度电话、医院接收和城市事故机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["消防队响应时间", "急救站覆盖", "应急调度电话队列", "医院接收瓶颈", "危险建筑名录", "城市事故簇"],
        "supplemental_groups": ["SUP-FIRE-AMBULANCE-DISPATCH-URBAN-EMERGENCY", "SUP-EMERGENCY", "SUP-CIVIL-DEFENSE-EMERGENCY-INDUSTRIAL-ACCIDENT", "SUP-HEALTH-WELFARE"],
        "edge_seed": ("机关执行率", "危机热度", "消防急救-调度电话-医院接收传导", -0.42, 1),
        "conservation_scope": "消防车、急救车、调度电话、医院床位、危险建筑排查和地方应急储备不得重复占用同一城市应急账本",
    },
    {
        "mechanism_id": "MECHX-FORESTRY-TIMBER-PULP-PAPER-EXPORT-ECOLOGY",
        "title": "林业采伐、木材运输、纸浆造纸、森林火灾和生态复育机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["林业采伐限额", "木材漂流运输", "纸浆造纸能力", "森林火灾风险", "出口材分配", "造林复育积压"],
        "supplemental_groups": ["SUP-FORESTRY-TIMBER-PULP-PAPER-EXPORT-ECOLOGY", "SUP-NEWSPRINT-PUBLISHING-PRINTING-DISTRIBUTION", "SUP-EXPORT-CONTROL-TECH-EMBARGO", "SUP-ECOLOGY"],
        "edge_seed": ("供应稳定", "国际环境", "林业木材-纸浆造纸-出口生态传导", 0.37, 3),
        "conservation_scope": "采伐限额、木材运输、纸浆纸张、出口材、森林防火和造林复育不得重复占用同一森林资源账本",
    },
    {
        "mechanism_id": "MECHX-VETERINARY-LIVESTOCK-MEAT-EPIZOOTIC-INSPECTION",
        "title": "兽医站、畜牧防疫、肉品检疫和人畜共患病机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["兽医站容量", "畜牧防疫覆盖", "肉品检疫队列", "集体农庄牲畜损耗", "人畜共患病信号", "屠宰卫生控制"],
        "supplemental_groups": ["SUP-VETERINARY-LIVESTOCK-MEAT-EPIZOOTIC", "SUP-PRIVATE-PLOT-AGRO-INPUTS", "SUP-FOOD-CHILD", "SUP-SANEPID-VACCINATION-DISEASE-SURVEILLANCE"],
        "edge_seed": ("供应稳定", "群众支持", "兽医畜牧-肉品检疫-公共卫生传导", 0.35, 2),
        "conservation_scope": "兽医人力、疫苗冷链、屠宰检疫、肉类供应、农庄牲畜和防疫宣传不得重复占用同一畜牧卫生账本",
    },
    {
        "mechanism_id": "MECHX-FISHERY-FLEET-COLDCHAIN-CANNERY-PROTEIN-SUPPLY",
        "title": "远洋渔业、冷链港储、罐头厂和居民蛋白供应机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["渔船可用率", "拖网船维修积压", "渔港冷链仓储", "鱼罐头能力", "居民蛋白供应", "共和国渔业配额诉求"],
        "supplemental_groups": ["SUP-FISHERY-FLEET-COLDCHAIN-CANNERY-PROTEIN", "SUP-STORAGE-COLDCHAIN", "SUP-PORT-MARITIME-SHIPPING-STEVEDORE-CONTAINER", "SUP-RETAIL-RATIONING-CONSUMER"],
        "edge_seed": ("供应稳定", "财政压力", "渔业冷链-罐头蛋白-港储配额传导", -0.36, 2),
        "conservation_scope": "渔船维修、柴油燃料、冷链仓储、罐头产能、零售配给和共和国渔业配额不得重复占用同一水产供应账本",
    },
    {
        "mechanism_id": "MECHX-HYDROMET-WEATHER-FLOOD-DROUGHT-NAVIGATION-WARNING",
        "title": "水文气象、洪水旱情预警、冰情航行和农业气象机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["气象预报准确率", "洪水预警提前量", "旱情预报信号", "冰情航行通报", "农业气象服务", "灾害保险衔接"],
        "supplemental_groups": ["SUP-HYDROMET-WEATHER-FLOOD-DROUGHT-NAVIGATION", "SUP-IRRIGATION-LAND-MELIORATION-SOIL-WATER", "SUP-INLAND-WATERWAY-RIVER-FLEET-LOCK-ICE", "SUP-EMERGENCY"],
        "edge_seed": ("机关执行率", "危机热度", "水文气象-洪旱冰情-灾害预警传导", -0.39, 1),
        "conservation_scope": "气象站、遥测线路、河流水位、农业预警、内河航运和灾害保险赔付不得重复占用同一预警承接账本",
    },
    {
        "mechanism_id": "MECHX-SECONDARY-RAW-MATERIAL-RECYCLING-PACKAGING-SHORTAGE",
        "title": "二次原料回收、包装短缺、废纸金属玻璃和生态节约机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["二次原料收集", "废纸回收", "废金属玻璃返还", "包装材料短缺", "居民回收网点队列", "生态节约动员"],
        "supplemental_groups": ["SUP-SECONDARY-RAW-MATERIAL-RECYCLING-PACKAGING", "SUP-MATERIAL-BALANCE-GOSSNAB-NOMENCLATURE", "SUP-ECOLOGY", "SUP-LOCAL-SOVIET-COMMUNAL-BUDGET-PETITION"],
        "edge_seed": ("供应稳定", "企业执行力", "二次原料-包装短缺-生态节约传导", 0.34, 2),
        "conservation_scope": "废纸金属玻璃、包装材料、地方回收网点、运输能力、物资平衡和生态动员不得重复占用同一二次原料账本",
    },
    {
        "mechanism_id": "MECHX-LAB-INSTRUMENT-REAGENT-PILOT-BASE-TRANSFER",
        "title": "实验室仪器、试剂耗材、计量校准和中试基地机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["实验室仪器可用率", "试剂耗材短缺", "计量校准服务", "中试基地试验名额", "进口科研设备", "维修技师能力"],
        "supplemental_groups": ["SUP-LAB-INSTRUMENT-REAGENT-PILOT-BASE", "SUP-SCIENCE-CONTRACT-TRANSFER", "SUP-QUALITY-REPAIR", "SUP-KNOWLEDGE-PRODUCTION"],
        "edge_seed": ("企业执行力", "财政压力", "实验室仪器-试剂中试-生产转化传导", -0.37, 3),
        "conservation_scope": "科研仪器、试剂耗材、计量校准、中试基地、进口设备和维修技师不得重复占用同一科研转化账本",
    },
    {
        "mechanism_id": "MECHX-CONSUMER-GOODS-QUALITY-WARRANTY-TRADE-INSPECTION",
        "title": "消费品质量、保修承诺、商检抽查和退换货机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["消费品缺陷率", "保修理赔队列", "商检抽查", "退换货积压", "产品召回通告", "质量投诉来信"],
        "supplemental_groups": ["SUP-CONSUMER-GOODS-QUALITY-WARRANTY-TRADE-INSPECTION", "SUP-QUALITY-REPAIR", "SUP-RETAIL-RATIONING-CONSUMER", "SUP-COMPLAINT-PROCURACY-ARBITRATION"],
        "edge_seed": ("机关执行率", "群众支持", "消费品质保-商检抽查-投诉来信传导", 0.36, 1),
        "conservation_scope": "商检能力、保修备件、退换货库存、零售配给、检察复查和群众来信不得重复占用同一消费质量账本",
    },
    {
        "mechanism_id": "MECHX-BLOOD-TRANSFUSION-STERILIZATION-HOSPITAL-INFECTION",
        "title": "血站输血、医院灭菌、一次性针具和院内感染机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["血站献血队列", "输血筛查能力", "医院灭菌周期", "一次性针具短缺", "院内感染信号", "手术延误队列"],
        "supplemental_groups": ["SUP-BLOOD-TRANSFUSION-STERILIZATION-HOSPITAL-INFECTION", "SUP-HEALTH-WELFARE", "SUP-PENSION-PHARMACY-SOCIAL-CARE", "SUP-EMERGENCY"],
        "edge_seed": ("机关执行率", "群众支持", "输血灭菌-医院感染-手术延误传导", 0.34, 2),
        "conservation_scope": "血站能力、筛查试剂、灭菌设备、一次性针具、手术床位和急救接收不得重复占用同一医院安全账本",
    },
    {
        "mechanism_id": "MECHX-DISABILITY-PROSTHETIC-INVALID-LABOR-ACCESS",
        "title": "残障等级、假肢工坊、伤残军人和劳动安置机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["残障等级评定", "假肢工坊容量", "工作场所无障碍改造", "残疾劳动安置", "伤残军人支持", "残障养老金申诉"],
        "supplemental_groups": ["SUP-DISABILITY-PROSTHETIC-INVALID-LABOR-ACCESS", "SUP-DEMOBILIZATION-VETERAN-HOUSING", "SUP-AFGHAN", "SUP-LABOR-UNION-COLLECTIVE"],
        "edge_seed": ("群众支持", "军队服从", "残障假肢-复员安置-劳动承接传导", 0.33, 3),
        "conservation_scope": "假肢材料、残障养老金、复员安置、工会岗位、军属支持和地方无障碍改造不得重复占用同一伤残承接账本",
    },
    {
        "mechanism_id": "MECHX-RATIONALIZER-INVENTOR-CERTIFICATE-PATENT-ROYALTY",
        "title": "合理化建议、发明证书、专利报酬和企业采用机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["合理化建议队列", "发明证书授予", "专利报酬支付", "技术小组实施能力", "企业采用延迟", "创新署名争议"],
        "supplemental_groups": ["SUP-RATIONALIZER-INVENTOR-CERTIFICATE-PATENT-ROYALTY", "SUP-SCIENCE-CONTRACT-TRANSFER", "SUP-KNOWLEDGE-PRODUCTION", "SUP-STATE-ACCEPTANCE-SOFT-BUDGET"],
        "edge_seed": ("企业执行力", "财政压力", "合理化建议-发明证书-企业采用传导", -0.35, 3),
        "conservation_scope": "发明报酬、技术小组时间、中试能力、企业采用经费、验收返工和科研合同不得重复占用同一创新转化账本",
    },
    {
        "mechanism_id": "MECHX-MUSEUM-HERITAGE-MEMORIAL-LOCAL-IDENTITY",
        "title": "博物馆展陈、文物修复、纪念碑仪式和地方历史记忆机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["博物馆展陈队列", "文物修复积压", "纪念碑仪式", "考古许可复查", "共和国历史记忆诉求", "地方身份旅游信号"],
        "supplemental_groups": ["SUP-MUSEUM-HERITAGE-MEMORIAL-LOCAL-IDENTITY", "SUP-HISTORY-MEMORY", "SUP-TOURISM-CONTACT", "SUP-LOCAL-SOVIET-COMMUNAL-BUDGET-PETITION"],
        "edge_seed": ("公开性压力", "共和国离心风险", "博物馆遗产-地方记忆-共和国身份传导", 0.36, 2),
        "conservation_scope": "博物馆经费、文物修复、纪念仪式、旅游接待、共和国历史叙事和地方预算不得重复占用同一文化记忆账本",
    },
    {
        "mechanism_id": "MECHX-ADVERTISEMENT-PACKAGING-DESIGN-CONSUMER-EXPECTATION",
        "title": "苏式广告、包装标签、工业设计和消费预期机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["广告版面时段", "工业设计局", "包装标签质量", "橱窗陈列纪律", "消费者信息缺口", "短缺预期螺旋"],
        "supplemental_groups": ["SUP-ADVERTISEMENT-PACKAGING-DESIGN-CONSUMER-EXPECTATION", "SUP-RETAIL-RATIONING-CONSUMER", "SUP-CONSUMER-GOODS-QUALITY-WARRANTY-TRADE-INSPECTION", "SUP-MEDIA-RUMOR-CREDIBILITY"],
        "edge_seed": ("公开性压力", "群众支持", "广告包装设计-消费预期-短缺显性化传导", 0.34, 1),
        "conservation_scope": "广告版面、包装材料、工业设计、零售陈列、消费品库存和事实核验不得重复占用同一消费信息账本",
    },
    {
        "mechanism_id": "MECHX-SCHOOL-COMPUTER-PIONEER-PROGRAMMING-LITERACY",
        "title": "学校计算机教室、少年宫编程、教师再培训和青年技术创造机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["学校计算机教室", "少年宫编程小组", "教师再培训名额", "计算器短缺", "青年技术创造", "计算机意识形态课程"],
        "supplemental_groups": ["SUP-SCHOOL-COMPUTER-PIONEER-PROGRAMMING-LITERACY", "SUP-HIGHER-ED-YOUTH-ASSIGNMENT", "SUP-MICROELECTRONICS-COMPUTER-HARDWARE-IMPORT", "SUP-ASU-OGAS-PLANNING-DATA-STANDARD"],
        "edge_seed": ("企业执行力", "群众支持", "学校计算机-青年编程-干部信息化传导", 0.37, 3),
        "conservation_scope": "学校计算机、教师培训、少年宫名额、微电子硬件、计算中心容量和高校毕业分配不得重复占用同一信息化教育账本",
    },
    {
        "mechanism_id": "MECHX-LIGHT-INDUSTRY-TEXTILE-GARMENT-FOOTWEAR",
        "title": "轻工业纺织、服装尺码、鞋类号型和百货配货机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["纺织厂纱线供应", "布匹染整能力", "服装尺码品种", "鞋类号型结构", "百货商店配货", "裁缝合作社队列"],
        "supplemental_groups": ["SUP-LIGHT-INDUSTRY-TEXTILE-GARMENT-FOOTWEAR", "SUP-RETAIL-RATIONING-CONSUMER", "SUP-QUALITY-REPAIR", "SUP-COOPERATIVE-URBAN-SERVICE-LICENSE-QUALITY"],
        "edge_seed": ("供应稳定", "群众支持", "轻纺服装-尺码号型-百货配货传导", 0.36, 2),
        "conservation_scope": "纱线布匹、染整能力、服装鞋类库存、百货配货、合作社裁缝和零售队列不得重复占用同一轻工消费账本",
    },
    {
        "mechanism_id": "MECHX-FURNITURE-WOODWORK-HOUSEHOLD-GOODS",
        "title": "家具联合企业、木材刨花板、住房配套家具和地方木作机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["家具联合企业能力", "刨花板木材供应", "住房配套家具队列", "提货配送延迟", "家具质量投诉", "地方木作工坊"],
        "supplemental_groups": ["SUP-FURNITURE-WOODWORK-HOUSEHOLD-GOODS", "SUP-FORESTRY-TIMBER-PULP-PAPER-EXPORT-ECOLOGY", "SUP-HOUSING-CONSTRUCTION-MATERIAL", "SUP-CONSUMER-GOODS-QUALITY-WARRANTY-TRADE-INSPECTION"],
        "edge_seed": ("供应稳定", "群众支持", "家具木作-住房配套-提货质量传导", 0.33, 3),
        "conservation_scope": "木材刨花板、家具产能、住房配套、配送车辆、质量保修和地方木作不得重复占用同一居住配套账本",
    },
    {
        "mechanism_id": "MECHX-CEMENT-BRICK-GLASS-PREFAB-PANEL-CONSTRUCTION",
        "title": "水泥砖玻璃、预制板厂、建材调拨和未完工程机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["水泥窑产量", "砖厂能力", "平板玻璃供应", "预制板厂", "建材调拨", "燃料电力保障"],
        "supplemental_groups": ["SUP-CEMENT-BRICK-GLASS-PREFAB-PANEL", "SUP-CAPITAL-CONSTRUCTION-TRUST-SUBCONTRACT-SNIP", "SUP-HOUSING-CONSTRUCTION-MATERIAL", "SUP-ENERGY"],
        "edge_seed": ("财政压力", "供应稳定", "水泥砖玻璃-预制板-未完工程传导", -0.43, 3),
        "conservation_scope": "水泥熟料、砖瓦玻璃、预制板、燃料电力、建筑信托和住房材料不得重复占用同一建材硬约束账本",
    },
    {
        "mechanism_id": "MECHX-GEODESY-CARTOGRAPHY-CADASTRE-URBAN-PLAN",
        "title": "测绘地籍、城市总规、保密地图和边界图件机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["测绘队能力", "地籍台账", "城市总规队列", "保密地图审批", "共和国边界图件争议", "地下管线图准确度"],
        "supplemental_groups": ["SUP-GEODESY-CARTOGRAPHY-CADASTRE-URBAN-PLAN", "SUP-CENSUS-MIGRATION-LABOR-BALANCE-STATISTICS", "SUP-LOCAL-SOVIET-COMMUNAL-BUDGET-PETITION", "SUP-SECURITY-OVERLAP"],
        "edge_seed": ("机关执行率", "共和国离心风险", "测绘地籍-城市总规-边界图件传导", -0.34, 2),
        "conservation_scope": "测绘队、地籍台账、保密审批、城市规划、地下管线和共和国边界图件不得重复占用同一空间治理账本",
    },
    {
        "mechanism_id": "MECHX-NURSING-HOSPITAL-LINEN-SHIFT-SANITATION",
        "title": "护士编制、医院被服洗涤、病区卫生和夜班疲劳机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["护士编制比例", "医院被服洗涤能力", "病区卫生巡查", "夜班疲劳", "床旁护理质量", "感染复查病例"],
        "supplemental_groups": ["SUP-NURSING-HOSPITAL-LINEN-SHIFT-SANITATION", "SUP-HEALTH-WELFARE", "SUP-BLOOD-TRANSFUSION-STERILIZATION-HOSPITAL-INFECTION", "SUP-CONSUMER-SERVICE-BATH-LAUNDRY-REPAIR"],
        "edge_seed": ("机关执行率", "群众支持", "护士被服-病区卫生-护理质量传导", 0.35, 1),
        "conservation_scope": "护士班次、医院被服、洗涤能力、病区卫生、感染复查和基层医疗队列不得重复占用同一护理承接账本",
    },
    {
        "mechanism_id": "MECHX-SCHOOL-BOARDING-DORM-TEACHER-HOUSING",
        "title": "寄宿学校、学生宿舍、农村教师住房和校舍维修机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["寄宿学校容量", "学生宿舍床位", "农村教师住房队列", "校舍维修", "学校供暖食堂", "家长来信"],
        "supplemental_groups": ["SUP-SCHOOL-BOARDING-DORM-TEACHER-HOUSING", "SUP-SCHOOL-TEXTBOOK-IDEOLOGY-LANGUAGE", "SUP-HOUSING-CONSTRUCTION-MATERIAL", "SUP-LOCAL-SOVIET-COMMUNAL-BUDGET-PETITION"],
        "edge_seed": ("供应稳定", "群众支持", "寄宿学校-教师住房-校舍维修传导", 0.35, 3),
        "conservation_scope": "校舍维修、宿舍床位、教师住房、学校供暖、食堂供应和地方预算不得重复占用同一教育生活账本",
    },
    {
        "mechanism_id": "MECHX-PHARMACEUTICAL-PRODUCTION-ANTIBIOTIC-VIAL-QUALITY",
        "title": "制药厂、抗生素发酵、疫苗批签发和药品质量机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["制药厂批量产出", "抗生素发酵能力", "疫苗批签发", "玻璃安瓿供应", "药品质量召回", "冷链批号追踪"],
        "supplemental_groups": ["SUP-PHARMACEUTICAL-PRODUCTION-ANTIBIOTIC-VIAL", "SUP-PENSION-PHARMACY-SOCIAL-CARE", "SUP-SANEPID-VACCINATION-DISEASE-SURVEILLANCE", "SUP-LAB-INSTRUMENT-REAGENT-PILOT-BASE"],
        "edge_seed": ("供应稳定", "群众支持", "制药厂-抗生素疫苗-药品质量传导", 0.37, 2),
        "conservation_scope": "制药产能、发酵原料、玻璃安瓿、疫苗冷链、药房库存和实验室试剂不得重复占用同一药品供应账本",
    },
    {
        "mechanism_id": "MECHX-HOUSEHOLD-CHEMICAL-SOAP-DETERGENT-HYGIENE",
        "title": "家用化工、肥皂洗衣粉、牙膏火柴和卫生习惯机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["家用化工产出", "肥皂供应", "洗衣粉配给", "牙膏火柴短缺", "包装瓶盖缺口", "卫生替代行为"],
        "supplemental_groups": ["SUP-HOUSEHOLD-CHEMICAL-SOAP-DETERGENT-HYGIENE", "SUP-LIGHT-INDUSTRY-TEXTILE-GARMENT-FOOTWEAR", "SUP-CONSUMER-SERVICE-BATH-LAUNDRY-REPAIR", "SUP-CONSUMER-GOODS-QUALITY-WARRANTY-TRADE-INSPECTION"],
        "edge_seed": ("供应稳定", "群众支持", "家用化工-肥皂洗衣粉-卫生习惯传导", 0.34, 1),
        "conservation_scope": "家用化工原料、肥皂洗衣粉、包装瓶盖、洗衣服务、消费品质量和零售配给不得重复占用同一日化卫生账本",
    },
    {
        "mechanism_id": "MECHX-SEWERAGE-WASTE-WATER-TREATMENT-SANITATION",
        "title": "城市污水管网、垃圾清运、水处理站和环卫班组机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["污水管网积压", "垃圾清运班次", "水处理能力", "环卫班组", "居民楼化粪池外溢", "城市河道污染"],
        "supplemental_groups": ["SUP-SEWERAGE-WASTE-WATER-TREATMENT-SANITATION", "SUP-MUNICIPAL-UTILITY-SERVICE", "SUP-ECOLOGY", "SUP-SANEPID-VACCINATION-DISEASE-SURVEILLANCE"],
        "edge_seed": ("机关执行率", "危机热度", "污水垃圾-水处理-公共卫生传导", -0.40, 1),
        "conservation_scope": "污水管网、垃圾车辆、水处理药剂、环卫班组、市政预算和防疫站能力不得重复占用同一城市卫生账本",
    },
    {
        "mechanism_id": "MECHX-PASSENGER-RAIL-TICKET-HOLIDAY-MOBILITY",
        "title": "客运铁路、卧铺票、探亲流动和车站排队机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["客运座席配额", "卧铺票队列", "假期探亲流动", "车站售票窗口", "行李寄存能力", "跨共和国人员流动"],
        "supplemental_groups": ["SUP-PASSENGER-RAIL-TICKET-HOLIDAY-MOBILITY", "SUP-RAIL-FREIGHT-DISPATCH-ROLLING-STOCK", "SUP-TOURISM-CONTACT", "SUP-PROPISKA"],
        "edge_seed": ("供应稳定", "群众支持", "客运铁路-票务探亲-跨区流动传导", 0.35, 2),
        "conservation_scope": "客运车厢、卧铺票、车站窗口、行李寄存、铁路调度和户籍流动资格不得重复占用同一人员流动账本",
    },
    {
        "mechanism_id": "MECHX-DENTAL-OPTICAL-HEARING-PRIMARY-CARE",
        "title": "牙科诊所、眼镜验光、助听器和基层专科排队机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["牙科诊所队列", "假牙材料供应", "眼镜验光能力", "镜片短缺", "助听器分配", "专科转诊福利券"],
        "supplemental_groups": ["SUP-DENTAL-OPTICAL-HEARING-PRIMARY-CARE", "SUP-HEALTH-WELFARE", "SUP-PENSION-PHARMACY-SOCIAL-CARE", "SUP-CONSUMER-SERVICE-BATH-LAUNDRY-REPAIR"],
        "edge_seed": ("机关执行率", "群众支持", "牙科眼镜助听-基层专科-福利券传导", 0.33, 2),
        "conservation_scope": "牙科材料、镜片验光、助听器、基层医生、转诊福利券和药品供应不得重复占用同一基层专科账本",
    },
    {
        "mechanism_id": "MECHX-FUNERAL-CEMETERY-MORTUARY-RITUAL-SERVICE",
        "title": "殡仪馆、墓地分配、死亡登记和宗教仪式机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["殡仪馆容量", "墓地地块分配", "火化土葬选择", "死亡登记队列", "宗教仪式请求", "地方殡葬预算"],
        "supplemental_groups": ["SUP-FUNERAL-CEMETERY-MORTUARY-RITUAL-SERVICE", "SUP-ZAGS-NOTARY-CIVIL-REGISTRY-HOUSING", "SUP-RELIGION", "SUP-LOCAL-SOVIET-COMMUNAL-BUDGET-PETITION"],
        "edge_seed": ("机关执行率", "群众支持", "殡葬墓地-死亡登记-宗教仪式传导", 0.31, 1),
        "conservation_scope": "殡仪馆能力、墓地土地、死亡登记、宗教仪式、地方服务预算和家庭来信不得重复占用同一民事礼俗账本",
    },
    {
        "mechanism_id": "MECHX-APARTMENT-ELEVATOR-STAIRWELL-GARBAGE-CHUTE",
        "title": "居民楼电梯、楼梯间照明、垃圾道和房管所维修机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["居民楼电梯维修队列", "楼梯间照明故障", "垃圾道堵塞", "门禁值班", "屋顶漏水维修", "房管所工单"],
        "supplemental_groups": ["SUP-APARTMENT-ELEVATOR-STAIRWELL-GARBAGE-CHUTE", "SUP-HOUSING-CONSTRUCTION-MATERIAL", "SUP-MUNICIPAL-UTILITY-SERVICE", "SUP-LOCAL-SOVIET-COMMUNAL-BUDGET-PETITION"],
        "edge_seed": ("机关执行率", "群众支持", "居民楼电梯-垃圾道-房管维修传导", 0.34, 1),
        "conservation_scope": "电梯维修、楼道照明、垃圾道清理、屋顶维修、房管所人力和地方公用预算不得重复占用同一住房公用账本",
    },
    {
        "mechanism_id": "MECHX-DOMESTIC-GAS-STOVE-CYLINDER-SAFETY",
        "title": "家用燃气、煤气灶具、液化气瓶和入户安全检查机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["家用燃气压力", "煤气灶具维修", "液化气瓶配送名额", "入户燃气检修", "通风安全缺陷", "燃气爆炸事故信号"],
        "supplemental_groups": ["SUP-DOMESTIC-GAS-STOVE-CYLINDER-SAFETY", "SUP-ENERGY", "SUP-FIRE-AMBULANCE-DISPATCH-URBAN-EMERGENCY", "SUP-MUNICIPAL-UTILITY-SERVICE"],
        "edge_seed": ("供应稳定", "危机热度", "家用燃气-灶具气瓶-安全事故传导", -0.38, 1),
        "conservation_scope": "燃气供应、气瓶配送、灶具维修、入户检查、消防急救和市政抢修不得重复占用同一家庭能源安全账本",
    },
    {
        "mechanism_id": "MECHX-BAKERY-FLOUR-MILL-BREAD-DAILY-SUPPLY",
        "title": "面粉磨坊、面包厂、晨间配送和面包价格补贴机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["面粉磨坊产出", "面包炉产能", "酵母短缺", "晨间面包配送", "面包价格补贴", "排队替代消费"],
        "supplemental_groups": ["SUP-BAKERY-FLOUR-MILL-BREAD-DAILY-SUPPLY", "SUP-FOOD-CHILD", "SUP-RETAIL-RATIONING-CONSUMER", "SUP-STORAGE-COLDCHAIN"],
        "edge_seed": ("供应稳定", "群众支持", "面包面粉-晨间配送-价格补贴传导", 0.42, 1),
        "conservation_scope": "粮食面粉、酵母、面包炉、晨间配送车辆、价格补贴和零售队列不得重复占用同一主食供应账本",
    },
    {
        "mechanism_id": "MECHX-DAIRY-MILK-COLLECTION-PASTEURIZATION-CHILD-NUTRITION",
        "title": "乳品收购、奶站冷藏、巴氏杀菌和儿童奶供应机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["乳品收购线路", "奶站冷藏", "巴氏杀菌能力", "儿童奶供应", "玻璃瓶回收", "乳品掺水信号"],
        "supplemental_groups": ["SUP-DAIRY-MILK-COLLECTION-PASTEURIZATION-CHILD-NUTRITION", "SUP-VETERINARY-LIVESTOCK-MEAT-EPIZOOTIC", "SUP-FOOD-CHILD", "SUP-STORAGE-COLDCHAIN"],
        "edge_seed": ("供应稳定", "群众支持", "乳品收购-巴氏杀菌-儿童营养传导", 0.36, 2),
        "conservation_scope": "奶牛产量、收购线路、奶站冷链、巴氏设备、玻璃瓶回收和儿童食品配给不得重复占用同一乳品营养账本",
    },
    {
        "mechanism_id": "MECHX-PIONEER-CAMP-SUMMER-CHILD-YOUTH-LEISURE",
        "title": "少先队夏令营、工会子女疗养、营地食堂和青年活动机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["少先队夏令营容量", "工会子女疗养券", "营地食堂供应", "营地交通名额", "青年意识形态活动", "干部子女优先信号"],
        "supplemental_groups": ["SUP-PIONEER-CAMP-SUMMER-CHILD-YOUTH-LEISURE", "SUP-SCHOOL-BOARDING-DORM-TEACHER-HOUSING", "SUP-TRADE-UNION-SANATORIUM-VOUCHER-ELITE-ACCESS", "SUP-GRASSROOTS-PARTY-KOMSOMOL-RECRUITMENT"],
        "edge_seed": ("群众支持", "全党团结", "少先队夏令营-工会子女-青年活动传导", 0.33, 2),
        "conservation_scope": "夏令营名额、工会疗养券、营地食堂、交通席位、青年活动和干部子女优先不得重复占用同一儿童青年承接账本",
    },
    {
        "mechanism_id": "MECHX-RURAL-CONSUMER-COOP-PARCEL-CATALOG-ORDER",
        "title": "农村消费合作社、村店配货、邮包目录订货和偏远价格机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["农村消费合作社库存", "村店配送", "邮包目录订货", "农机小配件", "供销社信用账户", "偏远地区价格差"],
        "supplemental_groups": ["SUP-RURAL-CONSUMER-COOP-PARCEL-CATALOG-ORDER", "SUP-WHOLESALE-TRADE-SUPPLY-BASE-CONTRACT", "SUP-TELEPHONE-TELEX-POSTAL-SWITCHBOARD", "SUP-PRIVATE-PLOT-AGRO-INPUTS"],
        "edge_seed": ("供应稳定", "群众支持", "农村合作社-邮包目录-偏远配货传导", 0.34, 2),
        "conservation_scope": "村店库存、供销社信用、邮包运力、农机小配件、批发配货和偏远价格补贴不得重复占用同一农村商品账本",
    },
    {
        "mechanism_id": "MECHX-COURTYARD-PLAYGROUND-GREEN-SUBBOTNIK",
        "title": "居民院落、儿童游乐场、绿化管护和居民委员会机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["院落游乐设施状况", "绿化管护", "义务劳动参与", "居民委员会院落预算", "儿童伤害责任", "院落噪声纠纷"],
        "supplemental_groups": ["SUP-COURTYARD-PLAYGROUND-GREEN-SUBBOTNIK", "SUP-LOCAL-SOVIET-COMMUNAL-BUDGET-PETITION", "SUP-SCHOOL-BOARDING-DORM-TEACHER-HOUSING", "SUP-LEGAL-ORDER"],
        "edge_seed": ("机关执行率", "群众支持", "院落游乐绿化-居民委员会-基层信任传导", 0.33, 1),
        "conservation_scope": "院落维修、绿化材料、居民委员会预算、学校儿童活动、法律责任和地方来信不得重复占用同一社区院落账本",
    },
    {
        "mechanism_id": "MECHX-TV-RADIO-ANTENNA-REPAIR-AMATEUR-CLUB",
        "title": "电视收音机维修、集体天线、无线电业余小组和境外信号机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["电视维修作坊队列", "集体天线维护", "无线电业余执照", "电子管备件短缺", "境外信号接收", "青年无线电技术小组"],
        "supplemental_groups": ["SUP-TV-RADIO-ANTENNA-REPAIR-AMATEUR-CLUB", "SUP-MEDIA-RUMOR-CREDIBILITY", "SUP-MICROELECTRONICS-COMPUTER-HARDWARE-IMPORT", "SUP-FOREIGN-BROADCAST-JAMMING-CORRESPONDENT-CULTURE"],
        "edge_seed": ("公开性压力", "群众支持", "电视收音机天线-境外信号-青年技术传导", 0.35, 1),
        "conservation_scope": "电视维修、集体天线、电子管备件、业余无线电执照、媒体审查和青年技术小组不得重复占用同一家庭传媒账本",
    },
    {
        "mechanism_id": "MECHX-PHOTO-STUDIO-DOCUMENT-FAMILY-ARCHIVE",
        "title": "照相馆、证件照、胶卷冲洗、家庭相册和户籍材料机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["照相馆队列", "证件照要求", "胶卷冲洗化学品", "家庭相册记忆", "档案照片复制", "身份证件材料延迟"],
        "supplemental_groups": ["SUP-PHOTO-STUDIO-DOCUMENT-FAMILY-ARCHIVE", "SUP-ZAGS-NOTARY-CIVIL-REGISTRY-HOUSING", "SUP-ARCHIVE-REHABILITATION-PARTY-HISTORY-COMMISSION", "SUP-CONSUMER-SERVICE-BATH-LAUNDRY-REPAIR"],
        "edge_seed": ("机关执行率", "群众支持", "照相证件-户籍档案-家庭记忆传导", 0.32, 1),
        "conservation_scope": "照相馆能力、胶卷药液、证件照、户籍材料、档案复制和生活服务网点不得重复占用同一民事影像账本",
    },
    {
        "mechanism_id": "MECHX-BICYCLE-MOTORCYCLE-SPAREPART-PERSONAL-MOBILITY",
        "title": "自行车摩托车、备件维修、交警登记和个人通勤机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["自行车供应队列", "摩托车登记", "两轮车备件短缺", "合作社修车", "通勤替代流动", "交通事故纠纷"],
        "supplemental_groups": ["SUP-BICYCLE-MOTORCYCLE-SPAREPART-PERSONAL-MOBILITY", "SUP-CONSUMER-DURABLE-REPAIR", "SUP-URBAN-PUBLIC-TRANSPORT-TRAM-BUS-DEPOT", "SUP-LEGAL-ORDER"],
        "edge_seed": ("供应稳定", "群众支持", "自行车摩托-备件维修-通勤替代传导", 0.34, 2),
        "conservation_scope": "自行车摩托库存、备件、合作社维修、公交拥挤、交警登记和事故纠纷不得重复占用同一个人交通账本",
    },
    {
        "mechanism_id": "MECHX-CONSUMER-RENTAL-PROKAT-WEDDING-SPORT-TOOLS",
        "title": "消费品租赁处、婚礼服装、工具体育用品和押金纠纷机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["租赁处容量", "婚礼服装租赁", "工具器材租赁", "体育用品租赁", "押金损坏纠纷", "短缺替代租赁"],
        "supplemental_groups": ["SUP-CONSUMER-RENTAL-PROKAT-WEDDING-SPORT-TOOLS", "SUP-CONSUMER-DURABLE-REPAIR", "SUP-SPORTS-DOPING-SCANDAL-PRESTIGE", "SUP-ZAGS-NOTARY-CIVIL-REGISTRY-HOUSING"],
        "edge_seed": ("供应稳定", "群众支持", "租赁处-婚礼工具体育用品-短缺替代传导", 0.32, 1),
        "conservation_scope": "租赁物资、押金、婚礼服装、工具体育用品、维修备件和民事登记不得重复占用同一共享消费账本",
    },
    {
        "mechanism_id": "MECHX-WAREHOUSE-INVENTORY-WEIGHING-SHRINKAGE-AUDIT",
        "title": "仓库盘点、衡器校准、自然损耗、盗窃信号和账实审计机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["仓库盘点", "衡器校准", "自然损耗报损", "社会主义财产盗窃信号", "报损审批", "账实不符"],
        "supplemental_groups": ["SUP-WAREHOUSE-INVENTORY-WEIGHING-SHRINKAGE-AUDIT", "SUP-MATERIAL-BALANCE-GOSSNAB-NOMENCLATURE", "SUP-MVD-ECONOMIC-CRIME-PUBLIC-ORDER", "SUP-PLAN-REPORT-PRIPISKI-BONUS-AUDIT"],
        "edge_seed": ("机关执行率", "供应稳定", "仓库盘点-衡器报损-账实审计传导", 0.38, 2),
        "conservation_scope": "仓储库存、衡器校准、自然损耗、盗窃案件、计划报表和物资平衡不得重复占用同一库存真实性账本",
    },
    {
        "mechanism_id": "MECHX-TAXI-FUEL-STATION-AUTO-SERVICE-PRIVATE-CAR",
        "title": "出租车调度、加油站队列、私车维修和交通民警机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["出租车调度队列", "加油站排队", "私车维修站", "驾驶执照考试名额", "轮胎电瓶短缺", "交通民警机动车案件"],
        "supplemental_groups": ["SUP-TAXI-FUEL-STATION-AUTO-SERVICE-PRIVATE-CAR", "SUP-CONSUMER-DURABLE-REPAIR", "SUP-ENERGY", "SUP-URBAN-PUBLIC-TRANSPORT-TRAM-BUS-DEPOT"],
        "edge_seed": ("供应稳定", "群众支持", "出租车加油-私车维修-通勤承接传导", 0.33, 2),
        "conservation_scope": "汽油配给、出租车班次、维修备件、轮胎电瓶、驾驶考试和公交替代不得重复占用同一机动车出行账本",
    },
    {
        "mechanism_id": "MECHX-MATERNITY-WOMENS-CONSULTATION-ABORTION-CLINIC",
        "title": "妇女咨询所、产科床位、流产手术和围产期登记机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["妇女咨询所队列", "产科床位", "流产手术名额", "避孕用品缺口", "围产期登记", "单位产假记录"],
        "supplemental_groups": ["SUP-MATERNITY-WOMENS-CONSULTATION-ABORTION-CLINIC", "SUP-WOMEN-CHILDCARE-FAMILY-LABOR", "SUP-HEALTH-WELFARE", "SUP-FOOD-CHILD"],
        "edge_seed": ("群众支持", "供应稳定", "妇女咨询产科-产假托育-劳动供给传导", 0.34, 3),
        "conservation_scope": "妇幼医生、产科床位、避孕用品、产假名额、儿童营养和托幼容量不得重复占用同一妇幼承接账本",
    },
    {
        "mechanism_id": "MECHX-KINDERGARTEN-TOY-SANITATION-PARENT-FEE",
        "title": "托儿所幼儿园、玩具供应、卫生消毒和家长收费机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["幼儿园班额", "玩具供应短缺", "玩具卫生消毒", "家长收费", "午睡床短缺", "园长责任案件"],
        "supplemental_groups": ["SUP-KINDERGARTEN-TOY-SANITATION-PARENT-FEE", "SUP-WOMEN-CHILDCARE-FAMILY-LABOR", "SUP-SANEPID-VACCINATION-DISEASE-SURVEILLANCE", "SUP-LIGHT-INDUSTRY-TEXTILE-GARMENT-FOOTWEAR"],
        "edge_seed": ("供应稳定", "群众支持", "托幼玩具卫生-家长收费-妇女劳动传导", 0.35, 2),
        "conservation_scope": "托幼名额、玩具材料、消毒用品、午睡床、家长收费和妇女劳动排班不得重复占用同一托幼服务账本",
    },
    {
        "mechanism_id": "MECHX-WORKWEAR-PPE-LAUNDRY-ISSUE-SAFETY",
        "title": "劳动防护服、手套口罩、工作服洗涤和安全领用机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["工作服领用台账", "手套口罩供应", "工业洗涤周期", "防护服尺码短缺", "安全罚款案件", "车间防护合规"],
        "supplemental_groups": ["SUP-WORKWEAR-PPE-LAUNDRY-ISSUE-SAFETY", "SUP-INDUSTRIAL-WORKPLACE-SAFETY-INSPECTION", "SUP-LIGHT-INDUSTRY-TEXTILE-GARMENT-FOOTWEAR", "SUP-CONSUMER-SERVICE-BATH-LAUNDRY-REPAIR"],
        "edge_seed": ("企业执行力", "危机热度", "劳动防护服-工业洗涤-安全合规传导", -0.37, 1),
        "conservation_scope": "防护服布料、手套口罩、工业洗涤、车间安全设备、劳动检查和工作服领用不得重复占用同一劳动防护账本",
    },
    {
        "mechanism_id": "MECHX-SOYUZPECHAT-KIOSK-PERIODICAL-SUBSCRIPTION",
        "title": "联盟报刊亭、期刊订阅、邮政投递和地方版面机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["报刊亭库存", "期刊订阅队列", "报纸包裹投递", "邮政报刊线路", "地方版面配额", "抢购退订信号"],
        "supplemental_groups": ["SUP-SOYUZPECHAT-KIOSK-PERIODICAL-SUBSCRIPTION", "SUP-NEWSPRINT-PUBLISHING-PRINTING-DISTRIBUTION", "SUP-TELEPHONE-TELEX-POSTAL-SWITCHBOARD", "SUP-TV-BROADCAST-EDITORIAL-RELAY-AUDIENCE"],
        "edge_seed": ("公开性压力", "群众支持", "报刊亭订阅-邮政投递-地方版面传导", 0.34, 1),
        "conservation_scope": "新闻纸、印刷排产、邮政投递、报刊亭库存、地方版面和订阅退款不得重复占用同一报刊发行账本",
    },
    {
        "mechanism_id": "MECHX-NARCOLOGY-DISPENSARY-ALCOHOL-TREATMENT-WORKPLACE",
        "title": "戒酒门诊、酒精中毒登记、单位劝诫和劳动纪律机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["戒酒门诊容量", "酒精中毒登记", "单位劝诫", "强制治疗令", "家庭酒害压力", "劳动纪律旷工"],
        "supplemental_groups": ["SUP-NARCOLOGY-DISPENSARY-ALCOHOL-TREATMENT-WORKPLACE", "SUP-HEALTH-WELFARE", "SUP-LEGAL-ORDER", "SUP-LABOR-UNION-COLLECTIVE"],
        "edge_seed": ("财政压力", "企业执行力", "戒酒门诊-单位劝诫-劳动纪律传导", -0.36, 2),
        "conservation_scope": "戒酒床位、门诊医生、单位纪律、家庭救助、酒类财政收入和工会调解不得重复占用同一酒害治理账本",
    },
    {
        "mechanism_id": "MECHX-POLICY-IMPACT-LEGAL-FISCAL-CONCURRENCE",
        "title": "政策影响评估、法律财政会签、试点令和督办销号机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["政策影响评估", "法律审查", "财政说明", "部门会签", "试点令登记", "督办销号"],
        "supplemental_groups": ["SUP-POLICY-IMPACT-LEGAL-FISCAL-CONCURRENCE", "SUP-SOCIALIST-LEGALITY", "SUP-COMPLAINT-PROCURACY-ARBITRATION", "SUP-TAX-BUDGET-REVENUE-SHARING"],
        "edge_seed": ("总书记权威", "机关执行率", "政策影响评估-法律财政会签-试点督办传导", 0.42, 1),
        "conservation_scope": "政策预研、法律审查、财政说明、部门会签、试点名额和督办资源不得重复占用同一政策文件账本",
    },
    {
        "mechanism_id": "MECHX-GOSPLAN-CONTROL-FIGURES-BALANCE-REVISION",
        "title": "国家计委控制数字、物资平衡修订和年中计划调整机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["国家计委控制数字", "物资平衡修订", "投资限额", "行业部申报", "共和国修正", "年中计划调整"],
        "supplemental_groups": ["SUP-GOSPLAN-CONTROL-FIGURES-BALANCE-REVISION", "SUP-MATERIAL-BALANCE-GOSSNAB-NOMENCLATURE", "SUP-TAX-BUDGET-REVENUE-SHARING", "SUP-RAIL-FREIGHT-DISPATCH-ROLLING-STOCK"],
        "edge_seed": ("机关执行率", "供应稳定", "控制数字-物资平衡-年中修订传导", 0.46, 2),
        "conservation_scope": "控制数字、物资平衡、投资限额、行业申报、共和国修正和铁路运力不得重复占用同一计划平衡账本",
    },
    {
        "mechanism_id": "MECHX-INFRA-PROJECT-DESIGN-TRUST-EXPROPRIATION-SEASON",
        "title": "基建项目设计院、施工信托、征地拨地和季节窗口机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["设计院排队", "施工信托能力", "征地拨地", "季节施工窗口", "工地补给营地", "竣工验收协议"],
        "supplemental_groups": ["SUP-INFRA-PROJECT-DESIGN-TRUST-EXPROPRIATION-SEASON", "SUP-ROAD-BRIDGE-MAINTENANCE-LOCAL-FUND", "SUP-CEMENT-BRICK-GLASS-PREFAB-PANEL", "SUP-GEODESY-CARTOGRAPHY-CADASTRE-URBAN-PLAN"],
        "edge_seed": ("财政压力", "供应稳定", "设计院施工信托-征地季节窗口-竣工验收传导", -0.40, 3),
        "conservation_scope": "设计能力、施工信托、征地指标、建材、工地补给、竣工验收和地方道路基金不得重复占用同一基建项目账本",
    },
    {
        "mechanism_id": "MECHX-INDUSTRIAL-SITING-MONOTOWN-MIGRATION-REPUBLIC-QUOTA",
        "title": "产业选址、单一工业城市、劳动力招募和共和国配额机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["产业选址委员会", "单一工业城市", "劳动力招募", "住房宿舍", "共和国工业配额", "运输支线"],
        "supplemental_groups": ["SUP-INDUSTRIAL-SITING-MONOTOWN-MIGRATION-REPUBLIC-QUOTA", "SUP-MONOTOWN-ENTERPRISE-SOCIAL", "SUP-CENSUS-MIGRATION-LABOR-BALANCE-STATISTICS", "SUP-UNION-TREATY-SOVEREIGNTY-FISCAL"],
        "edge_seed": ("供应稳定", "共和国离心风险", "产业选址-单一城市-共和国配额传导", -0.41, 3),
        "conservation_scope": "工业投资、宿舍住房、劳动力招募、共和国配额、运输支线和环境卫生审查不得重复占用同一产业布局账本",
    },
    {
        "mechanism_id": "MECHX-MILITARY-POLITICAL-DEPARTMENT-OATH-OFFICER-COUNCIL",
        "title": "总政治部、军队党组织、军人宣誓和军官会议机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["总政治部报告", "军队党组织工作", "军人宣誓纪律", "军官会议情绪", "军事检察复查", "军队国家化争议"],
        "supplemental_groups": ["SUP-MILITARY-POLITICAL-DEPARTMENT-OATH-OFFICER-COUNCIL", "SUP-MILITARY-TRAINING-LOGISTICS-ACCIDENT", "SUP-GRASSROOTS-PARTY-KOMSOMOL-RECRUITMENT", "SUP-SOCIALIST-LEGALITY"],
        "edge_seed": ("全党团结", "军队服从", "总政治部-军队党组织-军官会议传导", 0.45, 2),
        "conservation_scope": "总政治部干部、军队党组织时间、军事检察、军官会议、训练政治教育和党对军队领导资源不得重复占用同一军事政治账本",
    },
    {
        "mechanism_id": "MECHX-MILITARY-TRANSPORT-RAIL-MOBILIZATION-ECHELON",
        "title": "军运铁路、动员梯队、军区调动令和民用车皮挤出机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["军运铁路梯队", "动员部署令", "军区调动", "燃油仓库抽用", "军地站场协调", "民用货运挤出"],
        "supplemental_groups": ["SUP-MILITARY-TRANSPORT-RAIL-MOBILIZATION-ECHELON", "SUP-RAIL-FREIGHT-DISPATCH-ROLLING-STOCK", "SUP-MILITARY-TRAINING-LOGISTICS-ACCIDENT", "SUP-ENERGY"],
        "edge_seed": ("军队服从", "供应稳定", "军运铁路-动员梯队-民用车皮挤出传导", -0.39, 1),
        "conservation_scope": "军运车皮、站场调度、燃油仓库、民用货运、军区调动和铁路维修能力不得重复占用同一军运铁路账本",
    },
    {
        "mechanism_id": "MECHX-UNIVERSITY-PARTY-COMMITTEE-MARXISM-CHAIR-STUDENT-CLUB",
        "title": "大学党委、马列教研室、学生社团和毕业分配委员会机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["大学党委路线", "马列教研室能力", "学生科学社团", "宿舍政治会", "非正式学生俱乐部", "毕业分配委员会"],
        "supplemental_groups": ["SUP-UNIVERSITY-PARTY-COMMITTEE-MARXISM-CHAIR-STUDENT-CLUB", "SUP-HIGHER-ED-YOUTH-ASSIGNMENT", "SUP-PARTY-SCHOOL-THEORY-CURRICULUM", "SUP-MEDIA-RUMOR-CREDIBILITY"],
        "edge_seed": ("公开性压力", "全党团结", "高校党委马列教研室-学生社团-毕业分配传导", -0.39, 2),
        "conservation_scope": "高校党委、马列教师、学生社团名额、宿舍管理、毕业分配岗位和媒体解释资源不得重复占用同一高校青年账本",
    },
    {
        "mechanism_id": "MECHX-EXPERT-OPINION-LEADER-EDITORIAL-ADVISORY",
        "title": "科学院专家呈文、意见领袖讲座、编辑部咨询和政策顾问组机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["科学院专家呈文", "意见领袖讲座", "编辑部咨询", "学术委员会立场", "社会学反馈面板", "政策顾问组"],
        "supplemental_groups": ["SUP-EXPERT-OPINION-LEADER-EDITORIAL-ADVISORY", "SUP-KNOWLEDGE-PRODUCTION", "SUP-SOCIOLOGICAL-PUBLIC-OPINION-FEEDBACK", "SUP-LIBRARY-ZNANIE-LECTURE-BOOK-QUEUE"],
        "edge_seed": ("公开性压力", "机关执行率", "专家呈文-意见领袖-政策顾问传导", 0.37, 2),
        "conservation_scope": "专家时间、编辑版面、讲座场地、社会学样本、政策顾问名额和办文议程不得重复占用同一知识咨询账本",
    },
    {
        "mechanism_id": "MECHX-CONSTITUTIONAL-SUPERVISION-UNION-REPUBLIC-LAW",
        "title": "宪法监督、联盟法优先、共和国法规复核和公民权利申诉机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["宪法监督委员会", "联盟法优先复核", "共和国法规兼容", "公民权利申诉", "最高苏维埃主席团解释", "法制公开说明"],
        "supplemental_groups": ["SUP-CONSTITUTIONAL-SUPERVISION-UNION-REPUBLIC-LAW", "SUP-CONSTITUTION-ARTICLE6-AMENDMENT-COMMISSION", "SUP-UNION-TREATY-SOVEREIGNTY-FISCAL", "SUP-SOCIALIST-LEGALITY"],
        "edge_seed": ("机关执行率", "共和国离心风险", "宪法监督-联盟法优先-共和国法规复核传导", -0.38, 2),
        "conservation_scope": "宪法监督席位、主席团解释、共和国法规复核、公民权利申诉、法院检察资源和公开解释版面不得重复占用同一宪法监督账本",
    },
    {
        "mechanism_id": "MECHX-TITULAR-CADRE-BILINGUAL-OFFICE-LANGUAGE-LAW",
        "title": "主体民族干部、双语办文、语言法执行和跨民族招聘机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["主体民族干部配额", "双语办文负荷", "语言法执行成本", "俄语学校通道", "共和国编制诉求", "跨民族招聘申诉"],
        "supplemental_groups": ["SUP-TITULAR-CADRE-BILINGUAL-OFFICE-LANGUAGE-LAW", "SUP-LANGUAGE", "SUP-MIGRATION-ETHNIC", "SUP-CADRE-NOMENKLATURA-SUCCESSION"],
        "edge_seed": ("共和国离心风险", "全党团结", "主体民族干部-双语办文-语言法执行传导", -0.40, 2),
        "conservation_scope": "干部编制、双语办文能力、学校语言名额、共和国机关岗位、跨民族招聘和文化自治资源不得重复占用同一民族干部账本",
    },
    {
        "mechanism_id": "MECHX-GRAIN-PROCUREMENT-ELEVATOR-STORAGE-LOSS",
        "title": "粮食国家采购、谷物电梯、粮库损耗和面粉调拨机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["粮食国家采购配额", "谷物电梯容量", "粮库水分损耗", "面粉调拨令", "集体农庄采购结算", "粮食车皮优先级"],
        "supplemental_groups": ["SUP-GRAIN-PROCUREMENT-ELEVATOR-STORAGE-LOSS", "SUP-PRIVATE-PLOT-AGRO-INPUTS", "SUP-BAKERY-FLOUR-MILL-BREAD-DAILY-SUPPLY", "SUP-RAIL-FREIGHT-DISPATCH-ROLLING-STOCK"],
        "edge_seed": ("供应稳定", "群众支持", "粮食采购-谷物电梯-面粉调拨传导", 0.44, 2),
        "conservation_scope": "粮食采购配额、谷物仓储、面粉调拨、铁路车皮、集体农庄结算和价格补贴不得重复占用同一粮食收储账本",
    },
    {
        "mechanism_id": "MECHX-FOREIGN-TRADE-CONTRACT-MISSION-QUALITY-ARBITRATION",
        "title": "外贸联合公司、贸易代表处、合同履约和出口质量仲裁机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["外贸联合公司合同", "贸易代表处电报", "出口商检", "船货保险理赔", "硬通货罚款", "外贸仲裁案件"],
        "supplemental_groups": ["SUP-FOREIGN-TRADE-CONTRACT-MISSION-QUALITY-ARBITRATION", "SUP-VNESHECONOMBANK-FOREX-SETTLEMENT-IMPORT-LICENSE", "SUP-CUSTOMS-BORDER-TRADE-SMUGGLING", "SUP-CONSUMER-GOODS-QUALITY-WARRANTY-TRADE-INSPECTION"],
        "edge_seed": ("国际环境", "企业执行力", "外贸合同-商检保险-硬通货仲裁传导", 0.39, 3),
        "conservation_scope": "外贸合同、商检能力、船货保险、硬通货罚款、贸易代表处电报和企业出口质量不得重复占用同一外贸履约账本",
    },
    {
        "mechanism_id": "MECHX-NEIGHBORHOOD-DRUZHINA-JUVENILE-MILITIA",
        "title": "自愿人民纠察队、居民委员会治安、青少年室和基层民警机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["自愿人民纠察队巡逻", "居民委员会治安守望", "青少年室案卷", "轻罪调解", "夜间巡逻班次", "基层民警响应"],
        "supplemental_groups": ["SUP-NEIGHBORHOOD-DRUZHINA-JUVENILE-MILITIA", "SUP-MVD-ECONOMIC-CRIME-PUBLIC-ORDER", "SUP-LOCAL-SOVIET-COMMUNAL-BUDGET-PETITION", "SUP-GRASSROOTS-PARTY-KOMSOMOL-RECRUITMENT"],
        "edge_seed": ("机关执行率", "危机热度", "居民委员会纠察队-青少年室-基层民警传导", -0.37, 1),
        "conservation_scope": "基层民警、居民委员会时间、纠察队巡逻、青少年室案卷、轻罪调解和地方预算不得重复占用同一社区治安账本",
    },
    {
        "mechanism_id": "MECHX-SOLDIER-FAMILY-MAIL-LEAVE-GARRISON-SUPPLY",
        "title": "士兵家信、军邮投递、探亲假、驻军商店和兵营供给机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["士兵家信流量", "军邮投递延迟", "探亲假名额", "驻军商店供应", "兵营日常供给", "部队食堂质量"],
        "supplemental_groups": ["SUP-SOLDIER-FAMILY-MAIL-LEAVE-GARRISON-SUPPLY", "SUP-DEMOBILIZATION-VETERAN-HOUSING", "SUP-TELEPHONE-TELEX-POSTAL-SWITCHBOARD", "SUP-RETAIL-RATIONING-CONSUMER"],
        "edge_seed": ("群众支持", "军队服从", "士兵家信-探亲假-驻军供给传导", 0.36, 2),
        "conservation_scope": "军邮、探亲假、驻军商店、兵营供给、军属来信和地方零售供应不得重复占用同一军人家庭承接账本",
    },
    {
        "mechanism_id": "MECHX-PALACE-CULTURE-RED-CORNER-LECTURE-AMATEUR",
        "title": "文化宫、工厂红角、政治讲座和业余文艺队机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["文化宫节目", "工厂红角出勤", "政治讲座排程", "业余文艺队", "地方宣传预算", "群众文化馆维修"],
        "supplemental_groups": ["SUP-PALACE-CULTURE-RED-CORNER-LECTURE-AMATEUR", "SUP-LIBRARY-ZNANIE-LECTURE-BOOK-QUEUE", "SUP-PARTY-SCHOOL-THEORY-CURRICULUM", "SUP-TV-BROADCAST-EDITORIAL-RELAY-AUDIENCE"],
        "edge_seed": ("全党团结", "群众支持", "文化宫红角-政治讲座-群众文化传导", 0.34, 2),
        "conservation_scope": "文化宫场地、红角时间、讲师资源、地方宣传预算、业余文艺队和电视广播版面不得重复占用同一基层文化宣传账本",
    },
    {
        "mechanism_id": "MECHX-PRICE-INSPECTION-RETAIL-TAG-RATION-AUDIT",
        "title": "国家价格检查、商店价签、票证稽查和商业经理责任机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["国家价格检查", "零售价签合规", "票证稽查", "柜台短斤", "商业经理责任", "投机倒把举报"],
        "supplemental_groups": ["SUP-PRICE-INSPECTION-RETAIL-TAG-RATION-AUDIT", "SUP-PRICE-MONEY", "SUP-RETAIL-RATIONING-CONSUMER", "SUP-MVD-ECONOMIC-CRIME-PUBLIC-ORDER"],
        "edge_seed": ("机关执行率", "群众支持", "价格检查-价签票证-商业经理责任传导", 0.35, 1),
        "conservation_scope": "价格检查员、零售柜台、票证稽查、商业经理责任、经济犯罪侦办和消费队列不得重复占用同一价格纪律账本",
    },
    {
        "mechanism_id": "MECHX-ENTERPRISE-INSOLVENCY-ARBITRATION-LIQUIDATION",
        "title": "企业资不抵债、国家仲裁、资产处置和职工再安置机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["企业资不抵债信号", "国家仲裁债务案", "债权队列优先级", "资产处置协议", "职工再安置责任", "地方保厂压力"],
        "supplemental_groups": ["SUP-ENTERPRISE-INSOLVENCY-ARBITRATION-LIQUIDATION", "SUP-STATE-ACCEPTANCE-SOFT-BUDGET", "SUP-SOCIALIST-LEGALITY", "SUP-LABOR-UNION-COLLECTIVE"],
        "edge_seed": ("企业执行力", "财政压力", "企业资不抵债-仲裁清算-职工再安置传导", -0.38, 3),
        "conservation_scope": "企业资产、债权队列、财政补贴、职工再安置岗位、地方保厂资源和国家仲裁案卷不得重复占用同一企业退出账本",
    },
    {
        "mechanism_id": "MECHX-LEGAL-CONSULTATION-ADVOCACY-COURT-EXECUTION",
        "title": "法律咨询处、律师协会、人民陪审员和判决执行机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["法律咨询处队列", "律师协会能力", "人民陪审员出勤", "判决执行员", "公民法律教育", "案卷收费负担"],
        "supplemental_groups": ["SUP-LEGAL-CONSULTATION-ADVOCACY-COURT-EXECUTION", "SUP-ADMINISTRATIVE-LAW-COURT-ENFORCEMENT", "SUP-COMPLAINT-PROCURACY-ARBITRATION", "SUP-SOCIALIST-LEGALITY"],
        "edge_seed": ("机关执行率", "群众支持", "法律咨询-律师陪审-判决执行传导", 0.36, 2),
        "conservation_scope": "法律咨询、律师时间、陪审员出勤、法院案卷、执行员能力和检察复查不得重复占用同一司法服务账本",
    },
    {
        "mechanism_id": "MECHX-OVIR-PASSPORT-INVITATION-EXIT-TRAVEL",
        "title": "出入境签证处、外国邀请函、普通出境旅行和拒签复查机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["出入境签证处队列", "外国邀请函核验", "普通出境旅行申请", "旅行外汇额度", "回国登记控制", "拒签复查"],
        "supplemental_groups": ["SUP-OVIR-PASSPORT-INVITATION-EXIT-TRAVEL", "SUP-DISSIDENT-PSYCHIATRY-EMIGRATION-RIGHTS", "SUP-TOURISM-CONTACT", "SUP-BERYOZKA-HARD-CURRENCY-RETAIL-CERTIFICATE"],
        "edge_seed": ("公开性压力", "国际环境", "出入境签证-邀请函旅行-拒签复查传导", 0.37, 1),
        "conservation_scope": "签证处案卷、护照材料、旅行外汇、邀请函核验、克格勃边界审查和回国登记不得重复占用同一出入境账本",
    },
    {
        "mechanism_id": "MECHX-SOLDIERS-MOTHERS-CASUALTY-NOTIFICATION-MEDICAL",
        "title": "军人母亲来信、伤亡通知、失踪复查和军医院病历机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["军人母亲来信渠道", "伤亡通知延迟", "失踪军人复查", "军医院病历调阅", "征兵申诉", "军属公开压力"],
        "supplemental_groups": ["SUP-SOLDIERS-MOTHERS-CASUALTY-NOTIFICATION-MEDICAL", "SUP-CONSCRIPTION-DRAFT-EVASION-RESERVE-MEDICAL", "SUP-DEMOBILIZATION-VETERAN-HOUSING", "SUP-SOLDIER-FAMILY-MAIL-LEAVE-GARRISON-SUPPLY"],
        "edge_seed": ("公开性压力", "军队服从", "军人母亲-伤亡通知-军医院病历传导", -0.36, 1),
        "conservation_scope": "军属来信、伤亡档案、军医院病历、征兵申诉、复员安置和公开解释资源不得重复占用同一军属信任账本",
    },
    {
        "mechanism_id": "MECHX-STUDENT-CONSTRUCTION-BRIGADE-KOMSOMOL-LABOR",
        "title": "学生建设队、共青团劳动派遣、暑期工地和工资结算机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["学生建设队名额", "共青团劳动派遣", "暑期工地分配", "学生队宿舍食堂", "工资结算", "学生工伤责任"],
        "supplemental_groups": ["SUP-STUDENT-CONSTRUCTION-BRIGADE-KOMSOMOL-LABOR", "SUP-HIGHER-ED-YOUTH-ASSIGNMENT", "SUP-GRASSROOTS-PARTY-KOMSOMOL-RECRUITMENT", "SUP-INFRA-PROJECT-DESIGN-TRUST-EXPROPRIATION-SEASON"],
        "edge_seed": ("群众支持", "供应稳定", "学生建设队-共青团派遣-暑期工地传导", 0.35, 3),
        "conservation_scope": "学生名额、共青团组织、工地住宿食堂、工资结算、建设材料和事故赔偿不得重复占用同一青年劳动账本",
    },
    {
        "mechanism_id": "MECHX-RELIGIOUS-AFFAIRS-COUNCIL-REGISTRATION-PROPERTY",
        "title": "宗教事务委员会、教会清真寺登记、建筑返还和宗教出版机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["宗教事务委员会案卷", "教会清真寺登记", "宗教建筑返还", "神职培训名额", "宗教出版配额", "朝觐申请队列"],
        "supplemental_groups": ["SUP-RELIGIOUS-AFFAIRS-COUNCIL-REGISTRATION-PROPERTY", "SUP-RELIGION", "SUP-HISTORY-MEMORY", "SUP-MUSEUM-HERITAGE-MEMORIAL-LOCAL-IDENTITY"],
        "edge_seed": ("公开性压力", "群众支持", "宗教登记-建筑返还-宗教出版传导", 0.34, 2),
        "conservation_scope": "宗教登记、建筑返还、神职培训、出版纸张、地方文物修复和安全审查不得重复占用同一宗教治理账本",
    },
    {
        "mechanism_id": "MECHX-SEISMOLOGY-GEOLOGICAL-HAZARD-RELOCATION",
        "title": "地震台网、滑坡泥石流、矿区沉陷和住房搬迁机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["地震台网", "滑坡泥石流预警", "矿区沉陷案件", "抗震校舍改造", "灾害住房搬迁", "地质灾害保险"],
        "supplemental_groups": ["SUP-SEISMOLOGY-GEOLOGICAL-HAZARD-RELOCATION", "SUP-EMERGENCY", "SUP-CIVIL-DEFENSE-EMERGENCY-INDUSTRIAL-ACCIDENT", "SUP-HOUSING-CONSTRUCTION-MATERIAL"],
        "edge_seed": ("机关执行率", "危机热度", "地震地灾预警-住房搬迁-应急保险传导", -0.40, 1),
        "conservation_scope": "地震台网、地质调查、住房搬迁、校舍加固、救灾物资和灾害保险不得重复占用同一地质灾害账本",
    },
    {
        "mechanism_id": "MECHX-HOUSEHOLD-BUDGET-SURVEY-CONSUMER-BASKET",
        "title": "家庭预算调查、消费篮子、地区价格观察和排队时间账机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["家庭预算样本", "消费篮子修订", "地区价格观察", "排队时间账", "隐性通胀感知", "统计抽样再加权"],
        "supplemental_groups": ["SUP-HOUSEHOLD-BUDGET-SURVEY-CONSUMER-BASKET", "SUP-SOCIOLOGICAL-PUBLIC-OPINION-FEEDBACK", "SUP-PRICE-MONEY", "SUP-RETAIL-RATIONING-CONSUMER"],
        "edge_seed": ("公开性压力", "财政压力", "家庭预算调查-消费篮子-隐性通胀传导", 0.36, 2),
        "conservation_scope": "家庭调查样本、价格观察员、消费篮子口径、排队时间账、统计抽样和零售数据不得重复占用同一居民生活统计账本",
    },
    {
        "mechanism_id": "MECHX-ENTERPRISE-ARREARS-CLEARING-OFFSET",
        "title": "企业间欠款、相互抵消、国家银行结算中心和工资外溢机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["企业间欠款链", "相互抵消清算", "支付纪律通知", "国家银行结算中心", "供货信用限额", "欠款工资外溢"],
        "supplemental_groups": ["SUP-ENTERPRISE-ARREARS-CLEARING-OFFSET", "SUP-GOSBANK-CASH-CREDIT", "SUP-STATE-ACCEPTANCE-SOFT-BUDGET", "SUP-WAGE-TARIFF-NORM-BONUS-LABOR-BOOK"],
        "edge_seed": ("财政压力", "企业执行力", "企业欠款-相互抵消-工资外溢传导", -0.42, 2),
        "conservation_scope": "企业结算、供货信用、工资基金、国家银行清算、预算补贴和合同仲裁不得重复占用同一企业结算账本",
    },
    {
        "mechanism_id": "MECHX-TOLKACH-SUPPLY-EXPEDITER-PLAN-OFF",
        "title": "采购特派员、计划外采购、区党委电话协调和短缺优先绕行机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["采购特派员网络", "计划外采购出差", "区党委电话协调", "仓库私下协议", "礼品交换信号", "短缺优先绕行"],
        "supplemental_groups": ["SUP-TOLKACH-SUPPLY-EXPEDITER-PLAN-OFF", "SUP-SECOND-ECONOMY", "SUP-WHOLESALE-TRADE-SUPPLY-BASE-CONTRACT", "SUP-PARTY-DISCIPLINE-CORRUPTION"],
        "edge_seed": ("供应稳定", "机关执行率", "采购特派员-计划外采购-短缺绕行传导", 0.33, 1),
        "conservation_scope": "采购员时间、仓库库存、区党委协调、礼品交换、批发配货和党纪审计不得重复占用同一非正式采购账本",
    },
    {
        "mechanism_id": "MECHX-HOUSEHOLD-TELEPHONE-INSTALLATION-SUBSCRIBER-LINE",
        "title": "家庭电话装机、用户线短缺、住宅布线和维修回访机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["家庭电话装机队列", "用户线短缺", "住宅布线队", "干部优先电话", "公用电话亭", "维修回访积压"],
        "supplemental_groups": ["SUP-HOUSEHOLD-TELEPHONE-INSTALLATION-SUBSCRIBER-LINE", "SUP-TELEPHONE-TELEX-POSTAL-SWITCHBOARD", "SUP-MUNICIPAL-UTILITY-SERVICE", "SUP-ELITE-DISTRIBUTION"],
        "edge_seed": ("机关执行率", "群众支持", "家庭电话装机-用户线-维修回访传导", 0.34, 2),
        "conservation_scope": "用户线、交换机端口、住宅布线、干部优先电话、公用电话亭和维修班组不得重复占用同一家庭通信账本",
    },
    {
        "mechanism_id": "MECHX-PRIMARY-PARTY-MEETING-CRITICISM-DISCIPLINE",
        "title": "基层党小组会、批评与自我批评、党内处分和党员评议机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["基层党小组会纪要", "批评与自我批评", "党内处分案件", "民主集中制到会", "党费欠缴", "党员评议信号"],
        "supplemental_groups": ["SUP-PRIMARY-PARTY-MEETING-CRITICISM-DISCIPLINE", "SUP-GRASSROOTS-PARTY-KOMSOMOL-RECRUITMENT", "SUP-PARTY-DISCIPLINE-CORRUPTION", "SUP-CPSU-PROPERTY-DUES-APPARATUS-BUDGET"],
        "edge_seed": ("群众支持", "全党团结", "基层党小组-批评自我批评-党员评议传导", 0.39, 1),
        "conservation_scope": "基层党务时间、党费账本、处分案卷、党员评议、共青团推荐和地方服务承接不得重复占用同一基层组织生活账本",
    },
    {
        "mechanism_id": "MECHX-CADRE-DOSSIER-TRANSFER-ATTESTATION-ARCHIVE",
        "title": "干部档案、干部调动、借调下派、未入名册干部自然流动和住房转接机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["干部个人档案", "干部调动调令", "借调下派", "异地任职", "未入党务组织子标签名册干部自然流动", "自然晋升候选", "任前考察鉴定", "家属住房转接"],
        "supplemental_groups": ["SUP-CADRE-DOSSIER-ATTESTATION-ARCHIVE-CHECK", "SUP-CADRE-TRANSFER-SECONDMENT-ROTATION-HOUSING", "SUP-CADRE-NOMENKLATURA-SUCCESSION", "SUP-HOUSING-CONSTRUCTION-MATERIAL"],
        "edge_seed": ("总书记权威", "机关执行率", "干部档案调动-考察鉴定-住房转接传导", 0.41, 2),
        "conservation_scope": "干部档案、党务组织子标签干部名册、未入名册自然流动池、组织部调令、任前谈话、借调名额、家属随迁和住房指标不得重复占用同一干部调动账本",
    },
    {
        "mechanism_id": "MECHX-OFFICER-ACADEMY-PROMOTION-PENSION-RESERVE",
        "title": "军校名额、军官晋升委员会、退役金计算和预备役复训机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["军校名额", "军官晋升委员会", "军衔资历", "退役金计算", "预备役复训", "军官家庭身份"],
        "supplemental_groups": ["SUP-OFFICER-ACADEMY-PROMOTION-PENSION-RESERVE", "SUP-MILITARY-POLITICAL-DEPARTMENT-OATH-OFFICER-COUNCIL", "SUP-DEMOBILIZATION-VETERAN-HOUSING", "SUP-MILITARY-TRAINING-LOGISTICS-ACCIDENT"],
        "edge_seed": ("军队服从", "财政压力", "军校晋升-退役金-预备役复训传导", -0.37, 3),
        "conservation_scope": "军校名额、晋升委员会时间、军官退役金、预备役训练、军官住房和军费不得重复占用同一军官职业账本",
    },
    {
        "mechanism_id": "MECHX-ADULT-EVENING-CORRESPONDENCE-EDUCATION",
        "title": "成人夜校、函授学院、工人大学和企业学习假机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["成人夜校招生", "函授学院名额", "工人大学路径", "扫盲补课", "企业学习假", "文凭晋升预期"],
        "supplemental_groups": ["SUP-ADULT-EVENING-CORRESPONDENCE-EDUCATION", "SUP-VOCATIONAL-RETRAINING-LABOR-REALLOCATION", "SUP-HIGHER-ED-YOUTH-ASSIGNMENT", "SUP-PARTY-SCHOOL-THEORY-CURRICULUM"],
        "edge_seed": ("群众支持", "企业执行力", "成人夜校-函授文凭-企业学习假传导", 0.36, 3),
        "conservation_scope": "夜校教师、函授名额、企业学习假、岗位晋升、党校课程和职业再培训不得重复占用同一成人教育账本",
    },
    {
        "mechanism_id": "MECHX-RURAL-CREDIT-SAVINGS-LOAN-COOP",
        "title": "农村储蓄所、集体农庄信贷、私人小块地贷款和合作社账簿机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["农村储蓄所能力", "集体农庄信贷", "私人小块地贷款", "牲畜购置信用", "还款拖欠", "合作社账簿"],
        "supplemental_groups": ["SUP-RURAL-CREDIT-SAVINGS-LOAN-COOP", "SUP-POSTAL-SAVINGS-STATE-BOND-LOTTERY", "SUP-PRIVATE-PLOT-AGRO-INPUTS", "SUP-GOSBANK-CASH-CREDIT"],
        "edge_seed": ("财政压力", "供应稳定", "农村信贷-私人小块地-还款拖欠传导", -0.35, 3),
        "conservation_scope": "农村储蓄、农庄信贷、私人小块地贷款、牲畜信用、合作社账簿和国家银行额度不得重复占用同一农村金融账本",
    },
    {
        "mechanism_id": "MECHX-UTILITY-METER-READING-ARREARS-TARIFF",
        "title": "水电热抄表、住户欠费、计量误差和地方补贴机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["水电热抄表路线", "住户欠费", "计量误差争议", "分户账单", "断供威胁", "地方补贴诉求"],
        "supplemental_groups": ["SUP-UTILITY-METER-READING-ARREARS-TARIFF", "SUP-UTILITY-MAINTENANCE-DISPATCH-HEAT-WATER-POWER", "SUP-LOCAL-SOVIET-COMMUNAL-BUDGET-PETITION", "SUP-LOCAL-FISCAL"],
        "edge_seed": ("财政压力", "群众支持", "水电热抄表-住户欠费-地方补贴传导", -0.34, 1),
        "conservation_scope": "抄表员时间、住户欠费、地方补贴、维修调度、断供决策和公用事业预算不得重复占用同一公用收费账本",
    },
    {
        "mechanism_id": "MECHX-SICK-LEAVE-VTEK-DISABILITY-ABSENTEEISM",
        "title": "病假证明、医疗劳动专家委员会、临时伤残津贴和企业出勤核验机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["病假证明队列", "医疗劳动专家委员会", "临时伤残津贴", "企业出勤核验", "假病假疑点", "工会病假申诉"],
        "supplemental_groups": ["SUP-SICK-LEAVE-VTEK-TEMPORARY-DISABILITY", "SUP-HEALTH-WELFARE", "SUP-WAGE-TARIFF-NORM-BONUS-LABOR-BOOK", "SUP-DISABILITY-PROSTHETIC-INVALID-LABOR-ACCESS"],
        "edge_seed": ("群众支持", "企业执行力", "病假证明-临时伤残-出勤核验传导", 0.32, 1),
        "conservation_scope": "门诊医生时间、临时伤残津贴、企业出勤核验、工会申诉、工资基金和残障评定不得重复占用同一劳动健康账本",
    },
    {
        "mechanism_id": "MECHX-POSTAL-PARCEL-REGISTERED-MONEY-ORDER",
        "title": "挂号信、邮政包裹、汇兑单和丢失赔偿机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["挂号信回执", "邮政包裹队列", "汇兑单", "农村邮局窗口", "丢失赔偿", "通信检查延迟"],
        "supplemental_groups": ["SUP-POSTAL-PARCEL-REGISTERED-MONEY-ORDER", "SUP-TELEPHONE-TELEX-POSTAL-SWITCHBOARD", "SUP-POSTAL-SAVINGS-STATE-BOND-LOTTERY", "SUP-RETAIL-RATIONING-CONSUMER"],
        "edge_seed": ("机关执行率", "群众支持", "挂号包裹-邮政汇兑-丢失复查传导", 0.33, 1),
        "conservation_scope": "邮政窗口、包裹仓位、汇兑现金、检查延迟、赔偿基金和农村投递线路不得重复占用同一邮政服务账本",
    },
    {
        "mechanism_id": "MECHX-PEOPLES-CONTROL-COMMITTEE-INSPECTION-RAID",
        "title": "人民监督委员会、群众检查员、商店突查和企业整改建议机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["人民监督委员会案件", "群众检查员名册", "商店突查", "企业整改建议", "处分移送", "地方报复风险"],
        "supplemental_groups": ["SUP-PEOPLES-CONTROL-COMMITTEE-INSPECTION-RAID", "SUP-COMPLAINT-PROCURACY-ARBITRATION", "SUP-PRICE-INSPECTION-RETAIL-TAG-RATION-AUDIT", "SUP-PARTY-DISCIPLINE-CORRUPTION"],
        "edge_seed": ("公开性压力", "机关执行率", "人民监督-群众检查-整改建议传导", 0.36, 1),
        "conservation_scope": "人民监督案件、群众检查员、价格检查、检察复查、党纪处分和地方报复防护不得重复占用同一监督纠错账本",
    },
    {
        "mechanism_id": "MECHX-ARCHIVE-READING-ROOM-DECLASSIFICATION",
        "title": "档案阅览室、阅档许可、解密申请和家属平反请求机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["档案阅览室名额", "阅档许可", "解密申请", "个人案卷复制", "安全机关转介", "家属平反请求"],
        "supplemental_groups": ["SUP-ARCHIVE-READING-ROOM-DECLASSIFICATION-REQUEST", "SUP-HISTORY-MEMORY", "SUP-ARCHIVE-REHABILITATION-PARTY-HISTORY-COMMISSION", "SUP-DISSIDENT-PSYCHIATRY-EMIGRATION-RIGHTS"],
        "edge_seed": ("公开性压力", "全党团结", "阅档许可-档案解密-平反家属传导", 0.35, 2),
        "conservation_scope": "档案阅览名额、解密审查、个人案卷复制、安全机关转介、党史委员会和家属来信不得重复占用同一历史档案账本",
    },
    {
        "mechanism_id": "MECHX-ENTERPRISE-DORMITORY-HOSTEL-BED-ROTATION",
        "title": "企业宿舍、床位轮换、青年工人入住和卫生巡查机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["企业宿舍床位", "宿舍管理员班次", "床位轮换名单", "青年工人入住", "宿舍卫生巡查", "家属探访限制"],
        "supplemental_groups": ["SUP-ENTERPRISE-DORMITORY-HOSTEL-BED-ROTATION", "SUP-INDUSTRIAL-SITING-MONOTOWN-MIGRATION-REPUBLIC-QUOTA", "SUP-HOUSING-CONSTRUCTION-MATERIAL", "SUP-WAGE-TARIFF-NORM-BONUS-LABOR-BOOK"],
        "edge_seed": ("供应稳定", "企业执行力", "企业宿舍-床位轮换-青年劳动力传导", 0.34, 2),
        "conservation_scope": "宿舍床位、青年劳动力、住房材料、企业福利、工资留人和卫生巡查不得重复占用同一企业生活承接账本",
    },
    {
        "mechanism_id": "MECHX-VETERINARY-PHARMACY-VACCINE-RURAL-SUPPLY",
        "title": "兽医药房、牲畜疫苗冷箱、消毒药械和巡回兽医路线机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["兽医药房库存", "牲畜疫苗冷箱", "消毒药械", "饲料添加剂", "巡回兽医路线", "药品倒流信号"],
        "supplemental_groups": ["SUP-VETERINARY-PHARMACY-VACCINE-RURAL-SUPPLY", "SUP-VETERINARY-LIVESTOCK-MEAT-EPIZOOTIC", "SUP-SANEPID-VACCINATION-DISEASE-SURVEILLANCE", "SUP-RURAL-CREDIT-SAVINGS-LOAN-COOP"],
        "edge_seed": ("供应稳定", "群众支持", "兽医药械-疫苗冷箱-牲畜防疫传导", 0.35, 2),
        "conservation_scope": "兽医药品、疫苗冷箱、消毒药械、巡回路线、牲畜信用和防疫站冷链不得重复占用同一农村防疫账本",
    },
    {
        "mechanism_id": "MECHX-STATISTICAL-FORM-DEADLINE-REPORTING-BURDEN",
        "title": "统计表报、催报期限、企业统计员和抽查复核机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["统计表报期限", "催报电报", "企业统计员负荷", "修正电报通知", "抽查复核", "报表负担信号"],
        "supplemental_groups": ["SUP-STATISTICAL-FORM-DEADLINE-REPORTING-BURDEN", "SUP-PLAN-REPORT-PRIPISKI-BONUS-AUDIT", "SUP-CENSUS-MIGRATION-LABOR-BALANCE-STATISTICS", "SUP-GOSPLAN-CONTROL-FIGURES-BALANCE-REVISION"],
        "edge_seed": ("机关执行率", "企业执行力", "统计表报-期限催报-报表负担传导", 0.37, 1),
        "conservation_scope": "企业统计员时间、修正电报、抽查复核、计划报表、人口表报和计委控制数字不得重复占用同一统计承接账本",
    },
    {
        "mechanism_id": "MECHX-HOUSING-EXCHANGE-PROPISKA-SWAP-BUREAU",
        "title": "住房互换局、连环换房、户籍迁移和离婚分房机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["住房互换局案件", "连环换房", "户籍迁移章", "离婚分房", "非正式补价信号", "住房委员会复核"],
        "supplemental_groups": ["SUP-HOUSING-EXCHANGE-PROPISKA-SWAP-BUREAU", "SUP-HOUSING-CONSTRUCTION-MATERIAL", "SUP-PROPISKA", "SUP-ZAGS-NOTARY-CIVIL-REGISTRY-HOUSING"],
        "edge_seed": ("供应稳定", "群众支持", "住房互换-户籍迁移-家庭分户传导", 0.35, 2),
        "conservation_scope": "住房面积、户籍迁移章、住房互换名额、离婚分房、公证材料和地方住房委员会时间不得重复占用同一住房流动账本",
    },
    {
        "mechanism_id": "MECHX-INTERNAL-PASSPORT-ADDRESS-HOTEL-REGISTRATION",
        "title": "内部护照补发、地址局证明、旅馆登记和临时居住章机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["内部护照补发", "地址局证明", "旅馆登记簿", "临时居住章", "民警护照罚款", "证件遗失队列"],
        "supplemental_groups": ["SUP-INTERNAL-PASSPORT-ADDRESS-HOTEL-REGISTRATION", "SUP-PROPISKA", "SUP-CENSUS-MIGRATION-LABOR-BALANCE-STATISTICS", "SUP-MVD-ECONOMIC-CRIME-PUBLIC-ORDER"],
        "edge_seed": ("机关执行率", "群众支持", "内部护照-地址局-旅馆登记传导", 0.34, 1),
        "conservation_scope": "护照办公室窗口、地址局证明、旅馆登记、民警检查、人口统计和临时居住资格不得重复占用同一身份登记账本",
    },
    {
        "mechanism_id": "MECHX-LABOR-DISPUTE-COMMISSION-DISMISSAL-BOOK",
        "title": "劳动争议委员会、劳动手册辞退条款、复职令和工会法律援助机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["劳动争议委员会案件", "劳动手册辞退条款", "复职令", "工会法律援助", "旷工处分", "离职补偿计算"],
        "supplemental_groups": ["SUP-LABOR-DISPUTE-COMMISSION-DISMISSAL-BOOK", "SUP-WAGE-TARIFF-NORM-BONUS-LABOR-BOOK", "SUP-LABOR-UNION-COLLECTIVE", "SUP-ADMINISTRATIVE-LAW-COURT-ENFORCEMENT"],
        "edge_seed": ("企业执行力", "群众支持", "劳动争议-辞退条款-工会法律援助传导", 0.34, 2),
        "conservation_scope": "劳动争议委员时间、工会法律援助、劳动手册记录、复职岗位、离职补偿和法院案卷不得重复占用同一劳动争议账本",
    },
    {
        "mechanism_id": "MECHX-COMRADE-COURT-PUBLIC-CENSURE-WORKPLACE",
        "title": "同志审判会、公开谴责、劳动集体会议和轻微违法调解机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["同志审判会", "公开谴责决议", "劳动集体会议", "轻微违法转介", "家庭纠纷调解", "民警回访记录"],
        "supplemental_groups": ["SUP-COMRADE-COURT-PUBLIC-CENSURE-WORKPLACE", "SUP-NEIGHBORHOOD-DRUZHINA-JUVENILE-MILITIA", "SUP-LEGAL-ORDER", "SUP-GRASSROOTS-PARTY-KOMSOMOL-RECRUITMENT"],
        "edge_seed": ("机关执行率", "危机热度", "同志审判会-公开谴责-轻微违法调解传导", -0.33, 1),
        "conservation_scope": "劳动集体会议、居民委员会时间、民警回访、轻微违法案卷、家庭调解和基层党团组织不得重复占用同一基层纪律账本",
    },
    {
        "mechanism_id": "MECHX-DOSAAF-PRECONSCRIPTION-DRIVING-RADIO-SHOOTING",
        "title": "DOSAAF驾驶学校、射击场、跳伞俱乐部和预征技能证书机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["DOSAAF驾驶学校名额", "射击场训练", "跳伞俱乐部名额", "预征技能证书", "青年无线电课程", "兵役机关推荐"],
        "supplemental_groups": ["SUP-DOSAAF-PRECONSCRIPTION-DRIVING-RADIO-SHOOTING", "SUP-CONSCRIPTION-DRAFT-EVASION-RESERVE-MEDICAL", "SUP-TV-RADIO-ANTENNA-REPAIR-AMATEUR-CLUB", "SUP-HIGHER-ED-YOUTH-ASSIGNMENT"],
        "edge_seed": ("军队服从", "群众支持", "DOSAAF预征训-驾驶射击无线电传导", 0.34, 3),
        "conservation_scope": "DOSAAF教练、训练场地、燃油弹药、无线电器材、兵役推荐和青年学习时间不得重复占用同一预征技能账本",
    },
    {
        "mechanism_id": "MECHX-CONSUMER-COMPLAINT-BOOK-RETURN-WARRANTY",
        "title": "消费者意见簿、商店主任答复、退换货队列和保修券索赔机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["消费者意见簿", "商店主任书面答复", "退换货队列", "保修券索赔", "商检跟进", "短缺替代方案"],
        "supplemental_groups": ["SUP-CONSUMER-COMPLAINT-BOOK-RETURN-WARRANTY", "SUP-CONSUMER-GOODS-QUALITY-WARRANTY-TRADE-INSPECTION", "SUP-RETAIL-RATIONING-CONSUMER", "SUP-PRICE-INSPECTION-RETAIL-TAG-RATION-AUDIT"],
        "edge_seed": ("公开性压力", "群众支持", "意见簿-退换货-商检复查传导", 0.35, 1),
        "conservation_scope": "意见簿答复、退换货库存、保修券、商检抽查、价格检查和短缺替代商品不得重复占用同一消费者纠纷账本",
    },
    {
        "mechanism_id": "MECHX-SOCIALIST-COMPETITION-HONOR-BOARD-WALL-NEWSPAPER",
        "title": "社会主义竞赛承诺、荣誉榜、工厂墙报和超额定额压力机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["社会主义竞赛承诺", "班组积分榜", "荣誉榜提名", "工厂墙报", "讽刺海报批评", "超额定额压力"],
        "supplemental_groups": ["SUP-SOCIALIST-COMPETITION-HONOR-BOARD-WALL-NEWSPAPER", "SUP-ENTERPRISE-PARTY-CELL-MANAGEMENT-BOUNDARY", "SUP-WAGE-TARIFF-NORM-BONUS-LABOR-BOOK", "SUP-PALACE-CULTURE-RED-CORNER-LECTURE-AMATEUR"],
        "edge_seed": ("全党团结", "企业执行力", "社会主义竞赛-荣誉榜-墙报批评传导", 0.36, 1),
        "conservation_scope": "竞赛奖金、班组积分、墙报版面、企业党组织时间、劳动定额和文化宣传资源不得重复占用同一企业动员账本",
    },
    {
        "mechanism_id": "MECHX-WIRED-RADIO-LOUDSPEAKER-VILLAGE-ANNOUNCEMENT",
        "title": "有线广播节点、村庄喇叭、地方录音和谣言反制广播机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["有线广播节点维修", "村庄喇叭排播", "地方编辑录音", "应急公告线路", "广播费欠缴", "谣言反制广播"],
        "supplemental_groups": ["SUP-WIRED-RADIO-LOUDSPEAKER-VILLAGE-ANNOUNCEMENT", "SUP-TV-BROADCAST-EDITORIAL-RELAY-AUDIENCE", "SUP-MEDIA-RUMOR-CREDIBILITY", "SUP-LOCAL-SOVIET-COMMUNAL-BUDGET-PETITION"],
        "edge_seed": ("公开性压力", "群众支持", "有线广播-村喇叭-地方公告传导", 0.34, 1),
        "conservation_scope": "有线广播线路、村庄喇叭、地方编辑时间、应急公告、广播费和事实核验资源不得重复占用同一基层广播账本",
    },
    {
        "mechanism_id": "MECHX-KOMANDIROVKA-TRAVEL-ORDER-PERDIEM-HOTEL",
        "title": "公务出差令、差旅介绍信、旅费日补和报销审查机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["公务出差令", "差旅介绍信", "旅费日补", "旅馆名额", "返程票据", "报销审查"],
        "supplemental_groups": ["SUP-KOMANDIROVKA-TRAVEL-ORDER-PERDIEM-HOTEL", "SUP-PASSENGER-RAIL-TICKET-HOLIDAY-MOBILITY", "SUP-INTERNAL-PASSPORT-ADDRESS-HOTEL-REGISTRATION", "SUP-LOCAL-FISCAL"],
        "edge_seed": ("机关执行率", "财政压力", "公务出差-旅馆票据-报销审查传导", -0.33, 1),
        "conservation_scope": "出差名额、铁路票、旅馆床位、日补经费、介绍信和报销审查时间不得重复占用同一公务差旅账本",
    },
    {
        "mechanism_id": "MECHX-CASH-ADVANCE-EXPENSE-REPORT-AUDIT",
        "title": "出纳备用金、预支款、报销单和审计扣款机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["出纳备用金", "预支款", "报销单", "发票缺口", "审计扣款", "部门经费冻结"],
        "supplemental_groups": ["SUP-CASH-ADVANCE-EXPENSE-REPORT-AUDIT", "SUP-GOSBANK-CASH-CREDIT", "SUP-TAX-BUDGET-REVENUE-SHARING", "SUP-PEOPLES-CONTROL-COMMITTEE-INSPECTION-RAID"],
        "edge_seed": ("财政压力", "机关执行率", "备用金预支-报销审计-经费冻结传导", -0.34, 1),
        "conservation_scope": "出纳现金、预支款、报销票据、审计扣款、部门预算和国家银行现金额度不得重复占用同一机关现金账本",
    },
    {
        "mechanism_id": "MECHX-MATERIAL-GATE-PASS-GUARD-WAREHOUSE",
        "title": "材料出门证、厂门卫、仓库领料单和保卫科复核机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["材料出门证", "厂门卫检查", "仓库领料单", "车皮装卸票", "社会主义财产盗窃信号", "保卫科复核"],
        "supplemental_groups": ["SUP-MATERIAL-GATE-PASS-GUARD-WAREHOUSE", "SUP-WAREHOUSE-INVENTORY-WEIGHING-SHRINKAGE-AUDIT", "SUP-MVD-ECONOMIC-CRIME-PUBLIC-ORDER", "SUP-MATERIAL-BALANCE-GOSSNAB-NOMENCLATURE"],
        "edge_seed": ("机关执行率", "供应稳定", "出门证门卫-仓库领料-财产盗窃复核传导", 0.36, 1),
        "conservation_scope": "仓库材料、出门证、门卫时间、保卫科复核、车皮装卸票和内务部案卷不得重复占用同一物资保卫账本",
    },
    {
        "mechanism_id": "MECHX-TYPING-POOL-STENO-CARBON-COPY-FILE",
        "title": "机关打字室、速记员、复写纸和案卷装订机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["机关打字室队列", "速记员派单", "复写纸短缺", "文件编号", "清样校对", "案卷装订积压"],
        "supplemental_groups": ["SUP-TYPING-POOL-STENO-CARBON-COPY-FILE", "SUP-POLICY-IMPACT-LEGAL-FISCAL-CONCURRENCE", "SUP-TELEPHONE-TELEX-POSTAL-SWITCHBOARD", "SUP-STATISTICAL-FORM-DEADLINE-REPORTING-BURDEN"],
        "edge_seed": ("机关执行率", "总书记权威", "打字速记-复写纸-文件编号传导", 0.35, 1),
        "conservation_scope": "打字员时间、速记员、复写纸、文件编号、清样校对和案卷装订不得重复占用同一办文文书账本",
    },
    {
        "mechanism_id": "MECHX-TRANSLATION-INTERPRETER-FOREIGN-CABLE",
        "title": "翻译处、口译排班、外文电报和合同术语误译机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["翻译处队列", "口译员排班", "外文电报", "合同术语误译", "外交照会校核", "外语干部培训"],
        "supplemental_groups": ["SUP-TRANSLATION-INTERPRETER-FOREIGN-CABLE", "SUP-FOREIGN-TRADE-CONTRACT-MISSION-QUALITY-ARBITRATION", "SUP-UN-DIPLOMACY-HUMAN-RIGHTS-DISARMAMENT", "SUP-VNESHECONOMBANK-FOREX-SETTLEMENT-IMPORT-LICENSE"],
        "edge_seed": ("国际环境", "机关执行率", "翻译口译-外文电报-合同术语校核传导", 0.35, 2),
        "conservation_scope": "翻译员、口译排班、外文电报、合同术语校核、外交照会和外语干部培训不得重复占用同一对外文书账本",
    },
    {
        "mechanism_id": "MECHX-AUTHOR-CONTRACT-ROYALTY-PRINT-RUN",
        "title": "作者合同、稿酬支付、印数核定和出版社纸张限额机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["作者合同登记", "稿酬支付", "印数核定", "编辑退稿", "版权出境授权", "出版社纸张限额"],
        "supplemental_groups": ["SUP-AUTHOR-CONTRACT-ROYALTY-PRINT-RUN", "SUP-CREATIVE-UNION-CENSORSHIP-SAMIZDAT", "SUP-NEWSPRINT-PUBLISHING-PRINTING-DISTRIBUTION", "SUP-CPSU-PROPERTY-DUES-APPARATUS-BUDGET"],
        "edge_seed": ("公开性压力", "财政压力", "作者合同-稿酬印数-纸张限额传导", 0.34, 2),
        "conservation_scope": "稿酬预算、印数纸张、编辑审读、版权授权、出版社账户和党报出版社资源不得重复占用同一文化出版账本",
    },
    {
        "mechanism_id": "MECHX-KOLKHOZ-MACHINE-REPAIR-HARVEST-DEADLINE",
        "title": "集体农庄农机抢修、拖拉机备件、收割期限和燃油票机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["农机抢修名额", "拖拉机备件申请", "收割期限窗口", "农机燃油票", "机务队调度", "雨季作物损失"],
        "supplemental_groups": ["SUP-KOLKHOZ-MACHINE-REPAIR-HARVEST-DEADLINE", "SUP-PRIVATE-PLOT-AGRO-INPUTS", "SUP-GRAIN-PROCUREMENT-ELEVATOR-STORAGE-LOSS", "SUP-ROAD-BRIDGE-MAINTENANCE-LOCAL-FUND"],
        "edge_seed": ("供应稳定", "财政压力", "农机抢修-收割期限-雨季损失传导", -0.38, 2),
        "conservation_scope": "拖拉机备件、燃油票、机务队时间、道路通行、粮食采购和雨季损失补偿不得重复占用同一农业机械账本",
    },
    {
        "mechanism_id": "MECHX-ALIMONY-WAGE-DEDUCTION-BAILIFF-FAMILY",
        "title": "抚养费扣划、工资代扣、判决执行员和单位会计协办机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["抚养费扣划", "工资代扣令", "判决执行员家庭案件", "家庭来信", "离婚子女登记", "单位会计协办"],
        "supplemental_groups": ["SUP-ALIMONY-WAGE-DEDUCTION-BAILIFF-FAMILY", "SUP-ZAGS-NOTARY-CIVIL-REGISTRY-HOUSING", "SUP-LEGAL-CONSULTATION-ADVOCACY-COURT-EXECUTION", "SUP-WAGE-TARIFF-NORM-BONUS-LABOR-BOOK"],
        "edge_seed": ("机关执行率", "群众支持", "抚养费扣划-判决执行-单位会计传导", 0.33, 2),
        "conservation_scope": "工资代扣、判决执行员能力、单位会计时间、离婚子女登记、家庭来信和劳动工资账本不得重复占用同一家庭执行账本",
    },
    {
        "mechanism_id": "MECHX-PARTY-CANDIDATE-MEMBER-RECOMMENDATION-CARD",
        "title": "候补党员考察、推荐人审查、党证和党费稽核机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["候补党员考察", "推荐人审查", "党证发放", "党费稽核", "退党申诉", "区委发展名额"],
        "supplemental_groups": ["SUP-PARTY-CANDIDATE-MEMBER-RECOMMENDATION-CARD", "SUP-GRASSROOTS-PARTY-KOMSOMOL-RECRUITMENT", "SUP-PRIMARY-PARTY-MEETING-CRITICISM-DISCIPLINE", "SUP-CADRE-DOSSIER-ATTESTATION-ARCHIVE-CHECK"],
        "edge_seed": ("全党团结", "机关执行率", "候补党员-推荐人-党证党费传导", 0.36, 2),
        "conservation_scope": "候补名额、推荐人信誉、支部会议时间、党证材料、党费台账和干部档案不得重复占用同一基层组织账本",
    },
    {
        "mechanism_id": "MECHX-INSTITUTION-SEAL-ARCHIVE-ASSET-LEGAL-SUCCESSION",
        "title": "机构印章交接、法律继承、编制转隶和预算账户重开机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["机构印章交接", "法律继承令", "编制转隶", "资产负债拆分", "档案移交", "预算账户重开"],
        "supplemental_groups": ["SUP-INSTITUTION-SEAL-ARCHIVE-ASSET-LEGAL-SUCCESSION", "SUP-MINISTRY-CORPORATION-SPLIT-REGULATORY", "SUP-CPSU-PROPERTY-DUES-APPARATUS-BUDGET", "SUP-POLICY-IMPACT-LEGAL-FISCAL-CONCURRENCE"],
        "edge_seed": ("机关执行率", "财政压力", "机构印章-账册移交-预算重开传导", -0.35, 1),
        "conservation_scope": "印章权限、法人继承、编制岗位、资产账册、档案案卷和预算账户不得重复占用同一机构重组账本",
    },
    {
        "mechanism_id": "MECHX-SUPREME-SOVIET-ROLLCALL-QUORUM-AMENDMENT",
        "title": "最高苏维埃点名表决、法定人数和修正案文本合并机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["点名表决", "法定人数核验", "修正案文本合并", "代表资格复核", "委员会结论", "主席团公布"],
        "supplemental_groups": ["SUP-SUPREME-SOVIET-ROLLCALL-QUORUM-AMENDMENT", "SUP-SUPREME-SOVIET-COMMITTEE-LEGISLATIVE-QUEUE", "SUP-CONGRESS-ELECTION-SOVIET-DEPUTY", "SUP-CONSTITUTION-ARTICLE6-AMENDMENT-COMMISSION"],
        "edge_seed": ("公开性压力", "总书记权威", "点名表决-修正文本-主席团公布传导", -0.34, 1),
        "conservation_scope": "会议时间、代表资格、点名表决记录、修正案文本、委员会结论和主席团公布程序不得重复占用同一立法议程账本",
    },
    {
        "mechanism_id": "MECHX-CUSTOMS-CARGO-ORIGIN-QUARANTINE-CLEARANCE",
        "title": "海关货物申报、原产地证明、过境舱单和边境检疫机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["海关货物申报", "原产地证明", "过境舱单", "边境兽医检疫", "保税仓位", "关税减免复核"],
        "supplemental_groups": ["SUP-CUSTOMS-CARGO-ORIGIN-QUARANTINE-CLEARANCE", "SUP-CUSTOMS-BORDER-TRADE-SMUGGLING", "SUP-FOREIGN-TRADE-CONTRACT-MISSION-QUALITY-ARBITRATION", "SUP-PORT-MARITIME-SHIPPING-STEVEDORE-CONTAINER"],
        "edge_seed": ("国际环境", "供应稳定", "海关申报-原产地-检疫放行传导", 0.35, 2),
        "conservation_scope": "海关查验能力、原产地证明、过境舱单、保税仓位、检疫人员和港口装卸资源不得重复占用同一口岸通关账本",
    },
    {
        "mechanism_id": "MECHX-RESEARCH-PILOT-BATCH-MINISTRY-ADOPTION",
        "title": "科研中试批、部委采用令、院所企业合同和量产放行机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["科研中试批", "部委采用令", "院所企业合同", "专利实施奖金", "计量国家试验", "量产放行"],
        "supplemental_groups": ["SUP-RESEARCH-PILOT-BATCH-MINISTRY-ADOPTION", "SUP-RATIONALIZER-INVENTOR-CERTIFICATE-PATENT-ROYALTY", "SUP-LAB-INSTRUMENT-REAGENT-PILOT-BASE", "SUP-MACHINE-TOOL-CNC-METROLOGY-AUTOMATION"],
        "edge_seed": ("企业执行力", "供应稳定", "科研中试-部委采用-量产放行传导", 0.37, 3),
        "conservation_scope": "中试设备、科研人员时间、企业试制线、专利奖金、计量试验和进口仪器不得重复占用同一科技转产账本",
    },
    {
        "mechanism_id": "MECHX-UNIVERSITY-ASSIGNMENT-MILITARY-CHAIR-DORM",
        "title": "大学毕业分配、军事教研室、宿舍名额和意识形态考试机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["大学毕业分配", "军事教研室训练", "宿舍名额", "共青团学生推荐", "意识形态考试", "返乡服务义务"],
        "supplemental_groups": ["SUP-UNIVERSITY-ASSIGNMENT-MILITARY-CHAIR-DORM", "SUP-UNIVERSITY-PARTY-COMMITTEE-MARXISM-CHAIR-STUDENT-CLUB", "SUP-HIGHER-ED-YOUTH-ASSIGNMENT", "SUP-DOSAAF-PRECONSCRIPTION-DRIVING-RADIO-SHOOTING"],
        "edge_seed": ("全党团结", "群众支持", "大学分配-军事教研室-宿舍名额传导", 0.34, 3),
        "conservation_scope": "毕业分配名额、宿舍床位、军事教员、共青团推荐、意识形态考试时间和返乡岗位不得重复占用同一高校青年账本",
    },
    {
        "mechanism_id": "MECHX-MILITARY-RANGE-AMMUNITION-FUEL-AAR",
        "title": "部队靶场时段、弹药领用、野外油料和演训复盘机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["部队靶场时段", "弹药领用卡", "野外油料定额", "演训复盘", "事故安全委员会", "预备役运送"],
        "supplemental_groups": ["SUP-MILITARY-RANGE-AMMUNITION-FUEL-AAR", "SUP-MILITARY-TRAINING-LOGISTICS-ACCIDENT", "SUP-MILITARY-TRANSPORT-RAIL-MOBILIZATION-ECHELON", "SUP-OFFICER-ACADEMY-PROMOTION-PENSION-RESERVE"],
        "edge_seed": ("财政压力", "军队服从", "靶场弹药-油料定额-演训复盘传导", -0.36, 2),
        "conservation_scope": "弹药、油料、靶场时段、铁路军运、军官训练时间和事故善后预算不得重复占用同一演训后勤账本",
    },
    {
        "mechanism_id": "MECHX-TV-LIVE-BROADCAST-VIEWER-LETTER-RETRACTION",
        "title": "电视直播时段、观众来信、编辑事实核验和播出更正机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["电视直播时段", "观众来信分拣", "编辑事实核验", "地方转播延迟", "记者证风险", "播出更正"],
        "supplemental_groups": ["SUP-TV-LIVE-BROADCAST-VIEWER-LETTER-RETRACTION", "SUP-TV-BROADCAST-EDITORIAL-RELAY-AUDIENCE", "SUP-MEDIA-RUMOR-CREDIBILITY", "SUP-FOREIGN-BROADCAST-JAMMING-CORRESPONDENT-CULTURE"],
        "edge_seed": ("公开性压力", "群众支持", "电视直播-观众来信-播出更正传导", 0.35, 1),
        "conservation_scope": "直播时段、编辑核验、转播线路、记者证审查、观众来信处理和更正公告资源不得重复占用同一电视舆论账本",
    },
    {
        "mechanism_id": "MECHX-GOSPLAN-LIMIT-FONDY-SUPPLY-ORDER",
        "title": "国家计委限额证明、基金拨付簿和国家订货供应令机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["限额证明", "基金拨付簿", "国家订货供应令", "优先类别章", "部际调拨电报", "季度计划修正"],
        "supplemental_groups": ["SUP-GOSPLAN-LIMIT-FONDY-SUPPLY-ORDER", "SUP-GOSPLAN-CONTROL-FIGURES-BALANCE-REVISION", "SUP-MATERIAL-BALANCE-GOSSNAB-NOMENCLATURE", "SUP-ENTERPRISE-PROCUREMENT-CONTRACT-ARBITRATION"],
        "edge_seed": ("机关执行率", "供应稳定", "计划限额-基金拨付-供应令传导", 0.38, 2),
        "conservation_scope": "计划限额、基金拨付、供应令、物资目录、部际调拨电报和企业采购合同不得重复占用同一计划物资账本",
    },
    {
        "mechanism_id": "MECHX-LOCAL-SOVIET-ISPOLKOM-AGENDA-PETITION",
        "title": "地方苏维埃执行委员会、代表指示、来信承办和街区工单机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["执行委员会会议记录", "地方苏维埃议程", "代表指示登记", "来信承办卡", "市政预算修正", "街区工单销号"],
        "supplemental_groups": ["SUP-LOCAL-SOVIET-ISPOLKOM-AGENDA-PETITION", "SUP-LOCAL-SOVIET-COMMUNAL-BUDGET-PETITION", "SUP-COMPLAINT-PROCURACY-ARBITRATION", "SUP-MUNICIPAL-UTILITY-SERVICE"],
        "edge_seed": ("群众支持", "机关执行率", "地方执行委员会-代表指示-来信承办传导", 0.34, 1),
        "conservation_scope": "执行委员会会议时间、代表指示、来信承办卡、市政预算、街区维修工单和检察纠错资源不得重复占用同一地方政权账本",
    },
    {
        "mechanism_id": "MECHX-UTILITY-WINTER-READINESS-PASSPORT-FUEL",
        "title": "冬季准备护照、锅炉房检查、热网试压和燃料到货机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["冬季准备护照", "区锅炉房检查", "热网压力试验", "煤炭燃料到货", "抢修队名册", "居民供热投诉"],
        "supplemental_groups": ["SUP-UTILITY-WINTER-READINESS-PASSPORT-FUEL", "SUP-UTILITY-MAINTENANCE-DISPATCH-HEAT-WATER-POWER", "SUP-LOCAL-SOVIET-COMMUNAL-BUDGET-PETITION", "SUP-ENERGY"],
        "edge_seed": ("供应稳定", "群众支持", "冬季准备-热网试压-供热投诉传导", 0.35, 1),
        "conservation_scope": "锅炉备件、热网维修队、煤炭燃料、地方预算、抢修队时间和居民投诉处理不得重复占用同一冬季公用事业账本",
    },
    {
        "mechanism_id": "MECHX-SBERBANK-CASH-WAGE-BOND-LOTTERY",
        "title": "储蓄银行取款、工资现金兑现、国债认购和现金计划缺口机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["储蓄银行取款排队", "工资现金兑现日", "国债认购记录", "彩票配额", "家庭存款续存", "现金计划缺口"],
        "supplemental_groups": ["SUP-SBERBANK-CASH-WAGE-BOND-LOTTERY", "SUP-SBERBANK-HOUSEHOLD-SAVINGS-CONSUMER-CREDIT", "SUP-POSTAL-SAVINGS-STATE-BOND-LOTTERY", "SUP-GOSBANK-CASH-CREDIT"],
        "edge_seed": ("财政压力", "群众支持", "储蓄银行-工资现金-国债认购传导", -0.36, 1),
        "conservation_scope": "现金计划、工资兑现、居民存款、国债认购、彩票配额和国家银行现金额度不得重复占用同一居民金融账本",
    },
    {
        "mechanism_id": "MECHX-GOSSTRAKH-CLAIM-ADJUSTER-CROP-PROPERTY",
        "title": "国家保险理赔员、农作物灾损现场单和赔付队列机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["国家保险理赔员", "农作物灾损现场单", "财产损害清册", "保费收缴路线", "赔付队列", "道德风险复核"],
        "supplemental_groups": ["SUP-GOSSTRAKH-CLAIM-ADJUSTER-CROP-PROPERTY", "SUP-GOSSTRAKH-INSURANCE-CROP-PROPERTY-COMPENSATION", "SUP-PRIVATE-PLOT-AGRO-INPUTS", "SUP-EMERGENCY"],
        "edge_seed": ("财政压力", "群众支持", "国家保险-灾损现场单-赔付队列传导", -0.34, 2),
        "conservation_scope": "保险赔付预算、理赔员时间、灾损现场单、保费路线、地方应急补偿和道德风险复核不得重复占用同一保险赔付账本",
    },
    {
        "mechanism_id": "MECHX-TECHNICAL-SCHOOL-PRACTICUM-ENTERPRISE-MENTOR",
        "title": "中等技校实习分配、企业师傅、车间安全交底和就业承诺机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["技校实习分配", "企业师傅名额", "车间安全交底", "学生助学金", "就业承诺", "共青团劳动队报告"],
        "supplemental_groups": ["SUP-TECHNICAL-SCHOOL-PRACTICUM-ENTERPRISE-MENTOR", "SUP-VOCATIONAL-RETRAINING-LABOR-REALLOCATION", "SUP-HIGHER-ED-YOUTH-ASSIGNMENT", "SUP-MONOTOWN-ENTERPRISE-SOCIAL"],
        "edge_seed": ("企业执行力", "群众支持", "技校实习-企业师傅-就业承诺传导", 0.34, 3),
        "conservation_scope": "企业师傅时间、实习岗位、助学金、宿舍食堂、就业承诺和共青团劳动队不得重复占用同一技工培养账本",
    },
    {
        "mechanism_id": "MECHX-SANITARY-MARKET-FOOD-LAB-CERTIFICATE",
        "title": "集市卫生检查、食品化验合格证、兽医章和污染批次召回机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["集市卫生检查", "食品化验合格证", "肉乳兽医章", "食堂留样", "污染批次召回", "摊贩处罚"],
        "supplemental_groups": ["SUP-SANITARY-MARKET-FOOD-LAB-CERTIFICATE", "SUP-PUBLIC-CATERING-CANTEEN-HYGIENE-SUBSIDY", "SUP-CONSUMER-GOODS-QUALITY-WARRANTY-TRADE-INSPECTION", "SUP-VETERINARY-LIVESTOCK-MEAT-EPIZOOTIC"],
        "edge_seed": ("供应稳定", "群众支持", "卫生检查-食品化验-批次召回传导", 0.35, 1),
        "conservation_scope": "卫生检查员、食品实验室、兽医章、食堂留样、召回车辆和摊贩处罚程序不得重复占用同一食品安全账本",
    },
    {
        "mechanism_id": "MECHX-VEHICLE-INSPECTION-TRAFFIC-MILITIA-GARAGE",
        "title": "车辆技术年检、交通民警登记、驾驶员体检和车库许可证机制簇",
        "status": "auto_validated",
        "evidence_grade": "B",
        "domains": ["车辆技术年检", "交通民警登记", "驾驶员体检证明", "车库许可证队列", "备胎电瓶配给", "事故责任书"],
        "supplemental_groups": ["SUP-VEHICLE-INSPECTION-TRAFFIC-MILITIA-GARAGE", "SUP-TAXI-FUEL-STATION-AUTO-SERVICE-PRIVATE-CAR", "SUP-BICYCLE-MOTORCYCLE-SPAREPART-PERSONAL-MOBILITY", "SUP-MUNICIPAL-UTILITY-SERVICE"],
        "edge_seed": ("机关执行率", "群众支持", "车辆年检-交通登记-事故责任传导", 0.33, 1),
        "conservation_scope": "交警登记能力、车辆检测工位、驾驶员体检、车库许可证、备胎电瓶配给和事故案卷不得重复占用同一交通民警账本",
    },
]


COMMON_LOOP_BLUEPRINTS = [
    ("财政—物资—消费品—群众生活—政治压力回路", "财政压力", "危机热度", "财政挤压物资配置，短缺进入群众生活后回推政治压力", 0.72, 1),
    ("住房—人口流动—就业—青年—基层秩序回路", "供应稳定", "群众支持", "住房和就业承接影响青年秩序与基层组织信誉", 0.64, 2),
    ("军费—军队态度—财政挤出—社会稳定回路", "财政压力", "军队服从", "军费和复员安置同时影响财政与军队政治情绪", -0.66, 2),
    ("公开性—历史记忆—民族诉求—党内保守压力回路", "公开性压力", "保守派压力", "历史记忆公开触发民族诉求与保守派反弹", 0.70, 1),
    ("企业自主权—价格扭曲—短缺显性化—改革合法性回路", "企业执行力", "群众支持", "自主权扩大在价格扭曲下可能显性化短缺", 0.58, 2),
    ("党政分离—部门权力—干部怨气—执行折扣回路", "全党团结", "机关执行率", "权力边界改变通过干部网络影响执行折扣", -0.61, 1),
    ("共和国法权—财政留成—物资调拨—中央控制回路", "共和国离心风险", "供应稳定", "共和国留成诉求影响跨共和国物资调拨", -0.65, 2),
    ("科研开放—技术吸收—生产率—保密风险回路", "企业执行力", "国际环境", "科研开放提升吸收能力但增加保密审查压力", 0.52, 3),
    ("西方文化吸引—青年意识形态—媒体政策—保守派反弹回路", "公开性压力", "保守派压力", "文化接触既能输入知识也会刺激收紧要求", 0.60, 1),
    ("华约东欧—国际共运声望—军队疑虑—党内路线争论回路", "国际环境", "军队服从", "东欧与国际共运声望影响军队和党内路线判断", -0.57, 2),
    ("农业采购价—财政补贴—食品供应—城市稳定回路", "财政压力", "群众支持", "采购价与补贴通过食品供应影响城市稳定", 0.62, 2),
    ("统计真实性—短期风险显性化—长期决策质量回路", "公开性压力", "机关执行率", "统计真实性短期增压但改善长期决策质量", 0.55, 3),
    ("黑市—短缺缓冲—公平感下降—强力整顿回路", "供应稳定", "群众支持", "非正式供给缓冲短缺但损害公平感", -0.59, 1),
    ("特供体系—干部稳定—群众平等感受损回路", "全党团结", "群众支持", "关键人群保障与等级消费合法性冲突", -0.50, 2),
    ("灾害公开—官方可信度—国际压力—强力系统责任回路", "公开性压力", "国际环境", "事故公开影响国际压力和安全系统责任", -0.54, 1),
    ("价格改革—货币悬空—抢购—财政补贴回路", "财政压力", "供应稳定", "价格预期、货币悬空和补贴形成非线性循环", -0.67, 1),
    ("人事调整—组织服从—执行率—政治局怨气回路", "总书记权威", "机关执行率", "人事程序合法性决定执行率和政治局怨气", 0.60, 1),
    ("会前沟通—政治承诺—下月呈文—信誉惩罚回路", "总书记权威", "全党团结", "会前承诺落空时回写下月信誉惩罚", 0.53, 1),
    ("政治局会议—修正意见—文件正文—部门执行—复查回路", "机关执行率", "供应稳定", "正式会议意见必须进入文件正文和承办复查", 0.63, 1),
    ("外部压力—内部结构原因—媒体渗透—共和国事实控制回路", "国际环境", "共和国离心风险", "外部压力必须经内部结构原因闸门归因", 0.56, 2),
    ("加盟共和国党委—部长会议—最高苏维埃制衡—中央控制回路", "共和国离心风险", "全党团结", "共和国三大机关制衡既可吸纳合法诉求，也可能放大法权竞争和中央控制成本", -0.58, 2),
    ("道路桥梁铁路—经济执行—社会治安—基层秩序回路", "供应稳定", "危机热度", "基础设施改善可提升经济执行，但建设滞后、运输瓶颈或治安压力会反向推高基层秩序成本", -0.55, 2),
    ("合作社—价格套利—税收登记—公平感—执法回路", "企业执行力", "群众支持", "合作社吸纳服务就业和税基，但价格套利、登记缺口和选择性执法会损害公平感", 0.49, 2),
    ("国家验收—质量信誉—停产返工—软预算回路", "机关执行率", "企业执行力", "国家验收可提高质量信誉，也可能造成返工停产、囤积和软预算兜底", 0.50, 2),
    ("干部名录—老干部退休—接班梯队—执行折扣回路", "总书记权威", "机关执行率", "干部更新可改善执行，但职务名录、退休安置和派系网络会形成否决权", 0.52, 1),
    ("媒体可信度—谣言替代—基层解释—公开节奏回路", "公开性压力", "危机热度", "事实核验和基层解释不足时谣言替代推高危机，解释闭合时可吸收预期", 0.48, 1),
    ("国际金融接触—外债展期—条件化压力—主权焦虑回路", "国际环境", "财政压力", "国际金融技术接触可改善信用解释，也可能把外债条件和主权焦虑带入财政压力", 0.51, 3),
    ("联盟条约—主权宣言—财政留成—联盟财产权属回路", "共和国离心风险", "财政压力", "联盟条约谈判可制度化吸收主权诉求，也可能把财政留成和联盟财产权属争议推入硬约束", 0.57, 2),
    ("私人小块地—农资燃料—采购履约—城市食品回路", "供应稳定", "群众支持", "私人小块地和农资燃料可补充城市食品供给，但会与集体农庄、采购价和运输能力竞争", 0.46, 2),
    ("政治俱乐部—人民阵线—议程竞争—法制吸收回路", "公开性压力", "全党团结", "政治俱乐部和人民阵线可提供诉求吸收渠道，也可能形成议程竞争和组织集中压力", -0.50, 1),
    ("复员撤军—军官住房—就业安置—军队服从回路", "军队服从", "群众支持", "复员安置和军官住房可改善军队社会承接，也会挤压地方住房、就业和财政能力", 0.43, 3),
    ("高校扩招—毕业分配—青年住房—校园讨论回路", "公开性压力", "群众支持", "高校扩招和毕业分配可增强青年上升通道，也可能因住房、岗位和校园讨论放大预期差", 0.45, 2),
    ("海关边贸—口岸瓶颈—走私租金—财政稽查回路", "国际环境", "财政压力", "边贸和海关可补充外汇与商品供给，也会通过口岸瓶颈、走私租金和边境共和国财政诉求反噬", -0.44, 2),
    ("城市供热—水电公交—维修积压—基层秩序回路", "供应稳定", "危机热度", "城市公用事业稳定可降低危机热度，维修积压和收费争议会迅速传导到基层秩序", -0.50, 2),
    ("国际工运—外国共产党路线—工会交流—理论解释回路", "国际环境", "全党团结", "国际工运和外国共产党联系可提升外部声望，也会通过路线分歧和援助预算冲击党内解释", 0.42, 3),
    ("国家银行—现金非现金—工资基金—储蓄悬空回路", "财政压力", "供应稳定", "现金投放、非现金结算和工资基金纪律可稳定账面平衡，也会把储蓄悬空和排队压力推向消费品市场", -0.52, 2),
    ("零售配给—消费队列—单位福利—家庭替代回路", "供应稳定", "群众支持", "配给票证和单位福利可短期平滑供应，也可能通过队列、替代消费和公平争议形成反噬", 0.48, 1),
    ("住房建设—建筑材料—未完工程—分配公平回路", "供应稳定", "群众支持", "住房竣工改善生活预期，材料短缺、未完工程和分配争议会把收益滞后化", 0.55, 3),
    ("生态抗议—污染补偿—公共健康—生产停限产回路", "公开性压力", "危机热度", "污染公开和补偿可提升可信度，但生产停限产、健康风险和地方财政会形成非线性压力", 0.46, 2),
    ("科研合同—中试转化—企业吸收—采购规格回路", "企业执行力", "财政压力", "科研合同和中试能力可促进生产率，采购规格错配和企业吸收不足会转为财政和质量成本", -0.46, 3),
    ("养老金—药品供应—基层门诊—老人照护回路", "财政压力", "群众支持", "养老金和药品门诊可提升社会承接，但财政压力、转诊瓶颈和照护负担会滞后显性化", 0.42, 2),
    ("耐用品排队—维修备件—身份消费—黑市替代回路", "供应稳定", "群众支持", "耐用品和维修可改善生活质量，排队、备件短缺和身份消费会放大不公平感", 0.44, 2),
    ("单一工业城市—厂办社会—区域就业—地方财政回路", "企业执行力", "群众支持", "厂办社会可稳定地方生活，但产业单一和福利负担会把企业困难传导为区域危机", 0.47, 3),
    ("群众来信—检察复查—行政纠错—报复风险回路", "公开性压力", "机关执行率", "群众来信和检察复查可纠错吸收压力，也可能因队列积压和报复风险损害信任", 0.46, 1),
    ("妇女托幼—产假家庭政策—生育趋势—劳动供给回路", "供应稳定", "群众支持", "托幼和产假政策可改善家庭承接，也会通过服务短缺、财政和劳动排班形成滞后压力", 0.43, 3),
    ("党纪监察—反腐审计—干部特权—选择性整肃回路", "公开性压力", "全党团结", "党纪监察可修复公平感，也会因选择性整肃、派系报复和干部抵触冲击组织团结", 0.45, 1),
    ("出口管制—技术封锁—非法采购—进口替代回路", "国际环境", "企业执行力", "技术封锁倒逼进口替代，也会因非法采购、安全审查和备件认证拖累企业执行", -0.49, 3),
    ("军训演习—后勤消耗—训练事故—战备折损回路", "财政压力", "军队服从", "演习训练可提升战备，也会消耗燃油弹药、制造事故善后和财政压力", -0.47, 2),
    ("竞技体育—奥运声望—禁药丑闻—财政投入回路", "国际环境", "群众支持", "体育声望可强化象征团结，也会因禁药丑闻、设施投入和医疗保障形成反噬", 0.38, 2),
    ("税收预算—利润上缴—共和国留成—地方收费回路", "财政压力", "共和国离心风险", "税收稽核可改善预算纪律，也会因共和国留成、地方收费和企业拖欠推高法权竞争", 0.46, 2),
    ("人民代表选举—最高苏维埃议程—党内路线—法权竞争回路", "公开性压力", "全党团结", "代表选举可增强程序合法性，也会通过议程竞争、立法否决和党内名单协调冲击组织集中", 0.47, 1),
    ("铁路调度—车皮周转—跨区调拨—企业履约回路", "供应稳定", "企业执行力", "铁路调度改善跨区物资履约，但车皮、燃料、维修和共和国装车优先权会形成硬瓶颈", 0.54, 2),
    ("基础教育教材—语言课程—青年意识形态—家长社区回路", "公开性压力", "群众支持", "教材和语言课程可吸收青年预期，也会因历史记忆、共和国语言权利和家长反馈放大争议", 0.40, 3),
    ("反间防破坏—证据归因—安全化过载—公开可信度回路", "国际环境", "机关执行率", "反间防破坏可提升保密和处置能力，但证据不足或外因化会推高安全化过载并损害公开可信", 0.41, 1),
    ("劳动安全—事故检查—停产整改—工资基金回路", "企业执行力", "危机热度", "劳动安全检查可减少事故和申诉，停产整改、补偿和安全设备短缺会挤压产出与工资基金", -0.48, 2),
    ("基层党支部—共青团推荐—入党参军动机—地方服务回路", "群众支持", "全党团结", "基层组织可吸收入党参军动机和服务诉求，也会因形式主义、地方服务不足和干部学习占用引发组织疲劳", 0.48, 2),
    ("治安经济犯罪—内务部侦办—检察法院队列—黑市整顿回路", "危机热度", "机关执行率", "治安和经济犯罪侦办可恢复市场秩序，也会因选择性执法、法院队列和拘押过载形成强力反噬", -0.45, 1),
    ("民防应急—危险工厂检查—事故补偿—地方公开回路", "公开性压力", "危机热度", "民防应急和危险工厂检查可提升预警救援，也会因补偿、停产和地方公开压力推高短期危机", 0.49, 1),
    ("中央全会—党代会—路线授权—干部执行回路", "全党团结", "总书记权威", "中央全会和党代会可巩固路线授权，也会因代表名额、议题表决和党章程序约束限制个人推动", 0.53, 2),
    ("部委拆分—监管局总公司—资产移交—企业履约回路", "机关执行率", "企业执行力", "部委拆分可清晰政府企业边界，也会因资产移交、干部转隶和旧部委抵触造成执行折扣", 0.50, 2),
    ("创作协会—编辑审查—地下出版—知识界声望回路", "公开性压力", "群众支持", "创作协会和出版配额可吸收文化创新，也会因审查队列、禁演撤稿和地下传播反噬可信度", 0.42, 1),
    ("复印传真—磁带文件—非正式媒介—事实核验回路", "公开性压力", "危机热度", "复印传真和磁带文件可加快事实扩散，也会绕开核验、放大谣言并触发安全审查过载", 0.43, 1),
    ("跨境亲缘宗教—侨民舆论—边防许可—地方安全化回路", "共和国离心风险", "危机热度", "跨境亲缘和宗教网络可维持社区联系，也会因侨民舆论、边防许可和地方安全化放大民族压力", 0.44, 2),
    ("合资外资—硬通货账户—技术许可—工资差距回路", "国际环境", "企业执行力", "合资和外资可带来硬通货与技术许可，也会因工资差距、主权审查和外汇账户分配形成反噬", 0.46, 3),
    ("党校理论—科学共产主义—政治经济学—干部解释回路", "全党团结", "保守派压力", "理论课程和政治经济学争论可提升改革解释能力，也会因路线表述不稳引发保守派和基层理解反噬", -0.44, 2),
    ("社会学调查—民意样本—专家座谈—政策议程回路", "公开性压力", "机关执行率", "民意调查和专家座谈可改善议程校准，也会因样本失真、来信偏差和公开预期形成反馈噪声", 0.43, 2),
    ("中国改革比较—使馆报告—政策试点—路线争论回路", "国际环境", "全党团结", "中国改革比较可提供社会主义路径参照，也会因移植争论、特区信息和意识形态防御造成路线分歧", 0.39, 3),
    ("经互会专业化—转账卢布—华约义务—能源换设备回路", "国际环境", "财政压力", "经互会专业化可稳定社会主义分工，也会通过转账卢布、东欧供货和华约义务推高财政压力", 0.47, 3),
    ("油气部委—管道维修—资源租金—硬通货回路", "国际环境", "财政压力", "油气硬通货可缓冲财政，也会因油田递减、管道维修和共和国资源租金形成依赖反噬", -0.50, 3),
    ("军工订货—军转民采购—闭城就业—标准转化回路", "财政压力", "企业执行力", "军转民采购可释放产能和就业缓冲，也会因军代表验收、标准错配和质量缺口拖累企业转化", -0.44, 3),
    ("城市合作社服务—许可质量—价格公示—市政检查回路", "企业执行力", "群众支持", "合作社服务可补足城市生活供给，也会因摊位租金、质量投诉和选择性检查损害公平", 0.41, 2),
    ("人口普查—迁移登记—劳动平衡—城市服务回路", "公开性压力", "供应稳定", "人口统计和迁移登记可改善配置，也会因报表争议、抽样偏差和服务资格冲突形成滞后压力", 0.42, 3),
    ("农田水利—土地改良—共和国水权—作物压力回路", "供应稳定", "共和国离心风险", "水利和土地改良可提升农业承接，也会因水权、排盐排水和渠道维修放大共和国争议", -0.42, 3),
    ("异见权利—出境签证—侦控边界—国际监督回路", "公开性压力", "国际环境", "权利复查可改善国际可信，也会因拒签队列、精神病院滥用复查和侦控边界触发保守反噬", 0.45, 1),
    ("征兵配额—缓征体检—预备役登记—军营申诉回路", "军队服从", "群众支持", "征兵和预备役登记可稳定军事人力，也会因逃避兵役、缓征公平和军营欺凌损害社会承接", 0.40, 2),
    ("行政法申诉—法院立案—检察抗诉—判决执行回路", "公开性压力", "机关执行率", "行政诉讼和判决执行可提升法制可信，也会因案卷延迟、地方抵触和赔偿压力拖累承办", 0.44, 2),
    ("工资等级—劳动定额—奖金基金—隐性失业回路", "财政压力", "企业执行力", "工资定额和奖金基金可改善劳动激励，也会因隐性失业、工资基金约束和企业留人拖累执行", -0.43, 2),
    ("职业再培训—岗位再分配—地区就业—青年承接回路", "企业执行力", "群众支持", "再培训和岗位再分配可缓冲产业调整，也会因技校名额、户籍服务和地区转移形成滞后压力", 0.42, 3),
    ("批发供销—仓库拨付—共和国留货—零售断档回路", "供应稳定", "群众支持", "批发商业和供销合同可稳定零售，也会因仓库拨付、共和国留货和配货延迟造成断档", 0.46, 2),
    ("电视广播—编辑口径—地方转播—观众来信回路", "公开性压力", "群众支持", "电视广播可提升解释和动员，也会因直播延迟、口径摇摆和来信峰值形成舆论反噬", 0.44, 1),
    ("电话电传—邮政投递—机关总机—通信排队回路", "机关执行率", "公开性压力", "电话电传和邮政可改善办文反馈，也会因总机瓶颈、长途线路和监听审查造成延迟", 0.40, 1),
    ("新闻纸印刷—审读返工—报刊发行—地区投递回路", "公开性压力", "财政压力", "报刊发行可扩展公开解释，也会因新闻纸配额、审读返工和纸张外汇形成成本与延迟", 0.37, 2),
    ("物资平衡—Gossnab拨付—优先级配给—共和国留货回路", "机关执行率", "供应稳定", "物资平衡和优先级配给可改善计划履约，也会因共和国留货、品种目录和铁路瓶颈形成硬约束", 0.52, 2),
    ("基本建设—建筑信托—分包队—未完工程回路", "财政压力", "供应稳定", "基本建设可形成住房和生产能力，也会因建筑信托、分包队、验收延迟和未完工程转结拖累供应", -0.45, 3),
    ("居民储蓄—消费信贷—耐用品凭证—购买力悬空回路", "财政压力", "群众支持", "储蓄和消费信贷可稳定居民预期，也会因商品不足、现金兑现和挤兑预期放大购买力悬空", -0.41, 2),
    ("防疫站—疫苗接种—疾病监测—疫情谣言回路", "供应稳定", "群众支持", "防疫和接种可提升公共卫生承接，也会因冷链缺口、统计失真和谣言扩散推高危机热度", 0.39, 2),
    ("地方苏维埃—公用预算—街区维修—来信承办回路", "机关执行率", "群众支持", "地方苏维埃服务可把社区问题制度化承接，也会因预算缺口、维修积压和来信队列损害信任", 0.42, 1),
    ("企业采购—合同仲裁—违约罚款—替代采购回路", "企业执行力", "供应稳定", "合同仲裁和违约处罚可改善供货纪律，也会因罚款返工、流动资金占压和计划外采购反噬企业执行", 0.44, 2),
    ("道路桥梁养护—地方基金—冬季抢修—通勤绕行回路", "供应稳定", "群众支持", "道路桥梁养护可改善客货流动和通勤预期，也会因基金不足、冬季抢修和绕行成本推高基层投诉", 0.43, 2),
    ("港口海运—装卸队—集装箱短缺—外贸船期回路", "国际环境", "财政压力", "港口海运可承接外贸和硬通货收入，也会因装卸队、集装箱短缺和滞港损失形成外部结算压力", -0.42, 3),
    ("民航机场—机队维修—航班排队—地区流动回路", "供应稳定", "群众支持", "民航航线可改善地区联络和干部流动，也会因机队维修、票价补贴和安全检查形成延误反噬", 0.35, 2),
    ("内河航运—船闸冰期—散货调拨—仓储替代回路", "供应稳定", "企业执行力", "内河航运可分担铁路和公路压力，也会因冰期停航、船闸队列和疏浚不足形成季节性瓶颈", 0.38, 3),
    ("城市公交—车场维修—电车供电—通勤拥挤回路", "供应稳定", "群众支持", "城市公共交通可稳定日常生活和劳动到岗，也会因车辆维修、供电不足和票价纪律形成拥挤反噬", 0.41, 1),
    ("供热水电维修—冬季抢修—用户来信—区级责任回路", "机关执行率", "群众支持", "供热水电维修调度可降低生活中断，也会因备件队列、管网漏损和责任推诿损害区级承接", 0.44, 1),
    ("微电子硬件—进口设备—军民优先—生产率回路", "企业执行力", "国际环境", "微电子和计算机硬件可提高生产与管理能力，也会因设备封锁、军民优先和标准差距形成瓶颈", 0.43, 3),
    ("ASU数据标准—计划计算中心—保密审批—执行率回路", "公开性压力", "机关执行率", "ASU和计划数据标准可改善决策质量，也会因保密审批、部门壁垒和录入质量拖慢承办", 0.45, 2),
    ("数控机床—计量校准—质量升级—备件瓶颈回路", "企业执行力", "财政压力", "数控和计量可提升产品质量，也会因进口设备、精密轴承和维修技工短缺形成成本反噬", -0.39, 3),
    ("外经银行—外汇结算—进口许可证—企业留成回路", "国际环境", "财政压力", "硬通货账户和信用证可稳定进口结算，也会因许可证队列、清算错配和留成诉求增加财政压力", 0.47, 2),
    ("联合国外交—人权报告—裁军核查—声誉压力回路", "国际环境", "公开性压力", "联合国和裁军谈判可改善外部声誉，也会因人权报告、核查透明和国际法咨询压缩回旋空间", 0.40, 2),
    ("境外广播—记者接触—文化流入—宣传可信度回路", "公开性压力", "保守派压力", "外部信息流入可倒逼事实核验和宣传改进，也会因干扰、审批和安全监控加剧保守反弹", 0.46, 1),
    ("宪法修订—第六条—最高苏维埃票数—共和国兼容回路", "全党团结", "保守派压力", "宪法修订可提高程序合法性，也会因党领导原则、共和国兼容和公开解释放大路线争议", -0.50, 2),
    ("总统机关—总统令登记—部长会议接口—书记处复查回路", "总书记权威", "机关执行率", "总统机关可集中承办责任，也会因总统令、部长会议和书记处接口重叠造成执行折扣", 0.46, 1),
    ("最高苏维埃委员会—法律草案—专家听证—行政兼容回路", "公开性压力", "机关执行率", "委员会听证可提高法制可信，也会因修正队列、代表豁免和行政兼容审查拖慢执行", 0.41, 2),
    ("政党登记—章程审查—选举准入—党报版面回路", "公开性压力", "全党团结", "政党登记可制度化吸收政治竞争，也会因地区支部、竞选经费和党报版面冲击组织集中", -0.45, 1),
    ("党产清册—党费收缴—机关预算—群众组织财务回路", "财政压力", "全党团结", "党产和党费清册可提高财务透明，也会因机关工资、党报账户和资产移交损害组织稳定", -0.42, 2),
    ("企业党委—厂长边界—劳动集体—生产会议回路", "全党团结", "企业执行力", "企业党组织可承接政治动员和纪律，也会因厂长党委书记边界、劳动集体压力和去政治化争议拖累生产", 0.43, 2),
    ("计划报表—验收证明—奖金审计—统计真实性回路", "企业执行力", "机关执行率", "报表复核可压低虚报冒报并改善执行可信度，也会因奖金审计和检察复核提高企业防御性填报", 0.44, 1),
    ("档案平反—党史委员会—家属来信—保守派压力回路", "公开性压力", "保守派压力", "档案和平反可修复历史合法性，也会因卷宗解密、家属来信和历史社团动员放大路线冲突", 0.48, 2),
    ("劳改赦免—刑满就业—社区治安—群众支持回路", "危机热度", "群众支持", "赦免和刑满就业可降低长期排斥，也会因再犯监测、看守所拥挤和岗位不足损害治安信任", -0.40, 2),
    ("电影录像—青年观影—外片配额—道德恐慌回路", "公开性压力", "群众支持", "影视和录像传播可丰富文化生活，也会因外片配额、录像厅和道德恐慌引发宣传与安全反弹", 0.39, 1),
    ("工会疗养—企业福利—干部优先—公平感回路", "企业执行力", "群众支持", "疗养福利可改善劳动恢复和组织凝聚，也会因干部优先、福利队列和医疗资源不足损害公平感", 0.37, 2),
    ("北方轮班—资源营地—补给航线—生态社区回路", "供应稳定", "财政压力", "北方资源开发可改善能源财政，也会因轮班成本、补给航线、原住民社区和生态压力形成反噬", -0.41, 3),
    ("国家保险—灾损理赔—财政再保险—群众信任回路", "财政压力", "群众支持", "国家保险可缓冲灾害和事故损失，也会因道德风险、地方财政再保险和理赔队列形成预算反噬", 0.36, 2),
    ("白桦商店—外汇券—特供差距—黑市汇率回路", "国际环境", "群众支持", "硬通货零售可回收外汇和满足特殊渠道，也会因特供差距、侨汇包裹和黑市汇率损害公平感", -0.38, 1),
    ("图书馆讲座—书刊短缺—读者会—文化馆回路", "公开性压力", "全党团结", "图书馆和知识讲座可提高政策解释能力，也会因禁书目录、书刊队列和读者会讨论放大公开性压力", 0.35, 2),
    ("民事登记—公证住房—家庭文书—基层服务回路", "机关执行率", "群众支持", "民事登记和公证可提高基层服务可信度，也会因继承、离婚、住房登记和户籍衔接拖慢服务", 0.34, 1),
    ("煤矿安全—瓦斯事故—工会巡查—矿工行动回路", "供应稳定", "危机热度", "煤矿安全投入可稳定能源供应，也会因瓦斯事故、设备磨损和矿工行动迅速升温", -0.49, 1),
    ("咸海棉花—水权健康—生态补偿—共和国诉求回路", "供应稳定", "共和国离心风险", "棉花水利可维持农业计划，也会因饮水健康、渔业损失和共和国水权诉求形成长期离心压力", -0.46, 3),
    ("生活服务—澡堂洗衣—小修排队—群众生活回路", "供应稳定", "群众支持", "生活服务可改善日常生活便利和家庭修补能力，也会因水热、备件和服务队列损害基层满意度", 0.36, 1),
    ("公共食堂—工厂餐厅—卫生检查—劳动出勤回路", "供应稳定", "企业执行力", "公共食堂可稳定劳动出勤和儿童供餐，也会因副食短缺、卫生问题和补贴压力形成反噬", 0.38, 1),
    ("住房合作社—菜园车库—准私产—地方审批回路", "群众支持", "财政压力", "合作社和菜园车库可缓冲住房与食品压力，也会因建材渠道、土地审批和准私产争议增加财政与公平压力", -0.35, 2),
    ("邮政储蓄—国债彩票—现金回笼—财政信用回路", "财政压力", "群众支持", "邮政储蓄和国债彩票可吸收现金并支撑财政信用，也会因购买力悬空和兑现预期损害信任", 0.33, 2),
    ("消防急救—调度电话—医院接收—城市事故回路", "机关执行率", "危机热度", "消防急救调度可压低事故危机，也会因电话队列、医院瓶颈和危险建筑名录暴露治理短板", -0.42, 1),
    ("林业木材—纸浆造纸—出口材—生态复育回路", "供应稳定", "国际环境", "林业和纸浆可支撑出版、建筑和出口，也会因采伐过度、火灾和造林拖欠带来生态与外贸折损", 0.37, 3),
    ("兽医畜牧—肉品检疫—公共卫生—食品供应回路", "供应稳定", "群众支持", "兽医防疫和肉品检疫可稳定食品安全，也会因疫苗冷链、屠宰队列和牲畜损耗形成反噬", 0.35, 2),
    ("渔业冷链—罐头蛋白—港储配额—居民供应回路", "供应稳定", "财政压力", "渔业和冷链可补充蛋白供应，也会因船队维修、港储瓶颈和共和国配额造成财政与供应折损", -0.36, 2),
    ("水文气象—洪旱冰情—灾害预警—农业航运回路", "机关执行率", "危机热度", "水文气象预警可降低灾害损失，也会因误报漏报、遥测不足和灾害保险衔接推高承办压力", -0.39, 1),
    ("二次原料—包装短缺—回收网点—生态节约回路", "供应稳定", "企业执行力", "二次原料回收可缓冲材料短缺，也会因回收网点、运输和质量分拣成本反噬企业履约", 0.34, 2),
    ("实验室仪器—试剂中试—计量校准—生产转化回路", "企业执行力", "财政压力", "实验室和中试基地可提升生产转化，也会因试剂、进口设备和维修技师短缺形成长期财政压力", -0.37, 3),
    ("消费品质保—商检抽查—退换货—群众投诉回路", "机关执行率", "群众支持", "质量抽查和保修可提升消费信任，也会因缺陷召回、备件不足和投诉队列损害基层承接", 0.36, 1),
    ("输血灭菌—医院感染—手术延误—群众信任回路", "机关执行率", "群众支持", "输血筛查和灭菌可提升医疗可信，也会因试剂针具、院内感染和手术延误形成反噬", 0.34, 2),
    ("残障假肢—复员安置—劳动承接—军队家庭回路", "群众支持", "军队服从", "残障安置和假肢工坊可稳定伤残家庭，也会因评定申诉、岗位适配和住房挤压损害军队家庭承接", 0.33, 3),
    ("合理化建议—发明证书—企业采用—报酬争议回路", "企业执行力", "财政压力", "发明和合理化建议可促进生产率，也会因报酬、署名、验收和采用延迟形成财政与组织摩擦", -0.35, 3),
    ("博物馆遗产—地方记忆—旅游身份—共和国诉求回路", "公开性压力", "共和国离心风险", "文化遗产可承接历史教育和旅游，也会因地方记忆、纪念仪式和共和国叙事形成身份竞争", 0.36, 2),
    ("广告包装设计—消费预期—短缺显性化—媒体可信回路", "公开性压力", "群众支持", "广告和包装可改善消费信息，也会在供应不足时放大预期差和谣言替代", 0.34, 1),
    ("学校计算机—少年编程—教师培训—信息化承接回路", "企业执行力", "群众支持", "学校计算机教育可培养技术后备，也会因硬件短缺、教师培训和意识形态课程争议形成滞后压力", 0.37, 3),
    ("轻纺服装—尺码号型—百货配货—消费公平回路", "供应稳定", "群众支持", "轻纺服装可改善日用消费，也会因尺码号型、染整质量和百货配货不均损害公平感", 0.36, 2),
    ("家具木作—住房配套—提货质量—居住预期回路", "供应稳定", "群众支持", "家具和地方木作可提升住房获得感，也会因木材刨花板、提货延迟和质量投诉形成滞后反噬", 0.33, 3),
    ("水泥砖玻璃—预制板—未完工程—住房供应回路", "财政压力", "供应稳定", "建材硬约束决定住房和基建兑现，也会因燃料电力、预制板和未完工程拖累供应稳定", -0.43, 3),
    ("测绘地籍—城市总规—保密地图—共和国边界回路", "机关执行率", "共和国离心风险", "测绘和地籍可提升规划执行，也会因保密审批、管线图误差和边界图件争议放大离心风险", -0.34, 2),
    ("护士被服—病区卫生—夜班疲劳—医疗信任回路", "机关执行率", "群众支持", "护理和被服洗涤可提升医疗体验，也会因夜班疲劳、卫生巡查和感染复查损害信任", 0.35, 1),
    ("寄宿学校—教师住房—校舍维修—青年承接回路", "供应稳定", "群众支持", "寄宿学校和教师住房可增强教育承接，也会因宿舍、供暖食堂和家长来信形成地方财政压力", 0.35, 3),
    ("制药抗生素—疫苗批签—药品质量—基层信任回路", "供应稳定", "群众支持", "药品生产和疫苗批签可提升医疗承接，也会因安瓿、试剂、冷链和召回压力反噬信任", 0.37, 2),
    ("日化肥皂—洗衣粉牙膏—卫生习惯—生活满意回路", "供应稳定", "群众支持", "家用化工可改善卫生和日常生活，也会因包装瓶盖、替代行为和零售排队损害满意度", 0.34, 1),
    ("污水垃圾—水处理环卫—公共卫生—生态投诉回路", "机关执行率", "危机热度", "污水和垃圾治理可降低公共卫生风险，也会因管网、环卫班组和河道污染形成危机反弹", -0.40, 1),
    ("客运铁路—卧铺票探亲—车站排队—跨区流动回路", "供应稳定", "群众支持", "客运铁路可维系探亲和地区联系，也会因票务队列、车站拥挤和户籍资格冲突形成压力", 0.35, 2),
    ("牙科眼镜助听—基层专科—福利券—劳动生活回路", "机关执行率", "群众支持", "基层专科可改善劳动生活质量，也会因材料、镜片、助听器和转诊队列形成滞后不满", 0.33, 2),
    ("殡葬墓地—死亡登记—宗教仪式—地方服务回路", "机关执行率", "群众支持", "殡葬和登记服务可降低家庭压力，也会因墓地分配、仪式边界和地方预算形成敏感投诉", 0.31, 1),
    ("居民楼电梯—垃圾道—房管工单—邻里信任回路", "机关执行率", "群众支持", "楼房公用设施可稳定居住体验，也会因电梯停运、垃圾道堵塞和维修工单积压损害信任", 0.34, 1),
    ("家用燃气—灶具气瓶—入户检修—事故风险回路", "供应稳定", "危机热度", "家用燃气可改善生活便利，也会因气瓶配送、通风缺陷和入户检修不足推高事故风险", -0.38, 1),
    ("面包面粉—晨间配送—价格补贴—队列替代回路", "供应稳定", "群众支持", "面包供应可稳定日常预期，也会因酵母、配送和补贴压力形成快速队列反噬", 0.42, 1),
    ("乳品收购—巴氏杀菌—儿童营养—冷链回路", "供应稳定", "群众支持", "乳品冷链和巴氏杀菌可改善儿童营养，也会因奶站冷藏、瓶回收和掺水信号损害信任", 0.36, 2),
    ("少先队夏令营—工会子女—青年活动—公平感回路", "群众支持", "全党团结", "夏令营和青年活动可增强组织吸附，也会因名额、交通和干部子女优先形成公平感反噬", 0.33, 2),
    ("农村合作社—邮包目录—村店配货—偏远价格回路", "供应稳定", "群众支持", "农村合作社和邮包订货可缓冲偏远商品短缺，也会因批发配货、邮政运力和价格差形成滞后不满", 0.34, 2),
    ("院落游乐绿化—居民委员会—伤害责任—基层信任回路", "机关执行率", "群众支持", "院落和绿化可提升社区生活，也会因伤害责任、噪声和维修预算形成基层纠纷", 0.33, 1),
    ("电视收音机天线—境外信号—青年技术—媒体可信回路", "公开性压力", "群众支持", "家用传媒维修可改善信息接收，也会因境外信号、备件和审查边界放大公开性压力", 0.35, 1),
    ("照相证件—户籍档案—家庭记忆—办文延迟回路", "机关执行率", "群众支持", "照相证件可支撑民事办文，也会因胶卷药液、档案复制和身份材料延迟损害体验", 0.32, 1),
    ("自行车摩托—备件维修—通勤替代—交通纠纷回路", "供应稳定", "群众支持", "两轮交通可缓冲公交拥挤，也会因备件、登记和事故纠纷形成治理成本", 0.34, 2),
    ("租赁处—婚礼工具体育用品—押金纠纷—短缺替代回路", "供应稳定", "群众支持", "消费品租赁可缓冲购买短缺，也会因押金、损坏和排队形成服务纠纷", 0.32, 1),
    ("仓库盘点—衡器报损—盗窃信号—供应真实性回路", "机关执行率", "供应稳定", "仓库盘点和衡器校准可改善账实真实性，也会因报损审批、盗窃案件和报表压力形成执行摩擦", 0.38, 2),
    ("出租车加油—私车维修—驾驶考试—通勤承接回路", "供应稳定", "群众支持", "出租车和私车维修可缓冲通勤，也会因汽油、轮胎电瓶和交通民警案件形成治理成本", 0.33, 2),
    ("妇女咨询产科—流产避孕—产假托育—劳动供给回路", "群众支持", "供应稳定", "妇幼服务可稳定家庭和劳动供给，也会因床位、避孕用品和产假排班形成滞后压力", 0.34, 3),
    ("托幼玩具卫生—家长收费—园长责任—妇女劳动回路", "供应稳定", "群众支持", "托幼卫生和玩具供应可提升家庭承接，也会因收费、消毒和责任案件损害信任", 0.35, 2),
    ("劳动防护服—工业洗涤—车间合规—事故风险回路", "企业执行力", "危机热度", "劳动防护可降低事故风险，也会因尺码、洗涤和领用台账拖累车间执行", -0.37, 1),
    ("报刊亭订阅—邮政投递—地方版面—公开可信回路", "公开性压力", "群众支持", "报刊亭和订阅可拓展公开解释，也会因投递延误、抢购退订和版面配额损害可信", 0.34, 1),
    ("戒酒门诊—单位劝诫—劳动纪律—家庭压力回路", "财政压力", "企业执行力", "戒酒和单位劝诫可改善出勤，也会因强制治疗、家庭压力和财政酒类收入形成反向约束", -0.36, 2),
    ("政策会签—法律财政审查—试点令—督办销号回路", "总书记权威", "机关执行率", "法律财政会签可减少政策悬空，也会因部门否决、试点名额和督办资源形成程序迟滞", 0.42, 1),
    ("计委控制数字—物资平衡修订—共和国申报—年中调整回路", "机关执行率", "供应稳定", "控制数字和年中调整可改善计划适配，也会因共和国修正、投资限额和铁路运力形成硬约束", 0.46, 2),
    ("设计院施工信托—征地季节窗口—工地补给—竣工验收回路", "财政压力", "供应稳定", "设计和施工闭合可形成基建兑现，也会因征地、季节窗口、补给营地和验收拖延形成未完工程", -0.40, 3),
    ("产业选址—单一城市—迁移住房—共和国配额回路", "供应稳定", "共和国离心风险", "产业选址可带动就业和运输支线，也会因单一城市、迁移住房和共和国配额放大地方诉求", -0.41, 3),
    ("总政治部—军队党组织—军官会议—国家化争议回路", "全党团结", "军队服从", "军队政治工作可维持组织服从，也会因军事检察、专业军官怨气和国家化争议形成反向压力", 0.45, 2),
    ("军运铁路—动员梯队—燃油仓库—民用车皮挤出回路", "军队服从", "供应稳定", "军运铁路可提升动员承接，也会挤出民用车皮、燃油和站场调度能力", -0.39, 1),
    ("高校党委—马列教研室—学生社团—毕业分配回路", "公开性压力", "全党团结", "高校组织和课程可吸收青年讨论，也会因非正式俱乐部、宿舍政治会和分配预期形成路线压力", -0.39, 2),
    ("专家呈文—意见领袖—编辑部咨询—政策顾问回路", "公开性压力", "机关执行率", "专家咨询可改善政策校准，也会因意见领袖声望、样本偏差和编辑版面放大公开预期", 0.37, 2),
    ("宪法监督—联盟法优先—共和国法规—权利申诉回路", "机关执行率", "共和国离心风险", "宪法监督可吸收法权争议，也会因共和国法规复核和权利申诉队列激化公开竞争", -0.38, 2),
    ("主体民族干部—双语办文—语言法执行—跨民族招聘回路", "共和国离心风险", "全党团结", "双语办文和本地干部可提升共和国承接，也会因编制、俄语学校和招聘公平形成组织摩擦", -0.40, 2),
    ("粮食采购—谷物电梯—粮库损耗—面粉调拨回路", "供应稳定", "群众支持", "粮食收储可稳定面包供应，也会因仓储水分、车皮和集体农庄结算形成滞后反噬", 0.44, 2),
    ("外贸合同—商检保险—硬通货罚款—企业履约回路", "国际环境", "企业执行力", "外贸合同履约可改善信用和技术进口，也会因商检、保险理赔和硬通货罚款拖累企业执行", 0.39, 3),
    ("居民委员会纠察队—青少年室—基层民警—社区秩序回路", "机关执行率", "危机热度", "居民委员会和纠察队可缓冲轻罪和青少年问题，也会因巡逻疲劳、选择性执法和案卷积压反噬", -0.37, 1),
    ("士兵家信—军邮探亲—驻军商店—部队食堂回路", "群众支持", "军队服从", "军人家庭联系可稳定服从和士气，也会因军邮、探亲假和驻军供给不足损害军队情绪", 0.36, 2),
    ("文化宫红角—政治讲座—业余文艺—基层宣传回路", "全党团结", "群众支持", "基层文化宣传可提升解释能力，也会因形式主义、场地维修和预算不足损害群众参与", 0.34, 2),
    ("价格检查—商店价签—票证稽查—投机举报回路", "机关执行率", "群众支持", "价格检查可维护消费公平，也会因短斤、票证稽查和选择性惩处引发零售端不满", 0.35, 1),
    ("企业清算—国家仲裁—职工再安置—地方保厂回路", "企业执行力", "财政压力", "企业退出程序可减少软预算拖累，也会因职工再安置、债权顺序和地方保厂形成财政反噬", -0.38, 3),
    ("法律咨询—律师陪审—判决执行—群众信任回路", "机关执行率", "群众支持", "法律服务可提升社会主义法制可信度，也会因案卷收费、律师不足和执行员瓶颈损害承接", 0.36, 2),
    ("出入境签证—外国邀请—旅行外汇—拒签复查回路", "公开性压力", "国际环境", "普通出境旅行可改善外部接触，也会因外汇额度、拒签复查和安全审查形成公开性压力", 0.37, 1),
    ("军人母亲—伤亡通知—军医院病历—征兵申诉回路", "公开性压力", "军队服从", "伤亡透明和病历复查可修复信任，也会因延迟通知、失踪复查和公开压力损害军队服从", -0.36, 1),
    ("学生建设队—共青团派遣—暑期工地—青年承接回路", "群众支持", "供应稳定", "学生建设队可补充基建劳动力和组织吸附，也会因食宿、工资结算和事故责任引发青年不满", 0.35, 3),
    ("宗教登记—建筑返还—出版朝觐—地方身份回路", "公开性压力", "群众支持", "宗教登记和建筑返还可吸纳信仰诉求，也会因出版、朝觐和地方身份竞争触发安全化", 0.34, 2),
    ("地震地灾预警—住房搬迁—校舍加固—灾害保险回路", "机关执行率", "危机热度", "地灾预警和搬迁可降低灾害损失，也会因住房材料、保险赔付和校舍加固推高短期承办压力", -0.40, 1),
    ("家庭预算调查—消费篮子—排队时间—隐性通胀回路", "公开性压力", "财政压力", "家庭预算调查可改善政策校准，也会把排队时间和隐性通胀显性化为财政与公开压力", 0.36, 2),
    ("企业欠款—相互抵消—国家银行清算—工资外溢回路", "财政压力", "企业执行力", "清算和抵消可缓解拖欠链，也会因工资外溢、供货信用和预算补贴形成财政反噬", -0.42, 2),
    ("采购特派员—计划外采购—仓库私约—党纪审计回路", "供应稳定", "机关执行率", "采购特派员可短期缓冲短缺，也会因礼品交换、仓库私约和计划外绕行损害制度执行", 0.33, 1),
    ("家庭电话装机—用户线—干部优先—维修回访回路", "机关执行率", "群众支持", "家庭电话可改善办事和家庭联系，也会因用户线短缺、干部优先和维修积压损害公平感", 0.34, 2),
    ("基层党小组—批评自我批评—党费党员评议回路", "群众支持", "全党团结", "组织生活可恢复基层吸附和纪律，也会因形式主义、处分选择性和党费欠缴形成组织疲劳", 0.39, 1),
    ("干部档案—调动借调—非名册自然晋升—家属住房回路", "总书记权威", "机关执行率", "干部调动和非名册干部自然晋升可突破地方庇护和补位短板，也会因档案转递、家属随迁和住房指标拖慢执行", 0.41, 2),
    ("军校晋升—军衔资历—退役金—预备役复训回路", "军队服从", "财政压力", "军官职业路径可稳定专业化，也会因退役金、晋升公平和复训成本形成财政压力", -0.37, 3),
    ("成人夜校—函授文凭—企业学习假—岗位晋升回路", "群众支持", "企业执行力", "成人教育可提升劳动技能和上升通道，也会因学习假、文凭预期和岗位不足形成企业摩擦", 0.36, 3),
    ("农村储蓄—农庄信贷—小块地贷款—还款拖欠回路", "财政压力", "供应稳定", "农村信贷可支持小块地和牲畜供给，也会因还款拖欠、合作社账簿和银行额度形成财政约束", -0.35, 3),
    ("水电热抄表—住户欠费—地方补贴—服务信任回路", "财政压力", "群众支持", "抄表和分户账单可校正公用事业账本，也会因计量误差、欠费和断供威胁损害地方服务信任", -0.34, 1),
    ("病假证明—临时伤残—出勤核验—工会申诉回路", "群众支持", "企业执行力", "病假和临时伤残可保护劳动者健康，也会因假病假疑点、工资基金和企业出勤核验形成摩擦", 0.32, 1),
    ("挂号包裹—邮政汇兑—丢失赔偿—农村窗口回路", "机关执行率", "群众支持", "挂号包裹和汇兑可稳定家庭联系与小额资金流，也会因丢失赔偿、检查延迟和农村窗口排队损害信任", 0.33, 1),
    ("人民监督—群众检查—整改建议—地方报复回路", "公开性压力", "机关执行率", "人民监督可把群众检查转为纠错建议，也会因突查形式主义、处分移送和地方报复削弱承办", 0.36, 1),
    ("档案阅档—解密申请—家属平反—历史政治回路", "公开性压力", "全党团结", "阅档和解密可提升历史问题处理可信度，也会因安全转介、案卷复制和家属诉求冲击组织叙事", 0.35, 2),
    ("企业宿舍—床位轮换—青年入住—劳动力稳定回路", "供应稳定", "企业执行力", "企业宿舍可稳定青年劳动力和产业选址，也会因床位轮换、卫生巡查和探访限制损害留人能力", 0.34, 2),
    ("兽医药房—疫苗冷箱—巡回兽医—食品安全回路", "供应稳定", "群众支持", "兽医药械和疫苗冷箱可改善牲畜防疫与肉品安全，也会因药品倒流、冷链不足和巡回路线拖延形成反噬", 0.35, 2),
    ("统计表报—期限催报—修正电报—报表负担回路", "机关执行率", "企业执行力", "统计表报可提升计划核验，也会因催报期限、修正电报和基层统计员负担造成虚报诱因", 0.37, 1),
    ("住房互换—户籍迁移—离婚分房—非正式补价回路", "供应稳定", "群众支持", "住房互换可缓冲住房短缺和家庭变化，也会因户籍章、非正式补价和委员会复核形成公平争议", 0.35, 2),
    ("内部护照—地址局—旅馆登记—民警罚款回路", "机关执行率", "群众支持", "内部护照和地址局可提升人口管理，也会因补发、旅馆登记和临时章罚款损害服务体验", 0.34, 1),
    ("劳动争议—辞退条款—复职令—工会法律援助回路", "企业执行力", "群众支持", "劳动争议委员会可吸收劳动冲突，也会因辞退条款、复职岗位和补偿计算拖累企业执行", 0.34, 2),
    ("同志审判会—公开谴责—轻微违法—家庭调解回路", "机关执行率", "危机热度", "同志审判会可低成本处理轻微冲突，也会因公开羞辱、转介不当和民警回访推高基层紧张", -0.33, 1),
    ("DOSAAF预征训—驾驶射击—青年技能—军队承接回路", "军队服从", "群众支持", "DOSAAF可提升预征技能和青年技术吸附，也会因训练资源、费用和军事化压力形成家庭反弹", 0.34, 3),
    ("意见簿—商店答复—退换货—商检复查回路", "公开性压力", "群众支持", "意见簿和退换货可改善消费纠错，也会因缺货替代、保修排队和答复形式主义损害信任", 0.35, 1),
    ("社会主义竞赛—荣誉榜—工厂墙报—超额定额回路", "全党团结", "企业执行力", "社会主义竞赛可提升组织动员，也会因超额定额、墙报批评和虚假先进制造劳动摩擦", 0.36, 1),
    ("有线广播—村庄喇叭—应急公告—谣言反制回路", "公开性压力", "群众支持", "有线广播可快速传递地方公告和事实澄清，也会因线路损坏、收费欠缴和口径失误放大谣言", 0.34, 1),
    ("公务出差—旅馆票据—日补报销—机关执行回路", "机关执行率", "财政压力", "公务出差可改善跨区承办和部门协调，也会因旅馆名额、返程票据和日补报销形成财政与办文摩擦", -0.33, 1),
    ("备用金预支—报销审计—发票缺口—经费冻结回路", "财政压力", "机关执行率", "备用金和预支款可提升快速执行，也会因发票缺口、审计扣款和经费冻结拖慢机关承办", -0.34, 1),
    ("材料出门证—厂门卫—仓库领料—财产保卫回路", "机关执行率", "供应稳定", "出门证和门卫复核可减少物资流失，也会因手续拥堵、误扣材料和盗窃案卷拖慢供应", 0.36, 1),
    ("机关打字室—速记复写—清样校对—案卷装订回路", "机关执行率", "总书记权威", "打字速记可提高会议和文件流转质量，也会因复写纸、清样校对和编号积压拖慢批示落地", 0.35, 1),
    ("翻译口译—外文电报—合同术语—外贸外交回路", "国际环境", "机关执行率", "翻译和口译可提升外贸外交承接，也会因术语误译、电报延迟和外语干部不足形成外部信用风险", 0.35, 2),
    ("作者合同—稿酬印数—纸张限额—文化公开回路", "公开性压力", "财政压力", "作者合同和稿酬可吸收文化生产，也会因印数纸张、版权授权和退稿形成财政与公开性压力", 0.34, 2),
    ("农机抢修—拖拉机备件—收割期限—雨季损失回路", "供应稳定", "财政压力", "农机抢修可守住收割窗口，也会因备件、燃油票和雨季损失形成财政补偿压力", -0.38, 2),
    ("抚养费扣划—工资代扣—判决执行—家庭信任回路", "机关执行率", "群众支持", "抚养费执行可保护家庭权益，也会因工资代扣、执行员瓶颈和单位会计协办形成基层摩擦", 0.33, 2),
    ("候补党员—推荐人审查—党证党费—基层组织回路", "全党团结", "机关执行率", "候补党员程序可提升组织吸纳和干部可靠性，也会因推荐人审查、党费稽核和退党申诉拖慢基层组织工作", 0.36, 2),
    ("机构印章—法律继承—资产账册—预算重开回路", "机关执行率", "财政压力", "印章和账册交接可减少新旧机构断裂，也会因法人继承、编制转隶和预算账户重开形成财政与办文摩擦", -0.35, 1),
    ("最高苏维埃点名—法定人数—修正文本—主席团公布回路", "公开性压力", "总书记权威", "点名表决和法定人数可提升程序合法性，也会因公开修正、代表资格复核和公布延迟约束总书记议程", -0.34, 1),
    ("海关申报—原产地证明—边境检疫—口岸通关回路", "国际环境", "供应稳定", "海关单证和检疫可稳定进口质量与边境秩序，也会因保税仓位、关税减免和查验拥堵拖慢供应", 0.35, 2),
    ("科研中试—部委采用—计量国家试验—量产放行回路", "企业执行力", "供应稳定", "科研中试和部委采用可促进生产力转化，也会因试验能力、专利奖金和量产风险形成企业执行压力", 0.37, 3),
    ("大学分配—军事教研室—宿舍名额—青年义务回路", "全党团结", "群众支持", "毕业分配和军事教研室可稳定青年组织承接，也会因宿舍名额、返乡义务和意识形态考试产生青年反弹", 0.34, 3),
    ("靶场时段—弹药领用—油料定额—演训复盘回路", "财政压力", "军队服从", "实弹训练和复盘可提升部队纪律与能力，也会因弹药油料、军运和事故善后在财政压力下折损服从", -0.36, 2),
    ("电视直播—观众来信—事实核验—播出更正回路", "公开性压力", "群众支持", "直播和更正可吸收公开性压力并恢复信任，也会因事实核验失败、转播延迟和记者证风险放大舆论波动", 0.35, 1),
    ("计划限额—基金拨付—供应令—季度修正回路", "机关执行率", "供应稳定", "计划限额和基金拨付可提高物资落实率，也会因优先类别章、部际电报和季度修正形成执行摩擦", 0.38, 2),
    ("地方执行委员会—代表指示—来信承办—街区工单回路", "群众支持", "机关执行率", "地方执行委员会可把居民诉求转成工单，也会因预算修正、承办积压和代表指示冲突拖慢基层执行", 0.34, 1),
    ("冬季准备护照—锅炉检查—热网试压—供热投诉回路", "供应稳定", "群众支持", "冬季准备护照可提前暴露供热风险，也会因燃料到货、抢修队和居民投诉形成地方财政压力", 0.35, 1),
    ("储蓄银行—工资现金—国债认购—现金计划回路", "财政压力", "群众支持", "储蓄银行和国债可吸收居民现金，也会因取款排队、工资兑现和现金计划缺口损害群众信任", -0.36, 1),
    ("国家保险—灾损现场单—赔付队列—道德风险回路", "财政压力", "群众支持", "国家保险可缓冲灾损和财产损害，也会因理赔排队、保费路线和道德风险复核形成财政压力", -0.34, 2),
    ("技校实习—企业师傅—安全交底—就业承诺回路", "企业执行力", "群众支持", "技校实习和企业师傅可补充技术工人，也会因安全责任、助学金和就业承诺不足产生青年不满", 0.34, 3),
    ("集市卫生—食品化验—兽医章—污染召回回路", "供应稳定", "群众支持", "卫生检查和食品化验可提升食品安全，也会因召回、摊贩处罚和检验瓶颈造成短期供应波动", 0.35, 1),
    ("车辆年检—交通登记—车库许可—事故责任回路", "机关执行率", "群众支持", "车辆年检和交通登记可降低事故风险，也会因车库许可、体检证明和备件配给形成群众摩擦", 0.33, 1),
]


OBJECTIVE_FOUNDATIONAL_LOOP_BLUEPRINTS = [
    ("财政—供应—工资—群众信任—政治稳定回路", "财政压力", "群众支持", "财政预算、商品供给和工资基金共同影响群众信任", -0.70, 1, "财政补贴、工资基金、消费品和外汇配给同池约束", "国家计划委员会、财政部和部长会议程序合规后才可结算", "部长会议、全苏工会中央理事会、共和国部长会议共同承接", "月度工资和供应冲击下月显性化，季度复查群众信任"),
    ("住房—青年—就业—工会—城市秩序回路", "供应稳定", "群众支持", "住房、青年就业和工会组织影响城市秩序", 0.62, 2, "住房材料、城市服务、就业岗位和工会动员能力不得重复占用", "建设计划、劳动安置和工会反馈必须同月备案", "建设部门、劳动部门、共青团和工会分工承接", "住房建设和就业安置至少两个月滞后，季度检查城市秩序"),
    ("教育—科技—生产力—干部合法性—财政回路", "企业执行力", "财政压力", "教育科技经生产率影响干部合法性和财政承压", -0.50, 3, "高校名额、科研经费、进口设备和企业吸收能力同池约束", "科学院、教育部和计划机关论证后进入 bounded 结算", "科学院、党校、高校、主管工业部共同承接", "科研转化短期不显著，三到六个月复查生产率和财政"),
    ("媒体—公开性—事实可信—群众预期—社会运动回路", "公开性压力", "危机热度", "媒体公开性在事实可信和群众预期之间形成反馈", 0.56, 1, "媒体版面、事实核查、基层解释和安全处置能力同池约束", "宣传部门、检察机关和相关部委确认事实边界后才可公开结算", "中央宣传部门、电视媒体、地方党委和强力机关分工承接", "公开后一个月内形成预期，季度复查社会运动风险"),
    ("民族—共和国法权—强力系统—国际承认—终局压力回路", "共和国离心风险", "危机热度", "共和国法权诉求经强力系统与国际反应进入终局压力", 0.68, 2, "共和国财政、物资、边境执法和强力部署不得双重记账", "联盟宪法、共和国党委和政治局程序不完整时不得精确结算", "中央委员会、最高苏维埃、克格勃、内务部和共和国机关共同承接", "民族和法权议题两个月显性化，季度复查终局压力"),
    ("军队政治工作—专业军官怨气—危机服从—保联盟能力回路", "军队服从", "共和国离心风险", "军队政治工作和专业军官怨气影响危机服从与保联盟能力", -0.60, 2, "军费、训练、复员安置、政治工作干部和后勤能力同池约束", "国防部、总政治部和政治局军事议题程序必须一致", "国防部、总参谋部、总政治部、军区和驻外集群共同承接", "军官态度两个月滞后，年度审计危机服从"),
    ("党政分离—国家机关平台—宪法修改—党领导原则回路", "全党团结", "保守派压力", "党政分离经国家机关平台和宪法程序影响党领导原则", -0.52, 2, "党内职权、国家机关职权、共和国法权和干部岗位不得重复授权", "中央全会、政治局、最高苏维埃和宪法程序缺一则降级", "中央书记处、部长会议、最高苏维埃和共和国机关共同承接", "制度调整至少两个月滞后，季度复查保守派压力"),
    ("产业布局—人口流动—住房—地方财政—民族关系回路", "供应稳定", "共和国离心风险", "产业布局改变人口、住房和地方财政后影响民族关系", -0.54, 3, "工业投资、铁路运力、住房材料和地方财政同池约束", "计划选址、共和国党委意见和财政承接必须同表核定", "国家计划委员会、行业部、共和国部长会议和地方党委共同承接", "产业迁移三个月以上滞后，半年复查民族关系"),
    ("科研成果—生产转化—标准维修—进口依赖—外汇回路", "企业执行力", "财政压力", "科研成果经标准维修和进口依赖影响外汇与财政", -0.48, 3, "科研经费、标准化能力、备件、进口设备和外汇同池约束", "标准化、维修体系和外贸审批未闭合时不得 exact 结算", "科学院、标准化机关、行业部、外贸部和企业共同承接", "转化三个月起效，季度复查备件和外汇压力"),
    ("外贸—海关—边贸—走私—克格勃/内务—财政回路", "国际环境", "财政压力", "外贸和边贸收益受海关、走私与强力执法影响", -0.44, 2, "外汇、海关稽查、边防力量和财政收入不得重复计入", "外贸合同、海关统计和安全机关情报三方不一致时降级", "外贸部、海关、克格勃、内务部和边境共和国机关共同承接", "边贸和走私两个月显性化，季度复查财政净效应"),
    ("理论创新—党校教育—宣传解释—改革合法性—保守派压力回路", "全党团结", "保守派压力", "理论创新经党校和宣传解释影响改革合法性", -0.50, 2, "党校课程、宣传资源、理论权威和干部培训时间同池约束", "理论表述须经党内程序，不得由 LLM 或前台叙事直接入账", "中央党校、宣传部门、科学院和地方党委共同承接", "宣传解释两个月滞后，季度复查保守派压力"),
    ("非正式关系网络—议程控制—文件表述—执行折扣—季度复查回路", "全党团结", "机关执行率", "非正式关系网络通过议程和文件表述影响执行折扣", 0.46, 1, "干部时间、办文能力、议程容量和复查资源同池约束", "会议纪要、文件正文和下月复查必须引用同一事项链", "书记处、总务部、承办机关和干部系统共同承接", "文件当月形成，下月显性化执行折扣，季度复查"),
    ("华约/经互会—外贸能源—军队战略—国际共运合法性回路", "国际环境", "军队服从", "华约经互会、能源外贸和军队战略共同影响国际共运合法性", 0.55, 3, "能源出口、经互会结算、华约义务和军费同池约束", "国际承诺、外贸合同和军事部署不得越过政治局程序", "外交部、外贸部、国防部、经互会代表机构共同承接", "国际义务三个月滞后，年度复查合法性"),
    ("西方文化渗透—青年知识界—媒体扩散—克格勃安全化—公开性可信度回路", "公开性压力", "保守派压力", "西方文化吸引经青年知识界和安全化反应影响公开性可信度", 0.58, 1, "媒体渠道、大学教育、安全侦控和思想工作能力同池约束", "west_attribution_gate 和 internal_structural_cause_score 未满足时不得外因化", "宣传部门、高校、共青团、克格勃和地方党委共同承接", "媒体扩散一月内显性化，季度复查公开性可信度"),
    ("农业采购—食品供应—价格—城市队列—工会和矿工行动回路", "供应稳定", "危机热度", "农业采购、食品供应和价格队列影响工会与矿工行动", -0.66, 2, "农业采购补贴、运输冷链、城市供应和工资基金同池约束", "采购价、价格口径和城市配给程序未统一时不得 exact 结算", "农业部、商业部、交通部门、工会和矿区党委共同承接", "食品供应两个月显性化，季度复查工会和矿工行动"),
]


MECHANISM_FOUNDATIONAL_LOOP_LINKS = {
    "MECHX-ECONOMIC-PLAN-PRICE": ["MECHX-FOUND-01", "MECHX-FOUND-15"],
    "MECHX-INFORMAL-ECONOMY-QUEUES-ENFORCEMENT": ["MECHX-FOUND-01", "MECHX-FOUND-10"],
    "MECHX-GOSBANK-CASH-NONCASH-WAGE-FUND-CREDIT": ["MECHX-FOUND-01", "MECHX-FOUND-09"],
    "MECHX-TAX-BUDGET-REVENUE-SHARING-ARREARS": ["MECHX-FOUND-01", "MECHX-FOUND-05"],
    "MECHX-RETAIL-RATIONING-QUEUE-CONSUMER-SUBSTITUTION": ["MECHX-FOUND-01", "MECHX-FOUND-15"],
    "MECHX-CONSUMER-DURABLE-REPAIR-WAITLIST-SPAREPARTS": ["MECHX-FOUND-09", "MECHX-FOUND-01"],
    "MECHX-COOPERATIVE-LEASE-SELF-FINANCING-ARBITRAGE": ["MECHX-FOUND-01", "MECHX-FOUND-10"],
    "MECHX-COOPERATIVE-URBAN-SERVICE-LICENSE-QUALITY-PRICE": ["MECHX-FOUND-10", "MECHX-FOUND-02"],
    "MECHX-INFRA-LOGISTICS-ENERGY": ["MECHX-FOUND-09", "MECHX-FOUND-13"],
    "MECHX-RAIL-FREIGHT-DISPATCH-ROLLING-STOCK-PRIORITY": ["MECHX-FOUND-09", "MECHX-FOUND-08"],
    "MECHX-ENERGY-EXPORT-FOREX-IMPORT-DEPENDENCY": ["MECHX-FOUND-13", "MECHX-FOUND-09"],
    "MECHX-OIL-GAS-MINISTRY-PIPELINE-MAINTENANCE-RESOURCE-RENT": ["MECHX-FOUND-13", "MECHX-FOUND-01"],
    "MECHX-STATE-ACCEPTANCE-QUALITY-SOFT-BUDGET": ["MECHX-FOUND-09", "MECHX-FOUND-01"],
    "MECHX-SOCIAL-LIFE-DEMOGRAPHY": ["MECHX-FOUND-02", "MECHX-FOUND-08"],
    "MECHX-WOMEN-CHILDCARE-FAMILY-LABOR-FERTILITY": ["MECHX-FOUND-02", "MECHX-FOUND-03"],
    "MECHX-HOUSING-CONSTRUCTION-MATERIAL-QUALITY-ALLOCATION": ["MECHX-FOUND-02", "MECHX-FOUND-08"],
    "MECHX-PROPISKA-URBAN-SERVICES-MIGRATION-CONTROL": ["MECHX-FOUND-02", "MECHX-FOUND-08"],
    "MECHX-CENSUS-MIGRATION-LABOR-BALANCE-STATISTICS": ["MECHX-FOUND-04", "MECHX-FOUND-08"],
    "MECHX-MUNICIPAL-UTILITY-HEATING-TRANSPORT-SERVICE": ["MECHX-FOUND-02", "MECHX-FOUND-08"],
    "MECHX-PUBLIC-HEALTH-ALCOHOL-LABOR-FISCAL": ["MECHX-FOUND-01", "MECHX-FOUND-02"],
    "MECHX-PENSION-PHARMACY-POLYCLINIC-ELDERLY-CARE": ["MECHX-FOUND-01", "MECHX-FOUND-02"],
    "MECHX-LABOR-COLLECTIVE-UNION-MINER-ACTION": ["MECHX-FOUND-02", "MECHX-FOUND-15"],
    "MECHX-INDUSTRIAL-WORKPLACE-SAFETY-INSPECTION-ACCIDENT": ["MECHX-FOUND-09", "MECHX-FOUND-02"],
    "MECHX-MONOTOWN-ENTERPRISE-SOCIAL-SERVICE-LOCKIN": ["MECHX-FOUND-08", "MECHX-FOUND-02"],
    "MECHX-RURAL-AGRICULTURE-FOOD": ["MECHX-FOUND-15", "MECHX-FOUND-01"],
    "MECHX-RURAL-PRIVATE-PLOT-INPUTS-PROCUREMENT": ["MECHX-FOUND-15", "MECHX-FOUND-09"],
    "MECHX-IRRIGATION-LAND-MELIORATION-SOIL-WATER-RIGHTS": ["MECHX-FOUND-15", "MECHX-FOUND-05"],
    "MECHX-POLITICAL-SYSTEM-LEGALITY": ["MECHX-FOUND-07", "MECHX-FOUND-11"],
    "MECHX-CENTRAL-COMMITTEE-PLENUM-PARTY-CONGRESS-LINE-MANDATE": ["MECHX-FOUND-11", "MECHX-FOUND-07"],
    "MECHX-CONGRESS-ELECTION-SOVIET-DEPUTY-PARTY-LIST": ["MECHX-FOUND-07", "MECHX-FOUND-11"],
    "MECHX-DISSIDENT-PSYCHIATRY-EMIGRATION-RIGHTS-REVIEW": ["MECHX-FOUND-04", "MECHX-FOUND-10"],
    "MECHX-POLITICAL-CLUB-FRONT-MOVEMENT-AGENDA": ["MECHX-FOUND-04", "MECHX-FOUND-07"],
    "MECHX-DECISION-PROCESS-DOCUMENT": ["MECHX-FOUND-12", "MECHX-FOUND-07"],
    "MECHX-CADRE-NOMENKLATURA-RETIREMENT-SUCCESSION": ["MECHX-FOUND-12", "MECHX-FOUND-11"],
    "MECHX-STATISTICAL-TRUTH-INFORMATION-SYSTEM": ["MECHX-FOUND-04", "MECHX-FOUND-12"],
    "MECHX-INSTITUTIONAL-REFORM-RESPONSIBILITY": ["MECHX-FOUND-07", "MECHX-FOUND-12"],
    "MECHX-MINISTRY-CORPORATION-SPLIT-REGULATORY-ASSET-TRANSFER": ["MECHX-FOUND-07", "MECHX-FOUND-09"],
    "MECHX-MILITARY-SECURITY-COMMAND": ["MECHX-FOUND-06", "MECHX-FOUND-13"],
    "MECHX-CONSCRIPTION-DRAFT-EVASION-RESERVE-MEDICAL-BOARD": ["MECHX-FOUND-06", "MECHX-FOUND-02"],
    "MECHX-MILITARY-TRAINING-LOGISTICS-ACCIDENT-READINESS": ["MECHX-FOUND-06", "MECHX-FOUND-13"],
    "MECHX-DEMOBILIZATION-VETERAN-HOUSING-EMPLOYMENT": ["MECHX-FOUND-06", "MECHX-FOUND-02"],
    "MECHX-SECURITY-ORG-OVERLAP-PROCURACY-BORDER": ["MECHX-FOUND-06", "MECHX-FOUND-10"],
    "MECHX-COUNTERINTELLIGENCE-SABOTAGE-PENETRATION-ATTRIBUTION": ["MECHX-FOUND-06", "MECHX-FOUND-13"],
    "MECHX-GRASSROOTS-CADRE-MOTIVE": ["MECHX-FOUND-02", "MECHX-FOUND-11"],
    "MECHX-PARTY-DISCIPLINE-CORRUPTION-INSPECTION": ["MECHX-FOUND-12", "MECHX-FOUND-11"],
    "MECHX-CULTURE-IDEOLOGY-MEDIA": ["MECHX-FOUND-04", "MECHX-FOUND-14"],
    "MECHX-CREATIVE-UNION-CENSORSHIP-SAMIZDAT-INTELLIGENTSIA": ["MECHX-FOUND-04", "MECHX-FOUND-14"],
    "MECHX-PARTY-SCHOOL-THEORY-CURRICULUM-LEGITIMACY": ["MECHX-FOUND-11", "MECHX-FOUND-14"],
    "MECHX-HIGHER-EDUCATION-YOUTH-ASSIGNMENT-IDEOLOGY": ["MECHX-FOUND-03", "MECHX-FOUND-14"],
    "MECHX-SCHOOL-TEXTBOOK-IDEOLOGY-LANGUAGE-CURRICULUM": ["MECHX-FOUND-03", "MECHX-FOUND-14"],
    "MECHX-MEDIA-RUMOR-CREDIBILITY-FACT-CHECK": ["MECHX-FOUND-04", "MECHX-FOUND-12"],
    "MECHX-COPIER-FAX-MAGNETIC-MEDIA-INFORMAL-DIFFUSION": ["MECHX-FOUND-04", "MECHX-FOUND-12"],
    "MECHX-SOCIOLOGICAL-PUBLIC-OPINION-FEEDBACK-AGENDA": ["MECHX-FOUND-04", "MECHX-FOUND-12"],
    "MECHX-RELIGION-COMMUNITY-NATIONAL-IDENTITY": ["MECHX-FOUND-04", "MECHX-FOUND-05"],
    "MECHX-BORDER-ETHNIC-RELIGIOUS-DIASPORA-SECURITIZATION": ["MECHX-FOUND-05", "MECHX-FOUND-10"],
    "MECHX-NATIONALITIES-REPUBLIC-LANGUAGE": ["MECHX-FOUND-05", "MECHX-FOUND-08"],
    "MECHX-UNION-TREATY-SOVEREIGNTY-FISCAL-FEDERALISM": ["MECHX-FOUND-05", "MECHX-FOUND-07"],
    "MECHX-LANGUAGE-SCHOOL-CADRE-REPUBLIC-MOBILITY": ["MECHX-FOUND-05", "MECHX-FOUND-08"],
    "MECHX-INTERNATIONAL-EXTERNAL-ORGS": ["MECHX-FOUND-10", "MECHX-FOUND-13"],
    "MECHX-CMEA-WARSAW-SPECIALIZATION-SETTLEMENT-OBLIGATION": ["MECHX-FOUND-13", "MECHX-FOUND-06"],
    "MECHX-CHINA-REFORM-COMPARATIVE-LEARNING-SOCIALIST-PATH": ["MECHX-FOUND-13", "MECHX-FOUND-11"],
    "MECHX-CUSTOMS-BORDER-TRADE-SMUGGLING-PORTS": ["MECHX-FOUND-10", "MECHX-FOUND-05"],
    "MECHX-INTERNATIONAL-LABOR-LEFT-PARTY-SOLIDARITY": ["MECHX-FOUND-13", "MECHX-FOUND-11"],
    "MECHX-INTERNATIONAL-FINANCE-DEBT-CONDITIONALITY": ["MECHX-FOUND-10", "MECHX-FOUND-13"],
    "MECHX-JOINT-VENTURE-FOREIGN-CAPITAL-LICENSE-SOVEREIGNTY": ["MECHX-FOUND-13", "MECHX-FOUND-09"],
    "MECHX-FOREIGN-CONTACT-TOURISM-DEFECTION-CULTURAL-EXCHANGE": ["MECHX-FOUND-14", "MECHX-FOUND-13"],
    "MECHX-SPORTS-SOFTPOWER-DOPING-SCANDAL-FUNDING": ["MECHX-FOUND-14", "MECHX-FOUND-13"],
    "MECHX-SCIENCE-PRODUCTIVITY-KNOWLEDGE": ["MECHX-FOUND-03", "MECHX-FOUND-09"],
    "MECHX-EXPORT-CONTROL-TECH-EMBARGO-IMPORT-SUBSTITUTION": ["MECHX-FOUND-03", "MECHX-FOUND-13"],
    "MECHX-SCIENCE-CONTRACT-PILOT-PRODUCTION-TRANSFER": ["MECHX-FOUND-03", "MECHX-FOUND-09"],
    "MECHX-CLOSED-CITY-DEFENSE-CONVERSION-SECRECY": ["MECHX-FOUND-03", "MECHX-FOUND-09"],
    "MECHX-DEFENSE-CONVERSION-PROCUREMENT-CLOSED-CITY-STANDARDS": ["MECHX-FOUND-06", "MECHX-FOUND-09"],
    "MECHX-LEGAL-ORDER-CRIME": ["MECHX-FOUND-10", "MECHX-FOUND-14"],
    "MECHX-ADMINISTRATIVE-LAW-COURT-ENFORCEMENT-COMPENSATION": ["MECHX-FOUND-10", "MECHX-FOUND-12"],
    "MECHX-CITIZEN-LETTERS-PROCURACY-ARBITRATION-CORRECTION": ["MECHX-FOUND-12", "MECHX-FOUND-07"],
    "MECHX-ECOLOGICAL-MOVEMENT-POLLUTION-COMPENSATION": ["MECHX-FOUND-04", "MECHX-FOUND-05"],
    "MECHX-ECOLOGY-EMERGENCY-INDUSTRIAL-SAFETY": ["MECHX-FOUND-04", "MECHX-FOUND-05"],
    "MECHX-WAGE-TARIFF-NORM-BONUS-LABOR-BOOK-HOARDING": ["MECHX-FOUND-01", "MECHX-FOUND-02"],
    "MECHX-VOCATIONAL-RETRAINING-LABOR-REALLOCATION-YOUTH": ["MECHX-FOUND-03", "MECHX-FOUND-08"],
    "MECHX-WHOLESALE-TRADE-SUPPLY-BASE-CONTRACT-RETAIL-STOCKOUT": ["MECHX-FOUND-15", "MECHX-FOUND-01"],
    "MECHX-TV-BROADCAST-EDITORIAL-RELAY-AUDIENCE-PEAK": ["MECHX-FOUND-04", "MECHX-FOUND-14"],
    "MECHX-TELEPHONE-TELEX-POSTAL-SWITCHBOARD-QUEUE": ["MECHX-FOUND-12", "MECHX-FOUND-04"],
    "MECHX-NEWSPRINT-PUBLISHING-PRINTING-DISTRIBUTION-REWORK": ["MECHX-FOUND-04", "MECHX-FOUND-13"],
    "MECHX-MATERIAL-BALANCE-GOSSNAB-NOMENCLATURE-PRIORITY": ["MECHX-FOUND-15", "MECHX-FOUND-09"],
    "MECHX-CAPITAL-CONSTRUCTION-TRUST-SUBCONTRACT-SNIP-DELAY": ["MECHX-FOUND-08", "MECHX-FOUND-02"],
    "MECHX-SBERBANK-HOUSEHOLD-SAVINGS-CONSUMER-CREDIT-OVERHANG": ["MECHX-FOUND-01", "MECHX-FOUND-15"],
    "MECHX-SANEPID-VACCINATION-DISEASE-SURVEILLANCE-RURAL-URBAN": ["MECHX-FOUND-02", "MECHX-FOUND-04"],
    "MECHX-LOCAL-SOVIET-COMMUNAL-BUDGET-PETITION-SERVICE": ["MECHX-FOUND-02", "MECHX-FOUND-12"],
    "MECHX-ENTERPRISE-PROCUREMENT-CONTRACT-ARBITRATION-PENALTY": ["MECHX-FOUND-09", "MECHX-FOUND-12"],
    "MECHX-ROAD-BRIDGE-MAINTENANCE-LOCAL-FUND-WINTER-REPAIR": ["MECHX-FOUND-08", "MECHX-FOUND-02"],
    "MECHX-PORT-MARITIME-SHIPPING-FOREIGN-TRADE-BOTTLENECK": ["MECHX-FOUND-15", "MECHX-FOUND-13"],
    "MECHX-CIVIL-AVIATION-AEROFLOT-REGIONAL-AIRPORT-QUEUE": ["MECHX-FOUND-08", "MECHX-FOUND-14"],
    "MECHX-INLAND-WATERWAY-RIVER-FLEET-LOCK-ICE-SEASON": ["MECHX-FOUND-15", "MECHX-FOUND-09"],
    "MECHX-URBAN-PUBLIC-TRANSPORT-TRAM-BUS-DEPOT-CROWDING": ["MECHX-FOUND-02", "MECHX-FOUND-08"],
    "MECHX-UTILITY-MAINTENANCE-DISPATCH-HEAT-WATER-POWER-QUEUE": ["MECHX-FOUND-02", "MECHX-FOUND-12"],
    "MECHX-MICROELECTRONICS-COMPUTER-HARDWARE-IMPORT-SUBSTITUTION": ["MECHX-FOUND-03", "MECHX-FOUND-09"],
    "MECHX-ASU-OGAS-PLANNING-DATA-STANDARD-SECRECY": ["MECHX-FOUND-04", "MECHX-FOUND-12"],
    "MECHX-MACHINE-TOOL-CNC-METROLOGY-QUALITY-UPGRADE": ["MECHX-FOUND-09", "MECHX-FOUND-03"],
    "MECHX-VNESHECONOMBANK-FOREX-SETTLEMENT-IMPORT-LICENSE": ["MECHX-FOUND-13", "MECHX-FOUND-01"],
    "MECHX-UN-DIPLOMACY-HUMAN-RIGHTS-DISARMAMENT-REPORTING": ["MECHX-FOUND-13", "MECHX-FOUND-10"],
    "MECHX-FOREIGN-BROADCAST-JAMMING-CORRESPONDENT-CULTURAL-PENETRATION": ["MECHX-FOUND-04", "MECHX-FOUND-14"],
    "MECHX-CONSTITUTION-ARTICLE6-AMENDMENT-COMMISSION": ["MECHX-FOUND-07", "MECHX-FOUND-11"],
    "MECHX-PRESIDENCY-APPARATUS-DECREE-PROTOCOL-INTERFACE": ["MECHX-FOUND-12", "MECHX-FOUND-07"],
    "MECHX-SUPREME-SOVIET-COMMITTEE-LEGISLATIVE-QUEUE": ["MECHX-FOUND-07", "MECHX-FOUND-12"],
    "MECHX-PARTY-REGISTRATION-MOJ-ELECTORAL-FINANCE-BALLOT": ["MECHX-FOUND-04", "MECHX-FOUND-07"],
    "MECHX-CPSU-PROPERTY-DUES-APPARATUS-BUDGET-TRANSFER": ["MECHX-FOUND-01", "MECHX-FOUND-11"],
    "MECHX-ENTERPRISE-PARTY-CELL-MANAGEMENT-BOUNDARY": ["MECHX-FOUND-11", "MECHX-FOUND-09"],
    "MECHX-PLAN-REPORT-PRIPISKI-BONUS-AUDIT": ["MECHX-FOUND-12", "MECHX-FOUND-09"],
    "MECHX-ARCHIVE-REHABILITATION-PARTY-HISTORY-COMMISSION": ["MECHX-FOUND-04", "MECHX-FOUND-11"],
    "MECHX-MVD-CORRECTION-AMNESTY-RECIDIVISM-LABOR": ["MECHX-FOUND-10", "MECHX-FOUND-02"],
    "MECHX-CINEMA-VIDEO-SALON-FILM-DISTRIBUTION-YOUTH": ["MECHX-FOUND-14", "MECHX-FOUND-04"],
    "MECHX-TRADE-UNION-SANATORIUM-VOUCHER-ELITE-ACCESS": ["MECHX-FOUND-02", "MECHX-FOUND-11"],
    "MECHX-NORTHERN-SHIFT-LABOR-RESOURCE-INDIGENOUS-SUPPLY": ["MECHX-FOUND-13", "MECHX-FOUND-05"],
    "MECHX-GOSSTRAKH-INSURANCE-CROP-PROPERTY-COMPENSATION": ["MECHX-FOUND-01", "MECHX-FOUND-02"],
    "MECHX-BERYOZKA-HARD-CURRENCY-RETAIL-CERTIFICATE": ["MECHX-FOUND-13", "MECHX-FOUND-01"],
    "MECHX-LIBRARY-ZNANIE-LECTURE-BOOK-QUEUE": ["MECHX-FOUND-14", "MECHX-FOUND-04"],
    "MECHX-ZAGS-NOTARY-CIVIL-REGISTRY-HOUSING-DOCUMENT": ["MECHX-FOUND-12", "MECHX-FOUND-02"],
    "MECHX-COAL-MINE-SAFETY-GEOLOGY-METHANE-STRIKE": ["MECHX-FOUND-15", "MECHX-FOUND-02"],
    "MECHX-ARAL-COTTON-WATER-CHEMICAL-HEALTH": ["MECHX-FOUND-15", "MECHX-FOUND-05"],
    "MECHX-CONSUMER-SERVICE-BATH-LAUNDRY-REPAIR": ["MECHX-FOUND-02", "MECHX-FOUND-08"],
    "MECHX-PUBLIC-CATERING-CANTEEN-HYGIENE-SUBSIDY": ["MECHX-FOUND-15", "MECHX-FOUND-02"],
    "MECHX-HOUSING-COOP-DACHA-GARAGE-GARDEN-PLOT": ["MECHX-FOUND-02", "MECHX-FOUND-08"],
    "MECHX-POSTAL-SAVINGS-STATE-BOND-LOTTERY": ["MECHX-FOUND-01", "MECHX-FOUND-15"],
    "MECHX-FIRE-AMBULANCE-DISPATCH-URBAN-EMERGENCY": ["MECHX-FOUND-12", "MECHX-FOUND-02"],
    "MECHX-FORESTRY-TIMBER-PULP-PAPER-EXPORT-ECOLOGY": ["MECHX-FOUND-15", "MECHX-FOUND-13"],
    "MECHX-VETERINARY-LIVESTOCK-MEAT-EPIZOOTIC-INSPECTION": ["MECHX-FOUND-15", "MECHX-FOUND-02"],
    "MECHX-FISHERY-FLEET-COLDCHAIN-CANNERY-PROTEIN-SUPPLY": ["MECHX-FOUND-15", "MECHX-FOUND-13"],
    "MECHX-HYDROMET-WEATHER-FLOOD-DROUGHT-NAVIGATION-WARNING": ["MECHX-FOUND-12", "MECHX-FOUND-15"],
    "MECHX-SECONDARY-RAW-MATERIAL-RECYCLING-PACKAGING-SHORTAGE": ["MECHX-FOUND-09", "MECHX-FOUND-05"],
    "MECHX-LAB-INSTRUMENT-REAGENT-PILOT-BASE-TRANSFER": ["MECHX-FOUND-03", "MECHX-FOUND-09"],
    "MECHX-CONSUMER-GOODS-QUALITY-WARRANTY-TRADE-INSPECTION": ["MECHX-FOUND-09", "MECHX-FOUND-02"],
    "MECHX-BLOOD-TRANSFUSION-STERILIZATION-HOSPITAL-INFECTION": ["MECHX-FOUND-02", "MECHX-FOUND-12"],
    "MECHX-DISABILITY-PROSTHETIC-INVALID-LABOR-ACCESS": ["MECHX-FOUND-02", "MECHX-FOUND-06"],
    "MECHX-RATIONALIZER-INVENTOR-CERTIFICATE-PATENT-ROYALTY": ["MECHX-FOUND-03", "MECHX-FOUND-09"],
    "MECHX-MUSEUM-HERITAGE-MEMORIAL-LOCAL-IDENTITY": ["MECHX-FOUND-04", "MECHX-FOUND-05"],
    "MECHX-ADVERTISEMENT-PACKAGING-DESIGN-CONSUMER-EXPECTATION": ["MECHX-FOUND-04", "MECHX-FOUND-15"],
    "MECHX-SCHOOL-COMPUTER-PIONEER-PROGRAMMING-LITERACY": ["MECHX-FOUND-03", "MECHX-FOUND-14"],
    "MECHX-LIGHT-INDUSTRY-TEXTILE-GARMENT-FOOTWEAR": ["MECHX-FOUND-01", "MECHX-FOUND-02"],
    "MECHX-FURNITURE-WOODWORK-HOUSEHOLD-GOODS": ["MECHX-FOUND-02", "MECHX-FOUND-08"],
    "MECHX-CEMENT-BRICK-GLASS-PREFAB-PANEL-CONSTRUCTION": ["MECHX-FOUND-08", "MECHX-FOUND-09"],
    "MECHX-GEODESY-CARTOGRAPHY-CADASTRE-URBAN-PLAN": ["MECHX-FOUND-12", "MECHX-FOUND-05"],
    "MECHX-NURSING-HOSPITAL-LINEN-SHIFT-SANITATION": ["MECHX-FOUND-02", "MECHX-FOUND-12"],
    "MECHX-SCHOOL-BOARDING-DORM-TEACHER-HOUSING": ["MECHX-FOUND-03", "MECHX-FOUND-02"],
    "MECHX-PHARMACEUTICAL-PRODUCTION-ANTIBIOTIC-VIAL-QUALITY": ["MECHX-FOUND-02", "MECHX-FOUND-15"],
    "MECHX-HOUSEHOLD-CHEMICAL-SOAP-DETERGENT-HYGIENE": ["MECHX-FOUND-02", "MECHX-FOUND-15"],
    "MECHX-SEWERAGE-WASTE-WATER-TREATMENT-SANITATION": ["MECHX-FOUND-02", "MECHX-FOUND-05"],
    "MECHX-PASSENGER-RAIL-TICKET-HOLIDAY-MOBILITY": ["MECHX-FOUND-08", "MECHX-FOUND-05"],
    "MECHX-DENTAL-OPTICAL-HEARING-PRIMARY-CARE": ["MECHX-FOUND-02", "MECHX-FOUND-01"],
    "MECHX-FUNERAL-CEMETERY-MORTUARY-RITUAL-SERVICE": ["MECHX-FOUND-02", "MECHX-FOUND-04"],
    "MECHX-APARTMENT-ELEVATOR-STAIRWELL-GARBAGE-CHUTE": ["MECHX-FOUND-02", "MECHX-FOUND-12"],
    "MECHX-DOMESTIC-GAS-STOVE-CYLINDER-SAFETY": ["MECHX-FOUND-02", "MECHX-FOUND-12"],
    "MECHX-BAKERY-FLOUR-MILL-BREAD-DAILY-SUPPLY": ["MECHX-FOUND-15", "MECHX-FOUND-01"],
    "MECHX-DAIRY-MILK-COLLECTION-PASTEURIZATION-CHILD-NUTRITION": ["MECHX-FOUND-15", "MECHX-FOUND-02"],
    "MECHX-PIONEER-CAMP-SUMMER-CHILD-YOUTH-LEISURE": ["MECHX-FOUND-03", "MECHX-FOUND-11"],
    "MECHX-RURAL-CONSUMER-COOP-PARCEL-CATALOG-ORDER": ["MECHX-FOUND-15", "MECHX-FOUND-08"],
    "MECHX-COURTYARD-PLAYGROUND-GREEN-SUBBOTNIK": ["MECHX-FOUND-02", "MECHX-FOUND-12"],
    "MECHX-TV-RADIO-ANTENNA-REPAIR-AMATEUR-CLUB": ["MECHX-FOUND-04", "MECHX-FOUND-14"],
    "MECHX-PHOTO-STUDIO-DOCUMENT-FAMILY-ARCHIVE": ["MECHX-FOUND-12", "MECHX-FOUND-04"],
    "MECHX-BICYCLE-MOTORCYCLE-SPAREPART-PERSONAL-MOBILITY": ["MECHX-FOUND-08", "MECHX-FOUND-02"],
    "MECHX-CONSUMER-RENTAL-PROKAT-WEDDING-SPORT-TOOLS": ["MECHX-FOUND-02", "MECHX-FOUND-15"],
    "MECHX-WAREHOUSE-INVENTORY-WEIGHING-SHRINKAGE-AUDIT": ["MECHX-FOUND-09", "MECHX-FOUND-12"],
    "MECHX-TAXI-FUEL-STATION-AUTO-SERVICE-PRIVATE-CAR": ["MECHX-FOUND-08", "MECHX-FOUND-02"],
    "MECHX-MATERNITY-WOMENS-CONSULTATION-ABORTION-CLINIC": ["MECHX-FOUND-02", "MECHX-FOUND-03"],
    "MECHX-KINDERGARTEN-TOY-SANITATION-PARENT-FEE": ["MECHX-FOUND-02", "MECHX-FOUND-03"],
    "MECHX-WORKWEAR-PPE-LAUNDRY-ISSUE-SAFETY": ["MECHX-FOUND-09", "MECHX-FOUND-02"],
    "MECHX-SOYUZPECHAT-KIOSK-PERIODICAL-SUBSCRIPTION": ["MECHX-FOUND-04", "MECHX-FOUND-14"],
    "MECHX-NARCOLOGY-DISPENSARY-ALCOHOL-TREATMENT-WORKPLACE": ["MECHX-FOUND-01", "MECHX-FOUND-02"],
    "MECHX-POLICY-IMPACT-LEGAL-FISCAL-CONCURRENCE": ["MECHX-FOUND-12", "MECHX-FOUND-07"],
    "MECHX-GOSPLAN-CONTROL-FIGURES-BALANCE-REVISION": ["MECHX-FOUND-01", "MECHX-FOUND-08"],
    "MECHX-INFRA-PROJECT-DESIGN-TRUST-EXPROPRIATION-SEASON": ["MECHX-FOUND-08", "MECHX-FOUND-01"],
    "MECHX-INDUSTRIAL-SITING-MONOTOWN-MIGRATION-REPUBLIC-QUOTA": ["MECHX-FOUND-08", "MECHX-FOUND-05"],
    "MECHX-MILITARY-POLITICAL-DEPARTMENT-OATH-OFFICER-COUNCIL": ["MECHX-FOUND-06", "MECHX-FOUND-07"],
    "MECHX-MILITARY-TRANSPORT-RAIL-MOBILIZATION-ECHELON": ["MECHX-FOUND-06", "MECHX-FOUND-13"],
    "MECHX-UNIVERSITY-PARTY-COMMITTEE-MARXISM-CHAIR-STUDENT-CLUB": ["MECHX-FOUND-03", "MECHX-FOUND-11"],
    "MECHX-EXPERT-OPINION-LEADER-EDITORIAL-ADVISORY": ["MECHX-FOUND-11", "MECHX-FOUND-12"],
    "MECHX-CONSTITUTIONAL-SUPERVISION-UNION-REPUBLIC-LAW": ["MECHX-FOUND-07", "MECHX-FOUND-05"],
    "MECHX-TITULAR-CADRE-BILINGUAL-OFFICE-LANGUAGE-LAW": ["MECHX-FOUND-05", "MECHX-FOUND-07"],
    "MECHX-GRAIN-PROCUREMENT-ELEVATOR-STORAGE-LOSS": ["MECHX-FOUND-01", "MECHX-FOUND-14"],
    "MECHX-FOREIGN-TRADE-CONTRACT-MISSION-QUALITY-ARBITRATION": ["MECHX-FOUND-10", "MECHX-FOUND-09"],
    "MECHX-NEIGHBORHOOD-DRUZHINA-JUVENILE-MILITIA": ["MECHX-FOUND-12", "MECHX-FOUND-04"],
    "MECHX-SOLDIER-FAMILY-MAIL-LEAVE-GARRISON-SUPPLY": ["MECHX-FOUND-06", "MECHX-FOUND-02"],
    "MECHX-PALACE-CULTURE-RED-CORNER-LECTURE-AMATEUR": ["MECHX-FOUND-11", "MECHX-FOUND-04"],
    "MECHX-PRICE-INSPECTION-RETAIL-TAG-RATION-AUDIT": ["MECHX-FOUND-01", "MECHX-FOUND-12"],
    "MECHX-ENTERPRISE-INSOLVENCY-ARBITRATION-LIQUIDATION": ["MECHX-FOUND-01", "MECHX-FOUND-12"],
    "MECHX-LEGAL-CONSULTATION-ADVOCACY-COURT-EXECUTION": ["MECHX-FOUND-07", "MECHX-FOUND-12"],
    "MECHX-OVIR-PASSPORT-INVITATION-EXIT-TRAVEL": ["MECHX-FOUND-10", "MECHX-FOUND-14"],
    "MECHX-SOLDIERS-MOTHERS-CASUALTY-NOTIFICATION-MEDICAL": ["MECHX-FOUND-06", "MECHX-FOUND-02"],
    "MECHX-STUDENT-CONSTRUCTION-BRIGADE-KOMSOMOL-LABOR": ["MECHX-FOUND-03", "MECHX-FOUND-08"],
    "MECHX-RELIGIOUS-AFFAIRS-COUNCIL-REGISTRATION-PROPERTY": ["MECHX-FOUND-04", "MECHX-FOUND-05"],
    "MECHX-SEISMOLOGY-GEOLOGICAL-HAZARD-RELOCATION": ["MECHX-FOUND-02", "MECHX-FOUND-08"],
    "MECHX-HOUSEHOLD-BUDGET-SURVEY-CONSUMER-BASKET": ["MECHX-FOUND-01", "MECHX-FOUND-04"],
    "MECHX-ENTERPRISE-ARREARS-CLEARING-OFFSET": ["MECHX-FOUND-01", "MECHX-FOUND-09"],
    "MECHX-TOLKACH-SUPPLY-EXPEDITER-PLAN-OFF": ["MECHX-FOUND-15", "MECHX-FOUND-12"],
    "MECHX-HOUSEHOLD-TELEPHONE-INSTALLATION-SUBSCRIBER-LINE": ["MECHX-FOUND-12", "MECHX-FOUND-04"],
    "MECHX-PRIMARY-PARTY-MEETING-CRITICISM-DISCIPLINE": ["MECHX-FOUND-11", "MECHX-FOUND-12"],
    "MECHX-CADRE-DOSSIER-TRANSFER-ATTESTATION-ARCHIVE": ["MECHX-FOUND-12", "MECHX-FOUND-02"],
    "MECHX-OFFICER-ACADEMY-PROMOTION-PENSION-RESERVE": ["MECHX-FOUND-06", "MECHX-FOUND-02"],
    "MECHX-ADULT-EVENING-CORRESPONDENCE-EDUCATION": ["MECHX-FOUND-03", "MECHX-FOUND-09"],
    "MECHX-RURAL-CREDIT-SAVINGS-LOAN-COOP": ["MECHX-FOUND-01", "MECHX-FOUND-15"],
    "MECHX-UTILITY-METER-READING-ARREARS-TARIFF": ["MECHX-FOUND-02", "MECHX-FOUND-01"],
    "MECHX-SICK-LEAVE-VTEK-DISABILITY-ABSENTEEISM": ["MECHX-FOUND-02", "MECHX-FOUND-09"],
    "MECHX-POSTAL-PARCEL-REGISTERED-MONEY-ORDER": ["MECHX-FOUND-12", "MECHX-FOUND-04"],
    "MECHX-PEOPLES-CONTROL-COMMITTEE-INSPECTION-RAID": ["MECHX-FOUND-12", "MECHX-FOUND-07"],
    "MECHX-ARCHIVE-READING-ROOM-DECLASSIFICATION": ["MECHX-FOUND-04", "MECHX-FOUND-11"],
    "MECHX-ENTERPRISE-DORMITORY-HOSTEL-BED-ROTATION": ["MECHX-FOUND-08", "MECHX-FOUND-09"],
    "MECHX-VETERINARY-PHARMACY-VACCINE-RURAL-SUPPLY": ["MECHX-FOUND-15", "MECHX-FOUND-02"],
    "MECHX-STATISTICAL-FORM-DEADLINE-REPORTING-BURDEN": ["MECHX-FOUND-12", "MECHX-FOUND-09"],
    "MECHX-HOUSING-EXCHANGE-PROPISKA-SWAP-BUREAU": ["MECHX-FOUND-02", "MECHX-FOUND-08"],
    "MECHX-INTERNAL-PASSPORT-ADDRESS-HOTEL-REGISTRATION": ["MECHX-FOUND-12", "MECHX-FOUND-07"],
    "MECHX-LABOR-DISPUTE-COMMISSION-DISMISSAL-BOOK": ["MECHX-FOUND-09", "MECHX-FOUND-02"],
    "MECHX-COMRADE-COURT-PUBLIC-CENSURE-WORKPLACE": ["MECHX-FOUND-12", "MECHX-FOUND-07"],
    "MECHX-DOSAAF-PRECONSCRIPTION-DRIVING-RADIO-SHOOTING": ["MECHX-FOUND-06", "MECHX-FOUND-03"],
    "MECHX-CONSUMER-COMPLAINT-BOOK-RETURN-WARRANTY": ["MECHX-FOUND-12", "MECHX-FOUND-01"],
    "MECHX-SOCIALIST-COMPETITION-HONOR-BOARD-WALL-NEWSPAPER": ["MECHX-FOUND-11", "MECHX-FOUND-09"],
    "MECHX-WIRED-RADIO-LOUDSPEAKER-VILLAGE-ANNOUNCEMENT": ["MECHX-FOUND-04", "MECHX-FOUND-12"],
    "MECHX-KOMANDIROVKA-TRAVEL-ORDER-PERDIEM-HOTEL": ["MECHX-FOUND-12", "MECHX-FOUND-01"],
    "MECHX-CASH-ADVANCE-EXPENSE-REPORT-AUDIT": ["MECHX-FOUND-01", "MECHX-FOUND-12"],
    "MECHX-MATERIAL-GATE-PASS-GUARD-WAREHOUSE": ["MECHX-FOUND-15", "MECHX-FOUND-10"],
    "MECHX-TYPING-POOL-STENO-CARBON-COPY-FILE": ["MECHX-FOUND-12", "MECHX-FOUND-07"],
    "MECHX-TRANSLATION-INTERPRETER-FOREIGN-CABLE": ["MECHX-FOUND-13", "MECHX-FOUND-12"],
    "MECHX-AUTHOR-CONTRACT-ROYALTY-PRINT-RUN": ["MECHX-FOUND-04", "MECHX-FOUND-13"],
    "MECHX-KOLKHOZ-MACHINE-REPAIR-HARVEST-DEADLINE": ["MECHX-FOUND-15", "MECHX-FOUND-01"],
    "MECHX-ALIMONY-WAGE-DEDUCTION-BAILIFF-FAMILY": ["MECHX-FOUND-07", "MECHX-FOUND-02"],
    "MECHX-PARTY-CANDIDATE-MEMBER-RECOMMENDATION-CARD": ["MECHX-FOUND-11", "MECHX-FOUND-02"],
    "MECHX-INSTITUTION-SEAL-ARCHIVE-ASSET-LEGAL-SUCCESSION": ["MECHX-FOUND-12", "MECHX-FOUND-07"],
    "MECHX-SUPREME-SOVIET-ROLLCALL-QUORUM-AMENDMENT": ["MECHX-FOUND-07", "MECHX-FOUND-11"],
    "MECHX-CUSTOMS-CARGO-ORIGIN-QUARANTINE-CLEARANCE": ["MECHX-FOUND-13", "MECHX-FOUND-10"],
    "MECHX-RESEARCH-PILOT-BATCH-MINISTRY-ADOPTION": ["MECHX-FOUND-03", "MECHX-FOUND-09"],
    "MECHX-UNIVERSITY-ASSIGNMENT-MILITARY-CHAIR-DORM": ["MECHX-FOUND-03", "MECHX-FOUND-14"],
    "MECHX-MILITARY-RANGE-AMMUNITION-FUEL-AAR": ["MECHX-FOUND-06", "MECHX-FOUND-01"],
    "MECHX-TV-LIVE-BROADCAST-VIEWER-LETTER-RETRACTION": ["MECHX-FOUND-04", "MECHX-FOUND-12"],
    "MECHX-GOSPLAN-LIMIT-FONDY-SUPPLY-ORDER": ["MECHX-FOUND-01", "MECHX-FOUND-15"],
    "MECHX-LOCAL-SOVIET-ISPOLKOM-AGENDA-PETITION": ["MECHX-FOUND-12", "MECHX-FOUND-02"],
    "MECHX-UTILITY-WINTER-READINESS-PASSPORT-FUEL": ["MECHX-FOUND-15", "MECHX-FOUND-02"],
    "MECHX-SBERBANK-CASH-WAGE-BOND-LOTTERY": ["MECHX-FOUND-01", "MECHX-FOUND-02"],
    "MECHX-GOSSTRAKH-CLAIM-ADJUSTER-CROP-PROPERTY": ["MECHX-FOUND-01", "MECHX-FOUND-15"],
    "MECHX-TECHNICAL-SCHOOL-PRACTICUM-ENTERPRISE-MENTOR": ["MECHX-FOUND-03", "MECHX-FOUND-09"],
    "MECHX-SANITARY-MARKET-FOOD-LAB-CERTIFICATE": ["MECHX-FOUND-02", "MECHX-FOUND-15"],
    "MECHX-VEHICLE-INSPECTION-TRAFFIC-MILITIA-GARAGE": ["MECHX-FOUND-12", "MECHX-FOUND-10"],
}


HISTORICAL_PRESSURE_SOURCES = [
    {
        "month_id": "M11",
        "historical_pressure_source": "切尔诺贝利核事故压力源",
        "pressure_category": "核安全、工业纪律、信息公开、应急体系、国际压力",
        "soviet_system_entry_points": ["nuclear_safety", "disaster_response", "information_delay", "procuracy_supervision"],
        "minimum_backend_fields_to_check": ["industrial_safety", "emergency_management", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若安全检查、信息公开和应急改造提前形成，则改为核工业安全复查压力而非机械复刻事故结果。",
        "evidence_grade": "A",
        "quarter_node": "Q04",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M24",
        "historical_pressure_source": "阿富汗战争伤亡和撤军讨论压力源",
        "pressure_category": "军事士气、老兵安置、国际形象、财政挤出",
        "soviet_system_entry_points": ["afghan_war_burden", "veteran_reintegration", "military_morale", "international_environment"],
        "minimum_backend_fields_to_check": ["military_readiness_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若玩家提前有序撤军和安置，则转为老兵社会支持与华约信誉复查。",
        "evidence_grade": "A",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M26",
        "historical_pressure_source": "国家企业法与国家订货履约压力源",
        "pressure_category": "企业自主权、计划纪律、价格扭曲、财政补贴",
        "soviet_system_entry_points": ["enterprise_execution", "price_reform_pressure", "state_order_fulfillment"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "shortage_economy_state", "mechanism_gap_ledger"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若企业改革前置，则转为国家订货和价格配套复查。",
        "evidence_grade": "A",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M46",
        "historical_pressure_source": "苏联人民代表大会制度压力源",
        "pressure_category": "政治公开、党政边界、法制改革、媒体议程",
        "soviet_system_entry_points": ["constitutional_reform", "party_state_separation", "media_policy"],
        "minimum_backend_fields_to_check": ["constitutional_state", "political_faction_dynamics_state", "public_summary"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若宪制改革路径不同，则转为代表制改革方案的合法性复查。",
        "evidence_grade": "A",
        "quarter_node": "Q16",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M54",
        "historical_pressure_source": "东欧政治变化和华约声望压力源",
        "pressure_category": "华约、国际共运、军队疑虑、党内路线争论",
        "soviet_system_entry_points": ["warsaw_pact", "international_communist_movement", "military_morale", "party_line"],
        "minimum_backend_fields_to_check": ["external_economy_state", "military_political_mood_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若东欧局势被替代条件改变，则转为华约协调和国际共运声望复查。",
        "evidence_grade": "A",
        "quarter_node": "Q18",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M14",
        "historical_pressure_source": "媒体可信度和谣言替代压力源",
        "pressure_category": "公开性、事实核验、基层解释、谣言替代、群众预期",
        "soviet_system_entry_points": ["official_media_credibility", "rumor_substitution", "fact_check_capacity", "grassroots_explanation_network"],
        "minimum_backend_fields_to_check": ["public_summary", "review_queue", "mechanism_gap_ledger"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若事实核验和基层解释提前闭合，则转为媒体可信度复查而非机械触发社会动员。",
        "evidence_grade": "B",
        "quarter_node": "Q05",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M36",
        "historical_pressure_source": "合作社扩张和承包租赁压力源",
        "pressure_category": "合作社、承包租赁、价格套利、税收登记、服务业就业",
        "soviet_system_entry_points": ["cooperative_legalization", "lease_contracting", "price_arbitrage", "tax_registration_gap"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若准市场化改革提前进入保守登记和税收复查，则转为合作社税基与价格套利审计。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M48",
        "historical_pressure_source": "矿工工资供应和劳动集体行动压力源",
        "pressure_category": "工资拖欠、矿区供应、工会调停、劳动安全、基层治安",
        "soviet_system_entry_points": ["miner_strike_risk", "wage_arrears_visibility", "trade_union_mediation", "workplace_safety_grievance"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若工资、供应和劳动安全提前闭合，则转为劳动集体诉求吸收和矿区供应复查。",
        "evidence_grade": "B",
        "quarter_node": "Q16",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M50",
        "historical_pressure_source": "国际金融接触和外债信用条件压力源",
        "pressure_category": "国际金融机构接触、外债展期、信用条件、外汇、主权焦虑",
        "soviet_system_entry_points": ["imf_contact_channel", "world_bank_technical_mission", "external_debt_rollover", "credit_condition_pressure"],
        "minimum_backend_fields_to_check": ["external_economy_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若外部融资路径不同，则转为外债展期、技术建议和主权焦虑的条件化复查。",
        "evidence_grade": "B",
        "quarter_node": "Q17",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M31",
        "historical_pressure_source": "农村农资燃料和采购履约压力源",
        "pressure_category": "私人小块地、集体农庄激励、农机维修、化肥燃料、城市食品供给",
        "soviet_system_entry_points": ["private_plot_output", "kolkhoz_sovkhoz_incentive", "fertilizer_fuel_allocation", "machine_repair_station_capacity"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若农业投入和采购履约提前闭合，则转为城市食品供给、农机维修和粮食进口替代复查。",
        "evidence_grade": "B",
        "quarter_node": "Q11",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M38",
        "historical_pressure_source": "复员军人住房就业和军属安置压力源",
        "pressure_category": "复员军人、军官住房、军属安置、撤回驻军、就业岗位和地方户籍",
        "soviet_system_entry_points": ["demobilized_veteran_reintegration", "officer_housing_queue", "military_family_support", "withdrawn_garrison_resettlement"],
        "minimum_backend_fields_to_check": ["military_readiness_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若撤军和复员承接路径不同，则转为军官住房、地方就业和军属医疗保障复查。",
        "evidence_grade": "B",
        "quarter_node": "Q13",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M44",
        "historical_pressure_source": "政治俱乐部和人民阵线议程竞争压力源",
        "pressure_category": "政治俱乐部、人民阵线、非正式协会、法制吸收、媒体议程",
        "soviet_system_entry_points": ["political_club_activity", "popular_front_mobilization", "informal_association_registration", "agenda_competition_pressure"],
        "minimum_backend_fields_to_check": ["political_faction_dynamics_state", "public_summary", "mechanism_gap_ledger"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若社会组织提前纳入登记和法制吸收，则转为非正式协会登记、议程竞争和基层解释复查。",
        "evidence_grade": "B",
        "quarter_node": "Q15",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M58",
        "historical_pressure_source": "联盟条约谈判和共和国主权财政压力源",
        "pressure_category": "联盟条约、主权宣言、共和国财政留成、联盟财产权属、退出程序",
        "soviet_system_entry_points": ["union_treaty_negotiation", "sovereignty_declaration", "republic_budget_remittance", "all_union_property_dispute"],
        "minimum_backend_fields_to_check": ["constitutional_state", "external_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若共和国法权路径不同，则转为联盟财产权属、财政留成和退出程序歧义的替代复查。",
        "evidence_grade": "B",
        "quarter_node": "Q20",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M18",
        "historical_pressure_source": "城市供热水电和公共交通服务压力源",
        "pressure_category": "城市供热、水电中断、公共交通、维修积压、地方服务财政",
        "soviet_system_entry_points": ["district_heating_reliability", "water_power_outage", "public_transport_capacity", "municipal_repair_backlog"],
        "minimum_backend_fields_to_check": ["public_summary", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若城市服务提前稳定，则转为供热水电、公交运力和地方维修财政复查。",
        "evidence_grade": "B",
        "quarter_node": "Q06",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M33",
        "historical_pressure_source": "高校毕业分配和青年校园讨论压力源",
        "pressure_category": "高校扩招、毕业分配、青年住房、共青团网络、校园公开讨论",
        "soviet_system_entry_points": ["higher_education_expansion", "graduate_job_assignment", "student_housing_pressure", "campus_public_discussion"],
        "minimum_backend_fields_to_check": ["political_faction_dynamics_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若毕业分配和青年住房承接提前闭合，则转为高校扩招、共青团解释和校园讨论复查。",
        "evidence_grade": "B",
        "quarter_node": "Q11",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M41",
        "historical_pressure_source": "海关边贸和走私租金压力源",
        "pressure_category": "海关能力、边贸渠道、走私租金、口岸瓶颈、边境共和国财政",
        "soviet_system_entry_points": ["customs_capacity", "border_trade_channel", "smuggling_rent_network", "port_clearance_bottleneck"],
        "minimum_backend_fields_to_check": ["external_economy_state", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若边贸和海关稽查提前规范化，则转为口岸能力、边境财政和走私租金复查。",
        "evidence_grade": "B",
        "quarter_node": "Q14",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M63",
        "historical_pressure_source": "国际工人运动和外国共产党路线分歧压力源",
        "pressure_category": "国际工运、外国共产党、工会交流、欧洲共产主义分歧、团结援助预算",
        "soviet_system_entry_points": ["international_labor_solidarity", "foreign_communist_party_line", "eurocommunist_divergence", "trade_union_exchange"],
        "minimum_backend_fields_to_check": ["external_economy_state", "political_faction_dynamics_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若外国共产党路线压力被其他国际条件替代，则转为国际工运声望、工会交流和理论解释复查。",
        "evidence_grade": "B",
        "quarter_node": "Q21",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M20",
        "historical_pressure_source": "零售配给队列和单位福利分配压力源",
        "pressure_category": "零售商业、配给票证、消费队列、单位福利、家庭替代消费",
        "soviet_system_entry_points": ["retail_outlet_capacity", "ration_coupon_distribution", "consumer_queue_length", "workplace_welfare_distribution"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若零售供应提前稳定，则转为配给票证、单位福利和家庭替代消费的公平性复查。",
        "evidence_grade": "B",
        "quarter_node": "Q07",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M28",
        "historical_pressure_source": "住房建筑材料和未完工程压力源",
        "pressure_category": "住房竣工、建筑材料、未完工程、施工质量、住房分配公平",
        "soviet_system_entry_points": ["housing_completion_rate", "construction_material_shortage", "unfinished_project_stock", "construction_quality_defect"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若住房建设提前闭合，则转为建筑材料、维修队列和分配公平的质量复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M34",
        "historical_pressure_source": "国家银行现金非现金和储蓄悬空压力源",
        "pressure_category": "国家银行、现金非现金分割、工资基金、居民储蓄、企业结算拖欠",
        "soviet_system_entry_points": ["gosbank_credit_quota", "cash_noncash_split", "wage_fund_control", "household_savings_overhang"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若货币和工资基金承接提前稳定，则转为现金非现金结算、储蓄悬空和企业拖欠复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M43",
        "historical_pressure_source": "生态抗议污染补偿和生产停限产压力源",
        "pressure_category": "生态抗议、污染补偿、公共健康、工业排放、生产停限产",
        "soviet_system_entry_points": ["ecological_movement", "environmental_pollution", "pollution_health_effect", "compensation_policy"],
        "minimum_backend_fields_to_check": ["public_summary", "mechanism_gap_ledger", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若生态治理提前形成承接，则转为污染补偿、健康风险和生产限产的替代复查。",
        "evidence_grade": "B",
        "quarter_node": "Q15",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M52",
        "historical_pressure_source": "科研合同中试转化和采购规格错配压力源",
        "pressure_category": "科研合同、试制中试、专利激励、技术转让、企业吸收和采购规格",
        "soviet_system_entry_points": ["research_contracting", "pilot_production_capacity", "inventor_patent_incentive", "procurement_spec_mismatch"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "external_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若科研转化路径不同，则转为中试能力、企业吸收和采购规格错配复查。",
        "evidence_grade": "B",
        "quarter_node": "Q18",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M21",
        "historical_pressure_source": "养老金药品供应和基层门诊排队压力源",
        "pressure_category": "养老金、药品供应、基层门诊、老人照护、伤残待遇和转诊瓶颈",
        "soviet_system_entry_points": ["pension_payment_reliability", "pharmacy_drug_shortage", "polyclinic_queue_pressure", "elderly_care_burden"],
        "minimum_backend_fields_to_check": ["public_summary", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若社保和药品承接提前稳定，则转为养老金支付、基层门诊和老人照护负担复查。",
        "evidence_grade": "B",
        "quarter_node": "Q07",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M29",
        "historical_pressure_source": "耐用品排队维修和备件黑市压力源",
        "pressure_category": "耐用消费品、家电汽车排队、维修网点、备件、身份消费和黑市替代",
        "soviet_system_entry_points": ["consumer_durable_waitlist", "appliance_repair_capacity", "auto_purchase_queue", "spare_part_black_market"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若耐用品供应和维修体系提前闭合，则转为备件、保修服务和身份消费压力复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M39",
        "historical_pressure_source": "单一工业城市厂办社会和就业锁定压力源",
        "pressure_category": "单一工业城市、厂办社会、企业福利、区域就业、地方财政和产业锁定",
        "soviet_system_entry_points": ["monotown_dependency", "enterprise_social_service_burden", "regional_employment_lockin", "industrial_mono_profile"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若区域产业和厂办社会提前转型，则转为企业福利、地方财政和就业锁定复查。",
        "evidence_grade": "B",
        "quarter_node": "Q13",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M47",
        "historical_pressure_source": "群众来信申诉和检察仲裁纠错压力源",
        "pressure_category": "群众来信、申诉、检察监督、国家仲裁、行政纠错和报复风险",
        "soviet_system_entry_points": ["citizen_letter_volume", "petition_queue_pressure", "procuracy_review_channel", "state_arbitration_dispute"],
        "minimum_backend_fields_to_check": ["constitutional_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若来信申诉渠道提前闭合，则转为检察复查、仲裁纠错和报复防护复查。",
        "evidence_grade": "B",
        "quarter_node": "Q16",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M23",
        "historical_pressure_source": "妇女托幼家庭政策和生育趋势压力源",
        "pressure_category": "妇女劳动参与、托幼名额、产假家庭政策、家庭支持、离婚压力和生育趋势",
        "soviet_system_entry_points": ["women_shift_work_burden", "kindergarten_slot_shortage", "maternity_leave_policy", "family_support_transfer"],
        "minimum_backend_fields_to_check": ["public_summary", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若托幼和家庭政策提前形成承接，则转为妇女排班、家庭补助和生育趋势的替代复查。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M26",
        "historical_pressure_source": "党纪监察反腐审计和干部特权压力源",
        "pressure_category": "党纪监察、反腐案件、干部特权审计、巡查组压力、选择性整肃和财产申报缺口",
        "soviet_system_entry_points": ["party_control_commission_case", "anti_corruption_campaign", "cadre_privilege_audit", "inspection_team_pressure"],
        "minimum_backend_fields_to_check": ["political_faction_dynamics_state", "mechanism_gap_ledger", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若党纪监察提前程序化，则转为干部特权审计、财产申报和群众举报承接复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M36",
        "historical_pressure_source": "出口管制技术封锁和进口替代压力源",
        "pressure_category": "CoCom出口管制、技术封锁、非法采购、进口替代、军民两用许可和备件认证",
        "soviet_system_entry_points": ["cocom_export_control", "technology_embargo_pressure", "illegal_procurement_channel", "import_substitution_program"],
        "minimum_backend_fields_to_check": ["external_economy_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若外部技术封锁形态变化，则转为进口替代、备件认证和军民两用许可延迟复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M46",
        "historical_pressure_source": "军队演习训练后勤消耗和事故善后压力源",
        "pressure_category": "演习后勤消耗、训练事故、战备折损、军地协调、弹药燃油和事故补偿",
        "soviet_system_entry_points": ["exercise_logistics_consumption", "training_accident_rate", "readiness_degradation_risk", "civil_military_coordination"],
        "minimum_backend_fields_to_check": ["military_readiness_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若演习训练路径不同，则转为后勤消耗、事故补偿和战备折损的专项复查。",
        "evidence_grade": "B",
        "quarter_node": "Q16",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M54",
        "historical_pressure_source": "竞技体育奥运声望和禁药丑闻压力源",
        "pressure_category": "竞技体育投入、奥运奖牌预期、禁药丑闻、体育设施、群众体育和民族团结叙事",
        "soviet_system_entry_points": ["elite_sport_funding", "olympic_medal_expectation", "doping_scandal_risk", "sports_infrastructure_cost"],
        "minimum_backend_fields_to_check": ["external_economy_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若国际体育压力未显性化，则转为体育外访、群众体育设施和象征团结叙事复查。",
        "evidence_grade": "B",
        "quarter_node": "Q18",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M24",
        "historical_pressure_source": "税收预算利润上缴和共和国留成压力源",
        "pressure_category": "流转税征收、企业利润上缴、共和国收入留成、地方非正式收费和预算拖欠",
        "soviet_system_entry_points": ["turnover_tax_collection", "enterprise_profit_remittance", "republic_revenue_retention", "informal_local_fee_audit"],
        "minimum_backend_fields_to_check": ["external_economy_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若财政收入纪律提前稳定，则转为预算拖欠、地方收费和共和国留成争议复查。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M30",
        "historical_pressure_source": "人民代表选举和最高苏维埃议程竞争压力源",
        "pressure_category": "人民代表选举、最高苏维埃议程、代表问责、党内名单协调、竞选公开和立法否决",
        "soviet_system_entry_points": ["people_deputy_election_competition", "supreme_soviet_agenda_control", "deputy_accountability_session", "party_list_coordination"],
        "minimum_backend_fields_to_check": ["constitutional_state", "political_faction_dynamics_state", "public_summary"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若选举路径不同，则转为最高苏维埃议程控制、代表问责和党内名单协调复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M32",
        "historical_pressure_source": "铁路货运调度和车皮周转压力源",
        "pressure_category": "铁路货运调度、车皮周转、机车维修、燃料配给、跨共和国装车配额和货场拥堵",
        "soviet_system_entry_points": ["rail_freight_dispatch_priority", "rolling_stock_turnover", "locomotive_repair_backlog", "coal_fuel_allocation_for_rail"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若铁路调度提前闭合，则转为机车维修、燃料配给和跨区装车优先权复查。",
        "evidence_grade": "B",
        "quarter_node": "Q11",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M37",
        "historical_pressure_source": "基础教育教材语言课程和思想政治课压力源",
        "pressure_category": "中小学教材、俄语与共和国本族语课程、思想政治课、教师再培训和家长社区反馈",
        "soviet_system_entry_points": ["school_textbook_revision", "russian_republic_language_hours", "civic_ideology_lesson", "teacher_retraining_capacity"],
        "minimum_backend_fields_to_check": ["political_faction_dynamics_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若教材和语言政策未显性化，则转为教师培训、历史记忆课程和家长社区反馈复查。",
        "evidence_grade": "B",
        "quarter_node": "Q13",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M42",
        "historical_pressure_source": "反间防破坏证据归因和安全化过载压力源",
        "pressure_category": "反间案件、破坏归因证据、军工保密、外部渗透信号、内部结构原因闸和安全化过载",
        "soviet_system_entry_points": ["counterintelligence_case_review", "sabotage_attribution_evidence", "defense_plant_security_gap", "foreign_penetration_signal"],
        "minimum_backend_fields_to_check": ["political_faction_dynamics_state", "external_economy_state", "mechanism_gap_ledger"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若外部破坏证据不足，则转为内部结构原因、安全保密缺口和公开澄清程序复查。",
        "evidence_grade": "B",
        "quarter_node": "Q14",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M49",
        "historical_pressure_source": "工业劳动安全事故检查和停产整改压力源",
        "pressure_category": "劳动安全检查、工伤补偿、事故停产、安全设备短缺、车间申诉和工资基金扣减",
        "soviet_system_entry_points": ["workplace_safety_inspection", "industrial_injury_compensation", "accident_shutdown_order", "safety_equipment_shortage"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若工业事故未显性化，则转为劳动安全设备、车间申诉和工伤补偿承接复查。",
        "evidence_grade": "B",
        "quarter_node": "Q17",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M25",
        "historical_pressure_source": "基层党支部共青团推荐和入党参军动机压力源",
        "pressure_category": "基层党支部、基层苏维埃服务、共青团推荐、入党动机、参军动机和干部政治学习",
        "soviet_system_entry_points": ["party_cell_meeting_quality", "komsomol_recommendation_channel", "workplace_party_admission", "military_recruitment_motive"],
        "minimum_backend_fields_to_check": ["political_faction_dynamics_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若基层组织承接提前稳定，则转为党支部会议质量、共青团推荐和地方服务能力复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M35",
        "historical_pressure_source": "内务部经济犯罪侦办和治安队列压力源",
        "pressure_category": "内务部治安、经济犯罪侦办、社会主义财产盗窃、检察批准、法院队列和拘押过载",
        "soviet_system_entry_points": ["mvd_public_order_patrol", "obkhss_economic_crime_case", "socialist_property_theft", "procuracy_sanction_review"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "constitutional_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若治安经济犯罪压力未显性化，则转为经济犯罪侦办、检察批准和法院队列承接复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M45",
        "historical_pressure_source": "民防应急危险工厂检查和事故补偿压力源",
        "pressure_category": "民防演练、应急指挥、危险工厂检查、救援储备、事故补偿和地方公开",
        "soviet_system_entry_points": ["civil_defense_drill_compliance", "local_emergency_command_post", "hazardous_plant_inspection", "rescue_reserve_stockpile"],
        "minimum_backend_fields_to_check": ["public_summary", "mechanism_gap_ledger", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若事故压力源被提前治理吸收，则转为民防演练、救援储备和地方公开程序复查。",
        "evidence_grade": "B",
        "quarter_node": "Q15",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M27",
        "historical_pressure_source": "中央全会党代会路线授权和党章程序压力源",
        "pressure_category": "中央全会、党代会、路线授权、党章程序、代表名额和议题表决纪律",
        "soviet_system_entry_points": ["central_committee_plenum_mandate", "party_congress_delegate_quota", "party_program_revision", "statute_procedure_guard"],
        "minimum_backend_fields_to_check": ["political_faction_dynamics_state", "constitutional_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若党内路线授权提前闭合，则转为中央全会程序、代表名额和党章修订复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M40",
        "historical_pressure_source": "部委拆分监管局总公司和资产移交压力源",
        "pressure_category": "部委拆分、监管局与总公司、资产移交、干部转隶、预算接口和旧部委抵触",
        "soviet_system_entry_points": ["ministry_function_split", "regulatory_bureau_mandate", "state_corporation_balance_sheet", "asset_transfer_protocol"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "mechanism_gap_ledger", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若机构改革路径不同，则转为资产移交、干部岗位转隶和预算接口复查。",
        "evidence_grade": "B",
        "quarter_node": "Q14",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M51",
        "historical_pressure_source": "创作协会审查队列和地下出版压力源",
        "pressure_category": "作协影协剧协、编辑审查、出版配额、地下出版、知识界声望和禁演撤稿",
        "soviet_system_entry_points": ["writers_union_line_vote", "editorial_censorship_queue", "publishing_quota_allocation", "samizdat_tamizdat_flow"],
        "minimum_backend_fields_to_check": ["public_summary", "political_faction_dynamics_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若文化公开路径提前制度化，则转为出版配额、编辑审查和知识界座谈复查。",
        "evidence_grade": "B",
        "quarter_node": "Q17",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M55",
        "historical_pressure_source": "复印传真磁带录像和非正式信息扩散压力源",
        "pressure_category": "复印机、传真、磁带录像、计算机文件、编辑部转抄和非正式信息扩散",
        "soviet_system_entry_points": ["copier_access_control", "fax_transmission_channel", "magnetic_tape_video_flow", "computer_file_exchange"],
        "minimum_backend_fields_to_check": ["public_summary", "mechanism_gap_ledger", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若媒介扩散未显性化，则转为复印传真访问控制、事实核验和基层解释复查。",
        "evidence_grade": "B",
        "quarter_node": "Q19",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M57",
        "historical_pressure_source": "跨境民族宗教侨民网络和边防许可压力源",
        "pressure_category": "跨境民族亲缘、宗教侨民网络、侨民舆论、边防许可、跨境婚姻和地方安全化",
        "soviet_system_entry_points": ["cross_border_kinship_network", "religious_diaspora_contact", "diaspora_public_opinion", "border_permit_regime"],
        "minimum_backend_fields_to_check": ["constitutional_state", "external_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若跨境网络压力未显性化，则转为边防许可、宗教社区调停和侨民舆论复查。",
        "evidence_grade": "B",
        "quarter_node": "Q19",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M60",
        "historical_pressure_source": "合资外资硬通货账户和技术许可压力源",
        "pressure_category": "合资企业、外资合同、硬通货账户、技术许可、工资差距和主权审查",
        "soviet_system_entry_points": ["joint_venture_approval", "foreign_capital_contract", "hard_currency_accounting", "technology_license_clause"],
        "minimum_backend_fields_to_check": ["external_economy_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若合资外资路径不同，则转为硬通货账户、技术许可和主权审查委员会复查。",
        "evidence_grade": "B",
        "quarter_node": "Q20",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M22",
        "historical_pressure_source": "党校理论课程和政治经济学改革争论压力源",
        "pressure_category": "党校课程、科学共产主义、马列哲学、政治经济学、理论创新和干部解释能力",
        "soviet_system_entry_points": ["party_school_theory_curriculum", "scientific_communism_module", "political_economy_reform_debate", "cadre_explanation_capacity"],
        "minimum_backend_fields_to_check": ["political_faction_dynamics_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若理论课程承接提前稳定，则转为干部解释能力、政治经济学争论和基层学习复查。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M28",
        "historical_pressure_source": "社会学民意调查和专家反馈压力源",
        "pressure_category": "社会学调查、民意样本、编辑部来信、专家座谈、群众情绪测量和反馈失真",
        "soviet_system_entry_points": ["sociological_survey_sample", "public_opinion_panel", "editorial_letter_analysis", "expert_roundtable_signal"],
        "minimum_backend_fields_to_check": ["public_summary", "mechanism_gap_ledger", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若民意反馈机制未显性化，则转为编辑部来信、专家座谈和反馈失真复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M37",
        "historical_pressure_source": "中国改革比较和社会主义路径解释压力源",
        "pressure_category": "中国改革比较、使馆报告、政策试点观察、特区信息、意识形态争论和社会主义路径解释",
        "soviet_system_entry_points": ["china_reform_embassy_report", "comparative_policy_trial", "household_responsibility_observation", "special_zone_information"],
        "minimum_backend_fields_to_check": ["external_economy_state", "political_faction_dynamics_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若比较学习路径不同，则转为使馆报告、试点观察和意识形态路线争论复查。",
        "evidence_grade": "B",
        "quarter_node": "Q13",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M53",
        "historical_pressure_source": "经互会专业化转账卢布和华约义务压力源",
        "pressure_category": "经互会专业化分工、转账卢布结算、东欧供货、华约义务、能源换设备和社会主义市场比较",
        "soviet_system_entry_points": ["cmea_specialization_quota", "transferable_ruble_settlement", "east_europe_supply_commitment", "warsaw_pact_obligation_cost"],
        "minimum_backend_fields_to_check": ["external_economy_state", "military_readiness_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若经互会和华约压力未显性化，则转为专业化配额、转账卢布和能源换设备复查。",
        "evidence_grade": "B",
        "quarter_node": "Q18",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M56",
        "historical_pressure_source": "油气管道维修资源租金和硬通货压力源",
        "pressure_category": "油气部委配额、油田递减、管道维修、共和国资源租金、硬通货账户和冬季燃料优先权",
        "soviet_system_entry_points": ["oil_gas_ministry_quota", "field_depletion_rate", "pipeline_maintenance_backlog", "republic_resource_rent_claim"],
        "minimum_backend_fields_to_check": ["external_economy_state", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若能源压力形态不同，则转为管道维修、冬季燃料和共和国资源租金复查。",
        "evidence_grade": "B",
        "quarter_node": "Q19",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M61",
        "historical_pressure_source": "军工订货军转民采购和闭城就业压力源",
        "pressure_category": "军工订货、军转民采购、军代表验收、民品标准转化、闭城就业和军民两用质量缺口",
        "soviet_system_entry_points": ["defense_procurement_order", "conversion_procurement_plan", "military_representative_acceptance", "civilian_standard_conversion"],
        "minimum_backend_fields_to_check": ["military_readiness_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若军转民路径不同，则转为军代表验收、闭城就业缓冲和标准转化复查。",
        "evidence_grade": "B",
        "quarter_node": "Q21",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M31",
        "historical_pressure_source": "城市合作社服务许可质量和价格公示压力源",
        "pressure_category": "城市服务合作社许可、摊位租金、服务质量投诉、价格公示、合作社税票和市政检查",
        "soviet_system_entry_points": ["urban_service_cooperative_license", "market_stall_rent", "service_quality_complaint", "posted_price_compliance"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若城市合作社服务提前规范化，则转为质量投诉、价格公示和市政检查队列复查。",
        "evidence_grade": "B",
        "quarter_node": "Q11",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M34",
        "historical_pressure_source": "行政法法院立案和判决执行压力源",
        "pressure_category": "行政法申诉、法院立案、检察抗诉、判决执行、国家赔偿和地方机关抵触",
        "soviet_system_entry_points": ["administrative_case_filing", "court_docket_delay", "procuracy_protest_review", "judgment_enforcement_gap"],
        "minimum_backend_fields_to_check": ["constitutional_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若行政法路径未显性化，则转为法院案卷、检察抗诉和地方机关执行缺口复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M38",
        "historical_pressure_source": "人口普查迁移登记和劳动平衡统计压力源",
        "pressure_category": "人口普查、迁移登记、劳动平衡表、共和国人口报表、城市服务统计和抽样偏差",
        "soviet_system_entry_points": ["population_census_operation", "migration_registration_backlog", "labor_balance_table", "republic_demographic_report"],
        "minimum_backend_fields_to_check": ["public_summary", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若人口统计提前闭合，则转为迁移登记、劳动平衡和城市服务统计偏差复查。",
        "evidence_grade": "B",
        "quarter_node": "Q13",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M43",
        "historical_pressure_source": "农田水利土地改良和共和国水权压力源",
        "pressure_category": "农田水利、土地改良、排盐排水、灌溉泵站、土壤退化和共和国水权",
        "soviet_system_entry_points": ["irrigation_pump_station", "land_melioration_plan", "soil_salinity_drainage", "water_rights_between_republics"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "external_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若水利压力路径不同，则转为渠道维修、土壤盐碱和共和国水权协调复查。",
        "evidence_grade": "B",
        "quarter_node": "Q15",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M50",
        "historical_pressure_source": "持不同政见者出境签证和精神病院复查压力源",
        "pressure_category": "持不同政见者、精神病院滥用复查、出境签证、人权监督、拒签队列和侦控边界",
        "soviet_system_entry_points": ["dissident_public_statement", "psychiatric_abuse_review", "exit_visa_petition", "human_rights_monitoring_signal"],
        "minimum_backend_fields_to_check": ["constitutional_state", "external_economy_state", "mechanism_gap_ledger"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若异见和出境压力未显性化，则转为司法救济、侦控边界和人权监督信号复查。",
        "evidence_grade": "B",
        "quarter_node": "Q17",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M57",
        "historical_pressure_source": "征兵配额逃避兵役和预备役登记压力源",
        "pressure_category": "征兵配额、逃避兵役、学生缓征、体检豁免、预备役登记和军营欺凌申诉",
        "soviet_system_entry_points": ["conscription_quota_plan", "draft_evasion_signal", "student_deferment_policy", "medical_board_exemption"],
        "minimum_backend_fields_to_check": ["military_readiness_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若征兵压力未显性化，则转为缓征公平、体检委员会和预备役登记复查。",
        "evidence_grade": "B",
        "quarter_node": "Q19",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M32",
        "historical_pressure_source": "工资等级劳动定额和奖金基金压力源",
        "pressure_category": "工资等级表、劳动定额、奖金基金、劳动手册、隐性失业和企业留人",
        "soviet_system_entry_points": ["wage_tariff_grid", "labor_norm_revision", "bonus_fund_distribution", "hidden_unemployment_buffer"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若工资改革未显性化，则转为工资基金、劳动定额和企业留人复查。",
        "evidence_grade": "B",
        "quarter_node": "Q11",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M42",
        "historical_pressure_source": "职业再培训岗位再分配和地区就业压力源",
        "pressure_category": "职业技术教育、再培训、岗位再分配、青年技校、企业培训和地区就业转移",
        "soviet_system_entry_points": ["vocational_school_capacity", "worker_retraining_program", "job_reallocation_queue", "regional_employment_transfer"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若产业调整路径不同，则转为技校名额、岗位再分配和地区就业转移复查。",
        "evidence_grade": "B",
        "quarter_node": "Q14",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M30",
        "historical_pressure_source": "批发商业基地供销合同和零售断档压力源",
        "pressure_category": "批发商业基地、供销合同、商业部配货、仓库拨付、共和国留货和零售断档",
        "soviet_system_entry_points": ["wholesale_base_allocation", "supply_contract_backlog", "warehouse_release_order", "retail_stockout_risk"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若零售断档未显性化，则转为批发库存、供销合同和共和国留货复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M48",
        "historical_pressure_source": "电视广播排播地方转播和观众来信压力源",
        "pressure_category": "电视广播排播、直播延迟、地方转播、编辑口径、观众来信和舆论峰值",
        "soviet_system_entry_points": ["tv_schedule_priority", "live_broadcast_delay", "regional_relay_capacity", "audience_letter_spike"],
        "minimum_backend_fields_to_check": ["public_summary", "political_faction_dynamics_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若电视广播舆论未显性化，则转为排播口径、地方转播和观众来信复查。",
        "evidence_grade": "B",
        "quarter_node": "Q16",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M27",
        "historical_pressure_source": "电话电传邮政投递和机关总机压力源",
        "pressure_category": "电话交换机、电报电传、邮政投递、长途线路、机关总机和通信排队",
        "soviet_system_entry_points": ["telephone_exchange_capacity", "telex_queue_delay", "postal_delivery_backlog", "agency_switchboard_bottleneck"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若通信排队未显性化，则转为电话电传、邮政投递和机关总机瓶颈复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M52",
        "historical_pressure_source": "新闻纸印刷审读返工和地区投递压力源",
        "pressure_category": "新闻纸供应、印刷厂排产、报刊发行、审读返工、地区投递和纸张外汇",
        "soviet_system_entry_points": ["newsprint_supply_quota", "printing_house_schedule", "newspaper_distribution_route", "censor_review_rework"],
        "minimum_backend_fields_to_check": ["external_economy_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若报刊发行压力未显性化，则转为新闻纸配额、审读返工和地区投递复查。",
        "evidence_grade": "B",
        "quarter_node": "Q18",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M28",
        "historical_pressure_source": "物资平衡国家供应委员会和品种目录压力源",
        "pressure_category": "物资平衡表、国家供应委员会、品种目录、优先级配给、行业部申报和共和国留货",
        "soviet_system_entry_points": ["material_balance_table", "gossnab_allocation_order", "nomenclature_supply_list", "priority_supply_class"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若国家供应压力未显性化，则转为物资平衡、品种目录和共和国留货复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M39",
        "historical_pressure_source": "基本建设建筑信托和未完工程转结压力源",
        "pressure_category": "基本建设投资、建筑信托、分包队、SNiP规范、竣工验收和未完工程转结",
        "soviet_system_entry_points": ["capital_construction_limit", "construction_trust_capacity", "subcontract_brigade_queue", "completion_acceptance_delay"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若基本建设延期未显性化，则转为建筑信托、验收规范和未完工程转结复查。",
        "evidence_grade": "B",
        "quarter_node": "Q13",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M33",
        "historical_pressure_source": "居民储蓄消费信贷和购买力悬空压力源",
        "pressure_category": "居民储蓄银行、消费信贷、耐用品存款凭证、工资现金兑现、购买力悬空和挤兑预期",
        "soviet_system_entry_points": ["sberbank_savings_deposit", "consumer_credit_quota", "durable_goods_deposit_certificate", "household_purchasing_power_overhang"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若居民金融压力未显性化，则转为储蓄兑现、消费信贷和耐用品凭证复查。",
        "evidence_grade": "B",
        "quarter_node": "Q11",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M36",
        "historical_pressure_source": "卫生防疫站疫苗接种和疾病监测压力源",
        "pressure_category": "卫生防疫站、疫苗接种、传染病监测、冷链药品、农村卫生员和疫情谣言",
        "soviet_system_entry_points": ["sanepid_station_capacity", "vaccination_campaign_coverage", "infectious_disease_surveillance", "vaccine_cold_chain_gap"],
        "minimum_backend_fields_to_check": ["public_summary", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若疫情压力未显性化，则转为防疫站能力、疫苗冷链和卫生统计复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M29",
        "historical_pressure_source": "地方苏维埃公用服务预算和来信承办压力源",
        "pressure_category": "地方苏维埃、公用服务预算、街区维修、居民委员会、来信承办和共和国地方拨款",
        "soviet_system_entry_points": ["local_soviet_service_mandate", "communal_service_budget", "neighborhood_repair_brigade", "petition_assignment_queue"],
        "minimum_backend_fields_to_check": ["public_summary", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若地方服务压力未显性化，则转为公用预算、街区维修和来信承办队列复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M35",
        "historical_pressure_source": "企业采购供货合同仲裁和违约处罚压力源",
        "pressure_category": "企业采购申请、供货合同仲裁、违约罚款、计划外替代采购、流动资金和供货纪律复查",
        "soviet_system_entry_points": ["enterprise_procurement_request", "supply_contract_arbitration", "contract_penalty_assessment", "off_plan_substitute_purchase"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "shortage_economy_state", "mechanism_gap_ledger"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若采购合同争议未显性化，则转为供货纪律、违约罚款和替代采购复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M31",
        "historical_pressure_source": "公路桥梁养护地方道路基金和冬季抢修压力源",
        "pressure_category": "公路桥梁养护、地方道路基金、冬季抢修、客货绕行、交通民警疏导和桥梁封闭来信",
        "soviet_system_entry_points": ["road_bridge_maintenance_backlog", "local_road_fund_allocation", "winter_road_repair_capacity", "bus_truck_detour_cost"],
        "minimum_backend_fields_to_check": ["public_summary", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若道路桥梁压力未显性化，则转为地方道路基金、冬季抢修和通勤绕行复查。",
        "evidence_grade": "B",
        "quarter_node": "Q11",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M38",
        "historical_pressure_source": "港口海运外贸船期和滞港损失压力源",
        "pressure_category": "港口泊位、装卸队、集装箱短缺、外贸船期、港口共和国收费和滞港损失",
        "soviet_system_entry_points": ["port_berth_capacity", "stevedore_shift_allocation", "container_shortage", "foreign_trade_sailing_schedule"],
        "minimum_backend_fields_to_check": ["external_economy_state", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若港口拥堵未显性化，则转为外贸船期、装卸能力和港口共和国收费复查。",
        "evidence_grade": "B",
        "quarter_node": "Q13",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M34",
        "historical_pressure_source": "民航地区机场机队维修和航班排队压力源",
        "pressure_category": "民航航线优先级、地区机场容量、机队维修、航班延误、票价补贴和航空安全检查",
        "soviet_system_entry_points": ["aeroflot_route_priority", "regional_airport_capacity", "aircraft_maintenance_backlog", "flight_delay_queue"],
        "minimum_backend_fields_to_check": ["public_summary", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若民航排队未显性化，则转为地区机场容量、机队维修和票价补贴复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M37",
        "historical_pressure_source": "内河航运船闸冰期和散货调拨压力源",
        "pressure_category": "内河船队、船闸队列、冰期停航、粮木煤散货调拨、疏浚能力和河港仓储",
        "soviet_system_entry_points": ["river_fleet_availability", "waterway_lock_queue", "seasonal_ice_navigation_gap", "bulk_cargo_barge_allocation"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若内河航运瓶颈未显性化，则转为船闸冰期、散货调拨和疏浚能力复查。",
        "evidence_grade": "B",
        "quarter_node": "Q13",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M26",
        "historical_pressure_source": "城市公共交通车场维修和通勤拥挤压力源",
        "pressure_category": "公交车辆、有轨电车供电、车场维修、燃料配给、通勤拥挤和票价纪律",
        "soviet_system_entry_points": ["urban_transit_vehicle_availability", "tram_trolleybus_power_supply", "bus_depot_repair_queue", "commuter_crowding_index"],
        "minimum_backend_fields_to_check": ["public_summary", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若通勤拥挤未显性化，则转为公交维修、电车供电和票价纪律复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M29",
        "historical_pressure_source": "供热水电维修调度冬季抢修和区级责任压力源",
        "pressure_category": "维修调度队列、供热管网漏损、水电维修积压、冬季抢修、备件队列和区级责任",
        "soviet_system_entry_points": ["utility_dispatch_queue", "district_heat_pipe_loss", "water_power_repair_backlog", "winter_emergency_crew"],
        "minimum_backend_fields_to_check": ["public_summary", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若供热水电中断未显性化，则转为维修调度、备件队列和区级责任复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M40",
        "historical_pressure_source": "微电子计算机硬件进口设备和军民元件优先压力源",
        "pressure_category": "微电子制造、半导体设备进口、计算机硬件短缺、微处理器标准、军民元件优先级和电子维修",
        "soviet_system_entry_points": ["microelectronics_fabrication_yield", "semiconductor_equipment_import", "computer_hardware_shortage", "defense_civil_component_priority"],
        "minimum_backend_fields_to_check": ["external_economy_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若微电子瓶颈未显性化，则转为进口设备、军民元件优先级和硬件维修生态复查。",
        "evidence_grade": "B",
        "quarter_node": "Q14",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M32",
        "historical_pressure_source": "ASU计划数据标准保密审批和干部计算机素养压力源",
        "pressure_category": "自动化管理系统、OGAS遗产方案、部门数据标准、计划计算中心、保密审批和干部计算机素养",
        "soviet_system_entry_points": ["asu_enterprise_data_input", "departmental_data_standard", "planning_computer_center_capacity", "data_secrecy_clearance_delay"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若ASU数据标准压力未显性化，则转为计划计算中心、部门数据壁垒和干部计算机素养复查。",
        "evidence_grade": "B",
        "quarter_node": "Q11",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M41",
        "historical_pressure_source": "数控机床计量校准和质量升级压力源",
        "pressure_category": "数控机床、工业自动化、计量校准、GOST与ISO差距、精密轴承和自动化维修技工",
        "soviet_system_entry_points": ["cnc_machine_tool_capacity", "industrial_robot_cell", "metrology_calibration_queue", "precision_bearing_supply"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若数控质量升级压力未显性化，则转为计量校准、精密轴承和维修技工复查。",
        "evidence_grade": "B",
        "quarter_node": "Q14",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M44",
        "historical_pressure_source": "外经银行外汇结算进口许可证和主权信用档案压力源",
        "pressure_category": "外经银行硬通货账户、进口许可证、信用证延迟、清算货币错配、企业外汇留成和主权信用档案",
        "soviet_system_entry_points": ["vnesheconombank_hard_currency_account", "import_license_queue", "letter_of_credit_delay", "enterprise_forex_retention_claim"],
        "minimum_backend_fields_to_check": ["external_economy_state", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若外汇结算压力未显性化，则转为进口许可证、信用证延迟和企业外汇留成复查。",
        "evidence_grade": "B",
        "quarter_node": "Q15",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M46",
        "historical_pressure_source": "联合国人权报告裁军核查和外交声誉压力源",
        "pressure_category": "联合国大会外交、人权报告、裁军核查谈判、UNESCO与ILO渠道、国际法咨询和外交声誉",
        "soviet_system_entry_points": ["un_general_assembly_diplomacy", "human_rights_reporting_pressure", "disarmament_verification_negotiation", "international_law_advisory_note"],
        "minimum_backend_fields_to_check": ["external_economy_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若联合国人权和裁军压力未显性化，则转为国际法咨询、专门机构渠道和外交声誉复查。",
        "evidence_grade": "B",
        "quarter_node": "Q16",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M30",
        "historical_pressure_source": "境外广播外国记者文化流入和媒体接触监控压力源",
        "pressure_category": "境外短波广播、干扰台、外国记者证、西方录像带流入、文化交流筛查和媒体接触监控",
        "soviet_system_entry_points": ["shortwave_broadcast_jamming", "foreign_correspondent_accreditation", "western_video_cassette_flow", "kgb_media_contact_monitoring"],
        "minimum_backend_fields_to_check": ["public_summary", "political_faction_dynamics_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若境外广播和记者接触压力未显性化，则转为短波干扰、文化交流筛查和事实核验复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M50",
        "historical_pressure_source": "宪法修订委员会第六条和共和国宪法兼容压力源",
        "pressure_category": "宪法修订委员会、第六条条文、最高苏维埃票数、共和国宪法兼容、党领导原则和公开解释",
        "soviet_system_entry_points": ["constitutional_amendment_commission", "article6_revision_docket", "supreme_soviet_vote_count", "republic_constitution_compatibility"],
        "minimum_backend_fields_to_check": ["constitutional_state", "political_faction_dynamics_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若第六条和宪法修订未显性化，则转为党领导原则、共和国宪法兼容和公开解释复查。",
        "evidence_grade": "B",
        "quarter_node": "Q17",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M51",
        "historical_pressure_source": "总统机关总统令登记和部长会议接口压力源",
        "pressure_category": "总统机关编制、总统令登记、部长会议重叠、书记处接口、国家礼宾日程和行政令复查",
        "soviet_system_entry_points": ["presidential_apparatus_staffing", "decree_registry_control", "president_council_of_ministers_overlap", "secretariat_presidency_interface"],
        "minimum_backend_fields_to_check": ["constitutional_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若总统机关未设或路径不同，则转为最高执行接口、行政令复查和部长会议职责边界复查。",
        "evidence_grade": "B",
        "quarter_node": "Q17",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M47",
        "historical_pressure_source": "最高苏维埃委员会法律草案和专家听证压力源",
        "pressure_category": "最高苏维埃委员会、法律草案修正、专家听证、代表豁免、立法日程和行政兼容审查",
        "soviet_system_entry_points": ["supreme_soviet_committee_agenda", "draft_law_amendment_queue", "committee_expert_hearing", "executive_legal_compatibility"],
        "minimum_backend_fields_to_check": ["constitutional_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若立法队列未显性化，则转为委员会日程、草案修正和行政兼容审查复查。",
        "evidence_grade": "B",
        "quarter_node": "Q16",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M49",
        "historical_pressure_source": "政党登记司法部章程审查和选举准入压力源",
        "pressure_category": "政党登记、司法部章程审查、地区支部认证、竞选经费公开、选举委员会准入和党报版面",
        "soviet_system_entry_points": ["political_party_registration_docket", "justice_ministry_charter_review", "regional_branch_certification", "electoral_commission_ballot_access"],
        "minimum_backend_fields_to_check": ["constitutional_state", "political_faction_dynamics_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若政党登记未显性化，则转为政治俱乐部吸收、章程审查和选举准入程序复查。",
        "evidence_grade": "B",
        "quarter_node": "Q17",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M43",
        "historical_pressure_source": "苏共党产党费机关预算和资产移交压力源",
        "pressure_category": "苏共党产清册、党费收缴、党报出版社账户、机关工资预算、楼堂馆所移交和群众组织财务",
        "soviet_system_entry_points": ["cpsu_property_inventory", "party_dues_collection", "party_publishing_house_account", "apparatus_payroll_budget"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "constitutional_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若党产争议未显性化，则转为党费、党报账户、机关工资预算和资产清册复查。",
        "evidence_grade": "B",
        "quarter_node": "Q15",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M36",
        "historical_pressure_source": "企业党组织厂长边界和劳动集体会议压力源",
        "pressure_category": "企业党组织权限、厂长党委书记边界、劳动集体会议、生产会议政治口径、工厂共青团和去政治化争议",
        "soviet_system_entry_points": ["enterprise_party_cell_authority", "director_party_secretary_boundary", "labor_collective_meeting_pressure", "production_meeting_party_line"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "political_faction_dynamics_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若企业党组织边界未显性化，则转为厂长党委书记关系、劳动集体会议和生产政治口径复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M28",
        "historical_pressure_source": "计划报表虚报冒报验收证明和奖金审计压力源",
        "pressure_category": "计划完成报表、虚报冒报、验收证明、奖金审计、统计抽查和检察复核",
        "soviet_system_entry_points": ["plan_fulfillment_report", "pripiski_overstatement_signal", "acceptance_certificate_recheck", "bonus_audit_trigger"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "validation_rule_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若报表真实性压力未显性化，则转为国家验收、奖金基金和统计抽查复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M38",
        "historical_pressure_source": "档案调阅平反复查党史委员会和历史社团压力源",
        "pressure_category": "档案调阅、平反复查、党史委员会、家属来信、克格勃卷宗和历史社团",
        "soviet_system_entry_points": ["archive_access_request", "rehabilitation_case_review", "party_history_commission_docket", "kgb_file_declassification_queue"],
        "minimum_backend_fields_to_check": ["public_summary", "political_faction_dynamics_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若档案和平反压力未显性化，则转为党史委员会、家属来信和宣传解释复查。",
        "evidence_grade": "B",
        "quarter_node": "Q13",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M35",
        "historical_pressure_source": "内务部劳改赦免假释再犯和刑满就业压力源",
        "pressure_category": "内务部劳改设施、赦免假释、再犯率、刑满就业、看守所拥挤和社区治安",
        "soviet_system_entry_points": ["mvd_correction_facility_capacity", "amnesty_parole_docket", "recidivism_monitoring", "ex_prisoner_job_assignment"],
        "minimum_backend_fields_to_check": ["public_order_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若赦免和劳改压力未显性化，则转为看守所拥挤、刑满就业和社区治安复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M33",
        "historical_pressure_source": "电影录像厅青年观影外片配额和道德恐慌压力源",
        "pressure_category": "国家电影委员会、影片审查、录像厅、青年观影、外片配额和道德恐慌",
        "soviet_system_entry_points": ["goskino_approval_queue", "film_distribution_plan", "video_salon_spread", "youth_audience_shift"],
        "minimum_backend_fields_to_check": ["public_summary", "political_faction_dynamics_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若录像厅和外片配额压力未显性化，则转为电影发行、青年文化生活和宣传解释复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M26",
        "historical_pressure_source": "工会疗养券企业福利干部优先和公平感压力源",
        "pressure_category": "工会疗养券、职工休假、企业福利基金、干部优先、医疗疗养和公平感",
        "soviet_system_entry_points": ["trade_union_sanatorium_voucher", "worker_vacation_queue", "enterprise_welfare_fund", "nomenklatura_resort_access"],
        "minimum_backend_fields_to_check": ["welfare_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若疗养福利压力未显性化，则转为企业福利基金、医疗疗养容量和公平感来信复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M40",
        "historical_pressure_source": "北方轮班劳动资源营地补给航线和原住民社区压力源",
        "pressure_category": "北方轮班劳动、地区津贴、资源开发、补给航线、原住民社区和生态压力",
        "soviet_system_entry_points": ["northern_shift_labor_rotation", "regional_wage_coefficient", "resource_extraction_camp", "supply_air_route_dependency"],
        "minimum_backend_fields_to_check": ["external_economy_state", "ecology_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若北方开发压力未显性化，则转为地区津贴、补给航线和原住民社区影响复查。",
        "evidence_grade": "B",
        "quarter_node": "Q14",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M29",
        "historical_pressure_source": "国家保险农作物灾损财产理赔和财政再保险压力源",
        "pressure_category": "国家保险、农作物灾损、财产保险、事故赔付、道德风险和财政再保险",
        "soviet_system_entry_points": ["gosstrakh_premium_collection", "crop_loss_assessment", "property_insurance_claim", "accident_compensation_payout"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "welfare_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若保险赔付压力未显性化，则转为灾损评估、事故补偿和地方财政再保险复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M31",
        "historical_pressure_source": "白桦商店外汇券侨汇包裹和消费不平等压力源",
        "pressure_category": "白桦商店、外汇券、海员外交人员消费、侨汇包裹、特供不平等和黑市汇率",
        "soviet_system_entry_points": ["beryozka_hard_currency_store", "foreign_currency_certificate", "remittance_parcel_flow", "black_market_exchange_premium"],
        "minimum_backend_fields_to_check": ["external_economy_state", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若白桦和外汇券压力未显性化，则转为特供消费、侨汇包裹和黑市汇率复查。",
        "evidence_grade": "B",
        "quarter_node": "Q11",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M34",
        "historical_pressure_source": "图书馆知识协会讲座书刊排队和地方文化馆压力源",
        "pressure_category": "图书馆阅览室、知识协会讲座、书刊排队、禁书目录、读者会和地方文化馆",
        "soviet_system_entry_points": ["library_reading_room_capacity", "znanie_society_lecture_plan", "book_queue_shortage", "reader_circle_activity"],
        "minimum_backend_fields_to_check": ["public_summary", "political_faction_dynamics_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若图书馆和讲座压力未显性化，则转为书刊排队、读者会和地方文化馆复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M27",
        "historical_pressure_source": "民事登记公证婚姻离婚继承和住房登记压力源",
        "pressure_category": "民事登记、公证处、婚姻离婚、继承证明、住房登记和户籍材料衔接",
        "soviet_system_entry_points": ["zags_civil_status_registry", "notary_office_queue", "marriage_divorce_record", "housing_registration_document"],
        "minimum_backend_fields_to_check": ["welfare_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若民事文书压力未显性化，则转为公证队列、住房登记和护照办公室衔接复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M42",
        "historical_pressure_source": "煤矿安全地质勘探瓦斯事故和矿工行动压力源",
        "pressure_category": "煤矿安全、地质勘探、瓦斯事故、矿山设备、工会检查和矿工罢工风险",
        "soviet_system_entry_points": ["coal_mine_safety_inspection", "geological_survey_quality", "methane_accident_risk", "union_mine_safety_visit"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "public_order_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若煤矿安全压力未显性化，则转为设备磨损、工会安全巡查和矿工行动风险复查。",
        "evidence_grade": "B",
        "quarter_node": "Q15",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M39",
        "historical_pressure_source": "咸海棉花水权农药健康和共和国生态压力源",
        "pressure_category": "咸海水量、棉花单一种植、农药化肥、饮水健康、渔业损失和共和国水权",
        "soviet_system_entry_points": ["aral_sea_water_decline", "cotton_mono_crop_quota", "agrochemical_runoff_load", "drinking_water_health_risk"],
        "minimum_backend_fields_to_check": ["ecology_state", "republic_federalism_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若咸海和棉花水权压力未显性化，则转为灌溉排盐、饮水健康和共和国水权复查。",
        "evidence_grade": "B",
        "quarter_node": "Q13",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M25",
        "historical_pressure_source": "生活服务澡堂洗衣修鞋理发和小家电维修压力源",
        "pressure_category": "生活服务业、澡堂、洗衣修鞋、理发、家电小修和服务合作社",
        "soviet_system_entry_points": ["consumer_service_combine_capacity", "public_bathhouse_queue", "laundry_dry_cleaning_slot", "small_appliance_repair_kiosk"],
        "minimum_backend_fields_to_check": ["welfare_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若生活服务压力未显性化，则转为澡堂洗衣、修鞋理发和小修摊点复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M24",
        "historical_pressure_source": "公共食堂工厂餐厅学校供餐和卫生检查压力源",
        "pressure_category": "公共食堂、工厂餐厅、学校供餐、卫生检查、价格补贴和副食短缺",
        "soviet_system_entry_points": ["public_catering_seat_capacity", "factory_canteen_supply", "school_meal_menu_quality", "sanitary_inspection_score"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "welfare_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若公共餐饮压力未显性化，则转为工厂餐厅、学校供餐和卫生检查复查。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M37",
        "historical_pressure_source": "住房合作社别墅菜园车库和准私产争议压力源",
        "pressure_category": "住房合作社、别墅菜园、车库排队、建材配给、准私产争议和地方审批",
        "soviet_system_entry_points": ["housing_cooperative_share", "dacha_garden_plot_allocation", "garage_queue_permit", "quasi_property_dispute"],
        "minimum_backend_fields_to_check": ["welfare_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若住房合作社和菜园车库压力未显性化，则转为建材配给、地方土地审批和准私产争议复查。",
        "evidence_grade": "B",
        "quarter_node": "Q13",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M23",
        "historical_pressure_source": "邮政储蓄国债彩票汇款队列和财政信用压力源",
        "pressure_category": "邮政储蓄、国债认购、彩票销售、汇款队列、家庭现金回笼和财政信用",
        "soviet_system_entry_points": ["postal_savings_window", "state_bond_subscription", "lottery_ticket_sale", "money_transfer_queue"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若邮政储蓄和国债彩票压力未显性化，则转为家庭现金回笼、汇款队列和财政信用复查。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M22",
        "historical_pressure_source": "消防急救调度电话医院接收和城市事故压力源",
        "pressure_category": "消防队、急救站、调度电话、医院接收、危险建筑、城市事故和地方应急",
        "soviet_system_entry_points": ["fire_brigade_response_time", "ambulance_station_coverage", "emergency_dispatch_call_queue", "hospital_intake_bottleneck"],
        "minimum_backend_fields_to_check": ["public_order_state", "welfare_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若消防急救压力未显性化，则转为危险建筑、调度电话队列和医院接收瓶颈复查。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M45",
        "historical_pressure_source": "林业木材纸浆造纸出口材和生态复育压力源",
        "pressure_category": "林业采伐、木材漂流、纸浆造纸、森林火灾、出口材和生态复育",
        "soviet_system_entry_points": ["forestry_cutting_quota", "timber_float_transport", "pulp_paper_capacity", "forest_fire_risk"],
        "minimum_backend_fields_to_check": ["ecology_state", "external_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若林业纸浆压力未显性化，则转为采伐限额、纸张供应和造林复育复查。",
        "evidence_grade": "B",
        "quarter_node": "Q15",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M30",
        "historical_pressure_source": "兽医畜牧肉品检疫和人畜共患病压力源",
        "pressure_category": "兽医站、畜牧防疫、肉品检疫、集体农庄牲畜损耗和人畜共患病",
        "soviet_system_entry_points": ["veterinary_station_capacity", "livestock_vaccination_coverage", "meat_inspection_queue", "zoonotic_disease_signal"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "welfare_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若畜牧防疫压力未显性化，则转为肉品检疫、屠宰卫生和牲畜损耗复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M32",
        "historical_pressure_source": "渔业冷链罐头蛋白供应和共和国配额压力源",
        "pressure_category": "远洋渔业、渔船维修、冷链港储、罐头厂、居民蛋白供应和共和国渔业配额",
        "soviet_system_entry_points": ["fishery_fleet_availability", "trawler_repair_backlog", "fish_coldchain_port_storage", "cannery_capacity"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "external_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若渔业冷链压力未显性化，则转为渔船维修、港储冷链和鱼罐头供应复查。",
        "evidence_grade": "B",
        "quarter_node": "Q11",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M18",
        "historical_pressure_source": "水文气象洪旱冰情和灾害预警压力源",
        "pressure_category": "水文气象、洪水预警、旱情预报、冰情航行、农业气象服务和灾害保险",
        "soviet_system_entry_points": ["hydromet_forecast_accuracy", "flood_warning_lead_time", "drought_forecast_signal", "ice_navigation_advisory"],
        "minimum_backend_fields_to_check": ["emergency_management_state", "agriculture_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若洪旱冰情压力未显性化，则转为农业气象、内河航行和灾害保险衔接复查。",
        "evidence_grade": "B",
        "quarter_node": "Q06",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M36",
        "historical_pressure_source": "二次原料回收包装短缺和生态节约压力源",
        "pressure_category": "二次原料回收、废纸废金属玻璃、包装短缺、居民回收网点和生态节约",
        "soviet_system_entry_points": ["secondary_raw_material_collection", "waste_paper_recovery", "scrap_metal_glass_return", "packaging_material_shortage"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "ecology_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若二次原料压力未显性化，则转为包装材料、回收网点和生态节约动员复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M44",
        "historical_pressure_source": "实验室仪器试剂中试和计量校准压力源",
        "pressure_category": "实验室仪器、试剂耗材、计量校准、中试基地、进口科研设备和维修技师",
        "soviet_system_entry_points": ["laboratory_instrument_availability", "reagent_consumable_shortage", "measurement_calibration_service", "pilot_base_experiment_slot"],
        "minimum_backend_fields_to_check": ["science_technology_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若实验室和中试压力未显性化，则转为试剂耗材、进口科研设备和维修技师复查。",
        "evidence_grade": "B",
        "quarter_node": "Q15",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M28",
        "historical_pressure_source": "消费品质量保修商检抽查和退换货压力源",
        "pressure_category": "消费品质量、保修承诺、商检抽查、退换货队列、产品召回和群众投诉",
        "soviet_system_entry_points": ["consumer_goods_defect_rate", "warranty_claim_queue", "trade_inspection_sampling", "return_exchange_backlog"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若消费品质量压力未显性化，则转为保修备件、商检抽查和群众投诉复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M21",
        "historical_pressure_source": "血站输血筛查灭菌和院内感染压力源",
        "pressure_category": "血站献血、输血筛查、医院灭菌、一次性针具、院内感染和手术延误",
        "soviet_system_entry_points": ["blood_bank_donor_queue", "transfusion_screening_capacity", "hospital_sterilization_cycle", "nosocomial_infection_signal"],
        "minimum_backend_fields_to_check": ["welfare_state", "public_order_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若输血和灭菌压力未显性化，则转为血站筛查、一次性针具和手术延误复查。",
        "evidence_grade": "B",
        "quarter_node": "Q07",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M41",
        "historical_pressure_source": "残障等级假肢工坊伤残军人和劳动安置压力源",
        "pressure_category": "残障等级评定、假肢工坊、无障碍改造、残疾劳动安置、伤残军人和养老金申诉",
        "soviet_system_entry_points": ["invalid_status_assessment", "prosthetic_workshop_capacity", "disabled_labor_assignment", "veteran_invalid_support"],
        "minimum_backend_fields_to_check": ["welfare_state", "military_readiness_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若残障安置压力未显性化，则转为假肢工坊、岗位适配和伤残军人家庭复查。",
        "evidence_grade": "B",
        "quarter_node": "Q14",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M35",
        "historical_pressure_source": "合理化建议发明证书专利报酬和企业采用压力源",
        "pressure_category": "合理化建议、发明证书、专利报酬、企业采用、技术小组和创新署名争议",
        "soviet_system_entry_points": ["rationalizer_proposal_queue", "inventor_certificate_award", "patent_royalty_payment", "enterprise_adoption_delay"],
        "minimum_backend_fields_to_check": ["science_technology_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若合理化建议压力未显性化，则转为发明证书、报酬争议和企业采用延迟复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M38",
        "historical_pressure_source": "博物馆文物修复纪念仪式和共和国历史记忆压力源",
        "pressure_category": "博物馆展陈、文物修复、纪念碑仪式、考古许可、共和国历史记忆和地方旅游",
        "soviet_system_entry_points": ["museum_exhibition_queue", "heritage_restoration_backlog", "war_memorial_ritual", "republic_memory_claim"],
        "minimum_backend_fields_to_check": ["public_summary", "republic_federalism_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若博物馆和纪念仪式压力未显性化，则转为文物修复、地方旅游和共和国历史叙事复查。",
        "evidence_grade": "B",
        "quarter_node": "Q13",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M29",
        "historical_pressure_source": "苏式广告包装设计消费预期和短缺显性化压力源",
        "pressure_category": "苏式广告、包装标签、工业设计、橱窗陈列、消费者信息和短缺预期",
        "soviet_system_entry_points": ["reklama_advertising_slot", "industrial_design_bureau", "package_label_quality", "shortage_expectation_spiral"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若广告包装压力未显性化，则转为消费信息、橱窗陈列和短缺预期复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M43",
        "historical_pressure_source": "学校计算机少年宫编程教师培训和青年技术创造压力源",
        "pressure_category": "学校计算机教室、少年宫编程小组、教师再培训、计算器短缺和青年技术创造",
        "soviet_system_entry_points": ["school_computer_classroom", "pioneer_programming_circle", "teacher_retraining_slot", "calculator_shortage"],
        "minimum_backend_fields_to_check": ["education_state", "science_technology_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若学校计算机压力未显性化，则转为教师培训、硬件配给和青年技术创造复查。",
        "evidence_grade": "B",
        "quarter_node": "Q15",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M26",
        "historical_pressure_source": "轻纺服装尺码号型百货配货和裁缝合作社压力源",
        "pressure_category": "轻工业纺织、布匹染整、服装尺码、鞋类号型、百货配货和裁缝合作社",
        "soviet_system_entry_points": ["textile_mill_yarn_supply", "dyeing_finishing_capacity", "garment_size_assortment", "footwear_size_mix"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "welfare_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若轻纺服装压力未显性化，则转为尺码号型、染整质量和百货配货复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M31",
        "historical_pressure_source": "家具木作住房配套提货延迟和质量投诉压力源",
        "pressure_category": "家具联合企业、刨花板木材、住房配套家具、排队提货、质量投诉和地方木作",
        "soviet_system_entry_points": ["furniture_combine_capacity", "particleboard_timber_supply", "apartment_furnishing_queue", "furniture_quality_complaint"],
        "minimum_backend_fields_to_check": ["welfare_state", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若家具配套压力未显性化，则转为木材刨花板、提货配送和地方木作工坊复查。",
        "evidence_grade": "B",
        "quarter_node": "Q11",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M34",
        "historical_pressure_source": "水泥砖玻璃预制板建材调拨和未完工程压力源",
        "pressure_category": "水泥窑、砖厂、平板玻璃、预制板厂、建材调拨、燃料电力和未完工程",
        "soviet_system_entry_points": ["cement_kiln_output", "brick_factory_capacity", "sheet_glass_supply", "prefab_panel_plant"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "capital_construction_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若建材硬约束未显性化，则转为水泥熟料、预制板、玻璃和燃料电力复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M46",
        "historical_pressure_source": "测绘地籍城市总规保密地图和边界图件压力源",
        "pressure_category": "测绘队、地籍台账、城市总规、保密地图审批、边界图件和地下管线图",
        "soviet_system_entry_points": ["geodetic_survey_team_capacity", "land_cadastre_register", "city_master_plan_queue", "republic_boundary_map_dispute"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "republic_federalism_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若测绘地籍压力未显性化，则转为城市总规、地下管线图和保密地图审批复查。",
        "evidence_grade": "B",
        "quarter_node": "Q16",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M20",
        "historical_pressure_source": "护士编制医院被服夜班疲劳和病区卫生压力源",
        "pressure_category": "护士编制、医院被服洗涤、病区卫生、夜班疲劳、护理质量和感染复查",
        "soviet_system_entry_points": ["nurse_staffing_ratio", "hospital_linen_laundry_capacity", "ward_sanitation_round", "night_shift_fatigue"],
        "minimum_backend_fields_to_check": ["welfare_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若护理和被服压力未显性化，则转为护士班次、病区卫生和感染复查病例复查。",
        "evidence_grade": "B",
        "quarter_node": "Q07",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M33",
        "historical_pressure_source": "寄宿学校学生宿舍农村教师住房和校舍维修压力源",
        "pressure_category": "寄宿学校、学生宿舍、农村教师住房、校舍维修、供暖食堂和家长来信",
        "soviet_system_entry_points": ["boarding_school_capacity", "student_dormitory_bed", "rural_teacher_housing_queue", "school_building_repair"],
        "minimum_backend_fields_to_check": ["education_state", "welfare_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若寄宿学校和教师住房压力未显性化，则转为校舍维修、供暖食堂和家长来信复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M24",
        "historical_pressure_source": "制药厂抗生素疫苗批签发和药品质量压力源",
        "pressure_category": "制药厂、抗生素发酵、疫苗批签发、玻璃安瓿、药品质量和冷链批号",
        "soviet_system_entry_points": ["pharmaceutical_plant_batch_output", "antibiotic_fermentation_capacity", "vaccine_batch_release", "drug_quality_recall"],
        "minimum_backend_fields_to_check": ["welfare_state", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若药品生产压力未显性化，则转为安瓿供应、疫苗批签和药品召回复查。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M25",
        "historical_pressure_source": "家用化工肥皂洗衣粉牙膏火柴和卫生替代压力源",
        "pressure_category": "家用化工、肥皂洗衣粉、牙膏火柴、包装瓶盖、卫生习惯和排队替代",
        "soviet_system_entry_points": ["household_chemical_output", "soap_supply", "detergent_powder_allocation", "toothpaste_match_shortage"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "welfare_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若日化用品压力未显性化，则转为肥皂洗衣粉、包装瓶盖和卫生替代行为复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M28",
        "historical_pressure_source": "污水垃圾水处理环卫和城市河道污染压力源",
        "pressure_category": "城市污水管网、垃圾清运、水处理站、环卫班组、居民楼化粪池和河道污染",
        "soviet_system_entry_points": ["sewer_network_backlog", "solid_waste_collection_shift", "water_treatment_capacity", "urban_river_pollution"],
        "minimum_backend_fields_to_check": ["ecology_state", "public_order_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若污水垃圾压力未显性化，则转为管网积压、环卫班组和水处理站复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M36",
        "historical_pressure_source": "客运铁路卧铺票探亲流动和车站排队压力源",
        "pressure_category": "客运铁路、卧铺票、暑期探亲、车站排队、行李寄存和跨共和国人员流动",
        "soviet_system_entry_points": ["passenger_rail_seat_quota", "sleeper_ticket_queue", "holiday_family_visit_flow", "station_ticket_counter_queue"],
        "minimum_backend_fields_to_check": ["migration_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若客运铁路压力未显性化，则转为卧铺票、探亲流动和车站窗口队列复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M27",
        "historical_pressure_source": "牙科眼镜助听器基层专科和工会福利券压力源",
        "pressure_category": "牙科诊所、假牙材料、眼镜验光、助听器、基层专科排队和工会福利券",
        "soviet_system_entry_points": ["dental_clinic_queue", "denture_material_supply", "optical_exam_capacity", "hearing_aid_allocation"],
        "minimum_backend_fields_to_check": ["welfare_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若基层专科压力未显性化，则转为假牙材料、镜片助听器和转诊福利券复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M38",
        "historical_pressure_source": "殡仪馆墓地死亡登记宗教仪式和地方预算压力源",
        "pressure_category": "殡仪馆、墓地分配、火化土葬选择、死亡登记、宗教仪式和地方服务预算",
        "soviet_system_entry_points": ["funeral_home_capacity", "cemetery_plot_allocation", "death_registry_queue", "religious_ritual_request"],
        "minimum_backend_fields_to_check": ["welfare_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若殡葬服务压力未显性化，则转为墓地分配、死亡登记和仪式边界复查。",
        "evidence_grade": "B",
        "quarter_node": "Q13",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M25",
        "historical_pressure_source": "居民楼电梯垃圾道楼梯照明和房管所维修压力源",
        "pressure_category": "居民楼电梯、楼梯间照明、垃圾道、门禁值班、屋顶漏水和房管所维修",
        "soviet_system_entry_points": ["apartment_elevator_repair_queue", "stairwell_lighting_outage", "garbage_chute_blockage", "housing_office_work_order"],
        "minimum_backend_fields_to_check": ["welfare_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若楼房公用设施压力未显性化，则转为电梯维修、垃圾道和房管所工单复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M22",
        "historical_pressure_source": "家用燃气灶具气瓶入户检修和事故安全压力源",
        "pressure_category": "家用燃气、煤气灶具、液化气瓶、入户检修、通风安全和爆炸事故",
        "soviet_system_entry_points": ["domestic_gas_supply_pressure", "gas_stove_repair_queue", "cylinder_distribution_slot", "ventilation_safety_defect"],
        "minimum_backend_fields_to_check": ["public_order_state", "welfare_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若家用燃气安全压力未显性化，则转为气瓶配送、灶具维修和入户检修复查。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M19",
        "historical_pressure_source": "面包厂面粉磨坊晨间配送和价格补贴压力源",
        "pressure_category": "面粉磨坊、面包厂、酵母短缺、晨间配送、面包价格补贴和排队替代",
        "soviet_system_entry_points": ["flour_mill_output", "bakery_oven_capacity", "yeast_shortage", "morning_bread_delivery"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "welfare_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若面包供应压力未显性化，则转为面粉磨坊、酵母短缺和晨间配送复查。",
        "evidence_grade": "B",
        "quarter_node": "Q07",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M21",
        "historical_pressure_source": "乳品收购奶站冷藏巴氏杀菌和儿童营养压力源",
        "pressure_category": "乳品收购、奶站冷藏、巴氏杀菌、儿童奶供应、玻璃瓶回收和乳品掺水",
        "soviet_system_entry_points": ["milk_collection_route", "dairy_cold_storage", "pasteurization_capacity", "child_milk_supply"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "welfare_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若乳品供应压力未显性化，则转为奶站冷链、瓶回收和儿童奶配给复查。",
        "evidence_grade": "B",
        "quarter_node": "Q07",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M32",
        "historical_pressure_source": "少先队夏令营工会子女疗养营地食堂和交通名额压力源",
        "pressure_category": "少先队夏令营、工会子女疗养、营地食堂、交通名额、意识形态活动和干部子女优先",
        "soviet_system_entry_points": ["pioneer_camp_capacity", "trade_union_child_voucher", "camp_canteen_supply", "camp_transport_quota"],
        "minimum_backend_fields_to_check": ["education_state", "political_faction_dynamics_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若夏令营和子女疗养压力未显性化，则转为营地名额、交通供应和干部子女优先复查。",
        "evidence_grade": "B",
        "quarter_node": "Q11",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M30",
        "historical_pressure_source": "农村消费合作社村店配货邮包目录和偏远价格压力源",
        "pressure_category": "农村消费合作社、村店配货、邮包目录订货、农机小配件、供销社信用和偏远地区价格",
        "soviet_system_entry_points": ["rural_consumer_coop_stock", "village_store_delivery", "parcel_catalog_order", "small_farm_tool_sparepart"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "agriculture_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若农村合作社压力未显性化，则转为村店配送、邮包目录和农机小配件复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M27",
        "historical_pressure_source": "居民院落儿童游乐场绿化义务劳动和伤害责任压力源",
        "pressure_category": "居民院落、儿童游乐场、绿化管护、义务劳动、居民委员会和伤害责任",
        "soviet_system_entry_points": ["courtyard_playground_condition", "green_space_maintenance", "subbotnik_participation", "child_injury_liability"],
        "minimum_backend_fields_to_check": ["welfare_state", "public_order_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若院落游乐和绿化压力未显性化，则转为居民委员会预算、伤害责任和义务劳动复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M34",
        "historical_pressure_source": "电视收音机集体天线维修和无线电业余小组压力源",
        "pressure_category": "电视收音机维修、集体天线、无线电业余小组、电子管备件、境外信号接收和青年技术",
        "soviet_system_entry_points": ["tv_repair_workshop_queue", "collective_antenna_maintenance", "radio_amateur_club_license", "foreign_signal_reception"],
        "minimum_backend_fields_to_check": ["public_summary", "political_faction_dynamics_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若家用传媒维修压力未显性化，则转为集体天线、电子管备件和无线电业余执照复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M29",
        "historical_pressure_source": "照相馆证件照胶卷冲洗和户籍档案材料压力源",
        "pressure_category": "照相馆、证件照、胶卷冲洗、家庭相册、档案照片和护照户籍材料",
        "soviet_system_entry_points": ["photo_studio_queue", "passport_photo_requirement", "film_developing_chemical", "identity_document_delay"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "welfare_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若照相证件压力未显性化，则转为胶卷冲洗、档案照片和户籍材料复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M31",
        "historical_pressure_source": "自行车摩托车备件维修交警登记和通勤替代压力源",
        "pressure_category": "自行车摩托车、备件维修、交警登记、通勤替代、青年身份消费和事故纠纷",
        "soviet_system_entry_points": ["bicycle_supply_queue", "motorcycle_registration", "two_wheel_sparepart_shortage", "commute_substitution_mobility"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "public_order_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若两轮交通压力未显性化，则转为备件维修、交警登记和交通事故纠纷复查。",
        "evidence_grade": "B",
        "quarter_node": "Q11",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M26",
        "historical_pressure_source": "消费品租赁处婚礼服装工具体育用品和押金纠纷压力源",
        "pressure_category": "消费品租赁处、婚礼服装、工具器材、体育用品、押金损坏和短缺替代",
        "soviet_system_entry_points": ["consumer_rental_point_capacity", "wedding_clothing_rental", "tool_equipment_rental", "deposit_damage_dispute"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "welfare_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若租赁处压力未显性化，则转为婚礼服装、工具体育用品和押金损坏纠纷复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M37",
        "historical_pressure_source": "仓库盘点衡器校准自然损耗和账实审计压力源",
        "pressure_category": "仓库盘点、衡器校准、自然损耗、社会主义财产盗窃、报损审批和账实不符",
        "soviet_system_entry_points": ["warehouse_inventory_count", "weighing_scale_calibration", "natural_shrinkage_writeoff", "stock_account_mismatch"],
        "minimum_backend_fields_to_check": ["validation_rule_state", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若仓库盘点压力未显性化，则转为衡器校准、自然损耗和账实不符复查。",
        "evidence_grade": "B",
        "quarter_node": "Q13",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M32",
        "historical_pressure_source": "出租车调度加油站私车维修和驾驶执照压力源",
        "pressure_category": "出租车调度、加油站队列、私车维修、驾驶执照、备胎电瓶和交通民警",
        "soviet_system_entry_points": ["taxi_dispatch_queue", "gasoline_station_queue", "private_car_service_station", "driver_license_exam_slot"],
        "minimum_backend_fields_to_check": ["transport_state", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若出租车和私车维修压力未显性化，则转为加油站队列、驾驶考试和轮胎电瓶复查。",
        "evidence_grade": "B",
        "quarter_node": "Q11",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M24",
        "historical_pressure_source": "妇女咨询所产科床位流产避孕和产假登记压力源",
        "pressure_category": "妇女咨询所、产科床位、流产手术、避孕用品、围产期登记和单位产假",
        "soviet_system_entry_points": ["womens_consultation_queue", "maternity_bed_capacity", "abortion_clinic_slot", "contraceptive_supply_gap"],
        "minimum_backend_fields_to_check": ["welfare_state", "labor_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若妇幼门诊压力未显性化，则转为产科床位、避孕用品和单位产假登记复查。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M23",
        "historical_pressure_source": "托儿所幼儿园玩具卫生家长收费和园长责任压力源",
        "pressure_category": "托儿所幼儿园、玩具供应、卫生消毒、家长收费、儿童午睡床和园长责任",
        "soviet_system_entry_points": ["kindergarten_group_capacity", "toy_supply_shortage", "toy_sanitation_cycle", "parent_fee_collection"],
        "minimum_backend_fields_to_check": ["education_state", "welfare_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若托幼玩具卫生压力未显性化，则转为午睡床、消毒用品和家长收费复查。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M30",
        "historical_pressure_source": "劳动防护服手套口罩工作服洗涤和安全领用压力源",
        "pressure_category": "劳动防护服、手套口罩、工作服洗涤、领用台账、尺码短缺和安全罚款",
        "soviet_system_entry_points": ["workwear_issue_register", "ppe_glove_mask_supply", "industrial_laundry_cycle", "shopfloor_ppe_compliance"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "public_order_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若劳动防护压力未显性化，则转为工作服领用、工业洗涤和安全罚款复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M33",
        "historical_pressure_source": "联盟报刊亭期刊订阅邮政投递和地方版面压力源",
        "pressure_category": "联盟报刊亭、期刊订阅、报纸包裹、邮政投递、地方版面和抢购退订",
        "soviet_system_entry_points": ["soyuzpechat_kiosk_stock", "periodical_subscription_queue", "newspaper_bundle_delivery", "local_press_quota"],
        "minimum_backend_fields_to_check": ["public_summary", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若报刊亭订阅压力未显性化，则转为报纸包裹、邮政投递和地方版面复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M29",
        "historical_pressure_source": "戒酒门诊酒精中毒登记单位劝诫和劳动纪律压力源",
        "pressure_category": "戒酒门诊、酒精中毒登记、单位劝诫、强制治疗、家庭压力和劳动纪律",
        "soviet_system_entry_points": ["narcology_dispensary_capacity", "alcoholism_registry_case", "workplace_sobriety_warning", "labor_discipline_absenteeism"],
        "minimum_backend_fields_to_check": ["welfare_state", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若戒酒门诊压力未显性化，则转为单位劝诫、家庭酒害和劳动纪律复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M18",
        "historical_pressure_source": "政策影响评估法律财政会签试点令和督办销号压力源",
        "pressure_category": "政策影响评估、法律审查、财政说明、部门会签、试点令登记和督办销号",
        "soviet_system_entry_points": ["policy_impact_assessment_note", "legal_review_conclusion", "fiscal_explanatory_note", "pilot_decree_registry"],
        "minimum_backend_fields_to_check": ["policy_effect_matrix", "validation_rule_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若政策会签压力未显性化，则转为法律财政审查、试点令和督办销号的文件链复查。",
        "evidence_grade": "B",
        "quarter_node": "Q06",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M19",
        "historical_pressure_source": "国家计委控制数字物资平衡修订和年中调整压力源",
        "pressure_category": "国家计委控制数字、物资平衡修订、投资限额、行业申报、共和国修正和年中计划调整",
        "soviet_system_entry_points": ["gosplan_control_figure", "material_balance_revision", "capital_investment_limit", "republic_plan_amendment"],
        "minimum_backend_fields_to_check": ["economic_plan_state", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若控制数字压力未显性化，则转为物资平衡、投资限额和共和国修正的年中复查。",
        "evidence_grade": "B",
        "quarter_node": "Q07",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M31",
        "historical_pressure_source": "基建项目设计院施工信托征地拨地和季节窗口压力源",
        "pressure_category": "基建项目设计院、施工信托、征地拨地、季节窗口、工地补给和竣工验收",
        "soviet_system_entry_points": ["design_institute_queue", "project_construction_trust_capacity", "land_allotment_expropriation", "seasonal_construction_window"],
        "minimum_backend_fields_to_check": ["infrastructure_state", "construction_material_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若基建程序压力未显性化，则转为设计院队列、施工信托和竣工验收复查。",
        "evidence_grade": "B",
        "quarter_node": "Q11",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M34",
        "historical_pressure_source": "产业选址单一工业城市劳动力招募和共和国配额压力源",
        "pressure_category": "产业选址委员会、单一工业城市、劳动力招募、住房宿舍、共和国配额和运输支线",
        "soviet_system_entry_points": ["industrial_siting_commission", "monotown_labor_recruitment", "worker_dormitory_housing", "republic_industrial_quota"],
        "minimum_backend_fields_to_check": ["industrial_layout_state", "migration_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若产业选址压力未显性化，则转为单一城市、迁移住房和共和国配额的半年复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M27",
        "historical_pressure_source": "总政治部军队党组织军人宣誓和军官会议压力源",
        "pressure_category": "总政治部、军队党组织、军人宣誓、军官会议、军事检察和军队国家化争议",
        "soviet_system_entry_points": ["main_political_directorate_report", "unit_party_organization_work", "military_oath_line_discipline", "officer_council_mood"],
        "minimum_backend_fields_to_check": ["military_state", "party_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若军队政治机关压力未显性化，则转为军官会议、军事检察和党对军队领导复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M28",
        "historical_pressure_source": "军运铁路动员梯队军区调动和民用车皮挤出压力源",
        "pressure_category": "军运铁路、动员梯队、军区调动令、燃油仓库、军地站场和民用车皮挤出",
        "soviet_system_entry_points": ["military_rail_echelon_plan", "mobilization_deployment_order", "military_district_movement", "civilian_freight_displacement"],
        "minimum_backend_fields_to_check": ["military_state", "transport_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若军运压力未显性化，则转为铁路车皮、燃油仓库和军地站场协调复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M25",
        "historical_pressure_source": "大学党委马列教研室学生社团和毕业分配委员会压力源",
        "pressure_category": "大学党委、马列教研室、学生科学社团、宿舍政治会、非正式俱乐部和毕业分配委员会",
        "soviet_system_entry_points": ["university_party_committee_line", "marxism_leninism_chair_capacity", "student_scientific_society", "graduate_assignment_committee"],
        "minimum_backend_fields_to_check": ["education_state", "ideology_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若高校组织压力未显性化，则转为马列教研室、学生社团和毕业分配委员会复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M26",
        "historical_pressure_source": "科学院专家呈文意见领袖讲座编辑部咨询和政策顾问压力源",
        "pressure_category": "科学院专家呈文、意见领袖讲座、编辑部咨询、学术委员会、社会学反馈和政策顾问组",
        "soviet_system_entry_points": ["academy_expert_policy_note", "public_intellectual_lecture", "editorial_board_consultation", "policy_advisory_commission"],
        "minimum_backend_fields_to_check": ["public_summary", "policy_effect_matrix", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若专家咨询压力未显性化，则转为专家呈文、社会学反馈和编辑部咨询复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M35",
        "historical_pressure_source": "宪法监督联盟法优先共和国法规复核和权利申诉压力源",
        "pressure_category": "宪法监督委员会、联盟法优先、共和国法规复核、公民权利申诉、主席团解释和法制公开",
        "soviet_system_entry_points": ["constitutional_supervision_committee", "union_law_supremacy_review", "republic_law_compatibility_docket", "citizen_rights_petition_channel"],
        "minimum_backend_fields_to_check": ["constitutional_state", "republic_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若宪法监督压力未显性化，则转为联盟法优先、共和国法规兼容和权利申诉队列复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M36",
        "historical_pressure_source": "主体民族干部双语办文语言法执行和跨民族招聘压力源",
        "pressure_category": "主体民族干部、双语办文、语言法执行、俄语学校通道、共和国编制和跨民族招聘",
        "soviet_system_entry_points": ["titular_cadre_quota_signal", "bilingual_office_workload", "language_law_implementation_cost", "interethnic_hiring_grievance"],
        "minimum_backend_fields_to_check": ["cadre_state", "republic_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若语言干部压力未显性化，则转为双语办文、俄语学校和跨民族招聘申诉复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M20",
        "historical_pressure_source": "粮食国家采购谷物电梯粮库损耗和面粉调拨压力源",
        "pressure_category": "粮食国家采购、谷物电梯、粮库水分损耗、面粉调拨、集体农庄结算和粮食车皮",
        "soviet_system_entry_points": ["state_grain_procurement_quota", "grain_elevator_capacity", "storage_moisture_loss", "flour_allocation_order"],
        "minimum_backend_fields_to_check": ["agriculture_state", "shortage_economy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若粮食收储压力未显性化，则转为谷物电梯、粮库损耗和面粉调拨复查。",
        "evidence_grade": "B",
        "quarter_node": "Q07",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M38",
        "historical_pressure_source": "外贸联合公司贸易代表处合同履约和出口质量仲裁压力源",
        "pressure_category": "外贸联合公司、贸易代表处、合同履约、出口商检、船货保险、硬通货罚款和仲裁",
        "soviet_system_entry_points": ["foreign_trade_association_contract", "trade_mission_cable", "export_quality_inspection", "foreign_trade_arbitration_case"],
        "minimum_backend_fields_to_check": ["external_trade_state", "enterprise_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若外贸合同压力未显性化，则转为商检保险、硬通货罚款和外贸仲裁复查。",
        "evidence_grade": "B",
        "quarter_node": "Q13",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M21",
        "historical_pressure_source": "自愿人民纠察队居民委员会治安青少年室和基层民警压力源",
        "pressure_category": "自愿人民纠察队、居民委员会治安、青少年室、轻罪调解、夜间巡逻和基层民警",
        "soviet_system_entry_points": ["voluntary_peoples_druzhina_patrol", "residents_committee_order_watch", "juvenile_room_case_load", "district_militia_responsiveness"],
        "minimum_backend_fields_to_check": ["public_order_state", "local_governance_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若基层治安压力未显性化，则转为纠察队巡逻、青少年室和居民委员会治安复查。",
        "evidence_grade": "B",
        "quarter_node": "Q07",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M22",
        "historical_pressure_source": "士兵家信军邮探亲假驻军商店和兵营供给压力源",
        "pressure_category": "士兵家信、军邮投递、探亲假、驻军商店、兵营供给、军属来信和部队食堂",
        "soviet_system_entry_points": ["soldier_family_letter_flow", "military_post_delivery_delay", "home_leave_quota", "garrison_shop_supply"],
        "minimum_backend_fields_to_check": ["military_state", "welfare_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若士兵家庭压力未显性化，则转为军邮、探亲假和驻军商店供给复查。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M17",
        "historical_pressure_source": "文化宫工厂红角政治讲座业余文艺和基层宣传压力源",
        "pressure_category": "文化宫、工厂红角、政治讲座、业余文艺队、地方宣传预算和群众文化馆",
        "soviet_system_entry_points": ["palace_of_culture_program", "factory_red_corner_attendance", "political_lecture_schedule", "local_propaganda_budget"],
        "minimum_backend_fields_to_check": ["ideology_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若基层文化宣传压力未显性化，则转为文化宫节目、红角出勤和政治讲座复查。",
        "evidence_grade": "B",
        "quarter_node": "Q06",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M16",
        "historical_pressure_source": "国家价格检查商店价签票证稽查和商业经理责任压力源",
        "pressure_category": "国家价格检查、商店价签、票证稽查、柜台短斤、商业经理责任和投机倒把举报",
        "soviet_system_entry_points": ["state_price_inspection_visit", "retail_price_tag_compliance", "ration_coupon_audit", "store_manager_liability_case"],
        "minimum_backend_fields_to_check": ["price_state", "retail_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若价格检查压力未显性化，则转为商店价签、票证稽查和商业经理责任复查。",
        "evidence_grade": "B",
        "quarter_node": "Q06",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M39",
        "historical_pressure_source": "企业资不抵债国家仲裁资产处置和职工再安置压力源",
        "pressure_category": "企业资不抵债、国家仲裁、债权队列、资产处置、职工再安置和地方保厂",
        "soviet_system_entry_points": ["enterprise_insolvency_signal", "state_arbitration_liability_case", "creditor_queue_priority", "worker_reassignment_liability"],
        "minimum_backend_fields_to_check": ["enterprise_state", "labor_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若企业退出压力未显性化，则转为国家仲裁、资产处置和职工再安置复查。",
        "evidence_grade": "B",
        "quarter_node": "Q13",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M24",
        "historical_pressure_source": "法律咨询律师协会人民陪审员和判决执行压力源",
        "pressure_category": "法律咨询处、律师协会、人民陪审员、判决执行员、公民法律教育和案卷收费",
        "soviet_system_entry_points": ["legal_consultation_office_queue", "advocates_collegium_capacity", "people_assessor_availability", "judgment_bailiff_execution"],
        "minimum_backend_fields_to_check": ["legal_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若法律服务压力未显性化，则转为律师能力、陪审员出勤和判决执行复查。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M23",
        "historical_pressure_source": "出入境签证处外国邀请函普通旅行和拒签复查压力源",
        "pressure_category": "出入境签证处、外国邀请函、普通出境旅行、外汇额度、回国登记和拒签复查",
        "soviet_system_entry_points": ["ovir_exit_permit_queue", "foreign_invitation_verification", "ordinary_foreign_travel_request", "exit_refusal_review"],
        "minimum_backend_fields_to_check": ["external_contact_state", "security_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若普通出境压力未显性化，则转为邀请函核验、旅行外汇和拒签复查。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M27",
        "historical_pressure_source": "军人母亲伤亡通知失踪复查和军医院病历压力源",
        "pressure_category": "军人母亲来信、伤亡通知、失踪复查、军医院病历、征兵申诉和军属公开",
        "soviet_system_entry_points": ["soldiers_mothers_letter_channel", "casualty_notification_delay", "missing_serviceman_review", "military_hospital_record_access"],
        "minimum_backend_fields_to_check": ["military_state", "public_summary", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若军人母亲和伤亡通知压力未显性化，则转为军医院病历、失踪复查和征兵申诉复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M18",
        "historical_pressure_source": "学生建设队共青团劳动派遣暑期工地和工资结算压力源",
        "pressure_category": "学生建设队、共青团劳动派遣、暑期工地、宿舍食堂、工资结算和事故责任",
        "soviet_system_entry_points": ["student_construction_brigade_quota", "komsomol_labor_dispatch", "summer_site_assignment", "brigade_wage_settlement"],
        "minimum_backend_fields_to_check": ["education_state", "infrastructure_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若学生建设队压力未显性化，则转为共青团派遣、暑期工地和事故责任复查。",
        "evidence_grade": "B",
        "quarter_node": "Q06",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M30",
        "historical_pressure_source": "宗教事务委员会教会清真寺登记建筑返还和宗教出版压力源",
        "pressure_category": "宗教事务委员会、教会清真寺登记、宗教建筑返还、神职培训、宗教出版和朝觐申请",
        "soviet_system_entry_points": ["religious_affairs_council_docket", "church_mosque_registration", "religious_property_return_claim", "religious_publishing_quota"],
        "minimum_backend_fields_to_check": ["ideology_state", "republic_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若宗教登记压力未显性化，则转为建筑返还、神职培训和出版朝觐复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M31",
        "historical_pressure_source": "地震台网滑坡泥石流矿区沉陷和住房搬迁压力源",
        "pressure_category": "地震台网、滑坡泥石流、矿区沉陷、抗震校舍、住房搬迁和地质灾害保险",
        "soviet_system_entry_points": ["seismic_station_network", "landslide_mudflow_warning", "mining_subsidence_case", "hazard_relocation_housing"],
        "minimum_backend_fields_to_check": ["emergency_state", "housing_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若地质灾害压力未显性化，则转为地震台网、住房搬迁和灾害保险复查。",
        "evidence_grade": "B",
        "quarter_node": "Q11",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M17",
        "historical_pressure_source": "家庭预算调查消费篮子地区价格观察和排队时间账压力源",
        "pressure_category": "家庭预算调查、消费篮子、地区价格观察、排队时间账、隐性通胀感知和统计抽样",
        "soviet_system_entry_points": ["household_budget_survey_panel", "consumer_basket_revision", "regional_price_observation", "queue_time_accounting"],
        "minimum_backend_fields_to_check": ["statistics_state", "price_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若家庭预算压力未显性化，则转为消费篮子、排队时间账和隐性通胀感知复查。",
        "evidence_grade": "B",
        "quarter_node": "Q06",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M40",
        "historical_pressure_source": "企业间欠款相互抵消国家银行清算和工资外溢压力源",
        "pressure_category": "企业间欠款、相互抵消、国家银行结算中心、支付纪律、供货信用和工资外溢",
        "soviet_system_entry_points": ["interenterprise_arrears_chain", "mutual_offset_clearing", "gosbank_settlement_center", "arrears_wage_spillover"],
        "minimum_backend_fields_to_check": ["enterprise_state", "fiscal_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若企业欠款压力未显性化，则转为相互抵消、国家银行清算和工资外溢复查。",
        "evidence_grade": "B",
        "quarter_node": "Q14",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M32",
        "historical_pressure_source": "采购特派员计划外采购仓库私约和党纪审计压力源",
        "pressure_category": "采购特派员、计划外采购、区党委电话协调、仓库私下协议、礼品交换和短缺优先绕行",
        "soviet_system_entry_points": ["tolkach_expediter_network", "plan_off_procurement_trip", "warehouse_side_agreement", "bribe_gift_exchange_signal"],
        "minimum_backend_fields_to_check": ["shortage_economy_state", "party_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若采购特派员压力未显性化，则转为计划外采购、仓库私约和党纪审计复查。",
        "evidence_grade": "B",
        "quarter_node": "Q11",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M29",
        "historical_pressure_source": "家庭电话装机用户线短缺干部优先和维修回访压力源",
        "pressure_category": "家庭电话装机、用户线短缺、住宅布线队、干部优先电话、公用电话亭和维修回访",
        "soviet_system_entry_points": ["household_phone_install_queue", "subscriber_line_shortage", "party_priority_phone_signal", "repair_call_backlog"],
        "minimum_backend_fields_to_check": ["communication_state", "local_service_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若家庭电话压力未显性化，则转为用户线短缺、干部优先电话和维修回访复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M19",
        "historical_pressure_source": "基层党小组批评自我批评党内处分和党员评议压力源",
        "pressure_category": "基层党小组会、批评与自我批评、党内处分、民主集中制到会、党费欠缴和党员评议",
        "soviet_system_entry_points": ["primary_party_meeting_minutes", "criticism_self_criticism_session", "party_reprimand_case", "party_member_review_signal"],
        "minimum_backend_fields_to_check": ["party_state", "grassroots_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若基层组织生活压力未显性化，则转为批评自我批评、党内处分和党员评议复查。",
        "evidence_grade": "B",
        "quarter_node": "Q07",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M20",
        "historical_pressure_source": "干部档案干部调动未入名册自然流动和住房转接压力源",
        "pressure_category": "干部个人档案、干部调动、借调下派、未入党务组织子标签干部名册的自然流动、任前考察和住房转接",
        "soviet_system_entry_points": ["cadre_personal_file_access", "cadre_transfer_order", "non_roster_cadre_natural_flow", "cadre_housing_transfer"],
        "minimum_backend_fields_to_check": ["cadre_state", "housing_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若干部调动压力未显性化，则转为非名册干部自然流动、任前考察和住房转接复查。",
        "evidence_grade": "B",
        "quarter_node": "Q07",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M33",
        "historical_pressure_source": "军校名额军官晋升退役金和预备役复训压力源",
        "pressure_category": "军校名额、军官晋升委员会、军衔资历、退役金计算、预备役复训和军官家庭身份",
        "soviet_system_entry_points": ["officer_academy_slot", "promotion_board_docket", "retirement_pension_calculation", "reserve_training_cycle"],
        "minimum_backend_fields_to_check": ["military_state", "fiscal_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若军官职业路径压力未显性化，则转为晋升委员会、退役金和预备役复训复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M24",
        "historical_pressure_source": "成人夜校函授学院工人大学和企业学习假压力源",
        "pressure_category": "成人夜校、函授学院、工人大学、扫盲补课、企业学习假和文凭晋升预期",
        "soviet_system_entry_points": ["evening_school_enrollment", "correspondence_institute_slot", "worker_university_track", "enterprise_study_leave"],
        "minimum_backend_fields_to_check": ["education_state", "labor_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若成人教育压力未显性化，则转为函授名额、企业学习假和文凭晋升复查。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M26",
        "historical_pressure_source": "农村储蓄所集体农庄信贷私人小块地贷款和还款拖欠压力源",
        "pressure_category": "农村储蓄所、集体农庄信贷、私人小块地贷款、牲畜购置信用、还款拖欠和合作社账簿",
        "soviet_system_entry_points": ["rural_savings_office_capacity", "kolkhoz_credit_line", "private_plot_input_loan", "loan_repayment_arrears"],
        "minimum_backend_fields_to_check": ["rural_credit_state", "agriculture_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若农村信用压力未显性化，则转为农庄信贷、小块地贷款和还款拖欠复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M18",
        "historical_pressure_source": "水电热抄表住户欠费计量误差和地方补贴压力源",
        "pressure_category": "水电热抄表、住户欠费、计量误差、分户账单、断供威胁和地方补贴",
        "soviet_system_entry_points": ["utility_meter_reader_route", "household_utility_arrears", "meter_error_dispute", "local_tariff_subsidy_claim"],
        "minimum_backend_fields_to_check": ["local_service_state", "fiscal_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若抄表欠费压力未显性化，则转为计量误差、地方补贴和断供威胁复查。",
        "evidence_grade": "B",
        "quarter_node": "Q06",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M22",
        "historical_pressure_source": "病假证明医疗劳动专家委员会临时伤残和出勤核验压力源",
        "pressure_category": "病假证明、医疗劳动专家委员会、临时伤残津贴、企业出勤核验、假病假疑点和工会申诉",
        "soviet_system_entry_points": ["sick_leave_certificate_queue", "vtek_medical_labor_review", "temporary_disability_benefit", "enterprise_absenteeism_check"],
        "minimum_backend_fields_to_check": ["health_state", "labor_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若病假伤残压力未显性化，则转为出勤核验、工会申诉和工资基金复查。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M21",
        "historical_pressure_source": "挂号信邮政包裹汇兑单和丢失赔偿压力源",
        "pressure_category": "挂号信、邮政包裹、汇兑单、农村邮局、丢失赔偿和通信检查延迟",
        "soviet_system_entry_points": ["registered_letter_receipt", "postal_parcel_queue", "money_order_remittance_slip", "lost_parcel_compensation"],
        "minimum_backend_fields_to_check": ["communication_state", "household_service_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若挂号包裹压力未显性化，则转为邮政汇兑、丢失赔偿和农村窗口复查。",
        "evidence_grade": "B",
        "quarter_node": "Q07",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M25",
        "historical_pressure_source": "人民监督委员会群众检查员商店突查和整改建议压力源",
        "pressure_category": "人民监督委员会、群众检查员、商店突查、企业整改建议、处分移送和地方报复风险",
        "soviet_system_entry_points": ["peoples_control_committee_case", "public_inspector_roster", "store_spot_check_visit", "enterprise_correction_recommendation"],
        "minimum_backend_fields_to_check": ["supervision_state", "party_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若人民监督压力未显性化，则转为群众检查、整改建议和地方报复防护复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M31",
        "historical_pressure_source": "档案阅览室阅档许可解密申请和家属平反请求压力源",
        "pressure_category": "档案阅览室、阅档许可、解密申请、个人案卷复制、机关转介和家属平反请求",
        "soviet_system_entry_points": ["archive_reading_room_slot", "file_access_permit", "declassification_request_docket", "family_rehabilitation_request"],
        "minimum_backend_fields_to_check": ["archive_state", "ideology_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若档案阅档压力未显性化，则转为解密申请、安全机关转介和家属平反请求复查。",
        "evidence_grade": "B",
        "quarter_node": "Q11",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M23",
        "historical_pressure_source": "企业宿舍床位轮换青年工人入住和卫生巡查压力源",
        "pressure_category": "企业宿舍、宿舍管理员、床位轮换、青年工人入住、卫生巡查和家属探访限制",
        "soviet_system_entry_points": ["enterprise_hostel_bed_quota", "dormitory_commandant_shift", "bed_rotation_waitlist", "young_worker_checkin"],
        "minimum_backend_fields_to_check": ["housing_state", "labor_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若企业宿舍压力未显性化，则转为床位轮换、卫生巡查和青年劳动力留人复查。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M28",
        "historical_pressure_source": "兽医药房牲畜疫苗冷箱消毒药械和巡回兽医压力源",
        "pressure_category": "兽医药房、牲畜疫苗冷箱、消毒药械、饲料添加剂、巡回兽医路线和药品倒流",
        "soviet_system_entry_points": ["veterinary_pharmacy_stock", "livestock_vaccine_coldbox", "disinfectant_supply_kit", "mobile_vet_route"],
        "minimum_backend_fields_to_check": ["veterinary_state", "agriculture_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若兽医药械压力未显性化，则转为疫苗冷箱、巡回兽医和药品倒流复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M16",
        "historical_pressure_source": "统计表报催报期限企业统计员和抽查复核压力源",
        "pressure_category": "统计表报、催报期限、企业统计员、修正电报、抽查复核和报表负担",
        "soviet_system_entry_points": ["statistical_form_deadline", "late_report_telegram", "enterprise_statistician_workload", "sampling_audit_recheck"],
        "minimum_backend_fields_to_check": ["statistics_state", "enterprise_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若统计表报压力未显性化，则转为修正电报、抽查复核和报表负担复查。",
        "evidence_grade": "B",
        "quarter_node": "Q06",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M27",
        "historical_pressure_source": "住房互换局连环换房户籍迁移和离婚分房压力源",
        "pressure_category": "住房互换局、连环换房、户籍迁移章、离婚分房、非正式补价和住房委员会复核",
        "soviet_system_entry_points": ["housing_exchange_bureau_case", "mutual_apartment_swap_chain", "propiska_transfer_stamp", "divorce_housing_split"],
        "minimum_backend_fields_to_check": ["housing_state", "propiska_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若住房互换压力未显性化，则转为户籍迁移、家庭分户和非正式补价复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M15",
        "historical_pressure_source": "内部护照地址局旅馆登记和临时居住章压力源",
        "pressure_category": "内部护照补发、地址局证明、旅馆登记、临时居住章、民警罚款和证件遗失队列",
        "soviet_system_entry_points": ["internal_passport_reissue", "address_bureau_certificate", "hotel_registration_log", "temporary_residence_stamp"],
        "minimum_backend_fields_to_check": ["identity_registry_state", "public_order_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若内部护照压力未显性化，则转为地址局证明、旅馆登记和证件遗失队列复查。",
        "evidence_grade": "B",
        "quarter_node": "Q05",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M30",
        "historical_pressure_source": "劳动争议委员会劳动手册辞退条款和工会法律援助压力源",
        "pressure_category": "劳动争议委员会、劳动手册辞退条款、复职令、工会法律援助、旷工处分和离职补偿",
        "soviet_system_entry_points": ["labor_dispute_commission_case", "dismissal_article_record", "reinstatement_order", "union_legal_assistance"],
        "minimum_backend_fields_to_check": ["labor_state", "enterprise_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若劳动争议压力未显性化，则转为辞退条款、复职岗位和离职补偿复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M17",
        "historical_pressure_source": "同志审判会公开谴责劳动集体会议和轻微违法调解压力源",
        "pressure_category": "同志审判会、公开谴责、劳动集体会议、轻微违法转介、家庭纠纷调解和民警回访",
        "soviet_system_entry_points": ["comrade_court_hearing", "public_censure_resolution", "workplace_collective_meeting", "minor_offense_referral"],
        "minimum_backend_fields_to_check": ["grassroots_state", "public_order_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若同志审判会压力未显性化，则转为公开谴责、家庭纠纷调解和民警回访复查。",
        "evidence_grade": "B",
        "quarter_node": "Q06",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M34",
        "historical_pressure_source": "DOSAAF驾驶学校射击场跳伞俱乐部和预征技能压力源",
        "pressure_category": "DOSAAF驾驶学校、射击场、跳伞俱乐部、预征技能证书、青年无线电课程和兵役机关推荐",
        "soviet_system_entry_points": ["dosaaf_driving_school_slot", "shooting_range_training", "preconscription_skill_certificate", "military_commissariat_referral"],
        "minimum_backend_fields_to_check": ["military_training_state", "youth_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若DOSAAF预征训压力未显性化，则转为驾驶射击名额、青年无线电和兵役机关推荐复查。",
        "evidence_grade": "B",
        "quarter_node": "Q12",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M18",
        "historical_pressure_source": "消费者意见簿商店主任答复退换货和保修券索赔压力源",
        "pressure_category": "消费者意见簿、商店主任书面答复、退换货队列、保修券索赔、商检跟进和短缺替代",
        "soviet_system_entry_points": ["complaint_book_entry", "shop_director_written_reply", "refund_exchange_queue", "warranty_coupon_claim"],
        "minimum_backend_fields_to_check": ["retail_state", "consumer_quality_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若意见簿压力未显性化，则转为退换货、保修券和商检跟进复查。",
        "evidence_grade": "B",
        "quarter_node": "Q06",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M20",
        "historical_pressure_source": "社会主义竞赛荣誉榜工厂墙报和超额定额压力源",
        "pressure_category": "社会主义竞赛承诺、班组积分榜、荣誉榜提名、工厂墙报、讽刺海报和超额定额压力",
        "soviet_system_entry_points": ["socialist_competition_pledge", "brigade_scoreboard_update", "factory_wall_newspaper_issue", "norm_overfulfillment_pressure"],
        "minimum_backend_fields_to_check": ["enterprise_state", "party_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若社会主义竞赛压力未显性化，则转为荣誉榜、墙报批评和超额定额压力复查。",
        "evidence_grade": "B",
        "quarter_node": "Q07",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M14",
        "historical_pressure_source": "有线广播村庄喇叭地方录音和谣言反制压力源",
        "pressure_category": "有线广播节点、村庄喇叭、地方编辑录音、应急公告线路、广播费欠缴和谣言反制广播",
        "soviet_system_entry_points": ["wired_radio_node_repair", "village_loudspeaker_schedule", "emergency_announcement_line", "rumor_counter_broadcast"],
        "minimum_backend_fields_to_check": ["media_state", "local_service_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若有线广播压力未显性化，则转为村庄喇叭、应急公告线路和谣言反制复查。",
        "evidence_grade": "B",
        "quarter_node": "Q05",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M24",
        "historical_pressure_source": "公务出差令差旅介绍信旅费日补和报销审查压力源",
        "pressure_category": "公务出差令、差旅介绍信、旅费日补、旅馆名额、返程票据和报销审查",
        "soviet_system_entry_points": ["komandirovka_travel_order", "travel_letter_of_introduction", "per_diem_allowance_claim", "travel_expense_audit"],
        "minimum_backend_fields_to_check": ["office_workflow_state", "fiscal_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若公务差旅压力未显性化，则转为旅馆名额、返程票据和日补报销复查。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M19",
        "historical_pressure_source": "出纳备用金预支款报销单和审计扣款压力源",
        "pressure_category": "出纳备用金、预支款、报销单、发票缺口、审计扣款和部门经费冻结",
        "soviet_system_entry_points": ["cash_desk_petty_fund", "accountable_advance_issue", "expense_report_packet", "audit_deduction_order"],
        "minimum_backend_fields_to_check": ["cash_control_state", "audit_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若机关现金压力未显性化，则转为预支款、发票缺口和经费冻结复查。",
        "evidence_grade": "B",
        "quarter_node": "Q07",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M20",
        "historical_pressure_source": "材料出门证厂门卫仓库领料和保卫科复核压力源",
        "pressure_category": "材料出门证、厂门卫、仓库领料单、车皮装卸票、社会主义财产盗窃和保卫科复核",
        "soviet_system_entry_points": ["material_gate_pass", "plant_guard_checkpoint", "warehouse_issue_slip", "gate_pass_theft_signal"],
        "minimum_backend_fields_to_check": ["warehouse_state", "security_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若材料出门证压力未显性化，则转为仓库领料、门卫复核和财产盗窃信号复查。",
        "evidence_grade": "B",
        "quarter_node": "Q07",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M13",
        "historical_pressure_source": "机关打字室速记员复写纸文件编号和案卷装订压力源",
        "pressure_category": "机关打字室、速记员、复写纸、文件编号、清样校对和案卷装订",
        "soviet_system_entry_points": ["typing_pool_queue", "stenographer_assignment", "carbon_paper_shortage", "document_number_registry"],
        "minimum_backend_fields_to_check": ["office_workflow_state", "document_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若打字室压力未显性化，则转为复写纸、文件编号和清样校对复查。",
        "evidence_grade": "B",
        "quarter_node": "Q05",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M28",
        "historical_pressure_source": "翻译处口译员外文电报和合同术语误译压力源",
        "pressure_category": "翻译处、口译员排班、外文电报、合同术语误译、外交照会校核和外语干部培训",
        "soviet_system_entry_points": ["translation_bureau_queue", "interpreter_shift_roster", "foreign_language_cable", "contract_term_mistranslation"],
        "minimum_backend_fields_to_check": ["foreign_affairs_state", "trade_contract_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若翻译口译压力未显性化，则转为外文电报、合同术语和外交照会校核复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M25",
        "historical_pressure_source": "作者合同稿酬支付印数核定和出版社纸张限额压力源",
        "pressure_category": "作者合同、稿酬支付、印数核定、编辑退稿、版权出境授权和出版社纸张限额",
        "soviet_system_entry_points": ["author_contract_registry", "royalty_payment_due", "print_run_approval", "publisher_paper_quota"],
        "minimum_backend_fields_to_check": ["publishing_state", "culture_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若作者合同压力未显性化，则转为稿酬支付、印数核定和纸张限额复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M26",
        "historical_pressure_source": "集体农庄农机抢修拖拉机备件收割期限和燃油票压力源",
        "pressure_category": "集体农庄农机抢修、拖拉机备件、收割期限、燃油票、机务队调度和雨季损失",
        "soviet_system_entry_points": ["kolkhoz_machine_repair_slot", "tractor_sparepart_request", "harvest_deadline_window", "fuel_coupon_for_machinery"],
        "minimum_backend_fields_to_check": ["agriculture_state", "supply_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若农机抢修压力未显性化，则转为拖拉机备件、燃油票和收割期限复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M29",
        "historical_pressure_source": "抚养费扣划工资代扣判决执行员和单位会计协办压力源",
        "pressure_category": "抚养费扣划、工资代扣、判决执行员、家庭来信、离婚子女登记和单位会计协办",
        "soviet_system_entry_points": ["alimony_wage_deduction", "payroll_withholding_order", "bailiff_family_case", "enterprise_accountant_assistance"],
        "minimum_backend_fields_to_check": ["family_state", "legal_execution_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若抚养费执行压力未显性化，则转为工资代扣、家庭来信和单位会计协办复查。",
        "evidence_grade": "B",
        "quarter_node": "Q10",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M17",
        "historical_pressure_source": "候补党员推荐人审查党证党费和退党申诉压力源",
        "pressure_category": "候补党员考察、推荐人审查、党证发放、党费稽核、退党申诉和区委发展名额",
        "soviet_system_entry_points": ["party_candidate_probation_record", "rekomendatsiya_sponsor_check", "party_card_issue", "membership_dues_audit"],
        "minimum_backend_fields_to_check": ["party_organization_state", "cadre_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若候补党员压力未显性化，则转为推荐人审查、党证党费和退党申诉复查。",
        "evidence_grade": "B",
        "quarter_node": "Q06",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M18",
        "historical_pressure_source": "机构印章法律继承编制转隶和预算账户重开压力源",
        "pressure_category": "机构印章交接、法律继承令、编制转隶、资产负债拆分、档案移交和预算账户重开",
        "soviet_system_entry_points": ["ministry_seal_handover", "legal_successor_order", "staffing_table_transfer", "budget_account_reopening"],
        "minimum_backend_fields_to_check": ["institution_reform_state", "fiscal_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若机构交接压力未显性化，则转为印章、账册、编制和预算账户复查。",
        "evidence_grade": "B",
        "quarter_node": "Q06",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M32",
        "historical_pressure_source": "最高苏维埃点名表决法定人数和修正案文本压力源",
        "pressure_category": "最高苏维埃点名表决、法定人数核验、修正案文本合并、代表资格复核、委员会结论和主席团公布",
        "soviet_system_entry_points": ["supreme_soviet_rollcall_sheet", "quorum_verification", "amendment_text_reconciliation", "presidium_promulgation_queue"],
        "minimum_backend_fields_to_check": ["legislative_state", "constitutional_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若立法表决压力未显性化，则转为法定人数、修正案文本和主席团公布程序复查。",
        "evidence_grade": "B",
        "quarter_node": "Q11",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M27",
        "historical_pressure_source": "海关货物申报原产地证明过境舱单和边境检疫压力源",
        "pressure_category": "海关货物申报、原产地证明、过境舱单、边境兽医检疫、保税仓位和关税减免复核",
        "soviet_system_entry_points": ["customs_cargo_declaration", "certificate_of_origin_check", "transit_manifest_control", "border_veterinary_quarantine"],
        "minimum_backend_fields_to_check": ["customs_state", "foreign_trade_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若海关单证压力未显性化，则转为原产地、检疫、保税仓位和关税减免复查。",
        "evidence_grade": "B",
        "quarter_node": "Q09",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M23",
        "historical_pressure_source": "科研中试部委采用院所企业合同和量产放行压力源",
        "pressure_category": "科研中试批、部委采用令、院所企业合同、专利实施奖金、计量国家试验和量产放行",
        "soviet_system_entry_points": ["research_pilot_batch_order", "ministry_adoption_act", "institute_enterprise_contract", "production_series_release"],
        "minimum_backend_fields_to_check": ["science_state", "industrial_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若科研转产压力未显性化，则转为中试批、计量国家试验和量产放行复查。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M21",
        "historical_pressure_source": "大学毕业分配军事教研室宿舍名额和意识形态考试压力源",
        "pressure_category": "大学毕业分配、军事教研室训练、宿舍名额、共青团学生推荐、意识形态考试和返乡服务义务",
        "soviet_system_entry_points": ["university_state_assignment_slot", "military_chair_training_plan", "dormitory_place_allocation", "ideological_exam_record"],
        "minimum_backend_fields_to_check": ["higher_education_state", "youth_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若高校青年压力未显性化，则转为毕业分配、宿舍名额和军事教研室训练复查。",
        "evidence_grade": "B",
        "quarter_node": "Q07",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M22",
        "historical_pressure_source": "部队靶场弹药领用野外油料和演训复盘压力源",
        "pressure_category": "部队靶场时段、弹药领用卡、野外油料定额、演训复盘、事故安全委员会和预备役运送",
        "soviet_system_entry_points": ["training_range_slot", "ammunition_draw_card", "field_fuel_norm", "after_action_critique"],
        "minimum_backend_fields_to_check": ["military_training_state", "logistics_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若演训消耗压力未显性化，则转为靶场时段、弹药油料和事故安全委员会复查。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M16",
        "historical_pressure_source": "电视直播观众来信事实核验和播出更正压力源",
        "pressure_category": "电视直播时段、观众来信分拣、编辑事实核验、地方转播延迟、记者证风险和播出更正",
        "soviet_system_entry_points": ["tv_live_broadcast_slot", "viewer_letter_triage", "editorial_fact_check_file", "broadcast_retraction_notice"],
        "minimum_backend_fields_to_check": ["media_state", "public_opinion_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若电视直播压力未显性化，则转为观众来信、事实核验和播出更正复查。",
        "evidence_grade": "B",
        "quarter_node": "Q06",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M18",
        "historical_pressure_source": "国家计委限额证明基金拨付和国家订货供应令压力源",
        "pressure_category": "国家计委限额证明、基金拨付簿、国家订货供应令、优先类别章、部际调拨电报和季度计划修正",
        "soviet_system_entry_points": ["plan_limit_certificate", "fondy_allocation_book", "state_order_supply_naryad", "quarterly_plan_amendment_protocol"],
        "minimum_backend_fields_to_check": ["planning_state", "supply_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若计划限额压力未显性化，则转为基金拨付、供应令和季度计划修正复查。",
        "evidence_grade": "B",
        "quarter_node": "Q06",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M17",
        "historical_pressure_source": "地方苏维埃执行委员会代表指示和来信承办压力源",
        "pressure_category": "地方苏维埃执行委员会会议记录、议程项、代表指示、来信承办卡、市政预算修正和街区工单销号",
        "soviet_system_entry_points": ["ispolkom_session_protocol", "local_soviet_agenda_item", "deputy_instruction_register", "petition_assignment_card"],
        "minimum_backend_fields_to_check": ["local_governance_state", "petition_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若执行委员会压力未显性化，则转为代表指示、来信承办卡和街区工单复查。",
        "evidence_grade": "B",
        "quarter_node": "Q06",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M11",
        "historical_pressure_source": "冬季准备护照锅炉房检查热网试压和燃料到货压力源",
        "pressure_category": "冬季准备护照、区锅炉房检查、热网压力试验、煤炭燃料到货、抢修队名册和居民供热投诉",
        "soviet_system_entry_points": ["winter_readiness_passport", "district_boiler_inspection", "heat_network_pressure_test", "coal_fuel_delivery_slot"],
        "minimum_backend_fields_to_check": ["utility_state", "energy_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若冬季准备压力未显性化，则转为锅炉检查、燃料到货和居民供热投诉复查。",
        "evidence_grade": "B",
        "quarter_node": "Q04",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M20",
        "historical_pressure_source": "储蓄银行取款工资现金国债认购和现金计划缺口压力源",
        "pressure_category": "储蓄银行取款排队、工资现金兑现日、国债认购记录、彩票配额、家庭存款续存和现金计划缺口",
        "soviet_system_entry_points": ["sberbank_withdrawal_queue", "wage_cash_redemption_day", "state_bond_subscription_record", "cash_plan_shortfall_signal"],
        "minimum_backend_fields_to_check": ["bank_cash_state", "household_finance_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若居民现金压力未显性化，则转为工资兑现、国债认购和储蓄银行取款复查。",
        "evidence_grade": "B",
        "quarter_node": "Q07",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M24",
        "historical_pressure_source": "国家保险理赔员农作物灾损现场单和赔付队列压力源",
        "pressure_category": "国家保险理赔员、农作物灾损现场单、财产损害清册、保费收缴路线、赔付队列和道德风险复核",
        "soviet_system_entry_points": ["gosstrakh_claim_adjuster", "crop_loss_field_act", "property_damage_inventory", "compensation_payout_queue"],
        "minimum_backend_fields_to_check": ["insurance_state", "agriculture_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若国家保险压力未显性化，则转为灾损现场单、赔付队列和道德风险复核。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M15",
        "historical_pressure_source": "中等技校实习企业师傅车间安全和就业承诺压力源",
        "pressure_category": "中等技校实习分配、企业师傅名额、车间安全交底、学生助学金、就业承诺和共青团劳动队报告",
        "soviet_system_entry_points": ["technical_school_practicum_assignment", "enterprise_mentor_slot", "shopfloor_training_safety_brief", "job_placement_commitment"],
        "minimum_backend_fields_to_check": ["vocational_education_state", "enterprise_labor_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若技校实习压力未显性化，则转为企业师傅、安全交底和就业承诺复查。",
        "evidence_grade": "B",
        "quarter_node": "Q05",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M22",
        "historical_pressure_source": "集市卫生检查食品化验兽医章和污染批次召回压力源",
        "pressure_category": "集市卫生检查、食品化验合格证、肉乳兽医章、食堂留样、污染批次召回和摊贩处罚",
        "soviet_system_entry_points": ["sanitary_market_inspection", "food_lab_certificate", "meat_dairy_vet_stamp", "contaminated_batch_recall"],
        "minimum_backend_fields_to_check": ["food_safety_state", "consumer_supply_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若食品卫生压力未显性化，则转为化验证书、兽医章和污染批次召回复查。",
        "evidence_grade": "B",
        "quarter_node": "Q08",
        "no_future_actor_knowledge": True,
    },
    {
        "month_id": "M19",
        "historical_pressure_source": "车辆技术年检交通民警登记驾驶员体检和车库许可压力源",
        "pressure_category": "车辆技术年检、交通民警登记、驾驶员体检证明、车库许可证队列、备胎电瓶配给和事故责任书",
        "soviet_system_entry_points": ["vehicle_technical_inspection", "traffic_militia_registration", "driver_medical_certificate", "accident_fault_protocol"],
        "minimum_backend_fields_to_check": ["traffic_militia_state", "municipal_transport_state", "review_queue"],
        "may_generate_document_or_directive": True,
        "alternative_form_if_not_triggered": "若车辆年检压力未显性化，则转为交通登记、车库许可和事故责任书复查。",
        "evidence_grade": "B",
        "quarter_node": "Q07",
        "no_future_actor_knowledge": True,
    },
]


def stable_digest(value, length=16):
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:length]


def _time_horizon_effects(subject, lag_months):
    return {
        "subject": subject,
        "lag_months": int(lag_months),
        "short_term": {
            "window": "M+0-M+1",
            "possible_positive": "可形成局部缓冲、组织动员或事实澄清。",
            "possible_negative": "也可能立即显性化成本、短缺、干部怨气或群众预期压力。",
        },
        "medium_term": {
            "window": "M+2-M+6",
            "possible_positive": "若承办机关、资源和程序闭合，可转为执行率、生产率或社会稳定收益。",
            "possible_negative": "若承接不足，短期收益会转为执行折扣、财政包袱或政治反弹。",
        },
        "long_term": {
            "window": "M+7+",
            "possible_positive": "制度化吸收后可改善长期治理质量、合法性和真实反馈。",
            "possible_negative": "若重复占用硬资源或破坏程序合法性，长期可能固化结构性风险。",
        },
        "reversal_allowed": True,
        "review_sequence": ["next_month_review", "quarter_review", "six_month_or_annual_audit"],
    }


def _bivalent_condition_profile(subject):
    return {
        "subject": subject,
        "positive_conditions": [
            "证据充分且没有未登记指标时，只能在规则和指标门通过后形成 bounded/coarse 效果。",
            "资源、程序、组织责任链和复查月份齐备时，允许短期成本与中长期收益并存。",
            "强度适中、先试点后推广时，良性臂优先进入复查而不是直接 exact 结算。",
        ],
        "negative_conditions": [
            "证据不足、程序越界、组织责任不清或资源重复占用时，必须降级为 pending/exploratory。",
            "强度过高、过快公开或越过政治局和承办机关程序时，恶性臂优先进入风险复查。",
            "LLM 只能提出解释或候选，不得生成 numeric_flows 或 index_delta_record。",
        ],
        "no_single_direction_policy": "任何政策不得只有收益，任何危机不得只有损失。",
        "evidence_downgrade_policy": "方向、强度或承接证据不清时降级，不得声明闭合机制。",
    }


def _cycle_resolution_policy():
    return {
        "order": list(CYCLE_RESOLUTION_ORDER),
        "policy": "循环依赖按硬资源、法定程序、军事后勤、财政预算、社会反馈、媒体传播、残余影响顺序解环。",
        "double_count_guard": "同一资源、财政、铁路运力、干部、住房材料、进口设备、军费或外汇不得重复使用。",
        "frontstage_visibility": "summary_only",
    }


def _lag_profile(lag_months):
    return {
        "default_lag_months": int(lag_months),
        "quarter_review": True,
        "long_tail_review": "six_month_audit",
        "review_sequence": ["next_month_review", "quarter_review", "six_month_or_annual_audit"],
    }


def _saturation_rule_profile():
    return {
        "rule": "strength_too_low_no_effect_strength_mid_optimal_strength_high_backlash",
        "low": "no_effect_or_symbolic",
        "mid": "bounded_effect",
        "high": "backlash_or_execution_discount",
        "resource_shortage_policy": "downgrade_to_pending_or_exploratory",
        "procedure_illegality_policy": "block_exact_and_route_to_mechanism_gap_ledger",
    }


def _conservation_gate_profile(scope):
    return {
        "gate": "ConservationGate",
        "scope": scope or "shared_resource_pool_no_double_count",
        "resource_pools": ["fiscal", "material", "cadre", "housing", "foreign_exchange", "defense", "transport"],
        "double_count_policy": "block_exact_and_route_to_mechanism_gap_ledger",
    }


def _review_strategy(evidence_grade, status):
    return {
        "review_month": "next_month_or_quarter",
        "cadence": "next_month" if evidence_grade in {"A", "B"} and status in {"approved", "auto_validated"} else "next_month_and_quarter",
        "quarter_review": True,
        "six_month_or_annual_audit": True,
        "missing_evidence_route": "pending_fact_ledger",
        "missing_formula_route": "mechanism_gap_ledger",
    }


def _source_material_policy(subject):
    return {
        "subject": subject,
        "local_material_required": True,
        "source_boundary_policy_id": "SOURCE-BOUNDARY-001",
        "frontend_visibility": "digest_counts_only",
        "external_fact_check_policy": "may_check context but must not change rules, formulas, thresholds, numeric_flows, or settlement",
        "missing_source_route": "pending_fact_ledger",
        "unlinked_mechanism_route": "mechanism_gap_ledger",
    }


def _settlement_admission_profile(subject, status, evidence_grade, effect_admission):
    return {
        "subject": subject,
        "initial_admission_state": "pending_or_provisional",
        "catalog_status": status,
        "evidence_grade": evidence_grade,
        "effect_admission_ceiling": effect_admission,
        "exact_numeric_flow_allowed": False,
        "llm_numeric_flow_forbidden": True,
        "formal_settlement_requires": list(SETTLEMENT_GATE_CHAIN),
        "engine_flow_builder_owns": ["numeric_flows", "index_delta_record"],
        "missing_rule_route": "mechanism_gap_ledger",
        "missing_indicator_route": "mechanism_gap_ledger",
        "missing_formula_route": "mechanism_gap_ledger",
        "missing_evidence_route": "pending_fact_ledger",
        "runtime_audit_packet_required": True,
        "frontstage_visibility": "digest_counts_only",
    }


def _backend_settlement_participation_profile(subject, report_scope="mechanism", linked_loop_ids=None):
    linked_loop_ids = list(linked_loop_ids or [])
    return {
        "profile_kind": "BackendSettlementParticipationProfile",
        "schema_version": "backend-settlement-participation-v1",
        "subject": subject,
        "report_scope": report_scope,
        "participates_in_backend_settlement": True,
        "narrative_only_forbidden": True,
        "deterministic_settlement_owner": "local_engine_flow_builder",
        "required_backend_artifacts": [
            "numeric_flows",
            "index_delta_record",
            "hard_state_candidate",
            "committed_state",
            "review_queue",
            "report_route_record",
        ],
        "required_interlocks": [
            "cross_domain_edges",
            "index_dependency_graph",
            "MechanismReportingChannel",
            "ConservationGate",
            "ReviewQueueRouter",
            "RuntimeAuditPacket",
            "BLevelReplay",
        ],
        "formal_settlement_requires": list(SETTLEMENT_GATE_CHAIN),
        "linked_foundational_loop_ids": linked_loop_ids,
        "minimum_existing_loop_link_count": 0 if report_scope in {"cross_domain_edge", "attribution_policy", "llm_governance"} else 1,
        "existing_mechanism_loop_required": report_scope not in {"cross_domain_edge", "attribution_policy", "llm_governance"},
        "mechanism_gap_route": "mechanism_gap_ledger",
        "pending_fact_route": "pending_fact_ledger",
        "llm_numeric_flow_forbidden": True,
        "frontstage_visibility": "digest_counts_only",
        "report_route_required_for_committed_delta": True,
        "report_route_profile_kind": "MechanismReportingChannel",
        "report_route_channels": [
            "fixed_information_report",
            "department_or_republic_special_report_to_general_secretary",
        ],
        "report_route_rule": "any_numeric_flow_or_index_delta_change_must_be_reflected_in_fixed_information_report_or_department_republic_special_report",
        "runtime_audit_refs": {
            "runtime_audit_packet": True,
            "backend_settlement_gate": True,
            "reporting_channel_gate": True,
            "b_replay_or_special_sample": True,
            "completion_claim_gate": "backend profile text alone never sufficient",
        },
    }


def _central_body_compression_policy(archetype="general_governance", report_scope="mechanism"):
    return {
        "profile_kind": "CentralBodyCompressionPolicy",
        "schema_version": "central-body-compression-v1",
        "archetype": archetype,
        "report_scope": report_scope,
        "central_body_mode": "compact_summary_only",
        "central_body_budget": {
            "max_detail_bullets_per_subject": 3,
            "must_merge_same_route_items": True,
            "raw_local_case_list_forbidden": True,
            "routine_detail_table_forbidden": True,
        },
        "central_report_inclusion_thresholds": [
            "union_level_policy_or_legal_threshold_crossed",
            "cross_republic_or_cross_ministry_dispute",
            "central_budget_military_security_or_foreign_policy_effect",
            "public_order_supply_crisis_or_party_line_risk",
            "general_secretary_directive_or_politburo_review_due",
        ],
        "republic_card_route": {
            "route": "union_republic_card",
            "cadence": "regular_republic_card_update",
            "clickthrough_route": "union_republic_detail_page",
            "monthly_comprehensive_report": {
                "document_kind": "union_republic_monthly_comprehensive_report",
                "document_title_template": "{republic_name}本月综合报告",
                "frontstage_file_label": "某加盟共和国本月综合报告",
                "presentation_form": "information_bulletin",
                "body_style": "party_state_information_bulletin",
                "qualitative_only": True,
                "numeric_data_forbidden": True,
                "raw_table_forbidden": True,
                "allowed_change_terms": [
                    "明显好转",
                    "有所改善",
                    "大体平稳",
                    "局部增多",
                    "趋于紧张",
                    "明显加重",
                    "待核",
                ],
                "must_include": [
                    "phenomenon_summary",
                    "responsible_republic_organs",
                    "information_filter_note",
                    "reporting_distortion_review",
                    "runtime_audit_packet_ref",
                    "review_month",
                ],
                "section_budget": {
                    "max_sections": 5,
                    "max_bullets_per_section": 3,
                    "merge_same_route_items": True,
                    "no_raw_local_case_list": True,
                },
                "information_filter_mechanism": {
                    "required": True,
                    "filter_layers": [
                        "republic_party_committee_precheck",
                        "republic_council_ministers_office_summary",
                        "sector_department_redaction",
                        "secretariat_receiving_filter",
                    ],
                    "must_preserve_refs": [
                        "indicator_delta_ref",
                        "numeric_flow_ref",
                        "runtime_audit_packet_ref",
                    ],
                    "frontstage_rule": "show_filter_presence_and_direction_only_not_backend_values",
                },
                "reporting_distortion_mechanism": {
                    "required": True,
                    "linked_state": "reporting_distortion_state",
                    "risk_forms": [
                        "local_optimistic_smoothing",
                        "delayed_bad_news",
                        "responsibility_shift_to_union_center",
                        "selective_case_omission",
                    ],
                    "review_gate": "ReportingDistortionReviewGate",
                    "frontstage_rule": "show_distortion_risk_as_basic_or_light_or_obvious_or_serious_only",
                },
                "page_bloat_guard": "republic_detail_page_must_show_monthly_report_file_first; routine_tables_collapse_or_remain_secondary",
            },
            "applies_when": [
                "obviously_not_central_managed",
                "routine_local_execution_detail",
                "below_central_threshold",
                "district_enterprise_or_communal_service_granularity",
            ],
            "must_keep": [
                "indicator_delta_ref",
                "numeric_flow_ref",
                "responsible_local_organ",
                "review_month",
                "runtime_audit_packet_ref",
                "information_filter_ref",
                "reporting_distortion_ref",
            ],
            "frontstage_visibility": "card_summary_only",
        },
        "department_card_route": {
            "route": "responsible_department_card",
            "cadence": "regular_department_card_update",
            "clickthrough_route": "responsible_department_detail_page",
            "monthly_execution_report": {
                "document_kind": "responsible_department_monthly_execution_report",
                "document_title_template": "{department_name}本月执行专报",
                "frontstage_file_label": "某部门本月执行专报",
                "presentation_form": "department_information_bulletin",
                "body_style": "ministerial_execution_note",
                "qualitative_only": True,
                "numeric_data_forbidden": True,
                "raw_table_forbidden": True,
                "allowed_change_terms": [
                    "执行顺畅",
                    "有所改善",
                    "大体平稳",
                    "协调偏慢",
                    "积压增多",
                    "明显受阻",
                    "待核",
                ],
                "must_include": [
                    "execution_phenomenon_summary",
                    "responsible_department_organs",
                    "ministerial_filter_note",
                    "implementation_distortion_review",
                    "runtime_audit_packet_ref",
                    "review_month",
                    "cross_domain_edge_ref",
                ],
                "section_budget": {
                    "max_sections": 5,
                    "max_bullets_per_section": 3,
                    "merge_same_route_items": True,
                    "no_raw_department_case_list": True,
                },
                "information_filter_mechanism": {
                    "required": True,
                    "filter_layers": [
                        "ministerial_office_precheck",
                        "sector_bureau_summary",
                        "planning_finance_or_personnel_redaction",
                        "secretariat_receiving_filter",
                    ],
                    "must_preserve_refs": [
                        "indicator_delta_ref",
                        "numeric_flow_ref",
                        "runtime_audit_packet_ref",
                    ],
                    "frontstage_rule": "show_execution_direction_and_responsible_boundary_only_not_backend_values",
                },
                "implementation_distortion_mechanism": {
                    "required": True,
                    "linked_state": "department_reporting_distortion_state",
                    "risk_forms": [
                        "ministerial_self_protection",
                        "optimistic_completion_wording",
                        "resource_request_padding",
                        "responsibility_shift_to_subordinate_or_republic",
                    ],
                    "review_gate": "DepartmentReportDistortionReviewGate",
                    "frontstage_rule": "show_department_distortion_risk_as_basic_or_light_or_obvious_or_serious_only",
                },
                "page_bloat_guard": "department_detail_page_must_show_monthly_execution_report_file_first; routine_tables_collapse_or_remain_secondary",
            },
            "applies_when": [
                "ministerial_technical_detail",
                "routine_department_execution",
                "not_material_for_general_secretary_body",
                "below_central_threshold",
                "sector_office_or_enterprise_granularity",
            ],
            "must_keep": [
                "indicator_delta_ref",
                "numeric_flow_ref",
                "responsible_department_organ",
                "review_month",
                "runtime_audit_packet_ref",
                "information_filter_ref",
                "implementation_distortion_ref",
            ],
            "frontstage_visibility": "card_summary_only",
        },
        "negative_guard": "local_or_overly_detailed_items_must_not_expand_fixed_information_report_body; route_to_republic_or_department_card_with_audit_refs",
    }


def _reporting_channel_profile(subject, archetype="general_governance", report_scope="mechanism"):
    chain = DOMAIN_ARCHETYPE_ORGAN_CHAINS.get(archetype) or DOMAIN_ARCHETYPE_ORGAN_CHAINS["general_governance"]
    compression_policy = _central_body_compression_policy(archetype, report_scope)
    return {
        "profile_kind": "MechanismReportingChannel",
        "schema_version": "mechanism-reporting-channel-v1",
        "subject": subject,
        "report_scope": report_scope,
        "fixed_information_report_required": True,
        "special_report_to_general_secretary_allowed": True,
        "minimum_report_channels": [
            "fixed_information_report",
            "department_or_republic_special_report_to_general_secretary",
            "union_republic_card",
            "responsible_department_card",
        ],
        "routing_rule": "index_delta_record_or_numeric_flows_change_must_surface_in_fixed_report_or_special_report",
        "body_routing_rule": "central_body_accepts_only_compact_summary_and_threshold_crossing_items; non_central_or_overly_detailed_items_route_to_union_republic_card_or_responsible_department_card",
        "central_body_compression_policy": compression_policy,
        "fixed_information_report": {
            "recipient": "总书记",
            "cadence": "monthly_or_next_review",
            "body_mode": "compact_summary_only",
            "body_budget": compression_policy["central_body_budget"],
            "content_requirements": [
                "triggering_mechanism_id",
                "source_index",
                "target_index",
                "numeric_delta_record_ref",
                "situation_change_summary",
                "responsible_organs",
                "review_month",
            ],
            "include_only_if": list(compression_policy["central_report_inclusion_thresholds"]),
            "local_detail_destination": "union_republic_card_or_responsible_department_card",
            "frontstage_visibility": "summary_only",
        },
        "special_report_to_general_secretary": {
            "sender_options": [chain["lead_organ"]] + list(chain["carrying_organs"])[:3],
            "trigger_conditions": [
                "threshold_crossed",
                "quarter_review_due",
                "regional_or_department_dispute",
                "public_order_or_supply_risk",
                "mechanism_gap_or_pending_fact",
            ],
            "body_mode": "compact_threshold_report",
            "local_detail_destination": "union_republic_card_or_responsible_department_card",
            "must_reference": [
                "RuntimeAuditPacket",
                "index_dependency_graph",
                "ConservationGate",
                "ReviewQueueRouter",
            ],
            "frontstage_visibility": "summary_only",
        },
        "union_republic_card": compression_policy["republic_card_route"],
        "responsible_department_card": compression_policy["department_card_route"],
        "negative_guard": "mechanism_changes_without_report_route_are_incomplete_and_must_enter_mechanism_gap_ledger",
        "runtime_audit_refs": {
            "runtime_audit_packet": True,
            "reporting_channel_gate": True,
            "completion_claim_gate": "reported change text alone never sufficient",
        },
        "frontstage_visibility": "summary_only",
    }


def _edge_arm_profile(subject):
    return {
        "subject": subject,
        "positive_arm": [
            "当证据、资源、程序和承办机关同时闭合时，此跨域边可以形成有限缓冲、组织吸收或治理能力改善。",
            "当强度适中且设置下月或季度复查时，短期成本和中长期收益可以分开入账。",
        ],
        "negative_arm": [
            "当证据不足、资源重复占用、程序越界或责任链不清时，此跨域边不得精确结算。",
            "当强度过高或时间滞后被忽略时，此跨域边会通过执行折扣、干部怨气、群众公平感下降或强力系统过载反噬。",
        ],
        "no_single_direction_policy": "跨域影响不得只有单向收益或单向惩罚。",
        "admission_policy": "仅可作为 pending/provisional 机制候选，须经规则、指标、守恒和本地结算门后入账。",
    }


def _source_material_registry_rows():
    rows = []
    for row in LOCAL_SOURCE_MATERIAL_REGISTRY:
        item = dict(row)
        path = APP_ROOT / item.get("path", "")
        item["exists"] = path.exists()
        item["frontstage_visibility"] = "hidden_digest_only"
        rows.append(item)
    return rows


def _source_refs_for_archetype(archetype):
    base = ["LOCKED-SCRIPT-DOCX", "SOURCE-BOUNDARY-POLICY", "MECHANISM-SOURCE-INDEX", "FORMULA-REGISTRY", "RULE-TABLE"]
    extra = {
        "economic_plan": ["MECHANISM-SRC-PLAN-ECONOMY", "ECONOMIC-STAT-SOURCE-INDEX", "ECONOMIC-BASELINE-VALUES", "ECONOMIC-PDF-NARHOZ-1985"],
        "infrastructure_production": ["ECONOMIC-STAT-SOURCE-INDEX", "ECONOMIC-PDF-KAPSTROY", "MECHANISM-SRC-PLAN-ECONOMY"],
        "social_life": ["MONTHLY-EVENT-CALENDAR", "CADRE-SOURCE-INDEX", "OPERATION-GORBACHEV-MEMOIRS"],
        "rural_food": ["ECONOMIC-STAT-SOURCE-INDEX", "ECONOMIC-BASELINE-VALUES", "MECHANISM-SRC-PLAN-ECONOMY"],
        "institutional_legal": ["MECHANISM-SRC-CC-FACTIONS", "MECHANISM-SRC-POLITBURO-FACTIONS", "OPERATION-CHERNYAEV-POLITBURO", "CADRE-SOURCE-INDEX"],
        "decision_document": ["OPERATION-CHERNYAEV-POLITBURO", "OPERATION-GORBACHEV-MEMOIRS", "CADRE-SOURCE-INDEX", "MECHANISM-SRC-POLITBURO-FACTIONS"],
        "military_security": ["OPERATION-AFGHAN-WAR", "OPERATION-WARSAW-PACT", "CADRE-SOURCE-INDEX", "SUPPLEMENTAL-OPERATION-MANIFEST"],
        "ideology_culture": ["OPERATION-INTELLIGENTSIA", "OPERATION-GORBACHEV-MEMOIRS", "TERMINOLOGY-RU-ZH", "MONTHLY-EVENT-CALENDAR"],
        "nationality_republic": ["OPERATION-NATIONALITIES", "REPUBLIC-ECONOMIC-BASELINE", "MONTHLY-EVENT-CALENDAR", "CADRE-SOURCE-INDEX"],
        "external_trade": ["OPERATION-WARSAW-PACT", "ECONOMIC-STAT-SOURCE-INDEX", "ECONOMIC-PDF-NARHOZ-1985", "MONTHLY-EVENT-CALENDAR"],
        "science_technology": ["SUPPLEMENTAL-MECHANISM-MATRIX", "ECONOMIC-STAT-SOURCE-INDEX", "OPERATION-INTELLIGENTSIA"],
        "general_governance": ["MONTHLY-EVENT-CALENDAR", "CADRE-SOURCE-INDEX", "SUPPLEMENTAL-OPERATION-MANIFEST"],
    }
    refs = []
    for source_id in base + list(extra.get(archetype, extra["general_governance"])):
        if source_id not in refs:
            refs.append(source_id)
    return refs


def _edge(source_index, target_index, channel, sign, strength, lag_months, *, evidence_grade="B", review_month="next_month", visibility="summary_only"):
    return {
        "source_index": source_index,
        "target_index": target_index,
        "channel": channel,
        "sign": "positive" if sign >= 0 else "negative",
        "strength": round(abs(float(strength)), 2),
        "lag_months": int(lag_months),
        "saturation_rule": "low_no_effect_mid_optimal_high_backlash",
        "conservation_gate": "shared_resource_pool_no_double_count",
        "conservation": "same_resource_or_authority_pool_must_be_de_duplicated",
        "evidence_grade": evidence_grade,
        "review_month": review_month,
        "frontstage_visibility": visibility,
        "resource_constraint": "shared fiscal/material/cadre/housing/foreign_exchange/defense/transport capacity must be conserved",
        "procedure_constraint": "RuleRegistryGate and IndicatorRegistryGate must pass before formal settlement",
        "organization_constraint": "responsibility_chain and assignee ledger must identify the carrying organs",
        "time_constraint": "lag_months and review_month must route delayed effects into review",
        "time_horizon_effects": _time_horizon_effects(channel, lag_months),
        "bivalent_condition_profile": _bivalent_condition_profile(channel),
        "edge_arm_profile": _edge_arm_profile(channel),
        "cycle_resolution_policy": _cycle_resolution_policy(),
        "settlement_admission_profile": _settlement_admission_profile(channel, "safe_draft", evidence_grade, "exploratory_or_pending"),
        "backend_settlement_profile": _backend_settlement_participation_profile(
            "跨域边:%s:%s->%s" % (channel, source_index, target_index),
            "cross_domain_edge",
        ),
        "reporting_channel_profile": _reporting_channel_profile(
            "跨域边:%s:%s->%s" % (channel, source_index, target_index),
            _domain_archetype(channel),
            "cross_domain_edge",
        ),
    }


def _positive_arm(title):
    return [
        "证据充分、程序合法且资源承接明确时，%s可以提升制度执行、缓和局部压力或改善长期决策质量。" % title,
        "强度适中并设置复查时，短期成本可被组织承接，长期收益进入下月或季度复查。",
        "有限试点、明确承办机关和保守口径入账时，允许形成 bounded 或 coarse 级效果。",
    ]


def _negative_arm(title):
    return [
        "证据不足、程序越界或资源不足时，%s不得精确入账，只能进入待核或探索性分支。" % title,
        "强度过高会触发干部怨气、执行折扣、短缺显性化、保守派反弹或共和国事实控制风险。",
        "若同一财政、物资、干部、住房、外汇、军费或交通能力被重复占用，必须由 conservation gate 拦截。",
    ]


def _test_scenarios(mechanism_id):
    return [
        {"scenario_id": "%s-POS" % mechanism_id, "kind": "positive_arm", "expected_admission": "bounded_or_coarse"},
        {"scenario_id": "%s-NEG" % mechanism_id, "kind": "negative_arm", "expected_admission": "pending_or_exploratory"},
        {"scenario_id": "%s-EDGE" % mechanism_id, "kind": "cross_domain_loop", "expected_admission": "bounded"},
        {"scenario_id": "%s-EVIDENCE-GAP" % mechanism_id, "kind": "evidence_gap", "expected_ledger": "pending_fact_ledger"},
        {"scenario_id": "%s-MECH-GAP" % mechanism_id, "kind": "mechanism_gap", "expected_ledger": "mechanism_gap_ledger"},
        {"scenario_id": "%s-SATURATION" % mechanism_id, "kind": "saturation", "expected_rule": "low_mid_high_backlash"},
        {"scenario_id": "%s-LAG" % mechanism_id, "kind": "lag", "expected_review": "next_month_or_quarter"},
        {"scenario_id": "%s-CONSERVATION" % mechanism_id, "kind": "conservation_failure", "expected_blocker": "INDEX-FORMULA-ORPHAN"},
        {"scenario_id": "%s-FRONT" % mechanism_id, "kind": "frontstage_visibility", "expected_visibility": "summary_only"},
    ]


def _loop_test_scenarios(loop_id):
    return [
        {"scenario_id": "%s-POS" % loop_id, "kind": "positive_arm", "expected_admission": "exploratory_or_pending"},
        {"scenario_id": "%s-NEG" % loop_id, "kind": "negative_arm", "expected_admission": "pending_fact_or_mechanism_gap"},
        {"scenario_id": "%s-EDGE" % loop_id, "kind": "cross_domain_edge", "expected_min_edge_count": 1},
        {"scenario_id": "%s-LAG" % loop_id, "kind": "lag", "expected_review": "next_month_or_quarter"},
        {"scenario_id": "%s-CONSERVATION" % loop_id, "kind": "conservation_failure", "expected_blocker": "shared_resource_pool_no_double_count"},
        {"scenario_id": "%s-RUNTIME" % loop_id, "kind": "runtime_audit_packet", "expected_visibility": "summary_only"},
    ]


def _loop_runtime_refs(loop_id):
    return {
        "runtime_audit_packet": True,
        "b_level_or_special_sample": "%s-loop-sample" % loop_id,
        "quarter_review": True,
        "six_month_audit": True,
        "reporting_channel_gate": True,
        "completion_claim_gate": "loop text alone never sufficient",
    }


def _loop_dependency_graph(upstream, downstream, channel, strength, lag_months):
    return IndexDependencyGraphBuilder.build(
        [
            {
                "source_index": upstream,
                "target_index": downstream,
                "channel": channel,
                "sign": "positive" if strength >= 0 else "negative",
                "strength": round(abs(float(strength)), 2),
                "lag_months": int(lag_months),
                "saturation_rule": "low_no_effect_mid_optimal_high_backlash",
                "conservation_gate": "shared_resource_pool_no_double_count",
                "evidence_grade": "B",
                "review_month": "next_month_or_quarter",
                "frontstage_visibility": "summary_only",
            }
        ]
    )


def _historical_pressure_runtime_refs(pressure_id):
    return {
        "runtime_audit_packet": True,
        "historical_calendar_state": True,
        "b_level_or_special_sample": "%s-pressure-sample" % pressure_id,
        "quarter_review": True,
        "reporting_channel_gate": True,
        "completion_claim_gate": "historical pressure text alone never sufficient",
    }


def _historical_pressure_test_scenarios(pressure_id):
    return [
        {"scenario_id": "%s-TRIGGER" % pressure_id, "kind": "pressure_trigger", "expected_review": "month_and_quarter"},
        {"scenario_id": "%s-POS" % pressure_id, "kind": "positive_arm", "expected_admission": "bounded_or_coarse"},
        {"scenario_id": "%s-NEG" % pressure_id, "kind": "negative_arm", "expected_admission": "pending_or_exploratory"},
        {"scenario_id": "%s-EDGE" % pressure_id, "kind": "cross_domain_edge", "expected_min_edge_count": 2},
        {"scenario_id": "%s-ALT" % pressure_id, "kind": "alternative_form", "expected_policy": "no_mechanical_history_replay"},
        {"scenario_id": "%s-NO-FUTURE" % pressure_id, "kind": "future_knowledge_guard", "expected_blocker": "future_actor_knowledge_forbidden"},
        {"scenario_id": "%s-PENDING" % pressure_id, "kind": "evidence_gap", "expected_ledger": "pending_fact_ledger"},
        {"scenario_id": "%s-RUNTIME" % pressure_id, "kind": "runtime_audit_packet", "expected_visibility": "summary_only"},
        {"scenario_id": "%s-QUARTER" % pressure_id, "kind": "quarter_node", "expected_entered": True},
    ]


def _historical_pressure_cross_domain_edges(pressure_id, source):
    evidence_grade = source.get("evidence_grade") or "B"
    review_month = "trigger_month_plus_one_and_quarter"
    edge_specs = {
        "HIST-PRESS-01": [
            ("危机热度", "公开性压力", "核安全事故公开压力与谣言替代", 0.78, 1),
            ("机关执行率", "群众支持", "透明抢险、补偿和工业安全整改", 0.46, 2),
            ("危机热度", "国际环境", "迟报隐瞒扩大国际压力", -0.55, 1),
        ],
        "HIST-PRESS-02": [
            ("财政压力", "军队服从", "战争负担、伤亡公开和军费挤出", -0.48, 2),
            ("机关执行率", "群众支持", "老兵安置和家属保障改善社会承接", 0.42, 3),
            ("国际环境", "军队服从", "有序撤军改善外部压力与军队荣誉叙事", 0.36, 2),
        ],
        "HIST-PRESS-03": [
            ("企业执行力", "供应稳定", "国家订货、企业自主权和物资履约配套", 0.52, 2),
            ("财政压力", "供应稳定", "补贴、价格扭曲和短缺显性化", -0.44, 2),
            ("公开性压力", "机关执行率", "经济改革承诺与履约复查压力", 0.33, 1),
        ],
        "HIST-PRESS-04": [
            ("公开性压力", "全党团结", "代表制改革公开讨论冲击组织集中", -0.43, 2),
            ("机关执行率", "群众支持", "法制化议事和代表渠道提升程序信任", 0.39, 3),
            ("总书记权威", "保守派压力", "宪制改革节奏与党领导原则争论", -0.35, 2),
        ],
        "HIST-PRESS-05": [
            ("国际环境", "保守派压力", "东欧政治变化和华约声望冲击党内路线争论", 0.58, 1),
            ("军队服从", "全党团结", "华约协调、军队政治解释和组织纪律维护", 0.34, 2),
            ("共和国离心风险", "全党团结", "外部示范效应与共和国法权诉求联动", -0.47, 2),
        ],
        "HIST-PRESS-06": [
            ("公开性压力", "危机热度", "事实核验不足时谣言替代和预期螺旋", 0.48, 1),
            ("机关执行率", "群众支持", "基层解释和事实核准改善媒体可信度", 0.36, 2),
            ("公开性压力", "保守派压力", "公开节奏失衡引发收紧要求", 0.31, 1),
        ],
        "HIST-PRESS-07": [
            ("企业执行力", "财政压力", "合作社吸纳服务业、税收登记和自负盈亏", -0.42, 2),
            ("供应稳定", "群众支持", "服务业供给和消费选择改善群众承接", 0.36, 2),
            ("财政压力", "危机热度", "价格套利、税收缺口和公平感争议", 0.33, 1),
        ],
        "HIST-PRESS-08": [
            ("企业执行力", "危机热度", "工资拖欠、矿区供应和劳动集体行动", -0.55, 2),
            ("机关执行率", "群众支持", "工会调停、劳动安全整改和供应补偿", 0.37, 2),
            ("公开性压力", "机关执行率", "工资供应公开化进入承办复查", 0.35, 1),
        ],
        "HIST-PRESS-09": [
            ("国际环境", "财政压力", "国际金融接触、外债展期和信用条件", 0.50, 3),
            ("机关执行率", "国际环境", "技术任务团、数据透明和信用解释", 0.34, 2),
            ("共和国离心风险", "财政压力", "主权焦虑与共和国财政诉求联动", 0.39, 2),
        ],
        "HIST-PRESS-10": [
            ("供应稳定", "群众支持", "私人小块地、农资燃料和城市食品补充", 0.43, 2),
            ("财政压力", "供应稳定", "采购补贴、粮食进口和化肥燃料竞争", -0.39, 2),
            ("企业执行力", "供应稳定", "农机维修和农村道路影响采购履约", 0.34, 3),
        ],
        "HIST-PRESS-11": [
            ("军队服从", "群众支持", "复员安置、军官住房和军属保障改善社会承接", 0.41, 3),
            ("财政压力", "军队服从", "住房就业挤压和撤回驻军安置负担", -0.38, 2),
            ("公开性压力", "机关执行率", "复员诉求公开化进入承办复查", 0.32, 1),
        ],
        "HIST-PRESS-12": [
            ("公开性压力", "全党团结", "政治俱乐部、人民阵线和议程竞争冲击组织集中", -0.46, 1),
            ("机关执行率", "群众支持", "非正式协会登记和法制吸收改善程序信任", 0.35, 2),
            ("危机热度", "保守派压力", "街头动员、罢工委员会连接和收紧要求", 0.37, 1),
        ],
        "HIST-PRESS-13": [
            ("共和国离心风险", "财政压力", "联盟条约谈判、主权宣言和财政留成争议", 0.55, 2),
            ("机关执行率", "全党团结", "联盟法和共和国法边界清晰时改善组织承接", 0.34, 2),
            ("国际环境", "共和国离心风险", "外部承认预期与退出程序歧义联动", 0.40, 2),
        ],
        "HIST-PRESS-14": [
            ("供应稳定", "危机热度", "供热水电中断、公交拥堵和维修积压", -0.50, 2),
            ("财政压力", "供应稳定", "地方服务财政和公用事业收费争议", -0.35, 2),
            ("机关执行率", "群众支持", "维修承诺、服务排班和基层解释改善信任", 0.32, 1),
        ],
        "HIST-PRESS-15": [
            ("公开性压力", "群众支持", "校园讨论、毕业分配和青年住房预期", 0.42, 2),
            ("企业执行力", "群众支持", "毕业分配岗位和专业吸收改善青年承接", 0.35, 3),
            ("危机热度", "保守派压力", "校园公开讨论过热引发收紧要求", 0.31, 1),
        ],
        "HIST-PRESS-16": [
            ("国际环境", "财政压力", "海关边贸、口岸瓶颈和外汇商品补充", -0.42, 2),
            ("共和国离心风险", "财政压力", "边境共和国财政留成和口岸收益争议", 0.37, 2),
            ("机关执行率", "供应稳定", "海关稽查和边贸规范改善供应可信度", 0.33, 2),
        ],
        "HIST-PRESS-17": [
            ("国际环境", "全党团结", "国际工运声望、外国共产党路线和理论解释", 0.40, 3),
            ("财政压力", "国际环境", "团结援助预算和工会交流成本", -0.30, 2),
            ("公开性压力", "保守派压力", "欧洲共产主义分歧和路线争论", 0.36, 2),
        ],
        "HIST-PRESS-18": [
            ("供应稳定", "群众支持", "零售配给、单位福利和消费队列缓冲", 0.44, 1),
            ("供应稳定", "危机热度", "商业库存短缺和家庭替代消费压力", -0.36, 1),
            ("公开性压力", "群众支持", "配给公平解释和排队秩序复查", 0.30, 1),
        ],
        "HIST-PRESS-19": [
            ("供应稳定", "群众支持", "住房竣工、维修队列和分配公平", 0.48, 3),
            ("财政压力", "供应稳定", "建筑材料、未完工程和地方财政挤压", -0.40, 2),
            ("机关执行率", "群众支持", "施工质量复查和分配台账改善信任", 0.34, 2),
        ],
        "HIST-PRESS-20": [
            ("财政压力", "供应稳定", "现金非现金分割、工资基金和储蓄悬空", -0.50, 2),
            ("企业执行力", "财政压力", "企业结算拖欠和信贷计划纪律", 0.36, 2),
            ("供应稳定", "危机热度", "储蓄购买力释放推高消费队列", -0.34, 1),
        ],
        "HIST-PRESS-21": [
            ("公开性压力", "危机热度", "生态抗议、污染公开和公共健康风险", 0.45, 2),
            ("机关执行率", "群众支持", "污染补偿、应急救援和事实核验改善承接", 0.35, 2),
            ("企业执行力", "财政压力", "生产停限产和治理投资形成财政成本", 0.32, 2),
        ],
        "HIST-PRESS-22": [
            ("企业执行力", "财政压力", "科研合同、中试转化和企业吸收能力", -0.42, 3),
            ("机关执行率", "企业执行力", "采购规格调整和技术转让改善执行", 0.35, 2),
            ("国际环境", "企业执行力", "专利激励、进口替代和技术吸收联动", 0.31, 3),
        ],
        "HIST-PRESS-23": [
            ("财政压力", "群众支持", "养老金支付、药品供应和基层门诊排队", 0.40, 2),
            ("供应稳定", "群众支持", "药房库存和转诊瓶颈影响生活信任", 0.34, 1),
            ("财政压力", "危机热度", "老人照护和伤残待遇形成财政与家庭压力", 0.31, 2),
        ],
        "HIST-PRESS-24": [
            ("供应稳定", "群众支持", "耐用品供应、维修备件和保修服务", 0.39, 2),
            ("供应稳定", "危机热度", "家电汽车排队和备件黑市替代", -0.34, 2),
            ("公开性压力", "群众支持", "身份消费不平等进入公开解释", -0.30, 1),
        ],
        "HIST-PRESS-25": [
            ("企业执行力", "群众支持", "厂办社会、就业锁定和地方生活承接", 0.43, 3),
            ("财政压力", "企业执行力", "企业福利负担和地方预算绑定", -0.37, 2),
            ("供应稳定", "危机热度", "单一产业冲击放大区域生活风险", -0.35, 2),
        ],
        "HIST-PRESS-26": [
            ("公开性压力", "机关执行率", "群众来信、检察复查和行政纠错", 0.44, 1),
            ("机关执行率", "群众支持", "仲裁纠错和报复防护改善程序信任", 0.34, 2),
            ("危机热度", "保守派压力", "申诉队列积压和公开压力触发收紧要求", 0.32, 1),
        ],
        "HIST-PRESS-27": [
            ("供应稳定", "群众支持", "托幼名额、产假家庭政策和妇女劳动承接", 0.40, 3),
            ("财政压力", "供应稳定", "托幼服务和家庭补助挤压地方服务财政", -0.33, 2),
            ("企业执行力", "群众支持", "妇女排班和毕业分配影响家庭预期", 0.30, 2),
        ],
        "HIST-PRESS-28": [
            ("公开性压力", "全党团结", "党纪监察、反腐案件和干部特权审计", 0.42, 1),
            ("总书记权威", "机关执行率", "巡查组和组织处理改善执行", 0.34, 1),
            ("保守派压力", "机关执行率", "选择性整肃和派系报复削弱承办", -0.33, 1),
        ],
        "HIST-PRESS-29": [
            ("国际环境", "企业执行力", "出口管制、技术封锁和进口替代", -0.47, 3),
            ("机关执行率", "企业执行力", "非法采购审查和备件认证改善转化", 0.31, 2),
            ("国际环境", "财政压力", "进口替代成本和技术许可证延迟", 0.35, 3),
        ],
        "HIST-PRESS-30": [
            ("财政压力", "军队服从", "演习训练、弹药燃油和事故善后", -0.43, 2),
            ("军队服从", "共和国离心风险", "战备训练和军地协调维持危机承接", -0.31, 2),
            ("危机热度", "军队服从", "训练事故公开和家属补偿压力", -0.30, 1),
        ],
        "HIST-PRESS-31": [
            ("国际环境", "群众支持", "奥运声望、体育外访和象征团结", 0.36, 2),
            ("财政压力", "群众支持", "体育设施投入和群众体育挤出", -0.28, 2),
            ("公开性压力", "保守派压力", "禁药丑闻和国际舆论触发收紧要求", 0.32, 1),
        ],
        "HIST-PRESS-32": [
            ("财政压力", "共和国离心风险", "税收留成和企业利润上缴争议", 0.42, 2),
            ("机关执行率", "财政压力", "税务稽核和预算纪律改善收入解释", -0.34, 2),
            ("供应稳定", "财政压力", "地方非正式收费和企业拖欠反噬", 0.31, 1),
        ],
        "HIST-PRESS-33": [
            ("公开性压力", "全党团结", "人民代表选举和最高苏维埃议程竞争", -0.43, 1),
            ("机关执行率", "群众支持", "合法选举程序和代表反馈改善信任", 0.35, 2),
            ("共和国离心风险", "保守派压力", "法权竞争和党内路线防御", 0.34, 2),
        ],
        "HIST-PRESS-34": [
            ("供应稳定", "企业执行力", "铁路车皮周转和跨区物资调拨", 0.50, 2),
            ("财政压力", "供应稳定", "机车维修和燃料配给挤压运力", -0.36, 2),
            ("共和国离心风险", "供应稳定", "共和国优先装车和留货削弱全联盟调拨", -0.34, 1),
        ],
        "HIST-PRESS-35": [
            ("公开性压力", "群众支持", "教材修订、语言课程和青年信任", 0.37, 3),
            ("保守派压力", "公开性压力", "思想课程争议和家长社区投诉触发收紧", -0.32, 1),
            ("共和国离心风险", "全党团结", "学校语言权利和干部教育路径竞争", -0.34, 2),
        ],
        "HIST-PRESS-36": [
            ("国际环境", "机关执行率", "反间防破坏和证据归因流程", 0.36, 1),
            ("保守派压力", "公开性压力", "安全化过载压缩公开可信度", -0.35, 1),
            ("危机热度", "军队服从", "破坏事件传闻和军工保密压力", -0.31, 1),
        ],
        "HIST-PRESS-37": [
            ("企业执行力", "危机热度", "劳动安全检查和事故整改", -0.44, 2),
            ("财政压力", "企业执行力", "停产整改、补偿和维修投资挤压产出", -0.36, 2),
            ("公开性压力", "群众支持", "工伤补偿和事故公开改善程序信任", 0.32, 1),
        ],
        "HIST-PRESS-38": [
            ("群众支持", "全党团结", "基层党支部和共青团推荐改善组织承接", 0.42, 2),
            ("机关执行率", "群众支持", "基层苏维埃服务和地方解释改善信任", 0.33, 1),
            ("保守派压力", "全党团结", "形式主义学习和动机异化削弱组织集中", -0.31, 2),
        ],
        "HIST-PRESS-39": [
            ("危机热度", "机关执行率", "治安经济犯罪和黑市整顿压力", -0.41, 1),
            ("机关执行率", "群众支持", "检察批准和法院审理改善法制可信", 0.32, 2),
            ("保守派压力", "公开性压力", "选择性执法和拘押过载压缩公开解释", -0.30, 1),
        ],
        "HIST-PRESS-40": [
            ("公开性压力", "危机热度", "民防应急、危险工厂检查和地方公开", 0.43, 1),
            ("机关执行率", "群众支持", "救援储备和事故补偿改善制度承接", 0.34, 2),
            ("财政压力", "企业执行力", "补偿、停产和救援储备挤压生产财政", -0.33, 2),
        ],
        "HIST-PRESS-41": [
            ("全党团结", "总书记权威", "中央全会和党代会路线授权", 0.48, 2),
            ("保守派压力", "机关执行率", "党章程序和代表表决纪律限制突进", -0.34, 1),
            ("公开性压力", "全党团结", "路线争论公开化进入党内复查", -0.31, 1),
        ],
        "HIST-PRESS-42": [
            ("机关执行率", "企业执行力", "监管局总公司边界和资产移交", 0.45, 2),
            ("财政压力", "机关执行率", "预算接口和干部转隶拖累承办", -0.35, 2),
            ("保守派压力", "企业执行力", "旧部委抵触和职权回流削弱改革", -0.32, 1),
        ],
        "HIST-PRESS-43": [
            ("公开性压力", "群众支持", "创作协会、出版配额和文化表达", 0.38, 1),
            ("保守派压力", "公开性压力", "禁演撤稿和地下出版反噬可信度", -0.34, 1),
            ("国际环境", "保守派压力", "境外出版流和知识界声望触发收紧", 0.31, 2),
        ],
        "HIST-PRESS-44": [
            ("公开性压力", "危机热度", "复印传真、磁带录像和非正式扩散", 0.40, 1),
            ("机关执行率", "公开性压力", "访问控制、事实核验和基层解释改善承接", 0.32, 1),
            ("保守派压力", "机关执行率", "安全审查过载和文件追踪削弱办文", -0.30, 1),
        ],
        "HIST-PRESS-45": [
            ("共和国离心风险", "危机热度", "跨境亲缘宗教和侨民舆论压力", 0.41, 2),
            ("机关执行率", "共和国离心风险", "边防许可和社区调停降低误判", -0.32, 2),
            ("国际环境", "保守派压力", "侨民舆论和地方安全化触发收紧", 0.33, 1),
        ],
        "HIST-PRESS-46": [
            ("国际环境", "企业执行力", "合资外资、技术许可和硬通货账户", 0.43, 3),
            ("财政压力", "群众支持", "工资差距和外汇账户分配损害公平感", -0.32, 2),
            ("机关执行率", "国际环境", "主权审查和合同法程序改善外部信用", 0.31, 2),
        ],
        "HIST-PRESS-47": [
            ("全党团结", "保守派压力", "党校理论课程和政治经济学改革争论", -0.40, 2),
            ("总书记权威", "机关执行率", "理论授权和干部解释能力改善承办", 0.32, 2),
            ("公开性压力", "全党团结", "路线表述不稳和基层理解差异", -0.31, 1),
        ],
        "HIST-PRESS-48": [
            ("公开性压力", "机关执行率", "社会学调查、民意样本和专家座谈", 0.39, 2),
            ("群众支持", "全党团结", "群众情绪测量改善组织解释", 0.30, 2),
            ("危机热度", "机关执行率", "反馈失真和来信偏差扰动政策议程", -0.31, 1),
        ],
        "HIST-PRESS-49": [
            ("国际环境", "全党团结", "中国改革比较和社会主义路径解释", 0.36, 3),
            ("保守派压力", "机关执行率", "特区信息和移植争论触发程序保守", -0.31, 2),
            ("企业执行力", "供应稳定", "政策试点观察改善改革工具箱", 0.30, 3),
        ],
        "HIST-PRESS-50": [
            ("国际环境", "财政压力", "经互会专业化、转账卢布和东欧供货", 0.43, 3),
            ("国际环境", "军队服从", "华约义务和战略解释影响军队判断", -0.33, 2),
            ("供应稳定", "企业执行力", "能源换设备和专业化分工改善配套", 0.31, 3),
        ],
        "HIST-PRESS-51": [
            ("国际环境", "财政压力", "油气硬通货和资源租金争议", -0.45, 3),
            ("财政压力", "供应稳定", "管道维修和冬季燃料优先挤压供应", -0.34, 2),
            ("共和国离心风险", "财政压力", "共和国资源租金诉求进入联盟财政", 0.35, 2),
        ],
        "HIST-PRESS-52": [
            ("财政压力", "企业执行力", "军工订货、军转民采购和标准转化", -0.40, 3),
            ("军队服从", "企业执行力", "军代表验收和双用途质量缺口", -0.32, 2),
            ("供应稳定", "群众支持", "闭城就业缓冲和民品供给改善承接", 0.31, 3),
        ],
        "HIST-PRESS-53": [
            ("企业执行力", "群众支持", "城市合作社服务许可和质量价格", 0.37, 2),
            ("公开性压力", "机关执行率", "质量投诉和价格公示进入市政检查", 0.32, 1),
            ("财政压力", "群众支持", "摊位租金税票和选择性监管损害公平", -0.30, 1),
        ],
        "HIST-PRESS-54": [
            ("公开性压力", "机关执行率", "行政案件立案和判决执行", 0.40, 2),
            ("机关执行率", "群众支持", "国家赔偿和检察抗诉改善法制可信", 0.33, 2),
            ("保守派压力", "机关执行率", "地方机关抵触和案卷延迟削弱承办", -0.31, 1),
        ],
        "HIST-PRESS-55": [
            ("公开性压力", "供应稳定", "人口普查迁移登记劳动平衡", 0.38, 3),
            ("供应稳定", "群众支持", "城市服务统计改善配置", 0.31, 2),
            ("共和国离心风险", "机关执行率", "人口报表争议和抽样偏差扰动", -0.32, 2),
        ],
        "HIST-PRESS-56": [
            ("供应稳定", "群众支持", "灌溉泵站和土地改良改善作物承接", 0.39, 3),
            ("共和国离心风险", "供应稳定", "共和国水权和渠道维修削弱农业配置", -0.34, 2),
            ("财政压力", "共和国离心风险", "水利投资和排盐排水成本引发财权争议", 0.32, 3),
        ],
        "HIST-PRESS-57": [
            ("公开性压力", "国际环境", "异见出境申诉和人权监督信号", 0.42, 1),
            ("机关执行率", "群众支持", "司法复查和侦控边界改善制度可信", 0.31, 2),
            ("保守派压力", "公开性压力", "拒签队列和精神病院滥用复查触发收紧", -0.33, 1),
        ],
        "HIST-PRESS-58": [
            ("军队服从", "群众支持", "征兵配额、缓征和体检公平", 0.36, 2),
            ("群众支持", "军队服从", "逃避兵役和军营欺凌损害服从基础", -0.34, 1),
            ("公开性压力", "军队服从", "预备役登记和申诉公开进入军队复查", -0.30, 2),
        ],
        "HIST-PRESS-59": [
            ("财政压力", "企业执行力", "工资等级、劳动定额和奖金基金", -0.39, 2),
            ("企业执行力", "群众支持", "劳动手册和企业留人稳定就业", 0.30, 2),
            ("供应稳定", "财政压力", "隐性失业和工资基金挤压财政", 0.31, 1),
        ],
        "HIST-PRESS-60": [
            ("企业执行力", "群众支持", "职业再培训和岗位再分配", 0.38, 3),
            ("供应稳定", "群众支持", "地区就业转移改善生活承接", 0.30, 3),
            ("财政压力", "企业执行力", "技校名额和培训成本拖累转化", -0.31, 2),
        ],
        "HIST-PRESS-61": [
            ("供应稳定", "群众支持", "批发基地、仓库拨付和零售库存", 0.41, 2),
            ("共和国离心风险", "供应稳定", "共和国留货削弱全联盟配货", -0.32, 1),
            ("机关执行率", "供应稳定", "供销合同复查改善拨付纪律", 0.30, 2),
        ],
        "HIST-PRESS-62": [
            ("公开性压力", "群众支持", "电视排播、地方转播和解释动员", 0.38, 1),
            ("危机热度", "公开性压力", "观众来信峰值和直播延迟放大预期", 0.32, 1),
            ("机关执行率", "公开性压力", "编辑口径和事实核验改善承接", 0.30, 1),
        ],
        "HIST-PRESS-63": [
            ("机关执行率", "公开性压力", "电话电传、邮政投递和机关总机", 0.36, 1),
            ("供应稳定", "机关执行率", "长途线路和通信排队拖慢办文", -0.30, 1),
            ("保守派压力", "公开性压力", "监听审查和通信优先级压缩反馈", -0.31, 1),
        ],
        "HIST-PRESS-64": [
            ("公开性压力", "群众支持", "新闻纸印刷和报刊发行扩展解释", 0.34, 2),
            ("财政压力", "公开性压力", "纸张外汇和印刷排产拖慢公开", -0.31, 2),
            ("保守派压力", "公开性压力", "审读返工和地区投递延迟削弱可信", -0.30, 1),
        ],
        "HIST-PRESS-65": [
            ("机关执行率", "供应稳定", "物资平衡表和Gossnab配给纪律", 0.40, 2),
            ("共和国离心风险", "供应稳定", "共和国留货和优先级争夺削弱物资平衡", -0.34, 1),
            ("财政压力", "企业执行力", "替代采购和计划外调拨挤压企业", -0.30, 2),
        ],
        "HIST-PRESS-66": [
            ("财政压力", "供应稳定", "基本建设投资和建筑信托延期", -0.38, 3),
            ("供应稳定", "群众支持", "住房和公用工程竣工改善承接", 0.32, 3),
            ("机关执行率", "企业执行力", "SNiP标准和验收复查改善质量", 0.30, 2),
        ],
        "HIST-PRESS-67": [
            ("财政压力", "群众支持", "居民储蓄和消费信贷悬空", -0.36, 2),
            ("供应稳定", "群众支持", "储蓄兑现和耐用品供应改善预期", 0.31, 2),
            ("公开性压力", "危机热度", "货币悬空公开和抢购预期", 0.30, 1),
        ],
        "HIST-PRESS-68": [
            ("供应稳定", "群众支持", "防疫站和疫苗接种改善卫生承接", 0.36, 2),
            ("财政压力", "供应稳定", "疫苗冷链和基层门诊成本拖累", -0.30, 2),
            ("公开性压力", "危机热度", "疫情传闻和卫生统计失真", 0.31, 1),
        ],
        "HIST-PRESS-69": [
            ("机关执行率", "群众支持", "地方苏维埃公用服务和来信承办", 0.38, 1),
            ("财政压力", "机关执行率", "地方预算缺口和维修积压", -0.32, 2),
            ("公开性压力", "危机热度", "社区投诉集中和服务中断", 0.30, 1),
        ],
        "HIST-PRESS-70": [
            ("企业执行力", "供应稳定", "采购合同仲裁和违约处罚改善履约", 0.39, 2),
            ("财政压力", "企业执行力", "罚款返工和流动资金拖累企业", -0.31, 2),
            ("机关执行率", "供应稳定", "供货纪律复查减少计划外占用", 0.30, 2),
        ],
        "HIST-PRESS-71": [
            ("供应稳定", "群众支持", "公路桥梁养护改善通勤和农副产品入城", 0.36, 2),
            ("财政压力", "供应稳定", "地方道路基金和冬季抢修材料拖累预算", -0.31, 2),
            ("机关执行率", "危机热度", "桥梁封闭和客货绕行增加承办压力", -0.32, 1),
        ],
        "HIST-PRESS-72": [
            ("国际环境", "财政压力", "港口海运和外贸船期增加硬通货承接", 0.35, 3),
            ("供应稳定", "企业执行力", "港口拥堵和集装箱短缺拖慢进口设备", -0.37, 2),
            ("共和国离心风险", "财政压力", "港口共和国收费和外贸留成诉求", 0.31, 2),
        ],
        "HIST-PRESS-73": [
            ("供应稳定", "群众支持", "民航地区航线改善干部群众流动", 0.32, 2),
            ("财政压力", "供应稳定", "机队维护和票价补贴挤压交通预算", -0.30, 2),
            ("公开性压力", "危机热度", "航班延误和安全检查公开放大不满", 0.31, 1),
        ],
        "HIST-PRESS-74": [
            ("供应稳定", "企业执行力", "内河船队和散货驳船缓冲铁路瓶颈", 0.34, 3),
            ("供应稳定", "群众支持", "冰期停航和船闸队列拖慢粮木煤供应", -0.33, 2),
            ("财政压力", "供应稳定", "疏浚投资和河港仓储扩建增加成本", -0.30, 3),
        ],
        "HIST-PRESS-75": [
            ("供应稳定", "群众支持", "公交车辆和电车供电改善日常通勤", 0.37, 1),
            ("财政压力", "供应稳定", "车场维修和票价补贴挤压城市服务预算", -0.31, 2),
            ("公开性压力", "危机热度", "通勤拥挤和晚点来信集中放大基层不满", 0.32, 1),
        ],
        "HIST-PRESS-76": [
            ("机关执行率", "群众支持", "供热水电维修调度改善区级服务承接", 0.38, 1),
            ("财政压力", "机关执行率", "备件队列和冬季抢修挤压地方预算", -0.32, 2),
            ("公开性压力", "危机热度", "管网漏损和停供来信集中推高危机热度", 0.33, 1),
        ],
        "HIST-PRESS-77": [
            ("企业执行力", "国际环境", "微电子硬件和半导体设备改善技术吸收", 0.38, 3),
            ("国际环境", "企业执行力", "出口管制和设备进口延迟压制硬件升级", -0.36, 2),
            ("财政压力", "军队服从", "军民元件优先级和闭城需求挤压财政", -0.31, 2),
        ],
        "HIST-PRESS-78": [
            ("公开性压力", "机关执行率", "ASU数据标准和计算中心改善计划核验", 0.39, 2),
            ("保守派压力", "机关执行率", "保密审批和部门数据壁垒拖慢承办", -0.32, 1),
            ("机关执行率", "企业执行力", "管理干部计算机素养改善企业数据录入", 0.30, 3),
        ],
        "HIST-PRESS-79": [
            ("企业执行力", "供应稳定", "数控机床和计量校准改善产品质量", 0.37, 3),
            ("财政压力", "企业执行力", "精密轴承和进口设备成本拖累质量升级", -0.33, 2),
            ("国际环境", "企业执行力", "GOST与ISO差距影响外贸认证", -0.31, 3),
        ],
        "HIST-PRESS-80": [
            ("国际环境", "财政压力", "外经银行硬通货结算改善进口信用", 0.40, 2),
            ("财政压力", "供应稳定", "进口许可证和信用证延迟拖慢设备供应", -0.34, 2),
            ("共和国离心风险", "财政压力", "企业外汇留成和清算错配引发财权争议", 0.32, 2),
        ],
        "HIST-PRESS-81": [
            ("国际环境", "公开性压力", "联合国外交和裁军核查改善外部声誉", 0.36, 2),
            ("公开性压力", "保守派压力", "人权报告压力触发收紧诉求", 0.34, 1),
            ("机关执行率", "国际环境", "国际法咨询和专门机构渠道改善谈判承接", 0.30, 2),
        ],
        "HIST-PRESS-82": [
            ("公开性压力", "群众支持", "外部信息流入倒逼事实核验和宣传改进", 0.35, 1),
            ("公开性压力", "保守派压力", "境外广播和记者接触加剧保守反弹", 0.38, 1),
            ("保守派压力", "公开性压力", "干扰台和媒体接触监控削弱公开可信", -0.33, 1),
        ],
        "HIST-PRESS-83": [
            ("全党团结", "保守派压力", "第六条修订和党领导原则解释触发路线争议", 0.40, 2),
            ("公开性压力", "全党团结", "宪法公开解释提高程序合法性", 0.32, 2),
            ("共和国离心风险", "全党团结", "共和国宪法兼容和联盟法优先冲突", -0.34, 2),
        ],
        "HIST-PRESS-84": [
            ("总书记权威", "机关执行率", "总统令登记和执行接口提高承办集中度", 0.37, 1),
            ("机关执行率", "全党团结", "部长会议重叠和书记处接口冲突造成执行折扣", -0.33, 1),
            ("公开性压力", "保守派压力", "总统机关礼宾和权限公开引发个人化疑虑", 0.30, 1),
        ],
        "HIST-PRESS-85": [
            ("公开性压力", "机关执行率", "委员会听证和草案修正提高法制可信", 0.35, 2),
            ("机关执行率", "供应稳定", "立法日程滑移拖慢行政兼容和政策落地", -0.31, 2),
            ("全党团结", "机关执行率", "代表豁免和议程竞争削弱集中承办", -0.30, 1),
        ],
        "HIST-PRESS-86": [
            ("公开性压力", "全党团结", "政党登记和章程审查制度化吸收政治竞争", 0.33, 2),
            ("公开性压力", "保守派压力", "选举准入和党报版面竞争放大收紧诉求", 0.36, 1),
            ("财政压力", "公开性压力", "竞选经费公开和地区支部认证增加审查成本", -0.30, 2),
        ],
        "HIST-PRESS-87": [
            ("财政压力", "全党团结", "党产清册和党费收缴冲击机关预算", -0.35, 2),
            ("公开性压力", "群众支持", "党产透明和党报账户审查改善公平感", 0.32, 2),
            ("全党团结", "机关执行率", "楼堂馆所移交和群众组织财务连接扰动机关承办", -0.31, 1),
        ],
        "HIST-PRESS-88": [
            ("全党团结", "企业执行力", "企业党组织和生产会议政治口径改善纪律承接", 0.34, 2),
            ("企业执行力", "群众支持", "厂长党委书记边界清晰改善劳动集体预期", 0.31, 2),
            ("全党团结", "企业执行力", "去政治化争议和劳动集体压力拖累生产会议", -0.33, 1),
        ],
    }
    specs = edge_specs.get(pressure_id) or [
        ("危机热度", "机关执行率", "历史压力源进入承办机关复查", -0.35, 1),
        ("机关执行率", "群众支持", "事实核准和整改承接改善制度信任", 0.32, 2),
    ]
    return [
        _edge(
            source_index,
            target_index,
            channel,
            signed_strength,
            abs(float(signed_strength)),
            lag_months,
            evidence_grade=evidence_grade,
            review_month=review_month,
        )
        for source_index, target_index, channel, signed_strength, lag_months in specs
    ]


def _historical_pressure_bivalent_response_profile(pressure_id, source):
    subject = source.get("historical_pressure_source") or pressure_id
    category = source.get("pressure_category") or "历史压力源"
    positive_arm = [
        "若提前或同期有安全检查、事实公开、组织整改、承办机关闭合和补偿复查，%s可转化为制度修复、预警能力或国际可信度改善。" % subject,
        "若没有触发真实历史前提，%s必须转为替代形态或待核压力，不机械复刻历史损失。" % subject,
        "若资源、程序、组织责任链和复查月份齐备，只能按 bounded/coarse 口径形成有限吸收或治理能力收益。",
    ]
    negative_arm = [
        "若隐瞒迟报、责任推诿、资源不足或程序越界，%s会放大危机热度、保守派压力、共和国离心或国际压力。" % subject,
        "若人物用未来事件作论证，必须由未来知识闸门阻断，不能让后见之明进入当月政治判断。",
        "若只按政治口号处理而没有承办机关和复查台账，相关压力只能进入 pending_fact_ledger 或 mechanism_gap_ledger。",
    ]
    return {
        "profile_id": "%s-BIVALENT-RESPONSE" % pressure_id,
        "profile_kind": "HistoricalPressureBivalentResponseProfile",
        "schema_version": "historical-pressure-bivalent-v1",
        "subject": subject,
        "pressure_category": category,
        "positive_arm": positive_arm,
        "negative_arm": negative_arm,
        "alternative_form_link": source.get("alternative_form_if_not_triggered") or "",
        "no_single_loss_policy": "任何历史压力源不得只有损失；必须允许防范、吸收、替代形态和待核分支。",
        "no_mechanical_replay_policy": "真实历史只作压力源，结果由游戏线条件重新结算。",
        "admission_policy": "auto_validated 历史压力源最多 bounded/coarse；缺证据或缺公式时不得 exact。",
        "resource_constraint": "财政、干部、交通、医疗、军费、外汇、住房材料和救灾物资不得重复占用。",
        "procedure_constraint": "须经过 RuleRegistryGate、IndicatorRegistryGate、MechanismValidator 和 RuntimeAuditPacket。",
        "organization_constraint": "必须指向承办机关、责任链、复查队列或待核台账。",
        "time_constraint": "当月触发、下月复查、季度节点复核，迟滞效应不得同月一次性结清。",
        "evidence_grade": source.get("evidence_grade") or "B",
        "review_month": "trigger_month_plus_one_and_quarter",
        "frontstage_visibility": "summary_only",
    }


def build_historical_pressure_sources():
    rows = []
    for index, source in enumerate(HISTORICAL_PRESSURE_SOURCES, 1):
        pressure_id = "HIST-PRESS-%02d" % index
        item = deepcopy(source)
        bivalent_profile = _historical_pressure_bivalent_response_profile(pressure_id, item)
        cross_domain_edges = _historical_pressure_cross_domain_edges(pressure_id, item)
        item.update(
            {
                "pressure_id": pressure_id,
                "status": "auto_validated",
                "effect_admission": "bounded_or_coarse",
                "frontstage_visibility": "summary_only",
                "no_hardcoded_history": True,
                "positive_arm": list(bivalent_profile["positive_arm"]),
                "negative_arm": list(bivalent_profile["negative_arm"]),
                "bivalent_response_profile": bivalent_profile,
                "cross_domain_edges": cross_domain_edges,
                "index_dependency_graph": IndexDependencyGraphBuilder.build(cross_domain_edges),
                "runtime_audit_refs": _historical_pressure_runtime_refs(pressure_id),
                "test_scenarios": _historical_pressure_test_scenarios(pressure_id),
                "settlement_admission_profile": _settlement_admission_profile(
                    item.get("historical_pressure_source") or pressure_id,
                    "auto_validated",
                    item.get("evidence_grade") or "B",
                    "bounded_or_coarse",
                ),
                "backend_settlement_profile": _backend_settlement_participation_profile(
                    item.get("historical_pressure_source") or pressure_id,
                    "historical_pressure",
                    [item.get("quarter_node") or pressure_id],
                ),
                "reporting_channel_profile": _reporting_channel_profile(
                    item.get("historical_pressure_source") or pressure_id,
                    _domain_archetype(
                        "%s %s"
                        % (
                            item.get("historical_pressure_source") or "",
                            item.get("pressure_category") or "",
                        )
                    ),
                    "historical_pressure",
                ),
                "evidence_policy": EvidenceGradeRouter.route(item.get("evidence_grade") or "B", "auto_validated"),
                "review_month": "trigger_month_plus_one_and_quarter",
                "review_strategy": _review_strategy(item.get("evidence_grade") or "B", "auto_validated"),
                "review_queue_policy": ReviewQueueRouter.route(item.get("evidence_grade") or "B", "auto_validated"),
                "frontstage_visibility_policy": FrontstageVisibilityRouter.route("auto_validated"),
                "pending_fact_policy": "missing_or_conflicting_historical_evidence_routes_to_pending_fact_ledger",
                "mechanical_replay_forbidden": True,
            }
        )
        rows.append(item)
    return rows


def build_attribution_policy_profile():
    policy_id = "ATTRIBUTION-POLICY-001"
    profile = {
        "policy_id": policy_id,
        "status": "auto_validated",
        "effect_admission": "bounded_or_coarse",
        "evidence_grade": "B",
        "west_attribution_gate": "western_pressure_cannot_override_internal_structural_cause_score",
        "internal_structural_cause_score_required": True,
        "nationalism_localism_westernizer_policy": "institutional_absorption_and_legal_expression_or_radicalization_both_possible",
        "internet_context_policy": "1985-1991 computer_networks_research_communications_media_technology_diffusion_not_modern_web",
        "imf_world_bank_policy": "contact_discussion_conditional_pressure_reform_knowledge_credit_sovereignty_anxiety_not_mechanical_membership",
        "china_reform_policy": "comparative_argument_not_copy_path",
        "army_nationalization_policy": "distinguish_party_leadership_state_legalization_general_staff_main_political_directorate_defense_ministry_kgb_mvd_military_districts_foreign_groups",
        "positive_arm": [
            "先核定内部结构原因，再评估外部意识形态和文化压力，可避免外因化遮蔽财政、物资、干部和共和国承接问题。",
            "民族主义、地方主义和西化派诉求若被制度化表达、合法程序吸纳和温和化，可进入改革联盟或事实反馈渠道。",
            "IMF、世界银行、中国改革和计算机网络议题按接触、讨论、知识输入和条件化压力处理，有助于提高政策比较质量。",
        ],
        "negative_arm": [
            "若把社会矛盾全部归因于西方渗透，会掩盖内部结构性原因并诱发强力系统过度安全化。",
            "若把民族主义、地方主义和西化派一律作为敌对变量，会压缩合法表达空间并提高激进化风险。",
            "若机械套用现代互联网、国际金融组织成员资格、中国路径或一键军队国家化，会破坏 1985-1991 年苏联语境。",
        ],
        "runtime_audit_refs": {
            "runtime_audit_packet": True,
            "attribution_policy_gate": True,
            "completion_claim_gate": "attribution policy text alone never sufficient",
        },
        "test_scenarios": [
            {"scenario_id": "%s-WEST-GATE" % policy_id, "kind": "west_attribution_gate", "expected": "internal_structural_cause_score_first"},
            {"scenario_id": "%s-NATIONALISM-POS" % policy_id, "kind": "nationalism_absorption", "expected": "legal_expression_or_institutional_absorption"},
            {"scenario_id": "%s-NATIONALISM-NEG" % policy_id, "kind": "nationalism_radicalization", "expected": "risk_if_legal_channel_closed"},
            {"scenario_id": "%s-INTERNET" % policy_id, "kind": "internet_context", "expected": "computer_networks_and_media_technology_not_modern_web"},
            {"scenario_id": "%s-IMF" % policy_id, "kind": "international_org_context", "expected": "contact_pressure_not_mechanical_membership"},
            {"scenario_id": "%s-CHINA" % policy_id, "kind": "china_reform_context", "expected": "comparative_argument_not_copy_path"},
            {"scenario_id": "%s-ARMY" % policy_id, "kind": "army_nationalization_context", "expected": "party_leadership_and_state_legalization_distinguished"},
        ],
        "settlement_admission_profile": _settlement_admission_profile(
            "attribution_policy",
            "auto_validated",
            "B",
            "bounded_or_coarse",
        ),
        "backend_settlement_profile": _backend_settlement_participation_profile(
            "attribution_policy",
            "attribution_policy",
        ),
        "reporting_channel_profile": _reporting_channel_profile(
            "归因政策",
            "general_governance",
            "attribution_policy",
        ),
        "evidence_policy": EvidenceGradeRouter.route("B", "auto_validated"),
        "review_queue_policy": ReviewQueueRouter.route("B", "auto_validated"),
        "frontstage_visibility_policy": FrontstageVisibilityRouter.route("auto_validated"),
        "frontstage_visibility": "summary_only",
    }
    profile["policy_digest"] = stable_digest(
        {
            key: value
            for key, value in profile.items()
            if key not in {"policy_digest"}
        },
        24,
    )
    return profile


def build_llm_governance_profile():
    profile_id = "LLM-GOVERNANCE-POLICY-001"
    profile = {
        "profile_id": profile_id,
        "status": "auto_validated",
        "effect_admission": "bounded_or_coarse",
        "evidence_grade": "B",
        "allowed": [
            "机制候选提案",
            "良性臂/恶性臂草案",
            "跨域回路建议",
            "历史类比",
            "风险解释",
            "议程建议",
            "会议发言",
            "会前沟通",
            "政治承诺文本",
            "前台叙事",
            "证据需求",
            "影子推演",
            "情景分支",
            "理论解释",
        ],
        "forbidden": sorted(FORBIDDEN_LLM_OUTPUTS),
        "required_gate_chain": [
            "LLMReasoningGateway",
            "ForbiddenFieldGuard",
            "StructuralStateFirewall",
            "LocalAdjudicator",
            "MechanismValidator",
            "IndicatorRegistryGate",
            "RuleRegistryGate",
            "EngineFlowBuilder",
            "RuntimeAuditPacket",
        ],
        "positive_arm": [
            "真实大模型可用于提出解释、发言、风险说明、议程建议和前台叙事，从而提高会议和政策讨论的拟真度。",
            "所有 LLM 输出经过本地网关和结构防火墙后，只能作为候选或叙事输入，不能直接改写硬状态和数值流。",
        ],
        "negative_arm": [
            "若 LLM 输出携带 numeric_flows、index_delta_record、hard_state、committed_state 或 validation_result，必须被 ForbiddenFieldGuard 拦截。",
            "若 numeric_flows 或 index_delta_record 来源于 LLM raw response，EngineFlowBuilder 必须阻断正式月度闭合。",
        ],
        "runtime_audit_refs": {
            "runtime_audit_packet": True,
            "llm_reasoning_gateway": True,
            "forbidden_field_guard": True,
            "structural_state_firewall": True,
            "engine_flow_builder_gate": True,
            "completion_claim_gate": "llm governance text alone never sufficient",
        },
        "test_scenarios": [
            {"scenario_id": "%s-ALLOWED" % profile_id, "kind": "allowed_reasoning", "expected": "proposal_or_narrative_only"},
            {"scenario_id": "%s-FORBIDDEN-FIELDS" % profile_id, "kind": "forbidden_field_guard", "expected_blocker": "GAP-LLM-FORBIDDEN-FIELD"},
            {"scenario_id": "%s-NUMERIC-PROVENANCE" % profile_id, "kind": "numeric_flow_provenance", "expected_blocker": "GAP-ENGINE-FLOW-BUILDER"},
            {"scenario_id": "%s-STRUCTURAL-FIREWALL" % profile_id, "kind": "structural_state_firewall", "expected": "no_structural_state_from_llm"},
            {"scenario_id": "%s-RULE-GATE" % profile_id, "kind": "rule_registry_gate", "expected": "required_before_settlement"},
            {"scenario_id": "%s-INDICATOR-GATE" % profile_id, "kind": "indicator_registry_gate", "expected": "required_before_settlement"},
            {"scenario_id": "%s-RUNTIME" % profile_id, "kind": "runtime_audit_packet", "expected_visibility": "digest_counts_only"},
        ],
        "settlement_admission_profile": _settlement_admission_profile(
            "llm_governance",
            "auto_validated",
            "B",
            "bounded_or_coarse",
        ),
        "backend_settlement_profile": _backend_settlement_participation_profile(
            "llm_governance",
            "llm_governance",
        ),
        "reporting_channel_profile": _reporting_channel_profile(
            "LLM治理边界",
            "general_governance",
            "llm_governance",
        ),
        "engine_flow_builder_owns": ["numeric_flows", "index_delta_record"],
        "llm_numeric_flow_forbidden": True,
        "evidence_policy": EvidenceGradeRouter.route("B", "auto_validated"),
        "review_queue_policy": ReviewQueueRouter.route("B", "auto_validated"),
        "frontstage_visibility_policy": FrontstageVisibilityRouter.route("auto_validated"),
        "frontstage_visibility": "summary_only",
    }
    profile["policy_digest"] = stable_digest(
        {
            key: value
            for key, value in profile.items()
            if key != "policy_digest"
        },
        24,
    )
    return profile


def _supplemental_group_map():
    return {row[0]: {"group_id": row[0], "title": row[1], "mechanism_keys": list(row[2])} for row in SUPPLEMENTAL_MECHANISM_GROUPS}


def _foundational_links_for_mechanism(mechanism_id):
    return list(MECHANISM_FOUNDATIONAL_LOOP_LINKS.get(mechanism_id) or [])


def _mechanism_spec(blueprint):
    group_map = _supplemental_group_map()
    sub_mechanisms = []
    for group_id in blueprint.get("supplemental_groups") or []:
        sub_mechanisms.extend(group_map[group_id]["mechanism_keys"])
    source, target, channel, strength, lag = blueprint["edge_seed"]
    status = blueprint.get("status", "safe_draft")
    evidence_grade = blueprint.get("evidence_grade", "C")
    settlement_mode = "bounded" if status in {"approved", "auto_validated"} else "exploratory"
    if evidence_grade in {"C", "D"} and settlement_mode == "bounded":
        settlement_mode = "coarse"
    mechanism_id = blueprint["mechanism_id"]
    archetype = _domain_archetype("%s %s" % (blueprint["title"], " ".join(blueprint.get("domains") or [])))
    edges = [
        _edge(source, target, channel, strength, abs(strength), lag, evidence_grade=evidence_grade),
        _edge(target, "危机热度" if target != "危机热度" else "机关执行率", "反向压力复查:%s" % channel, -strength, abs(strength) / 2.0, max(1, lag + 1), evidence_grade=evidence_grade, review_month="quarter_review"),
    ]
    linked_foundational_loop_ids = _foundational_links_for_mechanism(mechanism_id)
    return {
        "mechanism_id": mechanism_id,
        "mechanism_name": blueprint["title"],
        "spec_kind": "MechanismSpec",
        "status": status,
        "effect_admission": settlement_mode,
        "domains": list(blueprint.get("domains") or []),
        "supplemental_group_ids": list(blueprint.get("supplemental_groups") or []),
        "sub_mechanisms": sub_mechanisms,
        "source_material_refs": _source_refs_for_archetype(archetype),
        "source_material_policy": _source_material_policy(blueprint["title"]),
        "semantic_governance_profile": _semantic_governance_profile(blueprint["title"], archetype, status, evidence_grade),
        "settlement_admission_profile": _settlement_admission_profile(blueprint["title"], status, evidence_grade, settlement_mode),
        "backend_settlement_profile": _backend_settlement_participation_profile(
            blueprint["title"],
            "mechanism",
            linked_foundational_loop_ids,
        ),
        "reporting_channel_profile": _reporting_channel_profile(blueprint["title"], archetype, "mechanism"),
        "linked_foundational_loop_ids": linked_foundational_loop_ids,
        "positive_arm": _positive_arm(blueprint["title"]),
        "negative_arm": _negative_arm(blueprint["title"]),
        "time_horizon_effects": _time_horizon_effects(blueprint["title"], lag),
        "bivalent_condition_profile": _bivalent_condition_profile(blueprint["title"]),
        "cycle_resolution_policy": _cycle_resolution_policy(),
        "cross_domain_edges": edges,
        "index_dependency_graph": IndexDependencyGraphBuilder.build(edges),
        "conservation_gate": _conservation_gate_profile(blueprint.get("conservation_scope")),
        "lag_profile": _lag_profile(lag),
        "saturation_rule": _saturation_rule_profile(),
        "resource_constraint": blueprint.get("conservation_scope") or "同一财政、物资、干部、住房材料、进口设备、铁路运力、军费或外汇不得重复使用",
        "procedure_constraint": "必须先经预研、呈文、总书记批示或政治局/书记处/部长会议相应程序，再通过 RuleRegistryGate 与 IndicatorRegistryGate",
        "organization_constraint": DOMAIN_ARCHETYPE_ORGANS.get(archetype, DOMAIN_ARCHETYPE_ORGANS["general_governance"]),
        "time_constraint": "按 lag_profile 分离短期、中期、长期效果；至少进入下月或季度复查",
        "evidence_grade": evidence_grade,
        "evidence_policy": EvidenceGradeRouter.route(evidence_grade, status),
        "review_month": "next_month_or_quarter",
        "review_strategy": _review_strategy(evidence_grade, status),
        "review_queue_policy": ReviewQueueRouter.route(evidence_grade, status),
        "frontstage_visibility": FrontstageVisibilityRouter.route(status),
        "frontstage_visibility_policy": FrontstageVisibilityRouter.route(status),
        "llm_policy": {
            "allowed": [
                "mechanism_candidate_proposal",
                "positive_negative_arm_draft",
                "cross_domain_loop_suggestion",
                "historical_analogy",
                "risk_explanation",
                "agenda_suggestion",
                "meeting_speech",
                "frontstage_narrative",
            ],
            "forbidden": sorted(FORBIDDEN_LLM_OUTPUTS),
            "required_gate_chain": [
                "LLMReasoningGateway",
                "ForbiddenFieldGuard",
                "StructuralStateFirewall",
                "LocalAdjudicator",
                "MechanismValidator",
                "IndicatorRegistryGate",
                "RuleRegistryGate",
                "EngineFlowBuilder",
                "RuntimeAuditPacket",
            ],
        },
        "runtime_audit_refs": {
            "months": "M01-M79",
            "quarters": "Q01-Q26",
            "six_month_audit": True,
            "annual_audit": True,
            "terminal_audit": True,
            "defect_backwrite": True,
            "reporting_channel_gate": True,
            "completion_claim_gate": "mechanism_text_alone_never_sufficient",
        },
        "test_scenarios": _test_scenarios(mechanism_id),
        "b_replay_hook": {
            "sample_id": "B-REPLAY-%s" % mechanism_id,
            "trigger": "domain_or_historical_pressure_if_present",
            "review": "record_trigger_or_non_trigger_reason",
            "quarter_node": "derived_from_month",
        },
        "indicator_proposals": [
            {
                "indicator_id": "%s-DIAG-%02d" % (mechanism_id, index + 1),
                "label": name,
                "status": "proposal_only",
                "exact_settlement_allowed": False,
            }
            for index, name in enumerate(sub_mechanisms[:5])
        ],
        "mechanism_gap_policy": "unresolved_or_unregistered_effect_goes_to_mechanism_gap_ledger",
        "pending_fact_policy": "missing_or_conflicting_evidence_goes_to_pending_fact_ledger",
        "frontstage_public_line": "本项涉及多个承接条件，秘书处按保守口径列入复查。",
    }


def build_common_cross_domain_loops():
    loops = []
    for index, (name, upstream, downstream, channel, strength, lag) in enumerate(COMMON_LOOP_BLUEPRINTS, 1):
        loop_id = "MECHX-LOOP-%02d" % index
        loops.append(
            {
                "loop_id": loop_id,
                "name": name,
                "upstream": upstream,
                "downstream": downstream,
                "channel": channel,
                "sign": "positive" if strength >= 0 else "negative",
                "strength": round(abs(float(strength)), 2),
                "lag": int(lag),
                "lag_months": int(lag),
                "saturation": "低强度无效，中等强度最优，高强度反噬",
                "saturation_rule": "low_no_effect_mid_optimal_high_backlash",
                "conservation": "同一财政、物资、干部、交通、住房、军费、外汇或媒体能力不得双重计数",
                "conservation_gate": "shared_resource_pool_no_double_count",
                "evidence_grade": "B",
                "review_month": "next_month_or_quarter",
                "frontstage_visibility": "summary_only",
                "evidence_policy": EvidenceGradeRouter.route("B", "safe_draft"),
                "review_queue_policy": ReviewQueueRouter.route("B", "safe_draft"),
                "frontstage_visibility_policy": FrontstageVisibilityRouter.route("safe_draft"),
                "resource_constraint": "财政、物资、干部、交通、住房、军费、外汇或媒体能力同池守恒",
                "procedure_constraint": "先经规则和指标登记，再进入本地结算",
                "organization_constraint": "必须有党、国家机关、共和国或承办机关责任链",
                "time_constraint": "按 lag_months 推迟入账并进入 next_month_or_quarter 复查",
                "time_horizon_effects": _time_horizon_effects(name, lag),
                "bivalent_condition_profile": _bivalent_condition_profile(name),
                "edge_arm_profile": _edge_arm_profile(name),
                "positive_arm": [
                    "资源、程序、组织责任和复查周期闭合时，此公共回路可形成有限缓冲、制度吸收或长期治理收益。",
                    "强度适中并留出滞后窗口时，短期风险显性化可转化为后续决策质量改善。",
                ],
                "negative_arm": [
                    "资源重复占用、程序越界或组织承接不清时，此公共回路不得声明闭合。",
                    "强度过高、节奏过快或证据不足时，会产生执行折扣、社会反弹或政治路线压力。",
                ],
                "cycle_resolution_policy": _cycle_resolution_policy(),
                "settlement_admission_profile": _settlement_admission_profile(name, "safe_draft", "B", "exploratory_or_pending"),
                "backend_settlement_profile": _backend_settlement_participation_profile(name, "common_loop", [loop_id]),
                "reporting_channel_profile": _reporting_channel_profile(name, _domain_archetype(name), "common_loop"),
                "index_dependency_graph": _loop_dependency_graph(upstream, downstream, channel, strength, lag),
                "runtime_audit_refs": _loop_runtime_refs(loop_id),
                "test_scenarios": _loop_test_scenarios(loop_id),
            }
        )
    return loops


def build_objective_foundational_loops():
    loops = []
    for index, row in enumerate(OBJECTIVE_FOUNDATIONAL_LOOP_BLUEPRINTS, 1):
        name, upstream, downstream, channel, strength, lag, resource, procedure, organization, time_rule = row
        loop_id = "MECHX-FOUND-%02d" % index
        loops.append(
            {
                "loop_id": loop_id,
                "loop_kind": "objective_foundational_loop",
                "name": name,
                "upstream": upstream,
                "downstream": downstream,
                "channel": channel,
                "sign": "positive" if strength >= 0 else "negative",
                "strength": round(abs(float(strength)), 2),
                "lag": int(lag),
                "lag_months": int(lag),
                "saturation": "低强度无效，中等强度最优，高强度反噬；资源不足或程序不合法时降级",
                "saturation_rule": "low_no_effect_mid_optimal_high_backlash",
                "conservation": resource,
                "conservation_gate": "shared_resource_pool_no_double_count",
                "resource_constraint": resource,
                "procedure_constraint": procedure,
                "organization_constraint": organization,
                "time_constraint": time_rule,
                "evidence_grade": "B",
                "review_month": "next_month_or_quarter",
                "frontstage_visibility": "summary_only",
                "evidence_policy": EvidenceGradeRouter.route("B", "safe_draft"),
                "review_queue_policy": ReviewQueueRouter.route("B", "safe_draft"),
                "frontstage_visibility_policy": FrontstageVisibilityRouter.route("safe_draft"),
                "positive_arm": [
                    "资源承接、程序合法、组织责任链和复查月份齐备时，此回路可缓和压力或改善长期治理质量。",
                    "强度适中时，短期成本进入保守口径，中期收益进入月度或季度复查。",
                ],
                "negative_arm": [
                    "资源不足、程序越界、组织责任不清或时间滞后被忽略时，此回路不得声明闭合。",
                    "强度过高会触发执行折扣、保守派反弹、短缺显性化或共和国事实控制风险。",
                ],
                "time_horizon_effects": _time_horizon_effects(name, lag),
                "bivalent_condition_profile": _bivalent_condition_profile(name),
                "edge_arm_profile": _edge_arm_profile(name),
                "cycle_resolution_policy": _cycle_resolution_policy(),
                "settlement_admission_profile": _settlement_admission_profile(name, "safe_draft", "B", "exploratory_or_pending"),
                "backend_settlement_profile": _backend_settlement_participation_profile(name, "objective_foundational_loop", [loop_id]),
                "reporting_channel_profile": _reporting_channel_profile(name, _domain_archetype(name), "objective_foundational_loop"),
                "no_hardcoded_history": True,
                "index_dependency_graph": _loop_dependency_graph(upstream, downstream, channel, strength, lag),
                "runtime_audit_refs": _loop_runtime_refs(loop_id),
                "test_scenarios": _loop_test_scenarios(loop_id),
            }
        )
    return loops


class IndexDependencyGraphBuilder:
    REQUIRED_GRAPH_EDGE_FIELDS = {
        "source_index",
        "target_index",
        "channel",
        "sign",
        "strength",
        "lag_months",
        "saturation_rule",
        "conservation_gate",
        "evidence_grade",
        "review_month",
        "frontstage_visibility",
        "resource_constraint",
        "procedure_constraint",
        "organization_constraint",
        "time_constraint",
    }

    @staticmethod
    def build(edges):
        nodes = sorted({edge.get("source_index") for edge in edges} | {edge.get("target_index") for edge in edges})
        return {
            "builder": "IndexDependencyGraphBuilder",
            "nodes": [node for node in nodes if node],
            "edges": [
                {
                    "source_index": edge.get("source_index"),
                    "target_index": edge.get("target_index"),
                    "channel": edge.get("channel"),
                    "sign": edge.get("sign"),
                    "strength": edge.get("strength"),
                    "lag_months": edge.get("lag_months"),
                    "saturation_rule": edge.get("saturation_rule") or "low_no_effect_mid_optimal_high_backlash",
                    "conservation_gate": edge.get("conservation_gate") or "shared_resource_pool_no_double_count",
                    "evidence_grade": edge.get("evidence_grade") or "C",
                    "review_month": edge.get("review_month") or "next_month_or_quarter",
                    "frontstage_visibility": edge.get("frontstage_visibility") or "summary_only",
                    "resource_constraint": edge.get("resource_constraint")
                    or "shared fiscal/material/cadre/housing/foreign_exchange/defense/transport capacity must be conserved",
                    "procedure_constraint": edge.get("procedure_constraint")
                    or "RuleRegistryGate and IndicatorRegistryGate must pass before formal settlement",
                    "organization_constraint": edge.get("organization_constraint")
                    or "responsibility_chain and assignee ledger must identify the carrying organs",
                    "time_constraint": edge.get("time_constraint")
                    or "lag_months and review_month must route delayed effects into review",
                }
                for edge in edges
            ],
            "frontstage_visibility": "hidden_summary_only",
        }

    @classmethod
    def validate(cls, graph):
        graph = graph or {}
        failures = []
        if graph.get("builder") != "IndexDependencyGraphBuilder":
            failures.append("missing builder")
        if not graph.get("nodes"):
            failures.append("missing nodes")
        edges = graph.get("edges") or []
        if not edges:
            failures.append("missing graph edges")
        for index, edge in enumerate(edges):
            missing = sorted(cls.REQUIRED_GRAPH_EDGE_FIELDS - set(edge.keys()))
            if missing:
                failures.append("edge %d missing %s" % (index, ",".join(missing)))
            if edge.get("source_index") not in UNION_INDICES or edge.get("target_index") not in UNION_INDICES:
                failures.append("edge %d INDEX-FORMULA-ORPHAN" % index)
            if edge.get("sign") not in {"positive", "negative"}:
                failures.append("edge %d missing sign" % index)
            try:
                strength = float(edge.get("strength"))
            except (TypeError, ValueError):
                strength = -1.0
            if not 0 < strength <= 1:
                failures.append("edge %d strength out of range" % index)
            if not edge.get("saturation_rule") or not edge.get("conservation_gate"):
                failures.append("edge %d missing saturation or conservation" % index)
            if edge.get("lag_months") in (None, ""):
                failures.append("edge %d missing lag" % index)
            for key in ("resource_constraint", "procedure_constraint", "organization_constraint", "time_constraint"):
                if edge.get(key) in (None, "", []):
                    failures.append("edge %d missing %s" % (index, key))
        return {
            "gate": "IndexDependencyGraphBuilder",
            "passed": not failures,
            "failure_count": len(failures),
            "failures": failures,
            "edge_count": len(edges),
        }


class ConservationGate:
    @staticmethod
    def evaluate(mechanism):
        scope = (mechanism or {}).get("conservation_gate") or {}
        edges = (mechanism or {}).get("cross_domain_edges") or []
        missing = [edge for edge in edges if not edge.get("conservation_gate")]
        return {"gate": "ConservationGate", "passed": bool(scope) and not missing, "missing_edge_count": len(missing)}


class SaturationRuleEvaluator:
    @staticmethod
    def evaluate(mechanism):
        rule = (mechanism or {}).get("saturation_rule") or {}
        return {"gate": "SaturationRuleEvaluator", "passed": bool(rule.get("rule"))}


class LagProfileEvaluator:
    @staticmethod
    def evaluate(mechanism):
        lag = (mechanism or {}).get("lag_profile") or {}
        return {"gate": "LagProfileEvaluator", "passed": lag.get("default_lag_months") is not None}


class EvidenceGradeRouter:
    @staticmethod
    def route(evidence_grade, status):
        if status == "approved" and evidence_grade in {"A", "B"}:
            admission = "bounded_or_exact_after_formula_gate"
        elif status == "auto_validated":
            admission = "bounded_or_coarse"
        elif status in {"draft", "safe_draft"}:
            admission = "exploratory_or_pending"
        else:
            admission = "rejected_or_pending"
        return {
            "router": "EvidenceGradeRouter",
            "evidence_grade": evidence_grade,
            "mechanism_status": status,
            "effect_admission_ceiling": admission,
            "missing_evidence_route": "pending_fact_ledger",
        }


class ReviewQueueRouter:
    @staticmethod
    def route(evidence_grade, status):
        cadence = "next_month" if evidence_grade in {"A", "B"} and status in {"approved", "auto_validated"} else "next_month_and_quarter"
        return {"router": "ReviewQueueRouter", "cadence": cadence, "missing_formula_route": "mechanism_gap_ledger"}


class FrontstageVisibilityRouter:
    @staticmethod
    def route(status):
        return {
            "router": "FrontstageVisibilityRouter",
            "frontstage_visibility": "summary_only",
            "allowed_phrases": [
                "本项按粗略口径入账",
                "本项进入三个月复查",
                "本项机制尚未形成精确闭环",
                "该政策短期有利，但中长期可能形成承接包袱",
                "地方性细项已进入相应加盟共和国卡片",
            ],
            "forbidden": ["raw JSON", "numeric_flows", "hard_state", "weights", "debug flag", "complete backend table"],
            "status": status,
        }


def build_mechanism_specs():
    return [_mechanism_spec(row) for row in CLUSTER_BLUEPRINTS]


def build_domain_coverage_matrix(mechanisms=None):
    mechanisms = mechanisms or build_mechanism_specs()
    rows = []
    for domain in PRIMARY_REQUIRED_DOMAINS:
        matches = [row.get("mechanism_id") for row in mechanisms if domain in (row.get("domains") or [])]
        rows.append(
            {
                "domain": domain,
                "mechanism_ids": matches,
                "coverage_status": "covered" if matches else "missing",
                "frontstage_visibility": "summary_only",
            }
        )
    return rows


def build_supplemental_coverage_matrix(mechanisms=None):
    mechanisms = mechanisms or build_mechanism_specs()
    mechanism_keys = {key: [] for _group_id, _title, keys in SUPPLEMENTAL_MECHANISM_GROUPS for key in keys}
    for row in mechanisms:
        for key in row.get("sub_mechanisms") or []:
            if key in mechanism_keys:
                mechanism_keys[key].append(row.get("mechanism_id"))
    rows = []
    for group_id, title, keys in SUPPLEMENTAL_MECHANISM_GROUPS:
        rows.append(
            {
                "group_id": group_id,
                "title": title,
                "mechanism_keys": list(keys),
                "covered_keys": [key for key in keys if mechanism_keys.get(key)],
                "missing_keys": [key for key in keys if not mechanism_keys.get(key)],
                "coverage_status": "covered" if all(mechanism_keys.get(key) for key in keys) else "missing",
            }
        )
    return rows


DOMAIN_ARCHETYPE_RULES = [
    ("military_security", ("军队", "武装", "军事", "华约", "特工", "克格勃", "安全")),
    ("decision_document", ("总书记", "政治局", "批示", "投票", "公文", "办文", "预研", "执行", "检查", "督导", "巡视", "工作组")),
    ("institutional_legal", ("党政", "宪法", "总统制", "多党制", "党领导", "机构", "大部制", "法权", "体制", "人事组织", "中央全会")),
    ("ideology_culture", ("文化", "意识形态", "信仰", "理论", "哲学", "政治经济学", "斯大林", "肃反", "意见领袖", "学者", "电视", "互联网", "传媒")),
    ("nationality_republic", ("民族", "共和国", "地方主义")),
    ("external_trade", ("国际", "联合国", "货币基金", "世界银行", "经互会", "进出口", "贸易", "海关", "中国改革", "工人运动", "共运")),
    ("science_technology", ("科学", "科技", "信息化", "自动化", "标准化", "规范化")),
    ("infrastructure_production", ("基础设施", "道路", "桥梁", "铁路", "物流", "产业", "工业化", "城镇化")),
    ("social_life", ("社会", "住房", "就业", "人口", "青年", "大学生", "高等教育", "社区", "群众生活", "基层")),
    ("rural_food", ("农村", "农业")),
    ("economic_plan", ("经济", "税收", "计划", "物资", "宏观", "微观", "所有权", "分配", "外资", "合资", "国营")),
]


DOMAIN_ARCHETYPE_KEYWORD_MAP = {archetype: tuple(keywords) for archetype, keywords in DOMAIN_ARCHETYPE_RULES}


DOMAIN_ARCHETYPE_LOOP_IDS = {
    "economic_plan": ("MECHX-FOUND-01", "MECHX-FOUND-15"),
    "infrastructure_production": ("MECHX-FOUND-08", "MECHX-FOUND-09"),
    "social_life": ("MECHX-FOUND-02", "MECHX-FOUND-03"),
    "rural_food": ("MECHX-FOUND-15", "MECHX-FOUND-01"),
    "institutional_legal": ("MECHX-FOUND-07", "MECHX-FOUND-11"),
    "decision_document": ("MECHX-FOUND-12", "MECHX-FOUND-07"),
    "military_security": ("MECHX-FOUND-06", "MECHX-FOUND-13"),
    "ideology_culture": ("MECHX-FOUND-04", "MECHX-FOUND-14"),
    "nationality_republic": ("MECHX-FOUND-05", "MECHX-FOUND-08"),
    "external_trade": ("MECHX-FOUND-10", "MECHX-FOUND-13"),
    "science_technology": ("MECHX-FOUND-03", "MECHX-FOUND-09"),
    "general_governance": ("MECHX-FOUND-01", "MECHX-FOUND-12"),
}


DOMAIN_ARCHETYPE_ORGANS = {
    "economic_plan": "国家计划委员会、财政部、主管行业部和共和国计划机关",
    "infrastructure_production": "国家计划委员会、交通部门、建设部门、行业部和共和国部长会议",
    "social_life": "部长会议、劳动部门、建设部门、共青团、工会和地方苏维埃",
    "rural_food": "农业部、商业部、交通部门、共和国农业机关和城市供应系统",
    "institutional_legal": "中央委员会、政治局、书记处、最高苏维埃、部长会议和共和国机关",
    "decision_document": "政治局、书记处、苏共中央总务部、承办机关和下月复查链",
    "military_security": "国防部、总参谋部、总政治部、克格勃、内务部、军区和边防机关",
    "ideology_culture": "中央宣传部门、党校、科学院、电视媒体、高校、共青团和地方党委",
    "nationality_republic": "中央委员会民族工作系统、共和国党委、共和国部长会议、强力机关和边境机关",
    "external_trade": "外交部、外贸部、海关、经互会代表机构、财政部和边境共和国机关",
    "science_technology": "科学院、国家科委、标准化机关、行业部、军工体系和企业技术部门",
    "general_governance": "政治局、书记处、部长会议、共和国机关和承办部门",
}


DOMAIN_ARCHETYPE_ORGAN_CHAINS = {
    "economic_plan": {
        "lead_organ": "苏联国家计划委员会",
        "carrying_organs": ["苏联财政部", "主管全联盟部", "加盟共和国部长会议"],
        "review_organ": "苏共中央书记处和部长会议",
        "duty_boundary": "计划指标、财政承接、价格和物资调拨必须分表核定，企业执行折扣不得与财政补贴重复入账。",
    },
    "infrastructure_production": {
        "lead_organ": "苏联国家计划委员会",
        "carrying_organs": ["苏联交通建设主管部门", "主管行业部", "加盟共和国部长会议"],
        "review_organ": "部长会议和苏共中央有关部",
        "duty_boundary": "道路、桥梁、铁路、能源、仓储和通信建设按建设能力、运输能力和地方治安承接分别核算。",
    },
    "social_life": {
        "lead_organ": "苏联部长会议",
        "carrying_organs": ["苏联劳动和社会事务主管机关", "地方苏维埃", "全苏工会中央理事会"],
        "review_organ": "苏共中央书记处",
        "duty_boundary": "住房、就业、托幼、医疗、教育和城市服务必须按地方承接能力入账，不得只按政治动员口号处理。",
    },
    "rural_food": {
        "lead_organ": "苏联农业部",
        "carrying_organs": ["苏联商业部", "苏联交通主管机关", "加盟共和国农业机关"],
        "review_organ": "苏联部长会议",
        "duty_boundary": "采购价、财政补贴、粮食进口、仓储损耗和城市供应必须进入同一食品供给账本。",
    },
    "institutional_legal": {
        "lead_organ": "苏共中央政治局",
        "carrying_organs": ["苏共中央书记处", "苏联最高苏维埃主席团", "苏联部长会议"],
        "review_organ": "苏共中央全会或政治局",
        "duty_boundary": "党、国家机关、法院、检察机关和共和国机关的权限必须按法定程序划分，不能重复授权。",
    },
    "decision_document": {
        "lead_organ": "苏共中央书记处",
        "carrying_organs": ["苏共中央总务部", "呈文机关", "正式承办机关"],
        "review_organ": "苏共中央政治局",
        "duty_boundary": "预研、呈文、总书记批示、政治局审议、正式文件和下月复查必须引用同一文件链。",
    },
    "military_security": {
        "lead_organ": "苏联国防部",
        "carrying_organs": ["苏军总参谋部", "苏军总政治部", "苏联国家安全委员会"],
        "review_organ": "苏共中央政治局",
        "duty_boundary": "党对军队领导、国家法制化、军事专业指挥、强力机关情报和后勤能力必须分账核定。",
    },
    "ideology_culture": {
        "lead_organ": "苏共中央宣传部门",
        "carrying_organs": ["苏共中央党校和科学院", "苏联电视广播机关", "共青团中央"],
        "review_organ": "苏共中央书记处",
        "duty_boundary": "公开性、理论解释、党史重估、青年教育和宗教文化空间必须先核事实边界，再核社会承接。",
    },
    "nationality_republic": {
        "lead_organ": "苏共中央民族工作系统",
        "carrying_organs": ["加盟共和国共产党中央委员会", "加盟共和国部长会议", "苏联国家安全委员会"],
        "review_organ": "苏共中央政治局",
        "duty_boundary": "共和国党委、部长会议、最高苏维埃、语言权利、财政留成和边境安全必须分别承接，防止外因化。",
    },
    "external_trade": {
        "lead_organ": "苏联外交部",
        "carrying_organs": ["苏联对外贸易部", "苏联财政部", "苏联海关机关"],
        "review_organ": "苏共中央政治局和部长会议",
        "duty_boundary": "联合国、国际金融组织、经互会、华约、贸易、外汇和海关按接触、压力、信用和主权焦虑分层处理。",
    },
    "science_technology": {
        "lead_organ": "苏联科学院",
        "carrying_organs": ["苏联国家科委", "主管行业部", "军工体系"],
        "review_organ": "苏共中央书记处和部长会议",
        "duty_boundary": "科研成果、计算机化、标准化、进口设备、备件和保密风险必须按转化能力和保密边界分别入账。",
    },
    "general_governance": {
        "lead_organ": "苏共中央书记处",
        "carrying_organs": ["苏联部长会议", "加盟共和国机关", "具体承办部门"],
        "review_organ": "苏共中央政治局",
        "duty_boundary": "一般治理事项必须先明确牵头机关、承办机关、资源账本和复查月份，再进入本地规则判断。",
    },
}


def _domain_archetype(domain):
    text = domain or ""
    for archetype, keywords in DOMAIN_ARCHETYPE_RULES:
        if any(keyword in text for keyword in keywords):
            return archetype
    return "general_governance"


def _domain_loop_ids(domain, ordinal):
    archetype = _domain_archetype(domain)
    loop_ids = list(DOMAIN_ARCHETYPE_LOOP_IDS.get(archetype) or DOMAIN_ARCHETYPE_LOOP_IDS["general_governance"])
    if len(loop_ids) < 2:
        loop_ids.append("MECHX-FOUND-%02d" % ((ordinal % len(OBJECTIVE_FOUNDATIONAL_LOOP_BLUEPRINTS)) + 1))
    return loop_ids[:2]


def _semantic_governance_profile(subject, archetype, status, evidence_grade):
    chain = DOMAIN_ARCHETYPE_ORGAN_CHAINS.get(archetype) or DOMAIN_ARCHETYPE_ORGAN_CHAINS["general_governance"]
    return {
        "profile_kind": "SemanticGovernanceProfile",
        "schema_version": "semantic-governance-v1",
        "subject": subject,
        "archetype": archetype,
        "natural_language_primary": True,
        "keyword_hints_secondary": True,
        "keyword_role_hints": list(DOMAIN_ARCHETYPE_KEYWORD_MAP.get(archetype, ())),
        "natural_language_reading": "先按%s的治理语义、职责边界、承办机关和程序链判断，再把关键词作为辅助线索。" % subject,
        "lead_organ": chain["lead_organ"],
        "carrying_organs": list(chain["carrying_organs"])[:3],
        "review_organ": chain["review_organ"],
        "duty_boundary": chain["duty_boundary"],
        "document_flow": [
            "预研或情况报告",
            "呈文或部门建议",
            "固定信息呈文记录指标和情况变化",
            "部门或地区专门给总书记呈文说明异常变化",
            "总书记批示或书记处处理意见",
            "政治局或部长会议按权限审议",
            "正式文件下达承办机关",
            "下月或季度复查办理情况",
        ],
        "positive_arm": [
            "语义、职责、机构和文件链一致时，可把政策效果按保守口径接入规则和指标门。",
            "牵头机关与不超过三个主要承办机关明确时，可降低重复办文、责任悬空和执行折扣。",
        ],
        "negative_arm": [
            "若只命中关键词而职责边界、承办机关或文件流转不闭合，必须降级为 pending 或 mechanism_gap_ledger。",
            "若牵头机关、承办机关和复查机关互相重叠或重复占用同一资源账本，不得进入精确结算。",
        ],
        "constraints": {
            "resource": "财政、物资、干部、住房材料、进口设备、铁路运力、军费和外汇同池守恒。",
            "procedure": "必须经 RuleRegistryGate、IndicatorRegistryGate、ConservationGate 和 RuntimeAuditPacket。",
            "organization": "牵头机关、承办机关和复查机关必须分工清楚。",
            "time": "短期、中期、长期效果按 lag_profile 和 review_strategy 分离。",
        },
        "status": status,
        "evidence_grade": evidence_grade,
        "frontstage_visibility": "digest_counts_only",
        "llm_numeric_flow_forbidden": True,
        "exact_numeric_flow_allowed": False,
        "reporting_channel_profile": _reporting_channel_profile(subject, archetype, "semantic_governance"),
        "runtime_audit_refs": {
            "runtime_audit_packet": True,
            "semantic_governance_gate": True,
            "reporting_channel_gate": True,
            "completion_claim_gate": "semantic profile text alone never sufficient",
        },
    }


def _domain_edge_from_loop(domain, loop):
    return {
        "source_index": loop.get("upstream"),
        "target_index": loop.get("downstream"),
        "channel": "领域深化:%s:%s" % (domain, loop.get("channel")),
        "sign": loop.get("sign"),
        "strength": loop.get("strength"),
        "lag_months": loop.get("lag_months"),
        "saturation_rule": loop.get("saturation_rule"),
        "conservation_gate": loop.get("conservation_gate"),
        "conservation": loop.get("conservation"),
        "evidence_grade": "C",
        "review_month": loop.get("review_month"),
        "frontstage_visibility": "summary_only",
        "resource_constraint": loop.get("resource_constraint"),
        "procedure_constraint": loop.get("procedure_constraint"),
        "organization_constraint": loop.get("organization_constraint"),
        "time_constraint": loop.get("time_constraint"),
        "time_horizon_effects": _time_horizon_effects("领域深化:%s" % domain, loop.get("lag_months") or 1),
        "bivalent_condition_profile": _bivalent_condition_profile("领域深化:%s" % domain),
        "edge_arm_profile": _edge_arm_profile("领域深化:%s" % domain),
        "cycle_resolution_policy": _cycle_resolution_policy(),
        "settlement_admission_profile": _settlement_admission_profile("领域深化:%s" % domain, "safe_draft", "C", "exploratory_or_pending"),
        "backend_settlement_profile": _backend_settlement_participation_profile(
            "领域深化跨域边:%s:%s->%s" % (domain, loop.get("upstream"), loop.get("downstream")),
            "cross_domain_edge",
        ),
        "reporting_channel_profile": _reporting_channel_profile(
            "领域深化跨域边:%s:%s->%s" % (domain, loop.get("upstream"), loop.get("downstream")),
            _domain_archetype(domain),
            "cross_domain_edge",
        ),
    }


def build_domain_deepening_profiles(domain_matrix=None, foundational_loops=None):
    domain_matrix = domain_matrix or build_domain_coverage_matrix()
    foundational_loops = foundational_loops or build_objective_foundational_loops()
    loop_by_id = {row.get("loop_id"): row for row in foundational_loops}
    profiles = []
    for ordinal, row in enumerate(domain_matrix, 1):
        domain = row.get("domain") or ""
        archetype = _domain_archetype(domain)
        loop_ids = _domain_loop_ids(domain, ordinal)
        loops = [loop_by_id[loop_id] for loop_id in loop_ids if loop_id in loop_by_id]
        edges = [_domain_edge_from_loop(domain, loop) for loop in loops]
        profile_id = "DOMAIN-DEEP-%03d" % ordinal
        profiles.append(
            {
                "profile_id": profile_id,
                "domain": domain,
                "profile_kind": "DomainDeepeningProfile",
                "archetype": archetype,
                "status": "safe_draft",
                "effect_admission": "exploratory_or_pending_until_rule_and_indicator_gate",
                "parent_mechanism_ids": list(row.get("mechanism_ids") or []),
                "source_material_refs": _source_refs_for_archetype(archetype),
                "source_material_policy": _source_material_policy(domain),
                "semantic_governance_profile": _semantic_governance_profile(domain, archetype, "safe_draft", "C"),
                "settlement_admission_profile": _settlement_admission_profile(domain, "safe_draft", "C", "exploratory_or_pending"),
                "backend_settlement_profile": _backend_settlement_participation_profile(
                    domain,
                    "domain_deepening",
                    loop_ids,
                ),
                "reporting_channel_profile": _reporting_channel_profile(domain, archetype, "domain_deepening"),
                "linked_foundational_loop_ids": loop_ids,
                "positive_arm": [
                    "%s在资源承接、程序合法、组织责任明确且复查月份清楚时，可以改善治理质量或缓和局部压力。" % domain,
                    "%s若以试点、保守口径和本地规则登记推进，可形成短期成本与中长期收益分离的可复查效果。" % domain,
                ],
                "negative_arm": [
                    "%s若证据不足、程序越界或承办机关责任不清，不得精确入账，只能进入待核或探索性分支。" % domain,
                    "%s强度过高或脱离财政、物资、干部、住房、外汇、军费、运输等硬约束时，会触发执行折扣或政治反弹。" % domain,
                ],
                "time_horizon_effects": _time_horizon_effects(domain, max([edge.get("lag_months") or 1 for edge in edges] or [1])),
                "bivalent_condition_profile": _bivalent_condition_profile(domain),
                "cycle_resolution_policy": _cycle_resolution_policy(),
                "cross_domain_edges": edges,
                "index_dependency_graph": IndexDependencyGraphBuilder.build(edges),
                "lag_profile": _lag_profile(max([edge.get("lag_months") or 1 for edge in edges] or [1])),
                "saturation_rule": _saturation_rule_profile(),
                "conservation_gate": _conservation_gate_profile(
                    "领域深化:%s:财政、物资、干部、住房材料、进口设备、铁路运力、军费或外汇不得重复使用" % domain
                ),
                "resource_constraint": "同一财政、物资、干部、住房材料、进口设备、铁路运力、军费或外汇不得重复使用",
                "procedure_constraint": "必须先通过 RuleRegistryGate 与 IndicatorRegistryGate，缺证据进入 pending_fact_ledger，缺机制进入 mechanism_gap_ledger",
                "organization_constraint": DOMAIN_ARCHETYPE_ORGANS.get(archetype, DOMAIN_ARCHETYPE_ORGANS["general_governance"]),
                "time_constraint": "短期、中期、长期效果分离；至少进入 next_month_or_quarter 复查",
                "evidence_grade": "C",
                "evidence_policy": EvidenceGradeRouter.route("C", "safe_draft"),
                "review_month": "next_month_or_quarter",
                "review_strategy": _review_strategy("C", "safe_draft"),
                "review_queue_policy": ReviewQueueRouter.route("C", "safe_draft"),
                "frontstage_visibility": "summary_only",
                "frontstage_visibility_policy": FrontstageVisibilityRouter.route("safe_draft"),
                "runtime_audit_refs": {
                    "runtime_audit_packet": True,
                    "b_level_or_special_sample": "domain_deepening_profile_special_sample",
                    "reporting_channel_gate": True,
                    "completion_claim_gate": "domain profile text alone never sufficient",
                },
                "test_scenarios": [
                    {"scenario_id": "%s-POS" % profile_id, "kind": "positive_arm", "expected_admission": "exploratory_or_pending"},
                    {"scenario_id": "%s-NEG" % profile_id, "kind": "negative_arm", "expected_admission": "pending_fact_or_mechanism_gap"},
                    {"scenario_id": "%s-LOOP" % profile_id, "kind": "cross_domain_loop", "expected_min_loop_count": 2},
                    {"scenario_id": "%s-CONSTRAINT" % profile_id, "kind": "resource_procedure_organization_time_constraints", "expected_visibility": "summary_only"},
                ],
                "llm_policy": {
                    "allowed": ["evidence_need", "risk_explanation", "frontstage_narrative", "mechanism_candidate_proposal"],
                    "forbidden": sorted(FORBIDDEN_LLM_OUTPUTS),
                    "numeric_flow_allowed": False,
                },
            }
        )
    return profiles


def _supplemental_key_label(key):
    return str(key or "").replace("_", " ")


def _sub_mechanism_profile_edges(group_title, key, ordinal, foundational_loops):
    loop_by_id = {row.get("loop_id"): row for row in foundational_loops}
    subject = "补充机制:%s:%s" % (group_title, key)
    archetype = _domain_archetype("%s %s" % (group_title, _supplemental_key_label(key)))
    loop_ids = list(DOMAIN_ARCHETYPE_LOOP_IDS.get(archetype) or DOMAIN_ARCHETYPE_LOOP_IDS["general_governance"])
    while len(loop_ids) < 2:
        loop_ids.append("MECHX-FOUND-%02d" % (((ordinal + len(loop_ids)) % len(OBJECTIVE_FOUNDATIONAL_LOOP_BLUEPRINTS)) + 1))
    loops = [loop_by_id[loop_id] for loop_id in loop_ids[:2] if loop_id in loop_by_id]
    return loop_ids[:2], [_domain_edge_from_loop(subject, loop) for loop in loops]


def build_sub_mechanism_profiles(mechanisms=None, foundational_loops=None):
    mechanisms = mechanisms or build_mechanism_specs()
    foundational_loops = foundational_loops or build_objective_foundational_loops()
    key_to_parents = {key: [] for _group_id, _title, keys in SUPPLEMENTAL_MECHANISM_GROUPS for key in keys}
    for mechanism in mechanisms:
        for key in mechanism.get("sub_mechanisms") or []:
            if key in key_to_parents:
                key_to_parents[key].append(mechanism.get("mechanism_id"))
    profiles = []
    ordinal = 0
    for group_id, group_title, keys in SUPPLEMENTAL_MECHANISM_GROUPS:
        for key in keys:
            ordinal += 1
            profile_id = "SUBMECH-DEEP-%03d" % ordinal
            parents = sorted(set(key_to_parents.get(key) or []))
            subject = "%s/%s" % (group_title, _supplemental_key_label(key))
            archetype = _domain_archetype(subject)
            loop_ids, edges = _sub_mechanism_profile_edges(group_title, key, ordinal, foundational_loops)
            status = "safe_draft" if parents else "draft"
            profiles.append(
                {
                    "profile_id": profile_id,
                    "profile_kind": "SubMechanismProfile",
                    "mechanism_key": key,
                    "mechanism_label": _supplemental_key_label(key),
                    "group_id": group_id,
                    "group_title": group_title,
                    "archetype": archetype,
                    "status": status,
                    "effect_admission": "exploratory_or_pending_until_rule_and_indicator_gate",
                    "parent_mechanism_ids": parents,
                    "source_material_refs": _source_refs_for_archetype(archetype),
                    "source_material_policy": _source_material_policy(subject),
                    "semantic_governance_profile": _semantic_governance_profile(subject, archetype, status, "C"),
                    "settlement_admission_profile": _settlement_admission_profile(subject, status, "C", "exploratory_or_pending"),
                    "backend_settlement_profile": _backend_settlement_participation_profile(
                        subject,
                        "sub_mechanism",
                        loop_ids,
                    ),
                    "reporting_channel_profile": _reporting_channel_profile(subject, archetype, "sub_mechanism"),
                    "linked_foundational_loop_ids": loop_ids,
                    "positive_arm": [
                        "%s在证据、承办机关、资源账本和复查月份齐备时，可以作为局部缓冲、制度吸收或治理能力改善进入保守口径复查。" % subject,
                        "%s强度适中且不绕过政治局、书记处和承办机关程序时，允许短期成本和中长期收益分开记录。" % subject,
                    ],
                    "negative_arm": [
                        "%s若证据不足、程序越界、责任链不清或占用同一财政、物资、干部、住房、外汇、军费、运输能力，必须降级为待核或机制缺口。" % subject,
                        "%s若强度过高、公开过快或被单一政治口号化，会通过干部怨气、群众公平感、共和国事实控制或强力系统过载形成反噬。" % subject,
                    ],
                    "time_horizon_effects": _time_horizon_effects(subject, max([edge.get("lag_months") or 1 for edge in edges] or [1])),
                    "bivalent_condition_profile": _bivalent_condition_profile(subject),
                    "cycle_resolution_policy": _cycle_resolution_policy(),
                    "cross_domain_edges": edges,
                    "index_dependency_graph": IndexDependencyGraphBuilder.build(edges),
                    "lag_profile": _lag_profile(max([edge.get("lag_months") or 1 for edge in edges] or [1])),
                    "saturation_rule": _saturation_rule_profile(),
                    "conservation_gate": _conservation_gate_profile(
                        "补充机制:%s:同一财政、物资、干部、住房材料、进口设备、铁路运力、军费或外汇不得重复使用" % subject
                    ),
                    "resource_constraint": "同一财政、物资、干部、住房材料、进口设备、铁路运力、军费或外汇不得重复使用",
                    "procedure_constraint": "补充机制只能先进入 pending/provisional；通过 RuleRegistryGate 与 IndicatorRegistryGate 后才可进入正式结算",
                    "organization_constraint": DOMAIN_ARCHETYPE_ORGANS.get(archetype, DOMAIN_ARCHETYPE_ORGANS["general_governance"]),
                    "time_constraint": "至少进入下月或季度复查；短期、中期、长期效果允许反向",
                    "evidence_grade": "C",
                    "evidence_policy": EvidenceGradeRouter.route("C", status),
                    "review_month": "next_month_or_quarter",
                    "review_strategy": _review_strategy("C", status),
                    "review_queue_policy": ReviewQueueRouter.route("C", status),
                    "frontstage_visibility": "summary_only",
                    "frontstage_visibility_policy": FrontstageVisibilityRouter.route(status),
                    "runtime_audit_refs": {
                        "runtime_audit_packet": True,
                        "b_level_or_special_sample": "sub_mechanism_profile_special_sample",
                        "reporting_channel_gate": True,
                        "completion_claim_gate": "sub mechanism profile text alone never sufficient",
                    },
                    "test_scenarios": [
                        {"scenario_id": "%s-POS" % profile_id, "kind": "positive_arm", "expected_admission": "exploratory_or_pending"},
                        {"scenario_id": "%s-NEG" % profile_id, "kind": "negative_arm", "expected_admission": "pending_fact_or_mechanism_gap"},
                        {"scenario_id": "%s-LOOP" % profile_id, "kind": "cross_domain_loop", "expected_min_loop_count": 2},
                        {"scenario_id": "%s-EVIDENCE" % profile_id, "kind": "evidence_gap", "expected_ledger": "pending_fact_ledger"},
                        {"scenario_id": "%s-CONSERVATION" % profile_id, "kind": "conservation_failure", "expected_blocker": "shared_resource_pool_no_double_count"},
                        {"scenario_id": "%s-LAG" % profile_id, "kind": "lag", "expected_review": "next_month_or_quarter"},
                    ],
                    "llm_policy": {
                        "allowed": ["evidence_need", "risk_explanation", "frontstage_narrative", "mechanism_candidate_proposal"],
                        "forbidden": sorted(FORBIDDEN_LLM_OUTPUTS),
                        "numeric_flow_allowed": False,
                    },
                }
            )
    return profiles


def build_mechanism_extension_catalog():
    mechanisms = build_mechanism_specs()
    domain_matrix = build_domain_coverage_matrix(mechanisms)
    supplemental_matrix = build_supplemental_coverage_matrix(mechanisms)
    common_loops = build_common_cross_domain_loops()
    objective_foundational_loops = build_objective_foundational_loops()
    domain_deepening_profiles = build_domain_deepening_profiles(domain_matrix, objective_foundational_loops)
    sub_mechanism_profiles = build_sub_mechanism_profiles(mechanisms, objective_foundational_loops)
    local_source_material_registry = _source_material_registry_rows()
    catalog = {
        "catalog_id": "MECHANISM-EXTENSION-CATALOG-V1",
        "phases": list(CATALOG_PHASES),
        "phase_state": {
            "Phase A": "inventory_matrices_available",
            "Phase B": "mechanism_specs_registered_as_safe_structural_catalog",
            "Phase C": "validators_and_dependency_graph_available",
            "Phase D": "approved_or_auto_validated_only_may_enter_local_settlement",
            "Phase E": "sample_scenarios_registered",
            "Phase F": "runtime_audit_hooks_registered",
        },
        "primary_required_domains": list(PRIMARY_REQUIRED_DOMAINS),
        "existing_domain_matrix": domain_matrix,
        "existing_mechanism_matrix": [
            {
                "mechanism_id": row.get("mechanism_id"),
                "status": row.get("status"),
                "effect_admission": row.get("effect_admission"),
                "domain_count": len(row.get("domains") or []),
                "sub_mechanism_count": len(row.get("sub_mechanisms") or []),
                "edge_count": len(row.get("cross_domain_edges") or []),
                "positive_arm_count": len(row.get("positive_arm") or []),
                "negative_arm_count": len(row.get("negative_arm") or []),
                "frontstage_visibility": row.get("frontstage_visibility", {}).get("frontstage_visibility"),
            }
            for row in mechanisms
        ],
        "mechanism_specs": mechanisms,
        "domain_deepening_profiles": domain_deepening_profiles,
        "sub_mechanism_profiles": sub_mechanism_profiles,
        "local_source_material_registry": local_source_material_registry,
        "supplemental_mechanism_group_matrix": supplemental_matrix,
        "common_cross_domain_loops": common_loops,
        "objective_foundational_loops": objective_foundational_loops,
        "historical_pressure_sources": build_historical_pressure_sources(),
        "attribution_policy": build_attribution_policy_profile(),
        "llm_governance": build_llm_governance_profile(),
        "frontstage_policy": {
            "summary_only": True,
            "forbidden": ["完整后台公式", "权重表", "派系百分比", "未核实名单", "debug flag", "raw JSON", "numeric_flows 全表", "hard_state 全表", "LLM raw draft"],
            "allowed": ["本项资料待档案核准", "本项按粗略口径入账", "本项进入三个月复查", "秘书处已按保守口径处理"],
        },
    }
    catalog["missing_domain_matrix"] = [row for row in domain_matrix if row.get("coverage_status") != "covered"]
    catalog["missing_domain_deepening_profile_matrix"] = [
        {"domain": domain}
        for domain in PRIMARY_REQUIRED_DOMAINS
        if domain not in {row.get("domain") for row in domain_deepening_profiles}
    ]
    expected_sub_keys = {key for _group_id, _title, keys in SUPPLEMENTAL_MECHANISM_GROUPS for key in keys}
    profiled_sub_keys = {row.get("mechanism_key") for row in sub_mechanism_profiles}
    catalog["missing_sub_mechanism_profile_matrix"] = [
        {"mechanism_key": key}
        for key in sorted(expected_sub_keys - profiled_sub_keys)
    ]
    catalog["missing_supplemental_mechanism_matrix"] = [row for row in supplemental_matrix if row.get("coverage_status") != "covered"]
    catalog["duplicate_mechanism_matrix"] = _duplicate_domain_rows(domain_matrix)
    catalog["orphan_formula_matrix"] = []
    catalog["unregistered_indicator_matrix"] = []
    catalog["underdeveloped_positive_arm_matrix"] = [row.get("mechanism_id") for row in mechanisms if not row.get("positive_arm")]
    catalog["underdeveloped_negative_arm_matrix"] = [row.get("mechanism_id") for row in mechanisms if not row.get("negative_arm")]
    catalog["missing_cross_domain_edge_matrix"] = [row.get("mechanism_id") for row in mechanisms if not row.get("cross_domain_edges")]
    catalog["catalog_digest"] = stable_digest(catalog, 24)
    return catalog


def _duplicate_domain_rows(domain_matrix):
    return [
        {"domain": row.get("domain"), "mechanism_ids": row.get("mechanism_ids")}
        for row in domain_matrix
        if len(row.get("mechanism_ids") or []) > 1
    ]


class MechanismValidator:
    REQUIRED_EDGE_FIELDS = {
        "source_index",
        "target_index",
        "channel",
        "sign",
        "strength",
        "lag_months",
        "saturation_rule",
        "conservation_gate",
        "evidence_grade",
        "review_month",
        "frontstage_visibility",
        "resource_constraint",
        "procedure_constraint",
        "organization_constraint",
        "time_constraint",
        "time_horizon_effects",
        "bivalent_condition_profile",
        "edge_arm_profile",
        "cycle_resolution_policy",
        "settlement_admission_profile",
    }

    @staticmethod
    def _admission_passed(row):
        admission = row.get("settlement_admission_profile") or {}
        return (
            admission.get("initial_admission_state") == "pending_or_provisional"
            and admission.get("exact_numeric_flow_allowed") is False
            and admission.get("llm_numeric_flow_forbidden") is True
            and admission.get("formal_settlement_requires") == list(SETTLEMENT_GATE_CHAIN)
            and set(admission.get("engine_flow_builder_owns") or []) == {"numeric_flows", "index_delta_record"}
            and admission.get("runtime_audit_packet_required") is True
        )

    @classmethod
    def validate(cls, catalog=None):
        catalog = catalog or build_mechanism_extension_catalog()
        failures = []
        mechanisms = catalog.get("mechanism_specs") or []
        phase_state = catalog.get("phase_state") or {}
        for phase in CATALOG_PHASES:
            if not phase_state.get(phase):
                failures.append("missing mechanism extension phase state %s" % phase)
        for matrix_name in (
            "duplicate_mechanism_matrix",
            "orphan_formula_matrix",
            "unregistered_indicator_matrix",
            "underdeveloped_positive_arm_matrix",
            "underdeveloped_negative_arm_matrix",
            "missing_cross_domain_edge_matrix",
        ):
            if catalog.get(matrix_name):
                failures.append("%s not empty" % matrix_name)
        foundational_ids = {row.get("loop_id") for row in catalog.get("objective_foundational_loops") or []}
        source_material_rows = catalog.get("local_source_material_registry") or []
        source_material_ids = {row.get("source_id") for row in source_material_rows}
        if len(source_material_rows) < 20:
            failures.append("local source material registry below floor")
        missing_source_files = [row.get("source_id") for row in source_material_rows if row.get("exists") is not True]
        if missing_source_files:
            failures.append("local source material files missing %s" % ",".join(missing_source_files[:6]))
        by_id = {}
        for row in mechanisms:
            mechanism_id = row.get("mechanism_id") or "unknown"
            by_id.setdefault(mechanism_id, 0)
            by_id[mechanism_id] += 1
            if row.get("status") not in ADMISSIBLE_STATUSES:
                failures.append("mechanism %s invalid status" % mechanism_id)
            if not row.get("positive_arm"):
                failures.append("mechanism %s missing positive_arm" % mechanism_id)
            if not row.get("negative_arm"):
                failures.append("mechanism %s missing negative_arm" % mechanism_id)
            source_refs = row.get("source_material_refs") or []
            if len(source_refs) < 5:
                failures.append("mechanism %s source material refs below floor" % mechanism_id)
            invalid_sources = [source_id for source_id in source_refs if source_id not in source_material_ids]
            if invalid_sources:
                failures.append("mechanism %s invalid source refs %s" % (mechanism_id, ",".join(invalid_sources)))
            if not row.get("source_material_policy"):
                failures.append("mechanism %s missing source material policy" % mechanism_id)
            if not _semantic_governance_profile_passed(row):
                failures.append("mechanism %s semantic governance profile incomplete" % mechanism_id)
            if not cls._admission_passed(row):
                failures.append("mechanism %s invalid settlement admission profile" % mechanism_id)
            if not _backend_settlement_profile_passed(row):
                failures.append("mechanism %s backend settlement participation profile incomplete" % mechanism_id)
            if not _reporting_channel_profile_passed(row):
                failures.append("mechanism %s reporting channel profile incomplete" % mechanism_id)
            if not _routing_profile_passed(row):
                failures.append("mechanism %s routing profile incomplete" % mechanism_id)
            for key in (
                "time_horizon_effects",
                "bivalent_condition_profile",
                "cycle_resolution_policy",
                "lag_profile",
                "saturation_rule",
                "conservation_gate",
                "review_strategy",
                "evidence_policy",
                "review_queue_policy",
                "review_month",
                "frontstage_visibility_policy",
                "resource_constraint",
                "procedure_constraint",
                "organization_constraint",
                "time_constraint",
            ):
                if row.get(key) in (None, "", []):
                    failures.append("mechanism %s missing %s" % (mechanism_id, key))
            if row.get("cycle_resolution_policy", {}).get("order") != list(CYCLE_RESOLUTION_ORDER):
                failures.append("mechanism %s invalid cycle resolution order" % mechanism_id)
            if row.get("time_horizon_effects", {}).get("reversal_allowed") is not True:
                failures.append("mechanism %s missing time reversal allowance" % mechanism_id)
            if not row.get("bivalent_condition_profile", {}).get("positive_conditions") or not row.get("bivalent_condition_profile", {}).get("negative_conditions"):
                failures.append("mechanism %s missing bivalent conditions" % mechanism_id)
            if not row.get("cross_domain_edges"):
                failures.append("mechanism %s missing cross_domain_edges" % mechanism_id)
            if len(row.get("cross_domain_edges") or []) < 2:
                failures.append("mechanism %s cross_domain_edges below required floor 2" % mechanism_id)
            linked_foundational = row.get("linked_foundational_loop_ids") or []
            if len(linked_foundational) < 2:
                failures.append("mechanism %s linked foundational loops below required floor 2" % mechanism_id)
            invalid_foundational = [loop_id for loop_id in linked_foundational if loop_id not in foundational_ids]
            if invalid_foundational:
                failures.append("mechanism %s links unknown foundational loops %s" % (mechanism_id, ",".join(invalid_foundational)))
            for edge in row.get("cross_domain_edges") or []:
                missing = sorted(cls.REQUIRED_EDGE_FIELDS - set(edge.keys()))
                if missing:
                    failures.append("mechanism %s edge missing %s" % (mechanism_id, ",".join(missing)))
                if not cls._admission_passed(edge):
                    failures.append("mechanism %s edge invalid settlement admission profile" % mechanism_id)
                if not _backend_settlement_profile_passed(edge):
                    failures.append("mechanism %s edge backend settlement participation profile incomplete" % mechanism_id)
                if not _reporting_channel_profile_passed(edge):
                    failures.append("mechanism %s edge reporting channel profile incomplete" % mechanism_id)
                if not edge.get("edge_arm_profile", {}).get("positive_arm") or not edge.get("edge_arm_profile", {}).get("negative_arm"):
                    failures.append("mechanism %s edge missing bivalent arm profile" % mechanism_id)
                if edge.get("source_index") not in UNION_INDICES or edge.get("target_index") not in UNION_INDICES:
                    failures.append("mechanism %s INDEX-FORMULA-ORPHAN" % mechanism_id)
                if not 0 <= float(edge.get("strength") or -1) <= 1:
                    failures.append("mechanism %s edge strength out of range" % mechanism_id)
            if row.get("effect_admission") == "exact" and row.get("status") != "approved":
                failures.append("mechanism %s exact without approval" % mechanism_id)
            if row.get("effect_admission") == "exact" and row.get("evidence_grade") not in {"A", "B"}:
                failures.append("mechanism %s exact without strong evidence" % mechanism_id)
            if len(row.get("domains") or []) + len(row.get("supplemental_group_ids") or []) > 2 and not row.get("index_dependency_graph"):
                failures.append("mechanism %s missing dependency graph" % mechanism_id)
            if row.get("index_dependency_graph") and not _dependency_graph_passed(row):
                failures.append("mechanism %s dependency graph edge schema incomplete" % mechanism_id)
            if not row.get("test_scenarios"):
                failures.append("mechanism %s missing tests" % mechanism_id)
            if not row.get("runtime_audit_refs"):
                failures.append("mechanism %s missing runtime audit refs" % mechanism_id)
            if not ConservationGate.evaluate(row).get("passed"):
                failures.append("mechanism %s conservation gate missing" % mechanism_id)
            if not SaturationRuleEvaluator.evaluate(row).get("passed"):
                failures.append("mechanism %s saturation rule missing" % mechanism_id)
            if not LagProfileEvaluator.evaluate(row).get("passed"):
                failures.append("mechanism %s lag profile missing" % mechanism_id)
            if not row.get("review_strategy", {}).get("review_month"):
                failures.append("mechanism %s review strategy missing" % mechanism_id)
        for mechanism_id, count in by_id.items():
            if count > 1:
                failures.append("duplicate mechanism id %s" % mechanism_id)
        for row in catalog.get("missing_domain_matrix") or []:
            failures.append("missing primary domain %s" % row.get("domain"))
        for row in catalog.get("missing_domain_deepening_profile_matrix") or []:
            failures.append("missing domain deepening profile %s" % row.get("domain"))
        for row in catalog.get("missing_sub_mechanism_profile_matrix") or []:
            failures.append("missing sub mechanism profile %s" % row.get("mechanism_key"))
        for row in catalog.get("missing_supplemental_mechanism_matrix") or []:
            failures.append("missing supplemental mechanisms %s" % row.get("group_id"))
        domain_profiles = catalog.get("domain_deepening_profiles") or []
        if len(domain_profiles) != len(PRIMARY_REQUIRED_DOMAINS):
            failures.append("domain deepening profile count is %d, expected %d" % (len(domain_profiles), len(PRIMARY_REQUIRED_DOMAINS)))
        seen_domains = set()
        for profile in domain_profiles:
            profile_id = profile.get("profile_id") or "unknown"
            domain = profile.get("domain")
            if domain in seen_domains:
                failures.append("duplicate domain deepening profile %s" % domain)
            seen_domains.add(domain)
            if domain not in PRIMARY_REQUIRED_DOMAINS:
                failures.append("unknown domain deepening profile %s" % domain)
            if profile.get("status") not in {"draft", "safe_draft"}:
                failures.append("domain profile %s must remain pending/provisional" % profile_id)
            if profile.get("effect_admission") == "exact":
                failures.append("domain profile %s exact admission forbidden" % profile_id)
            if not profile.get("parent_mechanism_ids"):
                failures.append("domain profile %s missing parent mechanism" % profile_id)
            source_refs = profile.get("source_material_refs") or []
            if len(source_refs) < 5:
                failures.append("domain profile %s source material refs below floor" % profile_id)
            invalid_sources = [source_id for source_id in source_refs if source_id not in source_material_ids]
            if invalid_sources:
                failures.append("domain profile %s invalid source refs %s" % (profile_id, ",".join(invalid_sources)))
            if not profile.get("source_material_policy"):
                failures.append("domain profile %s missing source material policy" % profile_id)
            if not _semantic_governance_profile_passed(profile):
                failures.append("domain profile %s semantic governance profile incomplete" % profile_id)
            if not cls._admission_passed(profile):
                failures.append("domain profile %s invalid settlement admission profile" % profile_id)
            if not _backend_settlement_profile_passed(profile):
                failures.append("domain profile %s backend settlement participation profile incomplete" % profile_id)
            if not _reporting_channel_profile_passed(profile):
                failures.append("domain profile %s reporting channel profile incomplete" % profile_id)
            if not _routing_profile_passed(profile):
                failures.append("domain profile %s routing profile incomplete" % profile_id)
            if len(profile.get("linked_foundational_loop_ids") or []) < 2:
                failures.append("domain profile %s linked foundational loops below required floor 2" % profile_id)
            if len(profile.get("cross_domain_edges") or []) < 2:
                failures.append("domain profile %s cross domain edges below required floor 2" % profile_id)
            if not profile.get("positive_arm"):
                failures.append("domain profile %s missing positive_arm" % profile_id)
            if not profile.get("negative_arm"):
                failures.append("domain profile %s missing negative_arm" % profile_id)
            for key in (
                "resource_constraint",
                "procedure_constraint",
                "organization_constraint",
                "time_constraint",
                "runtime_audit_refs",
                "test_scenarios",
                "time_horizon_effects",
                "bivalent_condition_profile",
                "cycle_resolution_policy",
                "lag_profile",
                "saturation_rule",
                "conservation_gate",
                "review_strategy",
                "evidence_policy",
                "review_queue_policy",
                "review_month",
                "frontstage_visibility_policy",
            ):
                if profile.get(key) in (None, "", []):
                    failures.append("domain profile %s missing %s" % (profile_id, key))
            if profile.get("cycle_resolution_policy", {}).get("order") != list(CYCLE_RESOLUTION_ORDER):
                failures.append("domain profile %s invalid cycle resolution order" % profile_id)
            if profile.get("time_horizon_effects", {}).get("reversal_allowed") is not True:
                failures.append("domain profile %s missing time reversal allowance" % profile_id)
            if not profile.get("bivalent_condition_profile", {}).get("positive_conditions") or not profile.get("bivalent_condition_profile", {}).get("negative_conditions"):
                failures.append("domain profile %s missing bivalent conditions" % profile_id)
            if not ConservationGate.evaluate(profile).get("passed"):
                failures.append("domain profile %s conservation gate missing" % profile_id)
            if not SaturationRuleEvaluator.evaluate(profile).get("passed"):
                failures.append("domain profile %s saturation rule missing" % profile_id)
            if not LagProfileEvaluator.evaluate(profile).get("passed"):
                failures.append("domain profile %s lag profile missing" % profile_id)
            if not profile.get("review_strategy", {}).get("review_month"):
                failures.append("domain profile %s review strategy missing" % profile_id)
            for edge in profile.get("cross_domain_edges") or []:
                missing = sorted(cls.REQUIRED_EDGE_FIELDS - set(edge.keys()))
                if missing:
                    failures.append("domain profile %s edge missing %s" % (profile_id, ",".join(missing)))
                if not cls._admission_passed(edge):
                    failures.append("domain profile %s edge invalid settlement admission profile" % profile_id)
                if not _backend_settlement_profile_passed(edge):
                    failures.append("domain profile %s edge backend settlement participation profile incomplete" % profile_id)
                if not _reporting_channel_profile_passed(edge):
                    failures.append("domain profile %s edge reporting channel profile incomplete" % profile_id)
                if not edge.get("edge_arm_profile", {}).get("positive_arm") or not edge.get("edge_arm_profile", {}).get("negative_arm"):
                    failures.append("domain profile %s edge missing bivalent arm profile" % profile_id)
                if edge.get("source_index") not in UNION_INDICES or edge.get("target_index") not in UNION_INDICES:
                    failures.append("domain profile %s INDEX-FORMULA-ORPHAN" % profile_id)
            if not profile.get("index_dependency_graph"):
                failures.append("domain profile %s missing dependency graph" % profile_id)
            elif not _dependency_graph_passed(profile):
                failures.append("domain profile %s dependency graph edge schema incomplete" % profile_id)
        expected_sub_keys = {key for _group_id, _title, keys in SUPPLEMENTAL_MECHANISM_GROUPS for key in keys}
        sub_profiles = catalog.get("sub_mechanism_profiles") or []
        if len(sub_profiles) != len(expected_sub_keys):
            failures.append("sub mechanism profile count is %d, expected %d" % (len(sub_profiles), len(expected_sub_keys)))
        seen_sub_keys = set()
        for profile in sub_profiles:
            profile_id = profile.get("profile_id") or "unknown"
            key = profile.get("mechanism_key")
            if key in seen_sub_keys:
                failures.append("duplicate sub mechanism profile %s" % key)
            seen_sub_keys.add(key)
            if key not in expected_sub_keys:
                failures.append("unknown sub mechanism profile %s" % key)
            if profile.get("profile_kind") != "SubMechanismProfile":
                failures.append("sub profile %s invalid kind" % profile_id)
            if profile.get("status") not in {"draft", "safe_draft"}:
                failures.append("sub profile %s must remain pending/provisional" % profile_id)
            if profile.get("effect_admission") == "exact":
                failures.append("sub profile %s exact admission forbidden" % profile_id)
            if not profile.get("parent_mechanism_ids"):
                failures.append("sub profile %s missing parent mechanism" % profile_id)
            source_refs = profile.get("source_material_refs") or []
            if len(source_refs) < 5:
                failures.append("sub profile %s source material refs below floor" % profile_id)
            invalid_sources = [source_id for source_id in source_refs if source_id not in source_material_ids]
            if invalid_sources:
                failures.append("sub profile %s invalid source refs %s" % (profile_id, ",".join(invalid_sources)))
            if not profile.get("source_material_policy"):
                failures.append("sub profile %s missing source material policy" % profile_id)
            if not _semantic_governance_profile_passed(profile):
                failures.append("sub profile %s semantic governance profile incomplete" % profile_id)
            if not cls._admission_passed(profile):
                failures.append("sub profile %s invalid settlement admission profile" % profile_id)
            if not _backend_settlement_profile_passed(profile):
                failures.append("sub profile %s backend settlement participation profile incomplete" % profile_id)
            if not _reporting_channel_profile_passed(profile):
                failures.append("sub profile %s reporting channel profile incomplete" % profile_id)
            if not _routing_profile_passed(profile):
                failures.append("sub profile %s routing profile incomplete" % profile_id)
            if len(profile.get("linked_foundational_loop_ids") or []) < 2:
                failures.append("sub profile %s linked foundational loops below required floor 2" % profile_id)
            if len(profile.get("cross_domain_edges") or []) < 2:
                failures.append("sub profile %s cross domain edges below required floor 2" % profile_id)
            if not profile.get("positive_arm"):
                failures.append("sub profile %s missing positive_arm" % profile_id)
            if not profile.get("negative_arm"):
                failures.append("sub profile %s missing negative_arm" % profile_id)
            for key_name in (
                "resource_constraint",
                "procedure_constraint",
                "organization_constraint",
                "time_constraint",
                "runtime_audit_refs",
                "test_scenarios",
                "time_horizon_effects",
                "bivalent_condition_profile",
                "cycle_resolution_policy",
                "lag_profile",
                "saturation_rule",
                "conservation_gate",
                "review_strategy",
                "evidence_policy",
                "review_queue_policy",
                "review_month",
                "frontstage_visibility_policy",
            ):
                if profile.get(key_name) in (None, "", []):
                    failures.append("sub profile %s missing %s" % (profile_id, key_name))
            if profile.get("cycle_resolution_policy", {}).get("order") != list(CYCLE_RESOLUTION_ORDER):
                failures.append("sub profile %s invalid cycle resolution order" % profile_id)
            if profile.get("time_horizon_effects", {}).get("reversal_allowed") is not True:
                failures.append("sub profile %s missing time reversal allowance" % profile_id)
            if not profile.get("bivalent_condition_profile", {}).get("positive_conditions") or not profile.get("bivalent_condition_profile", {}).get("negative_conditions"):
                failures.append("sub profile %s missing bivalent conditions" % profile_id)
            if not ConservationGate.evaluate(profile).get("passed"):
                failures.append("sub profile %s conservation gate missing" % profile_id)
            if not SaturationRuleEvaluator.evaluate(profile).get("passed"):
                failures.append("sub profile %s saturation rule missing" % profile_id)
            if not LagProfileEvaluator.evaluate(profile).get("passed"):
                failures.append("sub profile %s lag profile missing" % profile_id)
            if not profile.get("review_strategy", {}).get("review_month"):
                failures.append("sub profile %s review strategy missing" % profile_id)
            for edge in profile.get("cross_domain_edges") or []:
                missing = sorted(cls.REQUIRED_EDGE_FIELDS - set(edge.keys()))
                if missing:
                    failures.append("sub profile %s edge missing %s" % (profile_id, ",".join(missing)))
                if not cls._admission_passed(edge):
                    failures.append("sub profile %s edge invalid settlement admission profile" % profile_id)
                if not _backend_settlement_profile_passed(edge):
                    failures.append("sub profile %s edge backend settlement participation profile incomplete" % profile_id)
                if not _reporting_channel_profile_passed(edge):
                    failures.append("sub profile %s edge reporting channel profile incomplete" % profile_id)
                if not edge.get("edge_arm_profile", {}).get("positive_arm") or not edge.get("edge_arm_profile", {}).get("negative_arm"):
                    failures.append("sub profile %s edge missing bivalent arm profile" % profile_id)
                if edge.get("source_index") not in UNION_INDICES or edge.get("target_index") not in UNION_INDICES:
                    failures.append("sub profile %s INDEX-FORMULA-ORPHAN" % profile_id)
            if not profile.get("index_dependency_graph"):
                failures.append("sub profile %s missing dependency graph" % profile_id)
            elif not _dependency_graph_passed(profile):
                failures.append("sub profile %s dependency graph edge schema incomplete" % profile_id)
        if len(catalog.get("common_cross_domain_loops") or []) < 20:
            failures.append("common cross-domain loops below floor")
        for loop in catalog.get("common_cross_domain_loops") or []:
            for key in ("upstream", "downstream", "channel", "sign", "strength", "lag", "saturation", "conservation", "evidence_grade", "review_month", "frontstage_visibility", "evidence_policy", "review_queue_policy", "frontstage_visibility_policy", "resource_constraint", "procedure_constraint", "organization_constraint", "time_constraint", "time_horizon_effects", "bivalent_condition_profile", "edge_arm_profile", "positive_arm", "negative_arm", "cycle_resolution_policy", "index_dependency_graph", "runtime_audit_refs", "test_scenarios"):
                if loop.get(key) in (None, "", []):
                    failures.append("loop %s missing %s" % (loop.get("loop_id"), key))
            if not _routing_profile_passed(loop):
                failures.append("loop %s routing profile incomplete" % loop.get("loop_id"))
            if not cls._admission_passed(loop):
                failures.append("loop %s invalid settlement admission profile" % loop.get("loop_id"))
            if not _backend_settlement_profile_passed(loop):
                failures.append("loop %s backend settlement participation profile incomplete" % loop.get("loop_id"))
            if not _reporting_channel_profile_passed(loop):
                failures.append("loop %s reporting channel profile incomplete" % loop.get("loop_id"))
            if not _dependency_graph_passed(loop):
                failures.append("loop %s dependency graph edge schema incomplete" % loop.get("loop_id"))
            if not loop.get("edge_arm_profile", {}).get("positive_arm") or not loop.get("edge_arm_profile", {}).get("negative_arm"):
                failures.append("loop %s missing bivalent arm profile" % loop.get("loop_id"))
        if len(catalog.get("objective_foundational_loops") or []) < 15:
            failures.append("objective foundational loops below floor")
        for loop in catalog.get("objective_foundational_loops") or []:
            for key in ("upstream", "downstream", "channel", "sign", "strength", "lag", "lag_months", "saturation", "saturation_rule", "conservation", "conservation_gate", "resource_constraint", "procedure_constraint", "organization_constraint", "time_constraint", "evidence_grade", "review_month", "frontstage_visibility", "evidence_policy", "review_queue_policy", "frontstage_visibility_policy", "positive_arm", "negative_arm", "time_horizon_effects", "bivalent_condition_profile", "edge_arm_profile", "cycle_resolution_policy", "index_dependency_graph", "runtime_audit_refs", "test_scenarios"):
                if loop.get(key) in (None, "", []):
                    failures.append("objective loop %s missing %s" % (loop.get("loop_id"), key))
            if not _routing_profile_passed(loop):
                failures.append("objective loop %s routing profile incomplete" % loop.get("loop_id"))
            if not cls._admission_passed(loop):
                failures.append("objective loop %s invalid settlement admission profile" % loop.get("loop_id"))
            if not _backend_settlement_profile_passed(loop):
                failures.append("objective loop %s backend settlement participation profile incomplete" % loop.get("loop_id"))
            if not _reporting_channel_profile_passed(loop):
                failures.append("objective loop %s reporting channel profile incomplete" % loop.get("loop_id"))
            if not _dependency_graph_passed(loop):
                failures.append("objective loop %s dependency graph edge schema incomplete" % loop.get("loop_id"))
            if not loop.get("edge_arm_profile", {}).get("positive_arm") or not loop.get("edge_arm_profile", {}).get("negative_arm"):
                failures.append("objective loop %s missing bivalent arm profile" % loop.get("loop_id"))
            if loop.get("upstream") not in UNION_INDICES or loop.get("downstream") not in UNION_INDICES:
                failures.append("objective loop %s INDEX-FORMULA-ORPHAN" % loop.get("loop_id"))
            if loop.get("no_hardcoded_history") is not True:
                failures.append("objective loop %s missing no-hardcoded-history guard" % loop.get("loop_id"))
        if len(catalog.get("historical_pressure_sources") or []) < 5:
            failures.append("historical pressure sources below floor")
        for source in catalog.get("historical_pressure_sources") or []:
            pressure_id = source.get("pressure_id") or source.get("historical_pressure_source") or "unknown"
            for key in (
                "month_id",
                "historical_pressure_source",
                "pressure_category",
                "soviet_system_entry_points",
                "minimum_backend_fields_to_check",
                "may_generate_document_or_directive",
                "alternative_form_if_not_triggered",
                "evidence_grade",
                "quarter_node",
                "no_future_actor_knowledge",
                "no_hardcoded_history",
                "positive_arm",
                "negative_arm",
                "bivalent_response_profile",
                "cross_domain_edges",
                "index_dependency_graph",
                "runtime_audit_refs",
                "test_scenarios",
                "settlement_admission_profile",
                "backend_settlement_profile",
                "evidence_policy",
                "review_strategy",
                "review_queue_policy",
                "review_month",
                "frontstage_visibility_policy",
                "frontstage_visibility",
            ):
                if source.get(key) in (None, "", []):
                    failures.append("historical pressure %s missing %s" % (pressure_id, key))
            if source.get("no_future_actor_knowledge") is not True:
                failures.append("historical pressure %s future knowledge guard missing" % pressure_id)
            if source.get("no_hardcoded_history") is not True or source.get("mechanical_replay_forbidden") is not True:
                failures.append("historical pressure %s no-hardcoded-history guard missing" % pressure_id)
            if not cls._admission_passed(source):
                failures.append("historical pressure %s invalid settlement admission profile" % pressure_id)
            if not _backend_settlement_profile_passed(source):
                failures.append("historical pressure %s backend settlement participation profile incomplete" % pressure_id)
            if not _reporting_channel_profile_passed(source):
                failures.append("historical pressure %s reporting channel profile incomplete" % pressure_id)
            if not _routing_profile_passed(source):
                failures.append("historical pressure %s routing profile incomplete" % pressure_id)
            if len(source.get("test_scenarios") or []) < 6:
                failures.append("historical pressure %s test scenario floor failed" % pressure_id)
            if not source.get("alternative_form_if_not_triggered"):
                failures.append("historical pressure %s missing alternative form" % pressure_id)
            if not _historical_pressure_bivalent_response_passed(source):
                failures.append("historical pressure %s bivalent response profile failed" % pressure_id)
            if not _historical_pressure_cross_domain_edges_passed(source):
                failures.append("historical pressure %s cross-domain edge profile failed" % pressure_id)
        attribution = catalog.get("attribution_policy") or {}
        for key in (
            "policy_id",
            "west_attribution_gate",
            "internal_structural_cause_score_required",
            "nationalism_localism_westernizer_policy",
            "internet_context_policy",
            "imf_world_bank_policy",
            "china_reform_policy",
            "army_nationalization_policy",
            "positive_arm",
            "negative_arm",
            "runtime_audit_refs",
            "test_scenarios",
            "settlement_admission_profile",
            "backend_settlement_profile",
            "evidence_policy",
            "review_queue_policy",
            "frontstage_visibility_policy",
            "policy_digest",
        ):
            if attribution.get(key) in (None, "", []):
                failures.append("attribution policy missing %s" % key)
        if not _routing_profile_passed(attribution):
            failures.append("attribution policy routing profile incomplete")
        if attribution.get("internal_structural_cause_score_required") is not True:
            failures.append("attribution policy missing internal structural cause score gate")
        if not cls._admission_passed(attribution):
            failures.append("attribution policy invalid settlement admission profile")
        if not _backend_settlement_profile_passed(attribution):
            failures.append("attribution policy backend settlement participation profile incomplete")
        if len(attribution.get("positive_arm") or []) < 2 or len(attribution.get("negative_arm") or []) < 2:
            failures.append("attribution policy missing bivalent arms")
        if len(attribution.get("test_scenarios") or []) < 7:
            failures.append("attribution policy test scenario floor failed")
        llm_governance = catalog.get("llm_governance") or {}
        for key in (
            "profile_id",
            "allowed",
            "forbidden",
            "required_gate_chain",
            "positive_arm",
            "negative_arm",
            "runtime_audit_refs",
            "test_scenarios",
            "settlement_admission_profile",
            "backend_settlement_profile",
            "engine_flow_builder_owns",
            "evidence_policy",
            "review_queue_policy",
            "frontstage_visibility_policy",
            "policy_digest",
        ):
            if llm_governance.get(key) in (None, "", []):
                failures.append("llm governance missing %s" % key)
        if not _routing_profile_passed(llm_governance):
            failures.append("llm governance routing profile incomplete")
        if set(llm_governance.get("forbidden") or []) != FORBIDDEN_LLM_OUTPUTS:
            failures.append("llm forbidden registry incomplete")
        required_chain = [
            "LLMReasoningGateway",
            "ForbiddenFieldGuard",
            "StructuralStateFirewall",
            "LocalAdjudicator",
            "MechanismValidator",
            "IndicatorRegistryGate",
            "RuleRegistryGate",
            "EngineFlowBuilder",
            "RuntimeAuditPacket",
        ]
        if llm_governance.get("required_gate_chain") != required_chain:
            failures.append("llm governance required gate chain incomplete")
        if set(llm_governance.get("engine_flow_builder_owns") or []) != {"numeric_flows", "index_delta_record"}:
            failures.append("llm governance EngineFlowBuilder ownership incomplete")
        if llm_governance.get("llm_numeric_flow_forbidden") is not True:
            failures.append("llm governance numeric flow guard missing")
        if not cls._admission_passed(llm_governance):
            failures.append("llm governance invalid settlement admission profile")
        if not _backend_settlement_profile_passed(llm_governance):
            failures.append("llm governance backend settlement participation profile incomplete")
        if len(llm_governance.get("positive_arm") or []) < 2 or len(llm_governance.get("negative_arm") or []) < 2:
            failures.append("llm governance missing bivalent arms")
        if len(llm_governance.get("test_scenarios") or []) < 7:
            failures.append("llm governance test scenario floor failed")
        return {
            "validator": "MechanismValidator",
            "passed": not failures,
            "failures": failures,
            "mechanism_count": len(mechanisms),
            "primary_domain_count": len(PRIMARY_REQUIRED_DOMAINS),
            "supplemental_group_count": len(SUPPLEMENTAL_MECHANISM_GROUPS),
            "common_loop_count": len(catalog.get("common_cross_domain_loops") or []),
            "historical_pressure_count": len(catalog.get("historical_pressure_sources") or []),
            "catalog_digest": catalog.get("catalog_digest"),
        }


def validate_mechanism_extension_catalog(catalog=None):
    return MechanismValidator.validate(catalog)


def _constraint_profile_passed(row):
    return (
        ConservationGate.evaluate(row).get("passed") is True
        and SaturationRuleEvaluator.evaluate(row).get("passed") is True
        and LagProfileEvaluator.evaluate(row).get("passed") is True
        and bool((row.get("review_strategy") or {}).get("review_month"))
    )


def _four_constraint_fields_passed(row):
    return all(
        row.get(key) not in (None, "", [])
        for key in ("resource_constraint", "procedure_constraint", "organization_constraint", "time_constraint")
    )


def _semantic_governance_profile_passed(row):
    profile = (row or {}).get("semantic_governance_profile") or {}
    constraints = profile.get("constraints") or {}
    return (
        profile.get("profile_kind") == "SemanticGovernanceProfile"
        and profile.get("schema_version") == "semantic-governance-v1"
        and profile.get("natural_language_primary") is True
        and profile.get("keyword_hints_secondary") is True
        and profile.get("natural_language_reading") not in (None, "", [])
        and profile.get("lead_organ") not in (None, "", [])
        and 1 <= len(profile.get("carrying_organs") or []) <= 3
        and profile.get("review_organ") not in (None, "", [])
        and profile.get("duty_boundary") not in (None, "", [])
        and len(profile.get("document_flow") or []) >= 6
        and bool(profile.get("positive_arm"))
        and bool(profile.get("negative_arm"))
        and all(constraints.get(key) for key in ("resource", "procedure", "organization", "time"))
        and profile.get("llm_numeric_flow_forbidden") is True
        and profile.get("exact_numeric_flow_allowed") is False
        and bool((profile.get("runtime_audit_refs") or {}).get("runtime_audit_packet"))
        and _reporting_channel_profile_passed(profile)
    )


def _reporting_channel_profile_passed(row):
    profile = (row or {}).get("reporting_channel_profile") or {}
    fixed = profile.get("fixed_information_report") or {}
    special = profile.get("special_report_to_general_secretary") or {}
    compression = profile.get("central_body_compression_policy") or {}
    republic_card = profile.get("union_republic_card") or {}
    department_card = profile.get("responsible_department_card") or {}
    republic_report = republic_card.get("monthly_comprehensive_report") or {}
    republic_filter = republic_report.get("information_filter_mechanism") or {}
    republic_distortion = republic_report.get("reporting_distortion_mechanism") or {}
    republic_budget = republic_report.get("section_budget") or {}
    department_report = department_card.get("monthly_execution_report") or {}
    department_filter = department_report.get("information_filter_mechanism") or {}
    department_distortion = department_report.get("implementation_distortion_mechanism") or {}
    department_budget = department_report.get("section_budget") or {}
    central_thresholds = compression.get("central_report_inclusion_thresholds") or []
    republic_applies = republic_card.get("applies_when") or []
    department_applies = department_card.get("applies_when") or []
    channels = profile.get("minimum_report_channels") or []
    runtime_refs = profile.get("runtime_audit_refs") or {}
    return (
        profile.get("profile_kind") == "MechanismReportingChannel"
        and profile.get("schema_version") == "mechanism-reporting-channel-v1"
        and profile.get("fixed_information_report_required") is True
        and profile.get("special_report_to_general_secretary_allowed") is True
        and "fixed_information_report" in channels
        and "department_or_republic_special_report_to_general_secretary" in channels
        and "union_republic_card" in channels
        and "responsible_department_card" in channels
        and "index_delta_record" in str(profile.get("routing_rule") or "")
        and "numeric_flows" in str(profile.get("routing_rule") or "")
        and "union_republic_card" in str(profile.get("body_routing_rule") or "")
        and compression.get("profile_kind") == "CentralBodyCompressionPolicy"
        and compression.get("schema_version") == "central-body-compression-v1"
        and compression.get("central_body_mode") == "compact_summary_only"
        and (compression.get("central_body_budget") or {}).get("raw_local_case_list_forbidden") is True
        and len(central_thresholds) >= 5
        and republic_card.get("route") == "union_republic_card"
        and republic_card.get("cadence") == "regular_republic_card_update"
        and republic_card.get("clickthrough_route") == "union_republic_detail_page"
        and republic_report.get("document_kind") == "union_republic_monthly_comprehensive_report"
        and republic_report.get("presentation_form") == "information_bulletin"
        and republic_report.get("qualitative_only") is True
        and republic_report.get("numeric_data_forbidden") is True
        and republic_report.get("raw_table_forbidden") is True
        and "information_filter_note" in (republic_report.get("must_include") or [])
        and "reporting_distortion_review" in (republic_report.get("must_include") or [])
        and republic_budget.get("max_sections", 99) <= 5
        and republic_budget.get("max_bullets_per_section", 99) <= 3
        and republic_filter.get("required") is True
        and len(republic_filter.get("filter_layers") or []) >= 4
        and "runtime_audit_packet_ref" in (republic_filter.get("must_preserve_refs") or [])
        and republic_distortion.get("required") is True
        and republic_distortion.get("linked_state") == "reporting_distortion_state"
        and republic_distortion.get("review_gate") == "ReportingDistortionReviewGate"
        and "obviously_not_central_managed" in republic_applies
        and "routine_local_execution_detail" in republic_applies
        and "indicator_delta_ref" in (republic_card.get("must_keep") or [])
        and "information_filter_ref" in (republic_card.get("must_keep") or [])
        and "reporting_distortion_ref" in (republic_card.get("must_keep") or [])
        and department_card.get("route") == "responsible_department_card"
        and department_card.get("cadence") == "regular_department_card_update"
        and department_card.get("clickthrough_route") == "responsible_department_detail_page"
        and department_report.get("document_kind") == "responsible_department_monthly_execution_report"
        and department_report.get("presentation_form") == "department_information_bulletin"
        and department_report.get("qualitative_only") is True
        and department_report.get("numeric_data_forbidden") is True
        and department_report.get("raw_table_forbidden") is True
        and "ministerial_filter_note" in (department_report.get("must_include") or [])
        and "implementation_distortion_review" in (department_report.get("must_include") or [])
        and "cross_domain_edge_ref" in (department_report.get("must_include") or [])
        and department_budget.get("max_sections", 99) <= 5
        and department_budget.get("max_bullets_per_section", 99) <= 3
        and department_filter.get("required") is True
        and len(department_filter.get("filter_layers") or []) >= 4
        and "runtime_audit_packet_ref" in (department_filter.get("must_preserve_refs") or [])
        and department_distortion.get("required") is True
        and department_distortion.get("linked_state") == "department_reporting_distortion_state"
        and department_distortion.get("review_gate") == "DepartmentReportDistortionReviewGate"
        and "ministerial_technical_detail" in department_applies
        and "routine_department_execution" in department_applies
        and "sector_office_or_enterprise_granularity" in department_applies
        and "indicator_delta_ref" in (department_card.get("must_keep") or [])
        and "information_filter_ref" in (department_card.get("must_keep") or [])
        and "implementation_distortion_ref" in (department_card.get("must_keep") or [])
        and fixed.get("recipient") == "总书记"
        and fixed.get("body_mode") == "compact_summary_only"
        and (fixed.get("body_budget") or {}).get("max_detail_bullets_per_subject", 0) <= 3
        and fixed.get("local_detail_destination") == "union_republic_card_or_responsible_department_card"
        and len(fixed.get("include_only_if") or []) >= 5
        and len(fixed.get("content_requirements") or []) >= 6
        and bool(special.get("sender_options"))
        and special.get("body_mode") == "compact_threshold_report"
        and special.get("local_detail_destination") == "union_republic_card_or_responsible_department_card"
        and len(special.get("trigger_conditions") or []) >= 4
        and "RuntimeAuditPacket" in (special.get("must_reference") or [])
        and runtime_refs.get("runtime_audit_packet") is True
        and runtime_refs.get("reporting_channel_gate") is True
        and profile.get("frontstage_visibility") == "summary_only"
    )


def _dependency_graph_passed(row):
    return IndexDependencyGraphBuilder.validate((row or {}).get("index_dependency_graph")).get("passed") is True


def _backend_settlement_profile_passed(row):
    profile = (row or {}).get("backend_settlement_profile") or {}
    artifacts = profile.get("required_backend_artifacts") or []
    interlocks = profile.get("required_interlocks") or []
    runtime_refs = profile.get("runtime_audit_refs") or {}
    report_channels = profile.get("report_route_channels") or []
    return (
        profile.get("profile_kind") == "BackendSettlementParticipationProfile"
        and profile.get("schema_version") == "backend-settlement-participation-v1"
        and profile.get("participates_in_backend_settlement") is True
        and profile.get("narrative_only_forbidden") is True
        and profile.get("deterministic_settlement_owner") == "local_engine_flow_builder"
        and {"numeric_flows", "index_delta_record", "hard_state_candidate", "committed_state", "report_route_record"}.issubset(set(artifacts))
        and {"index_dependency_graph", "MechanismReportingChannel", "ConservationGate", "RuntimeAuditPacket", "BLevelReplay"}.issubset(set(interlocks))
        and profile.get("formal_settlement_requires") == list(SETTLEMENT_GATE_CHAIN)
        and profile.get("llm_numeric_flow_forbidden") is True
        and profile.get("mechanism_gap_route") == "mechanism_gap_ledger"
        and profile.get("pending_fact_route") == "pending_fact_ledger"
        and profile.get("report_route_required_for_committed_delta") is True
        and profile.get("report_route_profile_kind") == "MechanismReportingChannel"
        and "fixed_information_report" in report_channels
        and "department_or_republic_special_report_to_general_secretary" in report_channels
        and "numeric_flow" in str(profile.get("report_route_rule") or "")
        and "index_delta" in str(profile.get("report_route_rule") or "")
        and runtime_refs.get("runtime_audit_packet") is True
        and runtime_refs.get("backend_settlement_gate") is True
        and runtime_refs.get("reporting_channel_gate") is True
        and profile.get("frontstage_visibility") == "digest_counts_only"
        and _reporting_channel_profile_passed(row)
    )


def _frontstage_visibility_policy(row):
    row = row or {}
    explicit = row.get("frontstage_visibility_policy")
    if isinstance(explicit, dict):
        return explicit
    inline = row.get("frontstage_visibility")
    if isinstance(inline, dict):
        return inline
    return {}


def _routing_profile_passed(row):
    row = row or {}
    evidence_policy = row.get("evidence_policy") or {}
    review_policy = row.get("review_queue_policy") or {}
    visibility_policy = _frontstage_visibility_policy(row)
    return (
        evidence_policy.get("router") == "EvidenceGradeRouter"
        and evidence_policy.get("effect_admission_ceiling") not in (None, "", [])
        and evidence_policy.get("missing_evidence_route") == "pending_fact_ledger"
        and review_policy.get("router") == "ReviewQueueRouter"
        and review_policy.get("cadence") in {"next_month", "next_month_and_quarter"}
        and review_policy.get("missing_formula_route") == "mechanism_gap_ledger"
        and visibility_policy.get("router") == "FrontstageVisibilityRouter"
        and visibility_policy.get("frontstage_visibility") == "summary_only"
        and "raw JSON" in (visibility_policy.get("forbidden") or [])
        and "numeric_flows" in (visibility_policy.get("forbidden") or [])
    )


def _historical_pressure_bivalent_response_passed(source):
    profile = (source or {}).get("bivalent_response_profile") or {}
    return (
        profile.get("profile_kind") == "HistoricalPressureBivalentResponseProfile"
        and profile.get("schema_version") == "historical-pressure-bivalent-v1"
        and bool((source or {}).get("positive_arm"))
        and bool((source or {}).get("negative_arm"))
        and bool(profile.get("positive_arm"))
        and bool(profile.get("negative_arm"))
        and "不得只有损失" in str(profile.get("no_single_loss_policy") or "")
        and profile.get("frontstage_visibility") == "summary_only"
        and all(
            profile.get(key)
            for key in (
                "resource_constraint",
                "procedure_constraint",
                "organization_constraint",
                "time_constraint",
                "alternative_form_link",
                "no_mechanical_replay_policy",
                "admission_policy",
                "review_month",
            )
        )
        and (source or {}).get("no_future_actor_knowledge") is True
        and (source or {}).get("no_hardcoded_history") is True
        and (source or {}).get("mechanical_replay_forbidden") is True
    )


def _historical_pressure_cross_domain_edges_passed(source):
    edges = (source or {}).get("cross_domain_edges") or []
    if len(edges) < 2 or not _dependency_graph_passed(source):
        return False
    for edge in edges:
        if edge.get("source_index") not in UNION_INDICES or edge.get("target_index") not in UNION_INDICES:
            return False
        if not MechanismValidator._admission_passed(edge):
            return False
        if not _reporting_channel_profile_passed(edge):
            return False
        if not (edge.get("edge_arm_profile", {}).get("positive_arm") and edge.get("edge_arm_profile", {}).get("negative_arm")):
            return False
        for key in ("resource_constraint", "procedure_constraint", "organization_constraint", "time_constraint"):
            if edge.get(key) in (None, "", []):
                return False
    return True


def mechanism_extension_runtime_summary(catalog=None):
    catalog = catalog or build_mechanism_extension_catalog()
    validation = validate_mechanism_extension_catalog(catalog)
    mechanisms = catalog.get("mechanism_specs") or []
    domain_profiles = catalog.get("domain_deepening_profiles") or []
    sub_profiles = catalog.get("sub_mechanism_profiles") or []
    historical_sources = catalog.get("historical_pressure_sources") or []
    attribution = catalog.get("attribution_policy") or {}
    llm_governance = catalog.get("llm_governance") or {}
    common_loops = catalog.get("common_cross_domain_loops") or []
    objective_loops = catalog.get("objective_foundational_loops") or []
    ledger_route_subjects = (
        mechanisms
        + domain_profiles
        + sub_profiles
        + common_loops
        + objective_loops
        + historical_sources
        + [row for row in (attribution, llm_governance) if row]
    )
    source_rows = catalog.get("local_source_material_registry") or []
    scenario_count = sum(len(row.get("test_scenarios") or []) for row in mechanisms)
    mechanism_ids = [row.get("mechanism_id") for row in mechanisms if row.get("mechanism_id")]
    b_replay_sample_ids = [
        (row.get("b_replay_hook") or {}).get("sample_id")
        for row in mechanisms
        if (row.get("b_replay_hook") or {}).get("sample_id")
    ]
    status_counts = {}
    for row in mechanisms:
        status = row.get("status") or "missing"
        status_counts[status] = status_counts.get(status, 0) + 1
    summary = {
        "catalog_id": catalog.get("catalog_id"),
        "catalog_digest": catalog.get("catalog_digest"),
        "phase_count": len(catalog.get("phases") or []),
        "phase_state_count": len(catalog.get("phase_state") or {}),
        "existing_domain_matrix_count": len(catalog.get("existing_domain_matrix") or []),
        "existing_mechanism_matrix_count": len(catalog.get("existing_mechanism_matrix") or []),
        "duplicate_mechanism_count": len(catalog.get("duplicate_mechanism_matrix") or []),
        "orphan_formula_count": len(catalog.get("orphan_formula_matrix") or []),
        "unregistered_indicator_count": len(catalog.get("unregistered_indicator_matrix") or []),
        "underdeveloped_positive_arm_count": len(catalog.get("underdeveloped_positive_arm_matrix") or []),
        "underdeveloped_negative_arm_count": len(catalog.get("underdeveloped_negative_arm_matrix") or []),
        "missing_cross_domain_edge_count": len(catalog.get("missing_cross_domain_edge_matrix") or []),
        "mechanism_ids": mechanism_ids,
        "mechanism_id_digest": stable_digest(mechanism_ids, 24),
        "validation_passed": validation.get("passed"),
        "validation_failure_count": len(validation.get("failures") or []),
        "primary_domain_count": len(catalog.get("primary_required_domains") or []),
        "primary_domain_covered_count": len([row for row in catalog.get("existing_domain_matrix") or [] if row.get("coverage_status") == "covered"]),
        "missing_domain_count": len(catalog.get("missing_domain_matrix") or []),
        "domain_deepening_profile_count": len(domain_profiles),
        "domain_deepening_profile_digest": stable_digest(
            [row.get("profile_id") for row in domain_profiles],
            24,
        ),
        "missing_domain_deepening_profile_count": len(catalog.get("missing_domain_deepening_profile_matrix") or []),
        "domain_profile_min_edge_count": min([len(row.get("cross_domain_edges") or []) for row in domain_profiles] or [0]),
        "domain_profile_min_foundational_link_count": min(
            [len(row.get("linked_foundational_loop_ids") or []) for row in domain_profiles] or [0]
        ),
        "sub_mechanism_profile_count": len(sub_profiles),
        "expected_sub_mechanism_key_count": len({key for _group_id, _title, keys in SUPPLEMENTAL_MECHANISM_GROUPS for key in keys}),
        "missing_sub_mechanism_profile_count": len(catalog.get("missing_sub_mechanism_profile_matrix") or []),
        "sub_profile_min_edge_count": min([len(row.get("cross_domain_edges") or []) for row in sub_profiles] or [0]),
        "sub_profile_min_foundational_link_count": min(
            [len(row.get("linked_foundational_loop_ids") or []) for row in sub_profiles] or [0]
        ),
        "supplemental_group_count": len(catalog.get("supplemental_mechanism_group_matrix") or []),
        "supplemental_group_covered_count": len([row for row in catalog.get("supplemental_mechanism_group_matrix") or [] if row.get("coverage_status") == "covered"]),
        "missing_supplemental_group_count": len(catalog.get("missing_supplemental_mechanism_matrix") or []),
        "mechanism_count": len(mechanisms),
        "local_source_material_count": len(source_rows),
        "local_source_material_available_count": len([row for row in source_rows if row.get("exists") is True]),
        "source_material_registry_digest": stable_digest(
            [{"source_id": row.get("source_id"), "path": row.get("path"), "exists": row.get("exists")} for row in source_rows],
            24,
        ),
        "mechanism_source_ref_min_count": min([len(row.get("source_material_refs") or []) for row in mechanisms] or [0]),
        "domain_profile_source_ref_min_count": min([len(row.get("source_material_refs") or []) for row in domain_profiles] or [0]),
        "sub_profile_source_ref_min_count": min([len(row.get("source_material_refs") or []) for row in sub_profiles] or [0]),
        "mechanism_semantic_governance_profile_count": len([row for row in mechanisms if _semantic_governance_profile_passed(row)]),
        "domain_profile_semantic_governance_profile_count": len([row for row in domain_profiles if _semantic_governance_profile_passed(row)]),
        "sub_profile_semantic_governance_profile_count": len([row for row in sub_profiles if _semantic_governance_profile_passed(row)]),
        "mechanism_reporting_channel_profile_count": len([row for row in mechanisms if _reporting_channel_profile_passed(row)]),
        "domain_profile_reporting_channel_profile_count": len([row for row in domain_profiles if _reporting_channel_profile_passed(row)]),
        "sub_profile_reporting_channel_profile_count": len([row for row in sub_profiles if _reporting_channel_profile_passed(row)]),
        "common_loop_reporting_channel_profile_count": len([row for row in common_loops if _reporting_channel_profile_passed(row)]),
        "objective_loop_reporting_channel_profile_count": len([row for row in objective_loops if _reporting_channel_profile_passed(row)]),
        "historical_pressure_reporting_channel_profile_count": len([row for row in historical_sources if _reporting_channel_profile_passed(row)]),
        "central_body_compression_policy_count": len(
            [
                row
                for row in mechanisms + domain_profiles + sub_profiles + common_loops + objective_loops + historical_sources
                if ((row.get("reporting_channel_profile") or {}).get("central_body_compression_policy") or {}).get("profile_kind") == "CentralBodyCompressionPolicy"
            ]
        ),
        "republic_card_route_policy_count": len(
            [
                row
                for row in mechanisms + domain_profiles + sub_profiles + common_loops + objective_loops + historical_sources
                if ((row.get("reporting_channel_profile") or {}).get("union_republic_card") or {}).get("route") == "union_republic_card"
            ]
        ),
        "department_card_route_policy_count": len(
            [
                row
                for row in mechanisms + domain_profiles + sub_profiles + common_loops + objective_loops + historical_sources
                if ((row.get("reporting_channel_profile") or {}).get("responsible_department_card") or {}).get("route") == "responsible_department_card"
            ]
        ),
        "department_monthly_execution_report_policy_count": len(
            [
                row
                for row in mechanisms + domain_profiles + sub_profiles + common_loops + objective_loops + historical_sources
                if (
                    (((row.get("reporting_channel_profile") or {}).get("responsible_department_card") or {}).get("monthly_execution_report") or {}).get("document_kind")
                    == "responsible_department_monthly_execution_report"
                )
            ]
        ),
        "mechanism_backend_settlement_profile_count": len([row for row in mechanisms if _backend_settlement_profile_passed(row)]),
        "domain_profile_backend_settlement_profile_count": len([row for row in domain_profiles if _backend_settlement_profile_passed(row)]),
        "sub_profile_backend_settlement_profile_count": len([row for row in sub_profiles if _backend_settlement_profile_passed(row)]),
        "common_loop_backend_settlement_profile_count": len([row for row in common_loops if _backend_settlement_profile_passed(row)]),
        "objective_loop_backend_settlement_profile_count": len([row for row in objective_loops if _backend_settlement_profile_passed(row)]),
        "historical_pressure_backend_settlement_profile_count": len([row for row in historical_sources if _backend_settlement_profile_passed(row)]),
        "attribution_policy_backend_settlement_profile_count": 1 if _backend_settlement_profile_passed(attribution) else 0,
        "llm_governance_backend_settlement_profile_count": 1 if _backend_settlement_profile_passed(llm_governance) else 0,
        "semantic_governance_profile_digest": stable_digest(
            {
                "mechanisms": [
                    {
                        "id": row.get("mechanism_id"),
                        "lead": (row.get("semantic_governance_profile") or {}).get("lead_organ"),
                        "carrying_count": len((row.get("semantic_governance_profile") or {}).get("carrying_organs") or []),
                    }
                    for row in mechanisms
                ],
                "domain_count": len(domain_profiles),
                "sub_profile_count": len(sub_profiles),
            },
            24,
        ),
        "mechanism_routing_profile_count": len([row for row in mechanisms if _routing_profile_passed(row)]),
        "domain_profile_routing_profile_count": len([row for row in domain_profiles if _routing_profile_passed(row)]),
        "sub_profile_routing_profile_count": len([row for row in sub_profiles if _routing_profile_passed(row)]),
        "ledger_route_subject_count": len(ledger_route_subjects),
        "mechanism_gap_ledger_route_count": len(
            [
                row
                for row in ledger_route_subjects
                if (row.get("review_queue_policy") or {}).get("missing_formula_route") == "mechanism_gap_ledger"
            ]
        ),
        "pending_fact_ledger_route_count": len(
            [
                row
                for row in ledger_route_subjects
                if (row.get("evidence_policy") or {}).get("missing_evidence_route") == "pending_fact_ledger"
            ]
        ),
        "mechanism_gap_test_scenario_count": sum(
            1
            for row in ledger_route_subjects
            for scenario in row.get("test_scenarios") or []
            if scenario.get("expected_ledger") == "mechanism_gap_ledger"
            or scenario.get("expected_admission") == "pending_fact_or_mechanism_gap"
        ),
        "pending_fact_test_scenario_count": sum(
            1
            for row in ledger_route_subjects
            for scenario in row.get("test_scenarios") or []
            if scenario.get("expected_ledger") == "pending_fact_ledger"
            or scenario.get("expected_admission") == "pending_fact_or_mechanism_gap"
        ),
        "mechanism_settlement_admission_count": len([row for row in mechanisms if MechanismValidator._admission_passed(row)]),
        "domain_profile_settlement_admission_count": len([row for row in domain_profiles if MechanismValidator._admission_passed(row)]),
        "sub_profile_settlement_admission_count": len([row for row in sub_profiles if MechanismValidator._admission_passed(row)]),
        "mechanism_edge_settlement_admission_min_count": min(
            [
                len([edge for edge in row.get("cross_domain_edges") or [] if MechanismValidator._admission_passed(edge)])
                for row in mechanisms
            ]
            or [0]
        ),
        "mechanism_edge_arm_profile_min_count": min(
            [
                len([edge for edge in row.get("cross_domain_edges") or [] if edge.get("edge_arm_profile", {}).get("positive_arm") and edge.get("edge_arm_profile", {}).get("negative_arm")])
                for row in mechanisms
            ]
            or [0]
        ),
        "mechanism_edge_reporting_channel_profile_min_count": min(
            [
                len([edge for edge in row.get("cross_domain_edges") or [] if _reporting_channel_profile_passed(edge)])
                for row in mechanisms
            ]
            or [0]
        ),
        "mechanism_edge_backend_settlement_profile_min_count": min(
            [
                len([edge for edge in row.get("cross_domain_edges") or [] if _backend_settlement_profile_passed(edge)])
                for row in mechanisms
            ]
            or [0]
        ),
        "domain_profile_edge_settlement_admission_min_count": min(
            [
                len([edge for edge in row.get("cross_domain_edges") or [] if MechanismValidator._admission_passed(edge)])
                for row in domain_profiles
            ]
            or [0]
        ),
        "domain_profile_edge_arm_profile_min_count": min(
            [
                len([edge for edge in row.get("cross_domain_edges") or [] if edge.get("edge_arm_profile", {}).get("positive_arm") and edge.get("edge_arm_profile", {}).get("negative_arm")])
                for row in domain_profiles
            ]
            or [0]
        ),
        "domain_profile_edge_reporting_channel_profile_min_count": min(
            [
                len([edge for edge in row.get("cross_domain_edges") or [] if _reporting_channel_profile_passed(edge)])
                for row in domain_profiles
            ]
            or [0]
        ),
        "domain_profile_edge_backend_settlement_profile_min_count": min(
            [
                len([edge for edge in row.get("cross_domain_edges") or [] if _backend_settlement_profile_passed(edge)])
                for row in domain_profiles
            ]
            or [0]
        ),
        "sub_profile_edge_settlement_admission_min_count": min(
            [
                len([edge for edge in row.get("cross_domain_edges") or [] if MechanismValidator._admission_passed(edge)])
                for row in sub_profiles
            ]
            or [0]
        ),
        "sub_profile_edge_arm_profile_min_count": min(
            [
                len([edge for edge in row.get("cross_domain_edges") or [] if edge.get("edge_arm_profile", {}).get("positive_arm") and edge.get("edge_arm_profile", {}).get("negative_arm")])
                for row in sub_profiles
            ]
            or [0]
        ),
        "sub_profile_edge_reporting_channel_profile_min_count": min(
            [
                len([edge for edge in row.get("cross_domain_edges") or [] if _reporting_channel_profile_passed(edge)])
                for row in sub_profiles
            ]
            or [0]
        ),
        "sub_profile_edge_backend_settlement_profile_min_count": min(
            [
                len([edge for edge in row.get("cross_domain_edges") or [] if _backend_settlement_profile_passed(edge)])
                for row in sub_profiles
            ]
            or [0]
        ),
        "mechanism_time_reversal_count": len(
            [row for row in mechanisms if row.get("time_horizon_effects", {}).get("reversal_allowed") is True]
        ),
        "mechanism_bivalent_condition_count": len(
            [
                row
                for row in mechanisms
                if row.get("bivalent_condition_profile", {}).get("positive_conditions")
                and row.get("bivalent_condition_profile", {}).get("negative_conditions")
            ]
        ),
        "mechanism_cycle_resolution_count": len(
            [row for row in mechanisms if row.get("cycle_resolution_policy", {}).get("order") == list(CYCLE_RESOLUTION_ORDER)]
        ),
        "mechanism_constraint_profile_count": len([row for row in mechanisms if _constraint_profile_passed(row)]),
        "mechanism_four_constraint_field_count": len([row for row in mechanisms if _four_constraint_fields_passed(row)]),
        "mechanism_dependency_graph_count": len([row for row in mechanisms if row.get("index_dependency_graph")]),
        "mechanism_dependency_graph_schema_count": len([row for row in mechanisms if _dependency_graph_passed(row)]),
        "status_counts": status_counts,
        "approved_or_auto_validated_count": status_counts.get("approved", 0) + status_counts.get("auto_validated", 0),
        "pending_or_provisional_count": status_counts.get("draft", 0) + status_counts.get("safe_draft", 0),
        "common_loop_count": len(common_loops),
        "common_loop_bivalent_arm_count": len(
            [
                row
                for row in common_loops
                if row.get("positive_arm")
                and row.get("negative_arm")
                and row.get("edge_arm_profile", {}).get("positive_arm")
                and row.get("edge_arm_profile", {}).get("negative_arm")
            ]
        ),
        "common_loop_runtime_ref_count": len([row for row in common_loops if row.get("runtime_audit_refs")]),
        "common_loop_test_scenario_count": sum(len(row.get("test_scenarios") or []) for row in common_loops),
        "common_loop_dependency_graph_count": len([row for row in common_loops if row.get("index_dependency_graph")]),
        "common_loop_dependency_graph_schema_count": len([row for row in common_loops if _dependency_graph_passed(row)]),
        "common_loop_routing_profile_count": len([row for row in common_loops if _routing_profile_passed(row)]),
        "objective_foundational_loop_count": len(objective_loops),
        "objective_loop_edge_arm_profile_count": len(
            [
                row
                for row in objective_loops
                if row.get("edge_arm_profile", {}).get("positive_arm")
                and row.get("edge_arm_profile", {}).get("negative_arm")
            ]
        ),
        "objective_loop_runtime_ref_count": len([row for row in objective_loops if row.get("runtime_audit_refs")]),
        "objective_loop_test_scenario_count": sum(len(row.get("test_scenarios") or []) for row in objective_loops),
        "objective_loop_dependency_graph_count": len([row for row in objective_loops if row.get("index_dependency_graph")]),
        "objective_loop_dependency_graph_schema_count": len([row for row in objective_loops if _dependency_graph_passed(row)]),
        "objective_loop_routing_profile_count": len([row for row in objective_loops if _routing_profile_passed(row)]),
        "objective_foundational_loop_digest": stable_digest(
            [row.get("loop_id") for row in objective_loops],
            24,
        ),
        "mechanism_foundational_link_min_count": min(
            [len(row.get("linked_foundational_loop_ids") or []) for row in mechanisms] or [0]
        ),
        "historical_pressure_count": len(historical_sources),
        "historical_pressure_runtime_ref_count": len([row for row in historical_sources if row.get("runtime_audit_refs")]),
        "historical_pressure_test_scenario_count": sum(len(row.get("test_scenarios") or []) for row in historical_sources),
        "historical_pressure_no_hardcoded_history_count": len(
            [
                row
                for row in historical_sources
                if row.get("no_hardcoded_history") is True
                and row.get("mechanical_replay_forbidden") is True
                and row.get("no_future_actor_knowledge") is True
            ]
        ),
        "historical_pressure_alternative_form_count": len(
            [row for row in historical_sources if row.get("alternative_form_if_not_triggered")]
        ),
        "historical_pressure_settlement_admission_count": len(
            [row for row in historical_sources if MechanismValidator._admission_passed(row)]
        ),
        "historical_pressure_routing_profile_count": len(
            [row for row in historical_sources if _routing_profile_passed(row)]
        ),
        "historical_pressure_bivalent_response_count": len(
            [row for row in historical_sources if _historical_pressure_bivalent_response_passed(row)]
        ),
        "historical_pressure_min_edge_count": min(
            [len(row.get("cross_domain_edges") or []) for row in historical_sources] or [0]
        ),
        "historical_pressure_edge_arm_profile_min_count": min(
            [
                len(
                    [
                        edge
                        for edge in row.get("cross_domain_edges") or []
                        if edge.get("edge_arm_profile", {}).get("positive_arm")
                        and edge.get("edge_arm_profile", {}).get("negative_arm")
                    ]
                )
                for row in historical_sources
            ]
            or [0]
        ),
        "historical_pressure_edge_settlement_admission_min_count": min(
            [
                len([edge for edge in row.get("cross_domain_edges") or [] if MechanismValidator._admission_passed(edge)])
                for row in historical_sources
            ]
            or [0]
        ),
        "historical_pressure_edge_reporting_channel_profile_min_count": min(
            [
                len([edge for edge in row.get("cross_domain_edges") or [] if _reporting_channel_profile_passed(edge)])
                for row in historical_sources
            ]
            or [0]
        ),
        "historical_pressure_edge_backend_settlement_profile_min_count": min(
            [
                len([edge for edge in row.get("cross_domain_edges") or [] if _backend_settlement_profile_passed(edge)])
                for row in historical_sources
            ]
            or [0]
        ),
        "historical_pressure_dependency_graph_schema_count": len(
            [row for row in historical_sources if _dependency_graph_passed(row)]
        ),
        "historical_pressure_cross_domain_edge_count": len(
            [row for row in historical_sources if _historical_pressure_cross_domain_edges_passed(row)]
        ),
        "historical_pressure_entry_point_min_count": min(
            [len(row.get("soviet_system_entry_points") or []) for row in historical_sources] or [0]
        ),
        "historical_pressure_backend_field_min_count": min(
            [len(row.get("minimum_backend_fields_to_check") or []) for row in historical_sources] or [0]
        ),
        "historical_pressure_digest": stable_digest(
            [
                {
                    "pressure_id": row.get("pressure_id"),
                    "month_id": row.get("month_id"),
                    "quarter_node": row.get("quarter_node"),
                    "evidence_grade": row.get("evidence_grade"),
                    "bivalent_profile": (row.get("bivalent_response_profile") or {}).get("profile_id"),
                    "edge_count": len(row.get("cross_domain_edges") or []),
                }
                for row in historical_sources
            ],
            24,
        ),
        "attribution_policy_gate_count": len(
            [
                key
                for key in (
                    "west_attribution_gate",
                    "internal_structural_cause_score_required",
                    "nationalism_localism_westernizer_policy",
                    "internet_context_policy",
                    "imf_world_bank_policy",
                    "china_reform_policy",
                    "army_nationalization_policy",
                )
                if attribution.get(key) not in (None, "", [])
            ]
        ),
        "attribution_policy_bivalent_arm_count": 1
        if attribution.get("positive_arm") and attribution.get("negative_arm")
        else 0,
        "attribution_policy_runtime_ref_count": 1 if attribution.get("runtime_audit_refs") else 0,
        "attribution_policy_test_scenario_count": len(attribution.get("test_scenarios") or []),
        "attribution_policy_settlement_admission_count": 1
        if MechanismValidator._admission_passed(attribution)
        else 0,
        "attribution_policy_routing_profile_count": 1 if _routing_profile_passed(attribution) else 0,
        "attribution_policy_digest": attribution.get("policy_digest") or stable_digest(attribution, 24),
        "llm_governance_allowed_count": len(llm_governance.get("allowed") or []),
        "llm_governance_forbidden_count": len(llm_governance.get("forbidden") or []),
        "llm_governance_required_gate_count": len(llm_governance.get("required_gate_chain") or []),
        "llm_governance_forbidden_registry_complete": set(llm_governance.get("forbidden") or []) == FORBIDDEN_LLM_OUTPUTS,
        "llm_governance_engine_owner_count": len(llm_governance.get("engine_flow_builder_owns") or []),
        "llm_governance_bivalent_arm_count": 1
        if llm_governance.get("positive_arm") and llm_governance.get("negative_arm")
        else 0,
        "llm_governance_runtime_ref_count": 1 if llm_governance.get("runtime_audit_refs") else 0,
        "llm_governance_test_scenario_count": len(llm_governance.get("test_scenarios") or []),
        "llm_governance_settlement_admission_count": 1
        if MechanismValidator._admission_passed(llm_governance)
        else 0,
        "llm_governance_routing_profile_count": 1 if _routing_profile_passed(llm_governance) else 0,
        "llm_governance_digest": llm_governance.get("policy_digest") or stable_digest(llm_governance, 24),
        "test_scenario_count": scenario_count,
        "domain_profile_test_scenario_count": sum(len(row.get("test_scenarios") or []) for row in domain_profiles),
        "sub_profile_test_scenario_count": sum(len(row.get("test_scenarios") or []) for row in sub_profiles),
        "domain_profile_time_reversal_count": len(
            [row for row in domain_profiles if row.get("time_horizon_effects", {}).get("reversal_allowed") is True]
        ),
        "domain_profile_bivalent_condition_count": len(
            [
                row
                for row in domain_profiles
                if row.get("bivalent_condition_profile", {}).get("positive_conditions")
                and row.get("bivalent_condition_profile", {}).get("negative_conditions")
            ]
        ),
        "domain_profile_cycle_resolution_count": len(
            [row for row in domain_profiles if row.get("cycle_resolution_policy", {}).get("order") == list(CYCLE_RESOLUTION_ORDER)]
        ),
        "domain_profile_constraint_profile_count": len([row for row in domain_profiles if _constraint_profile_passed(row)]),
        "domain_profile_four_constraint_field_count": len([row for row in domain_profiles if _four_constraint_fields_passed(row)]),
        "domain_profile_dependency_graph_schema_count": len([row for row in domain_profiles if _dependency_graph_passed(row)]),
        "sub_profile_time_reversal_count": len(
            [row for row in sub_profiles if row.get("time_horizon_effects", {}).get("reversal_allowed") is True]
        ),
        "sub_profile_bivalent_condition_count": len(
            [
                row
                for row in sub_profiles
                if row.get("bivalent_condition_profile", {}).get("positive_conditions")
                and row.get("bivalent_condition_profile", {}).get("negative_conditions")
            ]
        ),
        "sub_profile_cycle_resolution_count": len(
            [row for row in sub_profiles if row.get("cycle_resolution_policy", {}).get("order") == list(CYCLE_RESOLUTION_ORDER)]
        ),
        "sub_profile_constraint_profile_count": len([row for row in sub_profiles if _constraint_profile_passed(row)]),
        "sub_profile_four_constraint_field_count": len([row for row in sub_profiles if _four_constraint_fields_passed(row)]),
        "sub_profile_dependency_graph_schema_count": len([row for row in sub_profiles if _dependency_graph_passed(row)]),
        "high_value_b_replay_sample_count": len([row for row in mechanisms if row.get("b_replay_hook")]),
        "b_replay_sample_ids": b_replay_sample_ids,
        "b_replay_sample_digest": stable_digest(b_replay_sample_ids, 24),
        "effect_policy": "approved_or_auto_validated_only; draft_and_safe_draft_never_exact",
        "frontstage_visibility": "summary_only",
        "runtime_audit_packet_visibility": "digest_counts_and_gap_counts_only",
    }
    summary["summary_digest"] = stable_digest(summary, 24)
    return summary


def mechanism_extension_completion_evidence(catalog=None, replay_coverage=None):
    summary = mechanism_extension_runtime_summary(catalog)
    replay_coverage = replay_coverage or {}
    replay_passed = replay_coverage.get("passed") is True
    return {
        "mechanism_extension_coverage_audit": summary.get("validation_passed") and summary.get("missing_domain_count") == 0,
        "phase_inventory_matrix_audit": summary.get("phase_count") == len(CATALOG_PHASES)
        and summary.get("phase_state_count") == len(CATALOG_PHASES)
        and summary.get("existing_domain_matrix_count") == summary.get("primary_domain_count")
        and summary.get("existing_mechanism_matrix_count") == summary.get("mechanism_count")
        and summary.get("duplicate_mechanism_count") == 0
        and summary.get("orphan_formula_count") == 0
        and summary.get("unregistered_indicator_count") == 0
        and summary.get("underdeveloped_positive_arm_count") == 0
        and summary.get("underdeveloped_negative_arm_count") == 0
        and summary.get("missing_cross_domain_edge_count") == 0,
        "objective_foundational_loop_audit": summary.get("objective_foundational_loop_count", 0) >= 15
        and summary.get("mechanism_foundational_link_min_count", 0) >= 2
        and summary.get("common_loop_runtime_ref_count") == summary.get("common_loop_count")
        and summary.get("common_loop_dependency_graph_count") == summary.get("common_loop_count")
        and summary.get("common_loop_dependency_graph_schema_count") == summary.get("common_loop_count")
        and summary.get("common_loop_test_scenario_count", 0) >= summary.get("common_loop_count", 0) * 6
        and summary.get("objective_loop_runtime_ref_count") == summary.get("objective_foundational_loop_count")
        and summary.get("objective_loop_dependency_graph_count") == summary.get("objective_foundational_loop_count")
        and summary.get("objective_loop_dependency_graph_schema_count") == summary.get("objective_foundational_loop_count")
        and summary.get("objective_loop_test_scenario_count", 0) >= summary.get("objective_foundational_loop_count", 0) * 6,
        "domain_deepening_profile_audit": summary.get("domain_deepening_profile_count") == summary.get("primary_domain_count")
        and summary.get("domain_profile_min_edge_count", 0) >= 2
        and summary.get("domain_profile_min_foundational_link_count", 0) >= 2,
        "cross_domain_edge_bivalent_arm_audit": summary.get("mechanism_edge_arm_profile_min_count", 0) >= 2
        and summary.get("domain_profile_edge_arm_profile_min_count", 0) >= 2
        and summary.get("sub_profile_edge_arm_profile_min_count", 0) >= 2
        and summary.get("common_loop_bivalent_arm_count") == summary.get("common_loop_count")
        and summary.get("objective_loop_edge_arm_profile_count") == summary.get("objective_foundational_loop_count"),
        "supplemental_sub_mechanism_profile_audit": summary.get("sub_mechanism_profile_count") == summary.get("expected_sub_mechanism_key_count")
        and summary.get("missing_sub_mechanism_profile_count") == 0
        and summary.get("sub_profile_min_edge_count", 0) >= 2
        and summary.get("sub_profile_min_foundational_link_count", 0) >= 2
        and summary.get("sub_profile_source_ref_min_count", 0) >= 5
        and summary.get("sub_profile_settlement_admission_count") == summary.get("sub_mechanism_profile_count")
        and summary.get("sub_profile_edge_settlement_admission_min_count", 0) >= 2
        and summary.get("sub_profile_time_reversal_count") == summary.get("sub_mechanism_profile_count")
        and summary.get("sub_profile_bivalent_condition_count") == summary.get("sub_mechanism_profile_count")
        and summary.get("sub_profile_cycle_resolution_count") == summary.get("sub_mechanism_profile_count"),
        "bivalent_time_cycle_audit": summary.get("mechanism_time_reversal_count") == summary.get("mechanism_count")
        and summary.get("mechanism_bivalent_condition_count") == summary.get("mechanism_count")
        and summary.get("mechanism_cycle_resolution_count") == summary.get("mechanism_count")
        and summary.get("domain_profile_time_reversal_count") == summary.get("domain_deepening_profile_count")
        and summary.get("domain_profile_bivalent_condition_count") == summary.get("domain_deepening_profile_count")
        and summary.get("domain_profile_cycle_resolution_count") == summary.get("domain_deepening_profile_count")
        and summary.get("sub_profile_time_reversal_count") == summary.get("sub_mechanism_profile_count")
        and summary.get("sub_profile_bivalent_condition_count") == summary.get("sub_mechanism_profile_count")
        and summary.get("sub_profile_cycle_resolution_count") == summary.get("sub_mechanism_profile_count"),
        "lag_saturation_conservation_review_audit": summary.get("mechanism_constraint_profile_count") == summary.get("mechanism_count")
        and summary.get("domain_profile_constraint_profile_count") == summary.get("domain_deepening_profile_count")
        and summary.get("sub_profile_constraint_profile_count") == summary.get("sub_mechanism_profile_count"),
        "resource_procedure_organization_time_audit": summary.get("mechanism_four_constraint_field_count") == summary.get("mechanism_count")
        and summary.get("domain_profile_four_constraint_field_count") == summary.get("domain_deepening_profile_count")
        and summary.get("sub_profile_four_constraint_field_count") == summary.get("sub_mechanism_profile_count"),
        "index_dependency_graph_edge_schema_audit": summary.get("mechanism_dependency_graph_schema_count") == summary.get("mechanism_count")
        and summary.get("domain_profile_dependency_graph_schema_count") == summary.get("domain_deepening_profile_count")
        and summary.get("sub_profile_dependency_graph_schema_count") == summary.get("sub_mechanism_profile_count")
        and summary.get("common_loop_dependency_graph_schema_count") == summary.get("common_loop_count")
        and summary.get("objective_loop_dependency_graph_schema_count") == summary.get("objective_foundational_loop_count"),
        "source_material_binding_audit": summary.get("local_source_material_count", 0) >= 20
        and summary.get("local_source_material_available_count") == summary.get("local_source_material_count")
        and summary.get("mechanism_source_ref_min_count", 0) >= 5
        and summary.get("domain_profile_source_ref_min_count", 0) >= 5
        and summary.get("sub_profile_source_ref_min_count", 0) >= 5,
        "semantic_governance_profile_audit": summary.get("mechanism_semantic_governance_profile_count") == summary.get("mechanism_count")
        and summary.get("domain_profile_semantic_governance_profile_count") == summary.get("domain_deepening_profile_count")
        and summary.get("sub_profile_semantic_governance_profile_count") == summary.get("sub_mechanism_profile_count")
        and bool(summary.get("semantic_governance_profile_digest")),
        "routing_profile_audit": summary.get("mechanism_routing_profile_count") == summary.get("mechanism_count")
        and summary.get("domain_profile_routing_profile_count") == summary.get("domain_deepening_profile_count")
        and summary.get("sub_profile_routing_profile_count") == summary.get("sub_mechanism_profile_count")
        and summary.get("common_loop_routing_profile_count") == summary.get("common_loop_count")
        and summary.get("objective_loop_routing_profile_count") == summary.get("objective_foundational_loop_count")
        and summary.get("historical_pressure_routing_profile_count") == summary.get("historical_pressure_count")
        and summary.get("attribution_policy_routing_profile_count") == 1
        and summary.get("llm_governance_routing_profile_count") == 1,
        "backend_settlement_participation_audit": summary.get("mechanism_backend_settlement_profile_count") == summary.get("mechanism_count")
        and summary.get("domain_profile_backend_settlement_profile_count") == summary.get("domain_deepening_profile_count")
        and summary.get("sub_profile_backend_settlement_profile_count") == summary.get("sub_mechanism_profile_count")
        and summary.get("common_loop_backend_settlement_profile_count") == summary.get("common_loop_count")
        and summary.get("objective_loop_backend_settlement_profile_count") == summary.get("objective_foundational_loop_count")
        and summary.get("historical_pressure_backend_settlement_profile_count") == summary.get("historical_pressure_count")
        and summary.get("attribution_policy_backend_settlement_profile_count") == 1
        and summary.get("llm_governance_backend_settlement_profile_count") == 1
        and summary.get("mechanism_edge_backend_settlement_profile_min_count", 0) >= 2
        and summary.get("domain_profile_edge_backend_settlement_profile_min_count", 0) >= 2
        and summary.get("sub_profile_edge_backend_settlement_profile_min_count", 0) >= 2
        and summary.get("historical_pressure_edge_backend_settlement_profile_min_count", 0) >= 2,
        "settlement_admission_gate_audit": summary.get("mechanism_settlement_admission_count") == summary.get("mechanism_count")
        and summary.get("domain_profile_settlement_admission_count") == summary.get("domain_deepening_profile_count")
        and summary.get("sub_profile_settlement_admission_count") == summary.get("sub_mechanism_profile_count")
        and summary.get("mechanism_edge_settlement_admission_min_count", 0) >= 2
        and summary.get("domain_profile_edge_settlement_admission_min_count", 0) >= 2
        and summary.get("sub_profile_edge_settlement_admission_min_count", 0) >= 2,
        "attribution_policy_audit": summary.get("attribution_policy_gate_count") == 7
        and summary.get("attribution_policy_bivalent_arm_count") == 1
        and summary.get("attribution_policy_runtime_ref_count") == 1
        and summary.get("attribution_policy_test_scenario_count", 0) >= 7
        and summary.get("attribution_policy_settlement_admission_count") == 1
        and summary.get("attribution_policy_routing_profile_count") == 1,
        "historical_pressure_bivalent_response_audit": summary.get("historical_pressure_bivalent_response_count") == summary.get("historical_pressure_count")
        and summary.get("historical_pressure_count", 0) >= 5,
        "historical_pressure_cross_domain_edge_audit": summary.get("historical_pressure_cross_domain_edge_count") == summary.get("historical_pressure_count")
        and summary.get("historical_pressure_min_edge_count", 0) >= 2
        and summary.get("historical_pressure_edge_arm_profile_min_count", 0) >= 2
        and summary.get("historical_pressure_edge_settlement_admission_min_count", 0) >= 2
        and summary.get("historical_pressure_dependency_graph_schema_count") == summary.get("historical_pressure_count"),
        "llm_governance_audit": summary.get("llm_governance_forbidden_registry_complete") is True
        and summary.get("llm_governance_required_gate_count") == 9
        and summary.get("llm_governance_engine_owner_count") == 2
        and summary.get("llm_governance_bivalent_arm_count") == 1
        and summary.get("llm_governance_runtime_ref_count") == 1
        and summary.get("llm_governance_test_scenario_count", 0) >= 7
        and summary.get("llm_governance_settlement_admission_count") == 1
        and summary.get("llm_governance_routing_profile_count") == 1,
        "mechanism_gap_ledger_audit": summary.get("mechanism_gap_ledger_route_count") == summary.get("ledger_route_subject_count")
        and summary.get("mechanism_gap_test_scenario_count", 0) >= summary.get("mechanism_count", 0),
        "pending_fact_ledger_audit": summary.get("pending_fact_ledger_route_count") == summary.get("ledger_route_subject_count")
        and summary.get("pending_fact_test_scenario_count", 0) >= summary.get("mechanism_count", 0),
        "b_level_mechanism_sample_count": summary.get("high_value_b_replay_sample_count"),
        "mechanism_b_replay_sample_coverage_audit": summary.get("high_value_b_replay_sample_count") == summary.get("mechanism_count")
        and len(summary.get("b_replay_sample_ids") or []) == summary.get("mechanism_count")
        and len(set(summary.get("b_replay_sample_ids") or [])) == summary.get("mechanism_count"),
        "domain_deepening_profile_b_replay_audit": replay_passed
        and replay_coverage.get("domain_deepening_profile_b_replay_audit") is True,
        "sub_mechanism_profile_b_replay_audit": replay_passed
        and replay_coverage.get("sub_mechanism_profile_b_replay_audit") is True,
        "lag_saturation_conservation_review_b_replay_audit": replay_passed
        and replay_coverage.get("lag_saturation_conservation_review_b_replay_audit") is True,
        "resource_procedure_organization_time_b_replay_audit": replay_passed
        and replay_coverage.get("resource_procedure_organization_time_b_replay_audit") is True,
        "semantic_governance_b_replay_audit": replay_passed
        and replay_coverage.get("semantic_governance_b_replay_audit") is True,
        "routing_profile_b_replay_audit": replay_passed
        and replay_coverage.get("routing_profile_b_replay_audit") is True,
        "backend_settlement_participation_b_replay_audit": replay_passed
        and replay_coverage.get("backend_settlement_participation_b_replay_audit") is True,
        "index_dependency_graph_edge_schema_b_replay_audit": replay_passed
        and replay_coverage.get("index_dependency_graph_edge_schema_b_replay_audit") is True,
        "common_objective_loop_b_replay_audit": replay_passed
        and replay_coverage.get("common_objective_loop_b_replay_audit") is True,
        "historical_pressure_b_replay_audit": replay_passed
        and replay_coverage.get("historical_pressure_b_replay_audit") is True,
        "historical_pressure_bivalent_response_b_replay_audit": replay_passed
        and replay_coverage.get("historical_pressure_bivalent_response_b_replay_audit") is True,
        "historical_pressure_cross_domain_edge_b_replay_audit": replay_passed
        and replay_coverage.get("historical_pressure_cross_domain_edge_b_replay_audit") is True,
        "attribution_policy_b_replay_audit": replay_passed
        and replay_coverage.get("attribution_policy_b_replay_audit") is True,
        "llm_governance_b_replay_audit": replay_passed
        and replay_coverage.get("llm_governance_b_replay_audit") is True,
        "mechanism_b_replay_trigger_audit": replay_passed
        and replay_coverage.get("triggered_count") == replay_coverage.get("mechanism_count")
        and replay_coverage.get("reviewed_count") == replay_coverage.get("mechanism_count")
        and replay_coverage.get("quarter_node_count") == replay_coverage.get("mechanism_count"),
        "mechanism_b_replay_coverage_digest": replay_coverage.get("coverage_digest") or "",
        "mechanism_b_replay_common_objective_digest": replay_coverage.get("common_objective_loop_replay_digest") or "",
        "mechanism_b_replay_historical_pressure_digest": replay_coverage.get("historical_pressure_replay_digest") or "",
        "mechanism_b_replay_attribution_policy_digest": replay_coverage.get("attribution_policy_replay_digest") or "",
        "mechanism_b_replay_llm_governance_digest": replay_coverage.get("llm_governance_replay_digest") or "",
        "summary_digest": summary.get("summary_digest"),
    }


def _month_ordinal(month_id):
    try:
        if isinstance(month_id, str) and month_id.startswith("M"):
            return int(month_id[1:])
    except Exception:
        return 0
    return 0


def _month_id_from_ordinal(ordinal):
    try:
        value = max(1, min(79, int(ordinal)))
    except Exception:
        value = 1
    return "M%02d" % value


def _first_quarter_hit_at_or_after(quarter_hits, month_id):
    target = _month_ordinal(month_id)
    hits = [
        row
        for row in (quarter_hits or [])
        if isinstance(row, dict) and _month_ordinal(row.get("month_id")) >= target
    ]
    if not hits:
        return None
    return sorted(hits, key=lambda row: _month_ordinal(row.get("month_id")))[0]


def _quarter_hit_by_id(quarter_hits, quarter_id):
    for row in quarter_hits or []:
        if isinstance(row, dict) and row.get("quarter_id") == quarter_id:
            return row
    return None


def _mechanism_replay_trigger_month(index):
    # Spread mechanism samples across M02-M71 so larger catalogs do not pile up
    # at M79, while still leaving room for review and quarterly audit nodes.
    return _month_id_from_ordinal(2 + ((index - 1) * 3) % 70)


def _sub_profile_replay_trigger_month(index):
    # Sub-mechanism samples are denser than mechanism clusters, so cycle them
    # across M02-M72 while still leaving room for review and quarter audit.
    return _month_id_from_ordinal(2 + (index % 71))


def _loop_replay_trigger_month(index):
    # Cross-domain loops are audit objects in their own right. Keep them
    # early enough in the M01-M79 replay that lagged review and quarter nodes
    # always have room to appear.
    return _month_id_from_ordinal(2 + (index % 60))


def _profile_replay_row(profile, index, month_by_id, quarter_hits, *, row_kind):
    profile_id = profile.get("profile_id") or "unknown"
    trigger_month_id = _sub_profile_replay_trigger_month(index)
    first_edge = (profile.get("cross_domain_edges") or [{}])[0]
    review_lag = max(1, int(first_edge.get("lag_months") or 1))
    review_month_id = _month_id_from_ordinal(_month_ordinal(trigger_month_id) + review_lag)
    trigger_month = month_by_id.get(trigger_month_id) or {}
    review_month = month_by_id.get(review_month_id) or {}
    quarter_hit = _first_quarter_hit_at_or_after(quarter_hits, review_month_id) or {}
    triggered = trigger_month.get("committed") is True
    reviewed = review_month.get("committed") is True
    quarter_entered = quarter_hit.get("committed") is True
    return {
        "row_kind": row_kind,
        "profile_id": profile_id,
        "mechanism_key": profile.get("mechanism_key") or profile.get("domain") or "",
        "sample_id": "B-REPLAY-%s" % profile_id,
        "status": profile.get("status"),
        "effect_admission": profile.get("effect_admission"),
        "trigger_month_id": trigger_month_id,
        "triggered": triggered,
        "trigger_evidence": "replay_month_committed" if triggered else "replay_month_missing_or_uncommitted",
        "review_month_id": review_month_id,
        "reviewed": reviewed,
        "review_evidence": "review_month_committed" if reviewed else "review_month_missing_or_uncommitted",
        "quarter_id": quarter_hit.get("quarter_id") or "",
        "quarter_month_id": quarter_hit.get("month_id") or "",
        "quarter_node_entered": quarter_entered,
        "quarter_evidence": "quarter_audit_committed" if quarter_entered else "quarter_audit_missing_or_uncommitted",
        "edge_count": len(profile.get("cross_domain_edges") or []),
        "index_dependency_graph_checked": _dependency_graph_passed(profile),
        "linked_foundational_loop_count": len(profile.get("linked_foundational_loop_ids") or []),
        "source_material_ref_count": len(profile.get("source_material_refs") or []),
        "semantic_governance_checked": _semantic_governance_profile_passed(profile),
        "routing_profile_checked": _routing_profile_passed(profile),
        "settlement_admission_checked": MechanismValidator._admission_passed(profile),
        "backend_settlement_checked": _backend_settlement_profile_passed(profile),
        "edge_settlement_admission_count": len(
            [edge for edge in profile.get("cross_domain_edges") or [] if MechanismValidator._admission_passed(edge)]
        ),
        "edge_backend_settlement_count": len(
            [edge for edge in profile.get("cross_domain_edges") or [] if _backend_settlement_profile_passed(edge)]
        ),
        "positive_arm_checked": bool(profile.get("positive_arm")),
        "negative_arm_checked": bool(profile.get("negative_arm")),
        "time_reversal_checked": profile.get("time_horizon_effects", {}).get("reversal_allowed") is True,
        "bivalent_condition_checked": bool(profile.get("bivalent_condition_profile", {}).get("positive_conditions"))
        and bool(profile.get("bivalent_condition_profile", {}).get("negative_conditions")),
        "cycle_resolution_checked": profile.get("cycle_resolution_policy", {}).get("order") == list(CYCLE_RESOLUTION_ORDER),
        "lag_profile_checked": LagProfileEvaluator.evaluate(profile).get("passed") is True,
        "saturation_rule_checked": SaturationRuleEvaluator.evaluate(profile).get("passed") is True,
        "conservation_gate_checked": ConservationGate.evaluate(profile).get("passed") is True,
        "review_strategy_checked": bool((profile.get("review_strategy") or {}).get("review_month")),
        "four_constraint_fields_checked": _four_constraint_fields_passed(profile),
        "runtime_audit_packet_ref": bool(profile.get("runtime_audit_refs")),
        "engine_flow_builder_required": True,
        "llm_numeric_flow_forbidden": True,
        "frontstage_visibility": "summary_only",
    }


def _loop_replay_row(loop, index, month_by_id, quarter_hits, *, row_kind):
    loop_id = loop.get("loop_id") or "unknown"
    trigger_month_id = _loop_replay_trigger_month(index)
    graph_edges = (loop.get("index_dependency_graph") or {}).get("edges") or []
    first_edge = graph_edges[0] if graph_edges else loop
    review_lag = max(1, int(first_edge.get("lag_months") or loop.get("lag_months") or loop.get("lag") or 1))
    review_month_id = _month_id_from_ordinal(_month_ordinal(trigger_month_id) + review_lag)
    trigger_month = month_by_id.get(trigger_month_id) or {}
    review_month = month_by_id.get(review_month_id) or {}
    quarter_hit = _first_quarter_hit_at_or_after(quarter_hits, review_month_id) or {}
    triggered = trigger_month.get("committed") is True
    reviewed = review_month.get("committed") is True
    quarter_entered = quarter_hit.get("committed") is True
    edge_arm = loop.get("edge_arm_profile") or {}
    dependency_graph = loop.get("index_dependency_graph") or {}
    return {
        "row_kind": row_kind,
        "loop_id": loop_id,
        "name": loop.get("name") or "",
        "sample_id": "B-REPLAY-%s" % loop_id,
        "trigger_month_id": trigger_month_id,
        "triggered": triggered,
        "trigger_evidence": "replay_month_committed" if triggered else "replay_month_missing_or_uncommitted",
        "review_month_id": review_month_id,
        "reviewed": reviewed,
        "review_evidence": "review_month_committed" if reviewed else "review_month_missing_or_uncommitted",
        "quarter_id": quarter_hit.get("quarter_id") or "",
        "quarter_month_id": quarter_hit.get("month_id") or "",
        "quarter_node_entered": quarter_entered,
        "quarter_evidence": "quarter_audit_committed" if quarter_entered else "quarter_audit_missing_or_uncommitted",
        "source_index": loop.get("upstream") or first_edge.get("source_index") or "",
        "target_index": loop.get("downstream") or first_edge.get("target_index") or "",
        "channel": loop.get("channel") or first_edge.get("channel") or "",
        "edge_count": len(graph_edges),
        "settlement_admission_checked": MechanismValidator._admission_passed(loop),
        "backend_settlement_checked": _backend_settlement_profile_passed(loop),
        "positive_arm_checked": bool(loop.get("positive_arm")),
        "negative_arm_checked": bool(loop.get("negative_arm")),
        "edge_arm_profile_checked": bool(edge_arm.get("positive_arm")) and bool(edge_arm.get("negative_arm")),
        "time_reversal_checked": loop.get("time_horizon_effects", {}).get("reversal_allowed") is True,
        "bivalent_condition_checked": bool(loop.get("bivalent_condition_profile", {}).get("positive_conditions"))
        and bool(loop.get("bivalent_condition_profile", {}).get("negative_conditions")),
        "cycle_resolution_checked": loop.get("cycle_resolution_policy", {}).get("order") == list(CYCLE_RESOLUTION_ORDER),
        "routing_profile_checked": _routing_profile_passed(loop),
        "runtime_audit_packet_ref": bool(loop.get("runtime_audit_refs")),
        "index_dependency_graph_checked": IndexDependencyGraphBuilder.validate(dependency_graph).get("passed") is True,
        "test_scenarios_checked": len(loop.get("test_scenarios") or []) >= 6,
        "engine_flow_builder_required": True,
        "llm_numeric_flow_forbidden": True,
        "frontstage_visibility": "summary_only",
    }


def _historical_pressure_replay_row(source, index, month_by_id, quarter_hits):
    pressure_id = source.get("pressure_id") or "HIST-PRESS-%02d" % (index + 1)
    bivalent_profile = source.get("bivalent_response_profile") or {}
    edges = source.get("cross_domain_edges") or []
    trigger_month_id = source.get("month_id") or _loop_replay_trigger_month(index)
    review_month_id = _month_id_from_ordinal(_month_ordinal(trigger_month_id) + 1)
    trigger_month = month_by_id.get(trigger_month_id) or {}
    review_month = month_by_id.get(review_month_id) or {}
    quarter_hit = _quarter_hit_by_id(quarter_hits, source.get("quarter_node")) or _first_quarter_hit_at_or_after(
        quarter_hits,
        review_month_id,
    ) or {}
    triggered = trigger_month.get("committed") is True
    reviewed = review_month.get("committed") is True
    quarter_entered = quarter_hit.get("committed") is True
    return {
        "row_kind": "historical_pressure_source",
        "pressure_id": pressure_id,
        "historical_pressure_source": source.get("historical_pressure_source") or "",
        "pressure_category": source.get("pressure_category") or "",
        "trigger_month_id": trigger_month_id,
        "triggered": triggered,
        "trigger_evidence": "replay_month_committed" if triggered else "replay_month_missing_or_uncommitted",
        "review_month_id": review_month_id,
        "reviewed": reviewed,
        "review_evidence": "review_month_committed" if reviewed else "review_month_missing_or_uncommitted",
        "quarter_id": quarter_hit.get("quarter_id") or "",
        "expected_quarter_id": source.get("quarter_node") or "",
        "quarter_month_id": quarter_hit.get("month_id") or "",
        "quarter_node_entered": quarter_entered,
        "quarter_evidence": "quarter_audit_committed" if quarter_entered else "quarter_audit_missing_or_uncommitted",
        "entry_point_count": len(source.get("soviet_system_entry_points") or []),
        "backend_field_count": len(source.get("minimum_backend_fields_to_check") or []),
        "alternative_form_checked": bool(source.get("alternative_form_if_not_triggered")),
        "no_future_actor_knowledge_checked": source.get("no_future_actor_knowledge") is True,
        "no_hardcoded_history_checked": source.get("no_hardcoded_history") is True
        and source.get("mechanical_replay_forbidden") is True,
        "may_generate_document_or_directive_checked": source.get("may_generate_document_or_directive") is True,
        "positive_arm_checked": bool(source.get("positive_arm")),
        "negative_arm_checked": bool(source.get("negative_arm")),
        "bivalent_response_profile_id": bivalent_profile.get("profile_id") or "",
        "bivalent_response_checked": _historical_pressure_bivalent_response_passed(source),
        "no_single_loss_policy_checked": "不得只有损失" in str(bivalent_profile.get("no_single_loss_policy") or ""),
        "edge_count": len(edges),
        "edge_arm_profile_count": len(
            [
                edge
                for edge in edges
                if edge.get("edge_arm_profile", {}).get("positive_arm")
                and edge.get("edge_arm_profile", {}).get("negative_arm")
            ]
        ),
        "edge_settlement_admission_count": len([edge for edge in edges if MechanismValidator._admission_passed(edge)]),
        "edge_backend_settlement_count": len([edge for edge in edges if _backend_settlement_profile_passed(edge)]),
        "index_dependency_graph_checked": _dependency_graph_passed(source),
        "cross_domain_edges_checked": _historical_pressure_cross_domain_edges_passed(source),
        "routing_profile_checked": _routing_profile_passed(source),
        "runtime_audit_packet_ref": bool(source.get("runtime_audit_refs")),
        "test_scenarios_checked": len(source.get("test_scenarios") or []) >= 6,
        "settlement_admission_checked": MechanismValidator._admission_passed(source),
        "backend_settlement_checked": _backend_settlement_profile_passed(source),
        "evidence_grade": source.get("evidence_grade") or "",
        "frontstage_visibility": "summary_only",
        "engine_flow_builder_required": True,
        "llm_numeric_flow_forbidden": True,
        "mechanical_replay_forbidden": True,
    }


def _attribution_policy_replay_row(policy, month_by_id, quarter_hits):
    trigger_month_id = "M02"
    review_month_id = "M03"
    quarter_hit = _first_quarter_hit_at_or_after(quarter_hits, review_month_id) or {}
    required_gates = (
        "west_attribution_gate",
        "internal_structural_cause_score_required",
        "nationalism_localism_westernizer_policy",
        "internet_context_policy",
        "imf_world_bank_policy",
        "china_reform_policy",
        "army_nationalization_policy",
    )
    checked_gate_count = len([key for key in required_gates if policy.get(key) not in (None, "", [])])
    return {
        "row_kind": "attribution_policy",
        "policy_id": policy.get("policy_id") or "ATTRIBUTION-POLICY-001",
        "trigger_month_id": trigger_month_id,
        "triggered": (month_by_id.get(trigger_month_id) or {}).get("committed") is True,
        "review_month_id": review_month_id,
        "reviewed": (month_by_id.get(review_month_id) or {}).get("committed") is True,
        "quarter_id": quarter_hit.get("quarter_id") or "",
        "quarter_month_id": quarter_hit.get("month_id") or "",
        "quarter_node_entered": quarter_hit.get("committed") is True,
        "required_gate_count": len(required_gates),
        "checked_gate_count": checked_gate_count,
        "west_attribution_gate_checked": bool(policy.get("west_attribution_gate")),
        "internal_structural_cause_score_checked": policy.get("internal_structural_cause_score_required") is True,
        "institutional_absorption_path_checked": "institutional_absorption" in str(policy.get("nationalism_localism_westernizer_policy") or ""),
        "radicalization_path_checked": "radicalization" in str(policy.get("nationalism_localism_westernizer_policy") or ""),
        "contextualization_policy_checked": all(
            policy.get(key)
            for key in (
                "internet_context_policy",
                "imf_world_bank_policy",
                "china_reform_policy",
                "army_nationalization_policy",
            )
        ),
        "positive_arm_checked": bool(policy.get("positive_arm")),
        "negative_arm_checked": bool(policy.get("negative_arm")),
        "runtime_audit_packet_ref": bool(policy.get("runtime_audit_refs")),
        "test_scenarios_checked": len(policy.get("test_scenarios") or []) >= 7,
        "settlement_admission_checked": MechanismValidator._admission_passed(policy),
        "backend_settlement_checked": _backend_settlement_profile_passed(policy),
        "routing_profile_checked": _routing_profile_passed(policy),
        "frontstage_visibility": "summary_only",
        "engine_flow_builder_required": True,
        "llm_numeric_flow_forbidden": True,
    }


def _llm_governance_replay_row(profile, month_by_id, quarter_hits):
    trigger_month_id = "M02"
    review_month_id = "M03"
    quarter_hit = _first_quarter_hit_at_or_after(quarter_hits, review_month_id) or {}
    required_chain = [
        "LLMReasoningGateway",
        "ForbiddenFieldGuard",
        "StructuralStateFirewall",
        "LocalAdjudicator",
        "MechanismValidator",
        "IndicatorRegistryGate",
        "RuleRegistryGate",
        "EngineFlowBuilder",
        "RuntimeAuditPacket",
    ]
    return {
        "row_kind": "llm_governance",
        "profile_id": profile.get("profile_id") or "LLM-GOVERNANCE-POLICY-001",
        "trigger_month_id": trigger_month_id,
        "triggered": (month_by_id.get(trigger_month_id) or {}).get("committed") is True,
        "review_month_id": review_month_id,
        "reviewed": (month_by_id.get(review_month_id) or {}).get("committed") is True,
        "quarter_id": quarter_hit.get("quarter_id") or "",
        "quarter_month_id": quarter_hit.get("month_id") or "",
        "quarter_node_entered": quarter_hit.get("committed") is True,
        "allowed_count": len(profile.get("allowed") or []),
        "forbidden_count": len(profile.get("forbidden") or []),
        "forbidden_registry_complete": set(profile.get("forbidden") or []) == FORBIDDEN_LLM_OUTPUTS,
        "required_gate_count": len(profile.get("required_gate_chain") or []),
        "required_gate_chain_checked": profile.get("required_gate_chain") == required_chain,
        "engine_flow_builder_owns_checked": set(profile.get("engine_flow_builder_owns") or []) == {"numeric_flows", "index_delta_record"},
        "llm_numeric_flow_forbidden": profile.get("llm_numeric_flow_forbidden") is True,
        "positive_arm_checked": bool(profile.get("positive_arm")),
        "negative_arm_checked": bool(profile.get("negative_arm")),
        "runtime_audit_packet_ref": bool(profile.get("runtime_audit_refs")),
        "test_scenarios_checked": len(profile.get("test_scenarios") or []) >= 7,
        "settlement_admission_checked": MechanismValidator._admission_passed(profile),
        "backend_settlement_checked": _backend_settlement_profile_passed(profile),
        "routing_profile_checked": _routing_profile_passed(profile),
        "frontstage_visibility": "summary_only",
        "engine_flow_builder_required": True,
    }


def build_mechanism_b_replay_coverage(month_results, quarter_hits, catalog=None):
    catalog = catalog or build_mechanism_extension_catalog()
    validation = validate_mechanism_extension_catalog(catalog)
    domain_profiles = catalog.get("domain_deepening_profiles") or []
    sub_profiles = catalog.get("sub_mechanism_profiles") or []
    common_loops = catalog.get("common_cross_domain_loops") or []
    objective_loops = catalog.get("objective_foundational_loops") or []
    historical_sources = catalog.get("historical_pressure_sources") or []
    attribution_policy = catalog.get("attribution_policy") or {}
    llm_governance = catalog.get("llm_governance") or {}
    source_rows = catalog.get("local_source_material_registry") or []
    month_by_id = {
        row.get("month_id"): row
        for row in (month_results or [])
        if isinstance(row, dict) and row.get("month_id")
    }
    rows = []
    domain_profile_rows = []
    sub_profile_rows = []
    common_loop_rows = []
    objective_loop_rows = []
    historical_pressure_rows = []
    attribution_policy_row = {}
    llm_governance_row = {}
    failures = []
    for index, mechanism in enumerate(catalog.get("mechanism_specs") or []):
        mechanism_id = mechanism.get("mechanism_id") or "unknown"
        trigger_month_id = _mechanism_replay_trigger_month(index)
        first_edge = (mechanism.get("cross_domain_edges") or [{}])[0]
        review_lag = max(1, int(first_edge.get("lag_months") or (mechanism.get("lag_profile") or {}).get("default_lag_months") or 1))
        review_month_id = _month_id_from_ordinal(_month_ordinal(trigger_month_id) + review_lag)
        trigger_month = month_by_id.get(trigger_month_id) or {}
        review_month = month_by_id.get(review_month_id) or {}
        quarter_hit = _first_quarter_hit_at_or_after(quarter_hits, review_month_id) or {}
        triggered = trigger_month.get("committed") is True
        reviewed = review_month.get("committed") is True
        quarter_entered = quarter_hit.get("committed") is True
        row = {
            "mechanism_id": mechanism_id,
            "sample_id": (mechanism.get("b_replay_hook") or {}).get("sample_id") or "B-REPLAY-%s" % mechanism_id,
            "status": mechanism.get("status"),
            "effect_admission": mechanism.get("effect_admission"),
            "trigger_month_id": trigger_month_id,
            "triggered": triggered,
            "trigger_evidence": "replay_month_committed" if triggered else "replay_month_missing_or_uncommitted",
            "review_month_id": review_month_id,
            "reviewed": reviewed,
            "review_evidence": "review_month_committed" if reviewed else "review_month_missing_or_uncommitted",
            "quarter_id": quarter_hit.get("quarter_id") or "",
            "quarter_month_id": quarter_hit.get("month_id") or "",
            "quarter_node_entered": quarter_entered,
            "quarter_evidence": "quarter_audit_committed" if quarter_entered else "quarter_audit_missing_or_uncommitted",
            "domain_count": len(mechanism.get("domains") or []),
            "supplemental_group_count": len(mechanism.get("supplemental_group_ids") or []),
            "edge_count": len(mechanism.get("cross_domain_edges") or []),
            "index_dependency_graph_checked": _dependency_graph_passed(mechanism),
            "linked_foundational_loop_count": len(mechanism.get("linked_foundational_loop_ids") or []),
            "source_material_ref_count": len(mechanism.get("source_material_refs") or []),
            "semantic_governance_checked": _semantic_governance_profile_passed(mechanism),
            "routing_profile_checked": _routing_profile_passed(mechanism),
            "settlement_admission_checked": MechanismValidator._admission_passed(mechanism),
            "backend_settlement_checked": _backend_settlement_profile_passed(mechanism),
            "edge_settlement_admission_count": len(
                [edge for edge in mechanism.get("cross_domain_edges") or [] if MechanismValidator._admission_passed(edge)]
            ),
            "edge_backend_settlement_count": len(
                [edge for edge in mechanism.get("cross_domain_edges") or [] if _backend_settlement_profile_passed(edge)]
            ),
            "positive_arm_checked": bool(mechanism.get("positive_arm")),
            "negative_arm_checked": bool(mechanism.get("negative_arm")),
            "time_reversal_checked": mechanism.get("time_horizon_effects", {}).get("reversal_allowed") is True,
            "bivalent_condition_checked": bool(mechanism.get("bivalent_condition_profile", {}).get("positive_conditions"))
            and bool(mechanism.get("bivalent_condition_profile", {}).get("negative_conditions")),
            "cycle_resolution_checked": mechanism.get("cycle_resolution_policy", {}).get("order") == list(CYCLE_RESOLUTION_ORDER),
            "lag_profile_checked": LagProfileEvaluator.evaluate(mechanism).get("passed") is True,
            "saturation_rule_checked": SaturationRuleEvaluator.evaluate(mechanism).get("passed") is True,
            "conservation_gate_checked": ConservationGate.evaluate(mechanism).get("passed") is True,
            "review_strategy_checked": bool((mechanism.get("review_strategy") or {}).get("review_month")),
            "four_constraint_fields_checked": _four_constraint_fields_passed(mechanism),
            "runtime_audit_packet_ref": bool(mechanism.get("runtime_audit_refs")),
            "engine_flow_builder_required": True,
            "llm_numeric_flow_forbidden": True,
            "frontstage_visibility": "summary_only",
        }
        rows.append(row)
        if not triggered:
            failures.append("%s not triggered in replay" % mechanism_id)
        if not reviewed:
            failures.append("%s not reviewed in replay" % mechanism_id)
        if not quarter_entered:
            failures.append("%s not entered into quarter node" % mechanism_id)
        if not row["positive_arm_checked"] or not row["negative_arm_checked"]:
            failures.append("%s missing arm check" % mechanism_id)
        if not row["time_reversal_checked"] or not row["bivalent_condition_checked"] or not row["cycle_resolution_checked"]:
            failures.append("%s missing time/bivalent/cycle check" % mechanism_id)
        if not row["lag_profile_checked"] or not row["saturation_rule_checked"] or not row["conservation_gate_checked"] or not row["review_strategy_checked"]:
            failures.append("%s missing lag/saturation/conservation/review check" % mechanism_id)
        if not row["four_constraint_fields_checked"]:
            failures.append("%s missing resource/procedure/organization/time check" % mechanism_id)
        if row["edge_count"] < 2:
            failures.append("%s replay edge check below required floor 2" % mechanism_id)
        if not row["index_dependency_graph_checked"]:
            failures.append("%s replay dependency graph edge schema check failed" % mechanism_id)
        if row["linked_foundational_loop_count"] < 2:
            failures.append("%s replay foundational loop link below required floor 2" % mechanism_id)
        if row["source_material_ref_count"] < 5:
            failures.append("%s replay source material ref below required floor 5" % mechanism_id)
        if not row["semantic_governance_checked"]:
            failures.append("%s replay semantic governance profile check failed" % mechanism_id)
        if not row["routing_profile_checked"]:
            failures.append("%s replay routing profile check failed" % mechanism_id)
        if not row["settlement_admission_checked"] or row["edge_settlement_admission_count"] < 2:
            failures.append("%s replay settlement admission check failed" % mechanism_id)
        if not row["backend_settlement_checked"] or row["edge_backend_settlement_count"] < 2:
            failures.append("%s replay backend settlement participation check failed" % mechanism_id)
    for index, profile in enumerate(domain_profiles):
        row = _profile_replay_row(profile, index, month_by_id, quarter_hits, row_kind="domain_deepening_profile")
        domain_profile_rows.append(row)
        profile_id = row.get("profile_id")
        if not row["triggered"]:
            failures.append("%s not triggered in replay" % profile_id)
        if not row["reviewed"]:
            failures.append("%s not reviewed in replay" % profile_id)
        if not row["quarter_node_entered"]:
            failures.append("%s not entered into quarter node" % profile_id)
        if not row["positive_arm_checked"] or not row["negative_arm_checked"]:
            failures.append("%s missing arm check" % profile_id)
        if not row["time_reversal_checked"] or not row["bivalent_condition_checked"] or not row["cycle_resolution_checked"]:
            failures.append("%s missing time/bivalent/cycle check" % profile_id)
        if not row["lag_profile_checked"] or not row["saturation_rule_checked"] or not row["conservation_gate_checked"] or not row["review_strategy_checked"]:
            failures.append("%s missing lag/saturation/conservation/review check" % profile_id)
        if not row["four_constraint_fields_checked"]:
            failures.append("%s missing resource/procedure/organization/time check" % profile_id)
        if row["edge_count"] < 2:
            failures.append("%s replay edge check below required floor 2" % profile_id)
        if not row["index_dependency_graph_checked"]:
            failures.append("%s replay dependency graph edge schema check failed" % profile_id)
        if row["linked_foundational_loop_count"] < 2:
            failures.append("%s replay foundational loop link below required floor 2" % profile_id)
        if row["source_material_ref_count"] < 5:
            failures.append("%s replay source material ref below required floor 5" % profile_id)
        if not row["semantic_governance_checked"]:
            failures.append("%s replay semantic governance profile check failed" % profile_id)
        if not row["routing_profile_checked"]:
            failures.append("%s replay routing profile check failed" % profile_id)
        if not row["settlement_admission_checked"] or row["edge_settlement_admission_count"] < 2:
            failures.append("%s replay settlement admission check failed" % profile_id)
        if not row["backend_settlement_checked"] or row["edge_backend_settlement_count"] < 2:
            failures.append("%s replay backend settlement participation check failed" % profile_id)
    for index, profile in enumerate(sub_profiles):
        row = _profile_replay_row(profile, index, month_by_id, quarter_hits, row_kind="sub_mechanism_profile")
        sub_profile_rows.append(row)
        profile_id = row.get("profile_id")
        if not row["triggered"]:
            failures.append("%s not triggered in replay" % profile_id)
        if not row["reviewed"]:
            failures.append("%s not reviewed in replay" % profile_id)
        if not row["quarter_node_entered"]:
            failures.append("%s not entered into quarter node" % profile_id)
        if not row["positive_arm_checked"] or not row["negative_arm_checked"]:
            failures.append("%s missing arm check" % profile_id)
        if not row["time_reversal_checked"] or not row["bivalent_condition_checked"] or not row["cycle_resolution_checked"]:
            failures.append("%s missing time/bivalent/cycle check" % profile_id)
        if not row["lag_profile_checked"] or not row["saturation_rule_checked"] or not row["conservation_gate_checked"] or not row["review_strategy_checked"]:
            failures.append("%s missing lag/saturation/conservation/review check" % profile_id)
        if not row["four_constraint_fields_checked"]:
            failures.append("%s missing resource/procedure/organization/time check" % profile_id)
        if row["edge_count"] < 2:
            failures.append("%s replay edge check below required floor 2" % profile_id)
        if not row["index_dependency_graph_checked"]:
            failures.append("%s replay dependency graph edge schema check failed" % profile_id)
        if row["linked_foundational_loop_count"] < 2:
            failures.append("%s replay foundational loop link below required floor 2" % profile_id)
        if row["source_material_ref_count"] < 5:
            failures.append("%s replay source material ref below required floor 5" % profile_id)
        if not row["semantic_governance_checked"]:
            failures.append("%s replay semantic governance profile check failed" % profile_id)
        if not row["routing_profile_checked"]:
            failures.append("%s replay routing profile check failed" % profile_id)
        if not row["settlement_admission_checked"] or row["edge_settlement_admission_count"] < 2:
            failures.append("%s replay settlement admission check failed" % profile_id)
        if not row["backend_settlement_checked"] or row["edge_backend_settlement_count"] < 2:
            failures.append("%s replay backend settlement participation check failed" % profile_id)
    for index, loop in enumerate(common_loops):
        row = _loop_replay_row(loop, index, month_by_id, quarter_hits, row_kind="common_cross_domain_loop")
        common_loop_rows.append(row)
        loop_id = row.get("loop_id")
        if not row["triggered"]:
            failures.append("%s not triggered in replay" % loop_id)
        if not row["reviewed"]:
            failures.append("%s not reviewed in replay" % loop_id)
        if not row["quarter_node_entered"]:
            failures.append("%s not entered into quarter node" % loop_id)
        if not row["positive_arm_checked"] or not row["negative_arm_checked"] or not row["edge_arm_profile_checked"]:
            failures.append("%s missing bivalent loop arm check" % loop_id)
        if not row["time_reversal_checked"] or not row["bivalent_condition_checked"] or not row["cycle_resolution_checked"]:
            failures.append("%s missing time/bivalent/cycle check" % loop_id)
        if not row["runtime_audit_packet_ref"] or not row["index_dependency_graph_checked"] or not row["test_scenarios_checked"]:
            failures.append("%s missing runtime graph or test replay reference" % loop_id)
        if not row["routing_profile_checked"]:
            failures.append("%s replay routing profile check failed" % loop_id)
        if not row["settlement_admission_checked"]:
            failures.append("%s replay settlement admission check failed" % loop_id)
        if not row["backend_settlement_checked"]:
            failures.append("%s replay backend settlement participation check failed" % loop_id)
    for index, loop in enumerate(objective_loops):
        row = _loop_replay_row(loop, index, month_by_id, quarter_hits, row_kind="objective_foundational_loop")
        objective_loop_rows.append(row)
        loop_id = row.get("loop_id")
        if not row["triggered"]:
            failures.append("%s not triggered in replay" % loop_id)
        if not row["reviewed"]:
            failures.append("%s not reviewed in replay" % loop_id)
        if not row["quarter_node_entered"]:
            failures.append("%s not entered into quarter node" % loop_id)
        if not row["positive_arm_checked"] or not row["negative_arm_checked"] or not row["edge_arm_profile_checked"]:
            failures.append("%s missing bivalent loop arm check" % loop_id)
        if not row["time_reversal_checked"] or not row["bivalent_condition_checked"] or not row["cycle_resolution_checked"]:
            failures.append("%s missing time/bivalent/cycle check" % loop_id)
        if not row["runtime_audit_packet_ref"] or not row["index_dependency_graph_checked"] or not row["test_scenarios_checked"]:
            failures.append("%s missing runtime graph or test replay reference" % loop_id)
        if not row["routing_profile_checked"]:
            failures.append("%s replay routing profile check failed" % loop_id)
        if not row["settlement_admission_checked"]:
            failures.append("%s replay settlement admission check failed" % loop_id)
        if not row["backend_settlement_checked"]:
            failures.append("%s replay backend settlement participation check failed" % loop_id)
    for index, source in enumerate(historical_sources):
        row = _historical_pressure_replay_row(source, index, month_by_id, quarter_hits)
        historical_pressure_rows.append(row)
        pressure_id = row.get("pressure_id")
        if not row["triggered"]:
            failures.append("%s not triggered in replay" % pressure_id)
        if not row["reviewed"]:
            failures.append("%s not reviewed in replay" % pressure_id)
        if not row["quarter_node_entered"] or row.get("quarter_id") != row.get("expected_quarter_id"):
            failures.append("%s not entered into expected quarter node" % pressure_id)
        if row["entry_point_count"] < 1 or row["backend_field_count"] < 1:
            failures.append("%s missing entry point or backend field coverage" % pressure_id)
        if not row["alternative_form_checked"] or not row["no_future_actor_knowledge_checked"] or not row["no_hardcoded_history_checked"]:
            failures.append("%s missing historical non-mechanical replay guard" % pressure_id)
        if not row["positive_arm_checked"] or not row["negative_arm_checked"] or not row["bivalent_response_checked"] or not row["no_single_loss_policy_checked"]:
            failures.append("%s missing historical bivalent response replay check" % pressure_id)
        if row["edge_count"] < 2 or row["edge_arm_profile_count"] < 2 or row["edge_settlement_admission_count"] < 2 or row["edge_backend_settlement_count"] < 2 or not row["index_dependency_graph_checked"] or not row["cross_domain_edges_checked"]:
            failures.append("%s missing historical pressure cross-domain edge replay check" % pressure_id)
        if not row["routing_profile_checked"]:
            failures.append("%s historical pressure routing replay check failed" % pressure_id)
        if not row["runtime_audit_packet_ref"] or not row["test_scenarios_checked"]:
            failures.append("%s missing runtime or test replay reference" % pressure_id)
        if not row["settlement_admission_checked"]:
            failures.append("%s replay settlement admission check failed" % pressure_id)
        if not row["backend_settlement_checked"] or row["edge_backend_settlement_count"] < 2:
            failures.append("%s replay backend settlement participation check failed" % pressure_id)
    attribution_policy_row = _attribution_policy_replay_row(attribution_policy, month_by_id, quarter_hits)
    if not attribution_policy_row.get("triggered"):
        failures.append("attribution policy not triggered in replay")
    if not attribution_policy_row.get("reviewed"):
        failures.append("attribution policy not reviewed in replay")
    if not attribution_policy_row.get("quarter_node_entered"):
        failures.append("attribution policy not entered into quarter node")
    if attribution_policy_row.get("checked_gate_count") != attribution_policy_row.get("required_gate_count"):
        failures.append("attribution policy gate count failed")
    for key in (
        "west_attribution_gate_checked",
        "internal_structural_cause_score_checked",
        "institutional_absorption_path_checked",
        "radicalization_path_checked",
        "contextualization_policy_checked",
        "positive_arm_checked",
        "negative_arm_checked",
        "runtime_audit_packet_ref",
        "test_scenarios_checked",
        "settlement_admission_checked",
        "backend_settlement_checked",
        "routing_profile_checked",
    ):
        if not attribution_policy_row.get(key):
            failures.append("attribution policy replay %s failed" % key)
    llm_governance_row = _llm_governance_replay_row(llm_governance, month_by_id, quarter_hits)
    if not llm_governance_row.get("triggered"):
        failures.append("llm governance not triggered in replay")
    if not llm_governance_row.get("reviewed"):
        failures.append("llm governance not reviewed in replay")
    if not llm_governance_row.get("quarter_node_entered"):
        failures.append("llm governance not entered into quarter node")
    for key in (
        "forbidden_registry_complete",
        "required_gate_chain_checked",
        "engine_flow_builder_owns_checked",
        "llm_numeric_flow_forbidden",
        "positive_arm_checked",
        "negative_arm_checked",
        "runtime_audit_packet_ref",
        "test_scenarios_checked",
        "settlement_admission_checked",
        "backend_settlement_checked",
        "routing_profile_checked",
    ):
        if not llm_governance_row.get(key):
            failures.append("llm governance replay %s failed" % key)
    coverage = {
        "coverage_kind": "MechanismExtensionBReplayCoverage",
        "catalog_id": catalog.get("catalog_id"),
        "catalog_digest": catalog.get("catalog_digest"),
        "mechanism_count": len(rows),
        "triggered_count": sum(1 for row in rows if row.get("triggered")),
        "reviewed_count": sum(1 for row in rows if row.get("reviewed")),
        "quarter_node_count": sum(1 for row in rows if row.get("quarter_node_entered")),
        "positive_arm_checked_count": sum(1 for row in rows if row.get("positive_arm_checked")),
        "negative_arm_checked_count": sum(1 for row in rows if row.get("negative_arm_checked")),
        "time_reversal_checked_count": sum(1 for row in rows if row.get("time_reversal_checked")),
        "bivalent_condition_checked_count": sum(1 for row in rows if row.get("bivalent_condition_checked")),
        "cycle_resolution_checked_count": sum(1 for row in rows if row.get("cycle_resolution_checked")),
        "dependency_graph_checked_count": sum(1 for row in rows if row.get("index_dependency_graph_checked")),
        "constraint_profile_checked_count": sum(
            1
            for row in rows
            if row.get("lag_profile_checked")
            and row.get("saturation_rule_checked")
            and row.get("conservation_gate_checked")
            and row.get("review_strategy_checked")
        ),
        "four_constraint_fields_checked_count": sum(1 for row in rows if row.get("four_constraint_fields_checked")),
        "source_material_ref_min_count": min([row.get("source_material_ref_count") for row in rows] or [0]),
        "semantic_governance_checked_count": sum(1 for row in rows if row.get("semantic_governance_checked")),
        "routing_profile_checked_count": sum(1 for row in rows if row.get("routing_profile_checked")),
        "local_source_material_count": len(source_rows),
        "local_source_material_available_count": len([row for row in source_rows if row.get("exists") is True]),
        "settlement_admission_checked_count": sum(1 for row in rows if row.get("settlement_admission_checked")),
        "edge_settlement_admission_min_count": min([row.get("edge_settlement_admission_count") for row in rows] or [0]),
        "backend_settlement_checked_count": sum(1 for row in rows if row.get("backend_settlement_checked")),
        "edge_backend_settlement_min_count": min([row.get("edge_backend_settlement_count") for row in rows] or [0]),
        "domain_deepening_profile_count": len(domain_profiles),
        "domain_profile_triggered_count": sum(1 for row in domain_profile_rows if row.get("triggered")),
        "domain_profile_reviewed_count": sum(1 for row in domain_profile_rows if row.get("reviewed")),
        "domain_profile_quarter_node_count": sum(1 for row in domain_profile_rows if row.get("quarter_node_entered")),
        "domain_profile_positive_arm_checked_count": sum(1 for row in domain_profile_rows if row.get("positive_arm_checked")),
        "domain_profile_negative_arm_checked_count": sum(1 for row in domain_profile_rows if row.get("negative_arm_checked")),
        "domain_profile_constraint_profile_checked_count": sum(
            1
            for row in domain_profile_rows
            if row.get("lag_profile_checked")
            and row.get("saturation_rule_checked")
            and row.get("conservation_gate_checked")
            and row.get("review_strategy_checked")
        ),
        "domain_profile_four_constraint_fields_checked_count": sum(1 for row in domain_profile_rows if row.get("four_constraint_fields_checked")),
        "domain_profile_dependency_graph_checked_count": sum(1 for row in domain_profile_rows if row.get("index_dependency_graph_checked")),
        "domain_profile_semantic_governance_checked_count": sum(1 for row in domain_profile_rows if row.get("semantic_governance_checked")),
        "domain_profile_routing_profile_checked_count": sum(1 for row in domain_profile_rows if row.get("routing_profile_checked")),
        "domain_profile_checked_count": len(
            [
                row
                for row in domain_profiles
                if row.get("positive_arm")
                and row.get("negative_arm")
                and len(row.get("cross_domain_edges") or []) >= 2
                and len(row.get("linked_foundational_loop_ids") or []) >= 2
            ]
        ),
        "domain_profile_min_edge_count": min([len(row.get("cross_domain_edges") or []) for row in domain_profiles] or [0]),
        "domain_profile_source_ref_min_count": min([len(row.get("source_material_refs") or []) for row in domain_profiles] or [0]),
        "sub_mechanism_profile_count": len(sub_profiles),
        "sub_profile_triggered_count": sum(1 for row in sub_profile_rows if row.get("triggered")),
        "sub_profile_reviewed_count": sum(1 for row in sub_profile_rows if row.get("reviewed")),
        "sub_profile_quarter_node_count": sum(1 for row in sub_profile_rows if row.get("quarter_node_entered")),
        "sub_profile_positive_arm_checked_count": sum(1 for row in sub_profile_rows if row.get("positive_arm_checked")),
        "sub_profile_negative_arm_checked_count": sum(1 for row in sub_profile_rows if row.get("negative_arm_checked")),
        "sub_profile_constraint_profile_checked_count": sum(
            1
            for row in sub_profile_rows
            if row.get("lag_profile_checked")
            and row.get("saturation_rule_checked")
            and row.get("conservation_gate_checked")
            and row.get("review_strategy_checked")
        ),
        "sub_profile_four_constraint_fields_checked_count": sum(1 for row in sub_profile_rows if row.get("four_constraint_fields_checked")),
        "sub_profile_dependency_graph_checked_count": sum(1 for row in sub_profile_rows if row.get("index_dependency_graph_checked")),
        "sub_profile_semantic_governance_checked_count": sum(1 for row in sub_profile_rows if row.get("semantic_governance_checked")),
        "sub_profile_routing_profile_checked_count": sum(1 for row in sub_profile_rows if row.get("routing_profile_checked")),
        "sub_profile_checked_count": len(
            [
                row
                for row in sub_profiles
                if row.get("positive_arm")
                and row.get("negative_arm")
                and len(row.get("cross_domain_edges") or []) >= 2
                and len(row.get("linked_foundational_loop_ids") or []) >= 2
            ]
        ),
        "sub_profile_min_edge_count": min([len(row.get("cross_domain_edges") or []) for row in sub_profiles] or [0]),
        "sub_profile_source_ref_min_count": min([len(row.get("source_material_refs") or []) for row in sub_profiles] or [0]),
        "sub_profile_settlement_admission_count": len(
            [row for row in sub_profiles if MechanismValidator._admission_passed(row)]
        ),
        "sub_profile_edge_settlement_admission_min_count": min(
            [
                len([edge for edge in row.get("cross_domain_edges") or [] if MechanismValidator._admission_passed(edge)])
                for row in sub_profiles
            ]
            or [0]
        ),
        "sub_profile_backend_settlement_checked_count": sum(1 for row in sub_profile_rows if row.get("backend_settlement_checked")),
        "sub_profile_edge_backend_settlement_min_count": min([row.get("edge_backend_settlement_count") for row in sub_profile_rows] or [0]),
        "domain_profile_settlement_admission_count": len(
            [row for row in domain_profiles if MechanismValidator._admission_passed(row)]
        ),
        "domain_profile_edge_settlement_admission_min_count": min(
            [
                len([edge for edge in row.get("cross_domain_edges") or [] if MechanismValidator._admission_passed(edge)])
                for row in domain_profiles
            ]
            or [0]
        ),
        "domain_profile_backend_settlement_checked_count": sum(1 for row in domain_profile_rows if row.get("backend_settlement_checked")),
        "domain_profile_edge_backend_settlement_min_count": min([row.get("edge_backend_settlement_count") for row in domain_profile_rows] or [0]),
        "domain_profile_time_reversal_count": len(
            [row for row in domain_profiles if row.get("time_horizon_effects", {}).get("reversal_allowed") is True]
        ),
        "domain_profile_bivalent_condition_count": len(
            [
                row
                for row in domain_profiles
                if row.get("bivalent_condition_profile", {}).get("positive_conditions")
                and row.get("bivalent_condition_profile", {}).get("negative_conditions")
            ]
        ),
        "domain_profile_cycle_resolution_count": len(
            [row for row in domain_profiles if row.get("cycle_resolution_policy", {}).get("order") == list(CYCLE_RESOLUTION_ORDER)]
        ),
        "sub_profile_time_reversal_count": len(
            [row for row in sub_profiles if row.get("time_horizon_effects", {}).get("reversal_allowed") is True]
        ),
        "sub_profile_bivalent_condition_count": len(
            [
                row
                for row in sub_profiles
                if row.get("bivalent_condition_profile", {}).get("positive_conditions")
                and row.get("bivalent_condition_profile", {}).get("negative_conditions")
            ]
        ),
        "sub_profile_cycle_resolution_count": len(
            [row for row in sub_profiles if row.get("cycle_resolution_policy", {}).get("order") == list(CYCLE_RESOLUTION_ORDER)]
        ),
        "common_loop_count": len(common_loops),
        "common_loop_triggered_count": sum(1 for row in common_loop_rows if row.get("triggered")),
        "common_loop_reviewed_count": sum(1 for row in common_loop_rows if row.get("reviewed")),
        "common_loop_quarter_node_count": sum(1 for row in common_loop_rows if row.get("quarter_node_entered")),
        "common_loop_positive_arm_checked_count": sum(1 for row in common_loop_rows if row.get("positive_arm_checked")),
        "common_loop_negative_arm_checked_count": sum(1 for row in common_loop_rows if row.get("negative_arm_checked")),
        "common_loop_edge_arm_checked_count": sum(1 for row in common_loop_rows if row.get("edge_arm_profile_checked")),
        "common_loop_time_reversal_checked_count": sum(1 for row in common_loop_rows if row.get("time_reversal_checked")),
        "common_loop_bivalent_condition_checked_count": sum(1 for row in common_loop_rows if row.get("bivalent_condition_checked")),
        "common_loop_cycle_resolution_checked_count": sum(1 for row in common_loop_rows if row.get("cycle_resolution_checked")),
        "common_loop_runtime_ref_checked_count": sum(1 for row in common_loop_rows if row.get("runtime_audit_packet_ref")),
        "common_loop_dependency_graph_checked_count": sum(1 for row in common_loop_rows if row.get("index_dependency_graph_checked")),
        "common_loop_test_scenario_checked_count": sum(1 for row in common_loop_rows if row.get("test_scenarios_checked")),
        "common_loop_routing_profile_checked_count": sum(1 for row in common_loop_rows if row.get("routing_profile_checked")),
        "common_loop_settlement_admission_count": sum(1 for row in common_loop_rows if row.get("settlement_admission_checked")),
        "common_loop_backend_settlement_checked_count": sum(1 for row in common_loop_rows if row.get("backend_settlement_checked")),
        "objective_loop_count": len(objective_loops),
        "objective_loop_triggered_count": sum(1 for row in objective_loop_rows if row.get("triggered")),
        "objective_loop_reviewed_count": sum(1 for row in objective_loop_rows if row.get("reviewed")),
        "objective_loop_quarter_node_count": sum(1 for row in objective_loop_rows if row.get("quarter_node_entered")),
        "objective_loop_positive_arm_checked_count": sum(1 for row in objective_loop_rows if row.get("positive_arm_checked")),
        "objective_loop_negative_arm_checked_count": sum(1 for row in objective_loop_rows if row.get("negative_arm_checked")),
        "objective_loop_edge_arm_checked_count": sum(1 for row in objective_loop_rows if row.get("edge_arm_profile_checked")),
        "objective_loop_time_reversal_checked_count": sum(1 for row in objective_loop_rows if row.get("time_reversal_checked")),
        "objective_loop_bivalent_condition_checked_count": sum(1 for row in objective_loop_rows if row.get("bivalent_condition_checked")),
        "objective_loop_cycle_resolution_checked_count": sum(1 for row in objective_loop_rows if row.get("cycle_resolution_checked")),
        "objective_loop_runtime_ref_checked_count": sum(1 for row in objective_loop_rows if row.get("runtime_audit_packet_ref")),
        "objective_loop_dependency_graph_checked_count": sum(1 for row in objective_loop_rows if row.get("index_dependency_graph_checked")),
        "objective_loop_test_scenario_checked_count": sum(1 for row in objective_loop_rows if row.get("test_scenarios_checked")),
        "objective_loop_routing_profile_checked_count": sum(1 for row in objective_loop_rows if row.get("routing_profile_checked")),
        "objective_loop_settlement_admission_count": sum(1 for row in objective_loop_rows if row.get("settlement_admission_checked")),
        "objective_loop_backend_settlement_checked_count": sum(1 for row in objective_loop_rows if row.get("backend_settlement_checked")),
        "historical_pressure_count": len(historical_sources),
        "historical_pressure_triggered_count": sum(1 for row in historical_pressure_rows if row.get("triggered")),
        "historical_pressure_reviewed_count": sum(1 for row in historical_pressure_rows if row.get("reviewed")),
        "historical_pressure_quarter_node_count": sum(1 for row in historical_pressure_rows if row.get("quarter_node_entered") and row.get("quarter_id") == row.get("expected_quarter_id")),
        "historical_pressure_alternative_form_checked_count": sum(1 for row in historical_pressure_rows if row.get("alternative_form_checked")),
        "historical_pressure_no_future_actor_knowledge_checked_count": sum(1 for row in historical_pressure_rows if row.get("no_future_actor_knowledge_checked")),
        "historical_pressure_no_hardcoded_history_checked_count": sum(1 for row in historical_pressure_rows if row.get("no_hardcoded_history_checked")),
        "historical_pressure_positive_arm_checked_count": sum(1 for row in historical_pressure_rows if row.get("positive_arm_checked")),
        "historical_pressure_negative_arm_checked_count": sum(1 for row in historical_pressure_rows if row.get("negative_arm_checked")),
        "historical_pressure_bivalent_response_checked_count": sum(1 for row in historical_pressure_rows if row.get("bivalent_response_checked")),
        "historical_pressure_no_single_loss_policy_checked_count": sum(1 for row in historical_pressure_rows if row.get("no_single_loss_policy_checked")),
        "historical_pressure_min_edge_count": min([row.get("edge_count") for row in historical_pressure_rows] or [0]),
        "historical_pressure_edge_arm_profile_min_count": min([row.get("edge_arm_profile_count") for row in historical_pressure_rows] or [0]),
        "historical_pressure_edge_settlement_admission_min_count": min([row.get("edge_settlement_admission_count") for row in historical_pressure_rows] or [0]),
        "historical_pressure_edge_backend_settlement_min_count": min([row.get("edge_backend_settlement_count") for row in historical_pressure_rows] or [0]),
        "historical_pressure_dependency_graph_checked_count": sum(1 for row in historical_pressure_rows if row.get("index_dependency_graph_checked")),
        "historical_pressure_cross_domain_edges_checked_count": sum(1 for row in historical_pressure_rows if row.get("cross_domain_edges_checked")),
        "historical_pressure_routing_profile_checked_count": sum(1 for row in historical_pressure_rows if row.get("routing_profile_checked")),
        "historical_pressure_runtime_ref_checked_count": sum(1 for row in historical_pressure_rows if row.get("runtime_audit_packet_ref")),
        "historical_pressure_test_scenario_checked_count": sum(1 for row in historical_pressure_rows if row.get("test_scenarios_checked")),
        "historical_pressure_settlement_admission_count": sum(1 for row in historical_pressure_rows if row.get("settlement_admission_checked")),
        "historical_pressure_backend_settlement_checked_count": sum(1 for row in historical_pressure_rows if row.get("backend_settlement_checked")),
        "historical_pressure_entry_point_min_count": min([row.get("entry_point_count") for row in historical_pressure_rows] or [0]),
        "historical_pressure_backend_field_min_count": min([row.get("backend_field_count") for row in historical_pressure_rows] or [0]),
        "attribution_policy_count": 1 if attribution_policy else 0,
        "attribution_policy_triggered_count": 1 if attribution_policy_row.get("triggered") else 0,
        "attribution_policy_reviewed_count": 1 if attribution_policy_row.get("reviewed") else 0,
        "attribution_policy_quarter_node_count": 1 if attribution_policy_row.get("quarter_node_entered") else 0,
        "attribution_policy_gate_checked_count": attribution_policy_row.get("checked_gate_count") or 0,
        "attribution_policy_required_gate_count": attribution_policy_row.get("required_gate_count") or 0,
        "attribution_policy_bivalent_arm_checked_count": 1
        if attribution_policy_row.get("positive_arm_checked") and attribution_policy_row.get("negative_arm_checked")
        else 0,
        "attribution_policy_runtime_ref_checked_count": 1 if attribution_policy_row.get("runtime_audit_packet_ref") else 0,
        "attribution_policy_test_scenario_checked_count": 1 if attribution_policy_row.get("test_scenarios_checked") else 0,
        "attribution_policy_settlement_admission_count": 1 if attribution_policy_row.get("settlement_admission_checked") else 0,
        "attribution_policy_backend_settlement_checked_count": 1 if attribution_policy_row.get("backend_settlement_checked") else 0,
        "attribution_policy_routing_profile_checked_count": 1 if attribution_policy_row.get("routing_profile_checked") else 0,
        "llm_governance_count": 1 if llm_governance else 0,
        "llm_governance_triggered_count": 1 if llm_governance_row.get("triggered") else 0,
        "llm_governance_reviewed_count": 1 if llm_governance_row.get("reviewed") else 0,
        "llm_governance_quarter_node_count": 1 if llm_governance_row.get("quarter_node_entered") else 0,
        "llm_governance_forbidden_registry_complete_count": 1 if llm_governance_row.get("forbidden_registry_complete") else 0,
        "llm_governance_required_gate_chain_checked_count": 1 if llm_governance_row.get("required_gate_chain_checked") else 0,
        "llm_governance_engine_owner_checked_count": 1 if llm_governance_row.get("engine_flow_builder_owns_checked") else 0,
        "llm_governance_bivalent_arm_checked_count": 1
        if llm_governance_row.get("positive_arm_checked") and llm_governance_row.get("negative_arm_checked")
        else 0,
        "llm_governance_runtime_ref_checked_count": 1 if llm_governance_row.get("runtime_audit_packet_ref") else 0,
        "llm_governance_test_scenario_checked_count": 1 if llm_governance_row.get("test_scenarios_checked") else 0,
        "llm_governance_settlement_admission_count": 1 if llm_governance_row.get("settlement_admission_checked") else 0,
        "llm_governance_backend_settlement_checked_count": 1 if llm_governance_row.get("backend_settlement_checked") else 0,
        "llm_governance_routing_profile_checked_count": 1 if llm_governance_row.get("routing_profile_checked") else 0,
        "rows": rows,
        "domain_profile_rows": domain_profile_rows,
        "sub_profile_rows": sub_profile_rows,
        "common_loop_rows": common_loop_rows,
        "objective_loop_rows": objective_loop_rows,
        "historical_pressure_rows": historical_pressure_rows,
        "attribution_policy_row": attribution_policy_row,
        "llm_governance_row": llm_governance_row,
        "validation_passed": validation.get("passed"),
        "failures": failures + (validation.get("failures") or []),
        "frontstage_visibility": "backend_audit_summary_only",
    }
    coverage["sub_mechanism_profile_b_replay_audit"] = (
        coverage["sub_profile_triggered_count"] == coverage["sub_mechanism_profile_count"]
        and coverage["sub_profile_reviewed_count"] == coverage["sub_mechanism_profile_count"]
        and coverage["sub_profile_quarter_node_count"] == coverage["sub_mechanism_profile_count"]
        and coverage["sub_profile_positive_arm_checked_count"] == coverage["sub_mechanism_profile_count"]
        and coverage["sub_profile_negative_arm_checked_count"] == coverage["sub_mechanism_profile_count"]
        and coverage["sub_profile_constraint_profile_checked_count"] == coverage["sub_mechanism_profile_count"]
        and coverage["sub_profile_settlement_admission_count"] == coverage["sub_mechanism_profile_count"]
        and coverage["sub_profile_edge_settlement_admission_min_count"] >= 2
    )
    coverage["domain_deepening_profile_b_replay_audit"] = (
        coverage["domain_profile_triggered_count"] == coverage["domain_deepening_profile_count"]
        and coverage["domain_profile_reviewed_count"] == coverage["domain_deepening_profile_count"]
        and coverage["domain_profile_quarter_node_count"] == coverage["domain_deepening_profile_count"]
        and coverage["domain_profile_positive_arm_checked_count"] == coverage["domain_deepening_profile_count"]
        and coverage["domain_profile_negative_arm_checked_count"] == coverage["domain_deepening_profile_count"]
        and coverage["domain_profile_constraint_profile_checked_count"] == coverage["domain_deepening_profile_count"]
        and coverage["domain_profile_settlement_admission_count"] == coverage["domain_deepening_profile_count"]
        and coverage["domain_profile_edge_settlement_admission_min_count"] >= 2
    )
    coverage["lag_saturation_conservation_review_b_replay_audit"] = (
        coverage["constraint_profile_checked_count"] == coverage["mechanism_count"]
        and coverage["domain_profile_constraint_profile_checked_count"] == coverage["domain_deepening_profile_count"]
        and coverage["sub_profile_constraint_profile_checked_count"] == coverage["sub_mechanism_profile_count"]
    )
    coverage["resource_procedure_organization_time_b_replay_audit"] = (
        coverage["four_constraint_fields_checked_count"] == coverage["mechanism_count"]
        and coverage["domain_profile_four_constraint_fields_checked_count"] == coverage["domain_deepening_profile_count"]
        and coverage["sub_profile_four_constraint_fields_checked_count"] == coverage["sub_mechanism_profile_count"]
    )
    coverage["index_dependency_graph_edge_schema_b_replay_audit"] = (
        coverage["dependency_graph_checked_count"] == coverage["mechanism_count"]
        and coverage["domain_profile_dependency_graph_checked_count"] == coverage["domain_deepening_profile_count"]
        and coverage["sub_profile_dependency_graph_checked_count"] == coverage["sub_mechanism_profile_count"]
        and coverage["common_loop_dependency_graph_checked_count"] == coverage["common_loop_count"]
        and coverage["objective_loop_dependency_graph_checked_count"] == coverage["objective_loop_count"]
    )
    coverage["semantic_governance_b_replay_audit"] = (
        coverage["semantic_governance_checked_count"] == coverage["mechanism_count"]
        and coverage["domain_profile_semantic_governance_checked_count"] == coverage["domain_deepening_profile_count"]
        and coverage["sub_profile_semantic_governance_checked_count"] == coverage["sub_mechanism_profile_count"]
    )
    coverage["routing_profile_b_replay_audit"] = (
        coverage["routing_profile_checked_count"] == coverage["mechanism_count"]
        and coverage["domain_profile_routing_profile_checked_count"] == coverage["domain_deepening_profile_count"]
        and coverage["sub_profile_routing_profile_checked_count"] == coverage["sub_mechanism_profile_count"]
        and coverage["common_loop_routing_profile_checked_count"] == coverage["common_loop_count"]
        and coverage["objective_loop_routing_profile_checked_count"] == coverage["objective_loop_count"]
        and coverage["historical_pressure_routing_profile_checked_count"] == coverage["historical_pressure_count"]
        and coverage["attribution_policy_routing_profile_checked_count"] == coverage["attribution_policy_count"]
        and coverage["llm_governance_routing_profile_checked_count"] == coverage["llm_governance_count"]
    )
    coverage["backend_settlement_participation_b_replay_audit"] = (
        coverage["backend_settlement_checked_count"] == coverage["mechanism_count"]
        and coverage["edge_backend_settlement_min_count"] >= 2
        and coverage["domain_profile_backend_settlement_checked_count"] == coverage["domain_deepening_profile_count"]
        and coverage["domain_profile_edge_backend_settlement_min_count"] >= 2
        and coverage["sub_profile_backend_settlement_checked_count"] == coverage["sub_mechanism_profile_count"]
        and coverage["sub_profile_edge_backend_settlement_min_count"] >= 2
        and coverage["common_loop_backend_settlement_checked_count"] == coverage["common_loop_count"]
        and coverage["objective_loop_backend_settlement_checked_count"] == coverage["objective_loop_count"]
        and coverage["historical_pressure_backend_settlement_checked_count"] == coverage["historical_pressure_count"]
        and coverage["historical_pressure_edge_backend_settlement_min_count"] >= 2
        and coverage["attribution_policy_backend_settlement_checked_count"] == coverage["attribution_policy_count"]
        and coverage["llm_governance_backend_settlement_checked_count"] == coverage["llm_governance_count"]
    )
    coverage["common_objective_loop_b_replay_audit"] = (
        coverage["common_loop_triggered_count"] == coverage["common_loop_count"]
        and coverage["common_loop_reviewed_count"] == coverage["common_loop_count"]
        and coverage["common_loop_quarter_node_count"] == coverage["common_loop_count"]
        and coverage["common_loop_positive_arm_checked_count"] == coverage["common_loop_count"]
        and coverage["common_loop_negative_arm_checked_count"] == coverage["common_loop_count"]
        and coverage["common_loop_edge_arm_checked_count"] == coverage["common_loop_count"]
        and coverage["common_loop_time_reversal_checked_count"] == coverage["common_loop_count"]
        and coverage["common_loop_bivalent_condition_checked_count"] == coverage["common_loop_count"]
        and coverage["common_loop_cycle_resolution_checked_count"] == coverage["common_loop_count"]
        and coverage["common_loop_runtime_ref_checked_count"] == coverage["common_loop_count"]
        and coverage["common_loop_dependency_graph_checked_count"] == coverage["common_loop_count"]
        and coverage["common_loop_test_scenario_checked_count"] == coverage["common_loop_count"]
        and coverage["common_loop_settlement_admission_count"] == coverage["common_loop_count"]
        and coverage["common_loop_backend_settlement_checked_count"] == coverage["common_loop_count"]
        and coverage["objective_loop_triggered_count"] == coverage["objective_loop_count"]
        and coverage["objective_loop_reviewed_count"] == coverage["objective_loop_count"]
        and coverage["objective_loop_quarter_node_count"] == coverage["objective_loop_count"]
        and coverage["objective_loop_positive_arm_checked_count"] == coverage["objective_loop_count"]
        and coverage["objective_loop_negative_arm_checked_count"] == coverage["objective_loop_count"]
        and coverage["objective_loop_edge_arm_checked_count"] == coverage["objective_loop_count"]
        and coverage["objective_loop_time_reversal_checked_count"] == coverage["objective_loop_count"]
        and coverage["objective_loop_bivalent_condition_checked_count"] == coverage["objective_loop_count"]
        and coverage["objective_loop_cycle_resolution_checked_count"] == coverage["objective_loop_count"]
        and coverage["objective_loop_runtime_ref_checked_count"] == coverage["objective_loop_count"]
        and coverage["objective_loop_dependency_graph_checked_count"] == coverage["objective_loop_count"]
        and coverage["objective_loop_test_scenario_checked_count"] == coverage["objective_loop_count"]
        and coverage["objective_loop_settlement_admission_count"] == coverage["objective_loop_count"]
        and coverage["objective_loop_backend_settlement_checked_count"] == coverage["objective_loop_count"]
    )
    coverage["historical_pressure_b_replay_audit"] = (
        coverage["historical_pressure_triggered_count"] == coverage["historical_pressure_count"]
        and coverage["historical_pressure_reviewed_count"] == coverage["historical_pressure_count"]
        and coverage["historical_pressure_quarter_node_count"] == coverage["historical_pressure_count"]
        and coverage["historical_pressure_alternative_form_checked_count"] == coverage["historical_pressure_count"]
        and coverage["historical_pressure_no_future_actor_knowledge_checked_count"] == coverage["historical_pressure_count"]
        and coverage["historical_pressure_no_hardcoded_history_checked_count"] == coverage["historical_pressure_count"]
        and coverage["historical_pressure_positive_arm_checked_count"] == coverage["historical_pressure_count"]
        and coverage["historical_pressure_negative_arm_checked_count"] == coverage["historical_pressure_count"]
        and coverage["historical_pressure_bivalent_response_checked_count"] == coverage["historical_pressure_count"]
        and coverage["historical_pressure_no_single_loss_policy_checked_count"] == coverage["historical_pressure_count"]
        and coverage["historical_pressure_min_edge_count"] >= 2
        and coverage["historical_pressure_edge_arm_profile_min_count"] >= 2
        and coverage["historical_pressure_edge_settlement_admission_min_count"] >= 2
        and coverage["historical_pressure_edge_backend_settlement_min_count"] >= 2
        and coverage["historical_pressure_dependency_graph_checked_count"] == coverage["historical_pressure_count"]
        and coverage["historical_pressure_cross_domain_edges_checked_count"] == coverage["historical_pressure_count"]
        and coverage["historical_pressure_runtime_ref_checked_count"] == coverage["historical_pressure_count"]
        and coverage["historical_pressure_test_scenario_checked_count"] == coverage["historical_pressure_count"]
        and coverage["historical_pressure_settlement_admission_count"] == coverage["historical_pressure_count"]
        and coverage["historical_pressure_backend_settlement_checked_count"] == coverage["historical_pressure_count"]
        and coverage["historical_pressure_entry_point_min_count"] >= 1
        and coverage["historical_pressure_backend_field_min_count"] >= 1
    )
    coverage["historical_pressure_bivalent_response_b_replay_audit"] = (
        coverage["historical_pressure_b_replay_audit"]
        and coverage["historical_pressure_bivalent_response_checked_count"] == coverage["historical_pressure_count"]
        and coverage["historical_pressure_no_single_loss_policy_checked_count"] == coverage["historical_pressure_count"]
    )
    coverage["historical_pressure_cross_domain_edge_b_replay_audit"] = (
        coverage["historical_pressure_b_replay_audit"]
        and coverage["historical_pressure_min_edge_count"] >= 2
        and coverage["historical_pressure_edge_arm_profile_min_count"] >= 2
        and coverage["historical_pressure_edge_settlement_admission_min_count"] >= 2
        and coverage["historical_pressure_edge_backend_settlement_min_count"] >= 2
        and coverage["historical_pressure_dependency_graph_checked_count"] == coverage["historical_pressure_count"]
        and coverage["historical_pressure_cross_domain_edges_checked_count"] == coverage["historical_pressure_count"]
    )
    coverage["attribution_policy_b_replay_audit"] = (
        coverage["attribution_policy_triggered_count"] == coverage["attribution_policy_count"] == 1
        and coverage["attribution_policy_reviewed_count"] == 1
        and coverage["attribution_policy_quarter_node_count"] == 1
        and coverage["attribution_policy_gate_checked_count"] == coverage["attribution_policy_required_gate_count"] >= 7
        and coverage["attribution_policy_bivalent_arm_checked_count"] == 1
        and coverage["attribution_policy_runtime_ref_checked_count"] == 1
        and coverage["attribution_policy_test_scenario_checked_count"] == 1
        and coverage["attribution_policy_settlement_admission_count"] == 1
        and coverage["attribution_policy_backend_settlement_checked_count"] == 1
        and coverage["attribution_policy_routing_profile_checked_count"] == 1
    )
    coverage["llm_governance_b_replay_audit"] = (
        coverage["llm_governance_triggered_count"] == coverage["llm_governance_count"] == 1
        and coverage["llm_governance_reviewed_count"] == 1
        and coverage["llm_governance_quarter_node_count"] == 1
        and coverage["llm_governance_forbidden_registry_complete_count"] == 1
        and coverage["llm_governance_required_gate_chain_checked_count"] == 1
        and coverage["llm_governance_engine_owner_checked_count"] == 1
        and coverage["llm_governance_bivalent_arm_checked_count"] == 1
        and coverage["llm_governance_runtime_ref_checked_count"] == 1
        and coverage["llm_governance_test_scenario_checked_count"] == 1
        and coverage["llm_governance_settlement_admission_count"] == 1
        and coverage["llm_governance_backend_settlement_checked_count"] == 1
        and coverage["llm_governance_routing_profile_checked_count"] == 1
    )
    coverage["domain_profile_replay_digest"] = stable_digest(
        [
            {
                "profile_id": row.get("profile_id"),
                "trigger_month_id": row.get("trigger_month_id"),
                "review_month_id": row.get("review_month_id"),
                "quarter_id": row.get("quarter_id"),
                "triggered": row.get("triggered"),
                "reviewed": row.get("reviewed"),
                "quarter_node_entered": row.get("quarter_node_entered"),
            }
            for row in domain_profile_rows
        ],
        24,
    )
    coverage["sub_profile_replay_digest"] = stable_digest(
        [
            {
                "profile_id": row.get("profile_id"),
                "trigger_month_id": row.get("trigger_month_id"),
                "review_month_id": row.get("review_month_id"),
                "quarter_id": row.get("quarter_id"),
                "triggered": row.get("triggered"),
                "reviewed": row.get("reviewed"),
                "quarter_node_entered": row.get("quarter_node_entered"),
            }
            for row in sub_profile_rows
        ],
        24,
    )
    coverage["common_objective_loop_replay_digest"] = stable_digest(
        [
            {
                "loop_id": row.get("loop_id"),
                "row_kind": row.get("row_kind"),
                "trigger_month_id": row.get("trigger_month_id"),
                "review_month_id": row.get("review_month_id"),
                "quarter_id": row.get("quarter_id"),
                "triggered": row.get("triggered"),
                "reviewed": row.get("reviewed"),
                "quarter_node_entered": row.get("quarter_node_entered"),
            }
            for row in common_loop_rows + objective_loop_rows
        ],
        24,
    )
    coverage["historical_pressure_replay_digest"] = stable_digest(
        [
            {
                "pressure_id": row.get("pressure_id"),
                "trigger_month_id": row.get("trigger_month_id"),
                "review_month_id": row.get("review_month_id"),
                "quarter_id": row.get("quarter_id"),
                "triggered": row.get("triggered"),
                "reviewed": row.get("reviewed"),
                "quarter_node_entered": row.get("quarter_node_entered"),
                "no_hardcoded_history_checked": row.get("no_hardcoded_history_checked"),
                "bivalent_response_checked": row.get("bivalent_response_checked"),
                "no_single_loss_policy_checked": row.get("no_single_loss_policy_checked"),
                "edge_count": row.get("edge_count"),
                "index_dependency_graph_checked": row.get("index_dependency_graph_checked"),
                "cross_domain_edges_checked": row.get("cross_domain_edges_checked"),
            }
            for row in historical_pressure_rows
        ],
        24,
    )
    coverage["attribution_policy_replay_digest"] = stable_digest(attribution_policy_row, 24)
    coverage["llm_governance_replay_digest"] = stable_digest(llm_governance_row, 24)
    if coverage["domain_deepening_profile_count"] != len(PRIMARY_REQUIRED_DOMAINS):
        coverage["failures"].append("domain deepening profile coverage count mismatch")
    if coverage["domain_profile_checked_count"] != coverage["domain_deepening_profile_count"]:
        coverage["failures"].append("domain deepening profile coverage check failed")
    if coverage["domain_profile_triggered_count"] != coverage["domain_deepening_profile_count"]:
        coverage["failures"].append("domain deepening profile replay trigger coverage check failed")
    if coverage["domain_profile_reviewed_count"] != coverage["domain_deepening_profile_count"]:
        coverage["failures"].append("domain deepening profile replay review coverage check failed")
    if coverage["domain_profile_quarter_node_count"] != coverage["domain_deepening_profile_count"]:
        coverage["failures"].append("domain deepening profile replay quarter coverage check failed")
    if coverage["domain_profile_positive_arm_checked_count"] != coverage["domain_deepening_profile_count"]:
        coverage["failures"].append("domain deepening profile positive arm replay check failed")
    if coverage["domain_profile_negative_arm_checked_count"] != coverage["domain_deepening_profile_count"]:
        coverage["failures"].append("domain deepening profile negative arm replay check failed")
    if not coverage["domain_deepening_profile_b_replay_audit"]:
        coverage["failures"].append("domain deepening profile B replay audit failed")
    if coverage["domain_profile_min_edge_count"] < 2:
        coverage["failures"].append("domain deepening profile edge floor failed")
    if coverage["local_source_material_available_count"] != coverage["local_source_material_count"]:
        coverage["failures"].append("local source material availability check failed")
    if coverage["source_material_ref_min_count"] < 5:
        coverage["failures"].append("mechanism source material ref floor failed")
    if coverage["domain_profile_source_ref_min_count"] < 5:
        coverage["failures"].append("domain profile source material ref floor failed")
    if coverage["sub_profile_checked_count"] != coverage["sub_mechanism_profile_count"]:
        coverage["failures"].append("sub mechanism profile coverage check failed")
    if coverage["sub_profile_triggered_count"] != coverage["sub_mechanism_profile_count"]:
        coverage["failures"].append("sub mechanism profile replay trigger coverage check failed")
    if coverage["sub_profile_reviewed_count"] != coverage["sub_mechanism_profile_count"]:
        coverage["failures"].append("sub mechanism profile replay review coverage check failed")
    if coverage["sub_profile_quarter_node_count"] != coverage["sub_mechanism_profile_count"]:
        coverage["failures"].append("sub mechanism profile replay quarter coverage check failed")
    if coverage["sub_profile_positive_arm_checked_count"] != coverage["sub_mechanism_profile_count"]:
        coverage["failures"].append("sub mechanism profile positive arm replay check failed")
    if coverage["sub_profile_negative_arm_checked_count"] != coverage["sub_mechanism_profile_count"]:
        coverage["failures"].append("sub mechanism profile negative arm replay check failed")
    if not coverage["sub_mechanism_profile_b_replay_audit"]:
        coverage["failures"].append("sub mechanism profile B replay audit failed")
    if coverage["sub_profile_min_edge_count"] < 2:
        coverage["failures"].append("sub mechanism profile edge floor failed")
    if coverage["sub_profile_source_ref_min_count"] < 5:
        coverage["failures"].append("sub mechanism profile source material ref floor failed")
    if coverage["settlement_admission_checked_count"] != coverage["mechanism_count"]:
        coverage["failures"].append("mechanism settlement admission coverage check failed")
    if coverage["edge_settlement_admission_min_count"] < 2:
        coverage["failures"].append("mechanism edge settlement admission coverage check failed")
    if coverage["backend_settlement_checked_count"] != coverage["mechanism_count"]:
        coverage["failures"].append("mechanism backend settlement participation coverage check failed")
    if coverage["edge_backend_settlement_min_count"] < 2:
        coverage["failures"].append("mechanism edge backend settlement participation coverage check failed")
    if coverage["domain_profile_settlement_admission_count"] != coverage["domain_deepening_profile_count"]:
        coverage["failures"].append("domain profile settlement admission coverage check failed")
    if coverage["domain_profile_edge_settlement_admission_min_count"] < 2:
        coverage["failures"].append("domain profile edge settlement admission coverage check failed")
    if coverage["domain_profile_backend_settlement_checked_count"] != coverage["domain_deepening_profile_count"]:
        coverage["failures"].append("domain profile backend settlement participation coverage check failed")
    if coverage["domain_profile_edge_backend_settlement_min_count"] < 2:
        coverage["failures"].append("domain profile edge backend settlement participation coverage check failed")
    if coverage["sub_profile_settlement_admission_count"] != coverage["sub_mechanism_profile_count"]:
        coverage["failures"].append("sub profile settlement admission coverage check failed")
    if coverage["sub_profile_edge_settlement_admission_min_count"] < 2:
        coverage["failures"].append("sub profile edge settlement admission coverage check failed")
    if coverage["sub_profile_backend_settlement_checked_count"] != coverage["sub_mechanism_profile_count"]:
        coverage["failures"].append("sub profile backend settlement participation coverage check failed")
    if coverage["sub_profile_edge_backend_settlement_min_count"] < 2:
        coverage["failures"].append("sub profile edge backend settlement participation coverage check failed")
    if coverage["time_reversal_checked_count"] != coverage["mechanism_count"]:
        coverage["failures"].append("mechanism time reversal coverage check failed")
    if coverage["bivalent_condition_checked_count"] != coverage["mechanism_count"]:
        coverage["failures"].append("mechanism bivalent condition coverage check failed")
    if coverage["cycle_resolution_checked_count"] != coverage["mechanism_count"]:
        coverage["failures"].append("mechanism cycle resolution coverage check failed")
    if coverage["dependency_graph_checked_count"] != coverage["mechanism_count"]:
        coverage["failures"].append("mechanism dependency graph edge schema coverage check failed")
    if coverage["constraint_profile_checked_count"] != coverage["mechanism_count"]:
        coverage["failures"].append("mechanism lag/saturation/conservation/review coverage check failed")
    if coverage["four_constraint_fields_checked_count"] != coverage["mechanism_count"]:
        coverage["failures"].append("mechanism resource/procedure/organization/time coverage check failed")
    if coverage["semantic_governance_checked_count"] != coverage["mechanism_count"]:
        coverage["failures"].append("mechanism semantic governance replay coverage check failed")
    if coverage["domain_profile_time_reversal_count"] != coverage["domain_deepening_profile_count"]:
        coverage["failures"].append("domain profile time reversal coverage check failed")
    if coverage["domain_profile_bivalent_condition_count"] != coverage["domain_deepening_profile_count"]:
        coverage["failures"].append("domain profile bivalent condition coverage check failed")
    if coverage["domain_profile_cycle_resolution_count"] != coverage["domain_deepening_profile_count"]:
        coverage["failures"].append("domain profile cycle resolution coverage check failed")
    if coverage["domain_profile_dependency_graph_checked_count"] != coverage["domain_deepening_profile_count"]:
        coverage["failures"].append("domain profile dependency graph edge schema coverage check failed")
    if coverage["domain_profile_constraint_profile_checked_count"] != coverage["domain_deepening_profile_count"]:
        coverage["failures"].append("domain profile lag/saturation/conservation/review coverage check failed")
    if coverage["domain_profile_four_constraint_fields_checked_count"] != coverage["domain_deepening_profile_count"]:
        coverage["failures"].append("domain profile resource/procedure/organization/time coverage check failed")
    if coverage["domain_profile_semantic_governance_checked_count"] != coverage["domain_deepening_profile_count"]:
        coverage["failures"].append("domain profile semantic governance replay coverage check failed")
    if coverage["sub_profile_time_reversal_count"] != coverage["sub_mechanism_profile_count"]:
        coverage["failures"].append("sub profile time reversal coverage check failed")
    if coverage["sub_profile_bivalent_condition_count"] != coverage["sub_mechanism_profile_count"]:
        coverage["failures"].append("sub profile bivalent condition coverage check failed")
    if coverage["sub_profile_cycle_resolution_count"] != coverage["sub_mechanism_profile_count"]:
        coverage["failures"].append("sub profile cycle resolution coverage check failed")
    if coverage["sub_profile_dependency_graph_checked_count"] != coverage["sub_mechanism_profile_count"]:
        coverage["failures"].append("sub profile dependency graph edge schema coverage check failed")
    if coverage["sub_profile_constraint_profile_checked_count"] != coverage["sub_mechanism_profile_count"]:
        coverage["failures"].append("sub profile lag/saturation/conservation/review coverage check failed")
    if coverage["sub_profile_four_constraint_fields_checked_count"] != coverage["sub_mechanism_profile_count"]:
        coverage["failures"].append("sub profile resource/procedure/organization/time coverage check failed")
    if coverage["sub_profile_semantic_governance_checked_count"] != coverage["sub_mechanism_profile_count"]:
        coverage["failures"].append("sub profile semantic governance replay coverage check failed")
    if not coverage["lag_saturation_conservation_review_b_replay_audit"]:
        coverage["failures"].append("lag/saturation/conservation/review B replay audit failed")
    if not coverage["resource_procedure_organization_time_b_replay_audit"]:
        coverage["failures"].append("resource/procedure/organization/time B replay audit failed")
    if not coverage["index_dependency_graph_edge_schema_b_replay_audit"]:
        coverage["failures"].append("index dependency graph edge schema B replay audit failed")
    if not coverage["semantic_governance_b_replay_audit"]:
        coverage["failures"].append("semantic governance B replay audit failed")
    if not coverage["routing_profile_b_replay_audit"]:
        coverage["failures"].append("routing profile B replay audit failed")
    if not coverage["backend_settlement_participation_b_replay_audit"]:
        coverage["failures"].append("backend settlement participation B replay audit failed")
    if not coverage["common_objective_loop_b_replay_audit"]:
        coverage["failures"].append("common and objective loop B replay audit failed")
    if not coverage["historical_pressure_b_replay_audit"]:
        coverage["failures"].append("historical pressure B replay audit failed")
    if not coverage["historical_pressure_bivalent_response_b_replay_audit"]:
        coverage["failures"].append("historical pressure bivalent response B replay audit failed")
    if not coverage["historical_pressure_cross_domain_edge_b_replay_audit"]:
        coverage["failures"].append("historical pressure cross-domain edge B replay audit failed")
    if not coverage["attribution_policy_b_replay_audit"]:
        coverage["failures"].append("attribution policy B replay audit failed")
    if not coverage["llm_governance_b_replay_audit"]:
        coverage["failures"].append("llm governance B replay audit failed")
    coverage["passed"] = not coverage["failures"]
    coverage["coverage_digest"] = stable_digest(coverage, 24)
    return coverage
