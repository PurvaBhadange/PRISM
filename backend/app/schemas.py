"""
PRISM FastAPI Pydantic Schemas
Defines request and response schemas for all PRISM surveillance and intelligence endpoints.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    status: str = "healthy"
    service: str = "PRISM Fraud Intelligence API"
    version: str = "0.1.0"
    datasets_loaded: bool = True
    operational_model: str = "XGB_NoType_Seed_0"
    graph_backend: str = "networkx"


class TypologyInfo(BaseModel):
    name: str
    alerts: int
    candidates_before_cap: int
    cap: int
    selection_order: Optional[str] = "first found in graph order"
    badge: Optional[str] = None
    search_limit_note: Optional[str] = None
    examined: Optional[Any] = None
    eligible: Optional[Any] = None
    inspected: Optional[Any] = None
    qualified: Optional[Any] = None
    emitted: Optional[int] = None
    alert_cap: Optional[int] = 50
    inspection_limit: Optional[str] = "-"


class SummaryResponse(BaseModel):
    execution_time_seconds: Optional[float] = None
    selected_model: str
    optimal_f2_threshold: float
    total_alerts: int
    tier_summary: Dict[str, int]
    recurrence_summary: Dict[str, int]
    typology_summary: Dict[str, int] = Field(default_factory=dict)
    typology_details: List[TypologyInfo] = Field(default_factory=list)
    partition_summary: Dict[str, int] = Field(default_factory=dict)
    partition_tier_summary: Dict[str, Dict[str, int]] = Field(default_factory=dict)
    out_of_sample_summary: Dict[str, Any] = Field(default_factory=dict)
    partition_volume_summary: Dict[str, Any] = Field(default_factory=dict)
    corroboration_summary: Dict[str, Any] = Field(default_factory=dict)
    total_incidents: int
    total_alert_volume: float = 0.0
    model_info: Dict[str, Any] = Field(default_factory=dict)
    last_generated_timestamp: Optional[str] = None
    test_evaluation: Optional[Dict[str, Any]] = None
    global_shap_importance: Optional[List[Dict[str, Any]]] = None


class EscalationInfo(BaseModel):
    level: int
    label: str
    window_count: int
    windows: List[int]
    primary_recurring_entity: Optional[str] = None
    missing_timestamp: bool = False
    status: str = "resolved"


class AlertItem(BaseModel):
    alert_id: str
    pattern_type: str
    severity: str
    confidence: float
    ml_score: Optional[float] = None
    entities: List[str]
    entity_names: Optional[List[str]] = None
    total_flow: float
    algorithm: Optional[str] = None
    source: str
    description: str
    recommendation: Optional[str] = None
    tier: int
    tier_label: str
    corroborated_by: List[str] = Field(default_factory=list)
    corroboration_type: str
    corroboration_caveat: Optional[str] = None
    escalation: Optional[EscalationInfo] = None
    latest_decision: Optional[DecisionRecord] = None
    partition: str = "train"
    recurrence_label: str = "Seen in 1 window"
    incident_id: Optional[str] = None


class PaginatedAlertsResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    items: List[AlertItem]


class DecisionRecord(BaseModel):
    id: int
    incident_id: str
    alert_id: Optional[str] = None
    action: str
    note: str
    user_id: int = 1
    user_role: str = "analyst"
    analyst_id: str = "analyst_1"
    timestamp: str
    prev_hash: Optional[str] = None
    row_hash: Optional[str] = None


class IncidentItem(BaseModel):
    incident_id: str
    alert_ids: List[str]
    alert_count: int
    entities: List[str]
    entity_count: int
    worst_severity: str
    primary_pattern: str
    patterns: List[str]
    max_ml_score: float
    total_flow: float
    clustering_rationale: str
    decisions: List[DecisionRecord] = Field(default_factory=list)
    partitions: List[str] = Field(default_factory=list)
    out_of_sample_alert_count: int = 0


class PaginatedIncidentsResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    items: List[IncidentItem]


class AccountOverview(BaseModel):
    account_id: str
    in_degree: int
    out_degree: int
    total_received_usd: float
    total_sent_usd: float
    net_flow_usd: float
    transaction_count: int
    active_days: int
    counterparties: List[str]
    associated_alert_ids: List[str]
    associated_incident_ids: List[str]
    is_flagged: bool


class GraphNode(BaseModel):
    id: str
    in_degree: int
    out_degree: int
    total_volume: float
    is_target: bool = False
    is_flagged: bool = False


class GraphLink(BaseModel):
    source: str
    target: str
    total_amount: float
    transaction_count: int
    is_flagged: bool = False


class GraphResponse(BaseModel):
    account_id: str
    hops: int
    node_count: int
    edge_count: int
    nodes: List[GraphNode]
    links: List[GraphLink]


class ExplanationResponse(BaseModel):
    alert_id: str
    entities: List[str]
    ml_score: float
    confidence: float
    severity: str
    tier: int
    tier_label: str
    top_shap_features: List[Dict[str, Any]]
    fired_typology_rules: List[str]
    risk_narrative: str
    caveat: str


class IncidentSummaryRequest(BaseModel):
    include_raw_transactions: bool = False


class IncidentSummaryResponse(BaseModel):
    incident_id: str
    summary_markdown: str
    referenced_alert_ids: List[str]
    referenced_account_ids: List[str]
    referenced_transaction_ids: List[str]
    requires_analyst_review: bool = True
    caveats: List[str]


class DecisionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: str = Field(..., description="Analyst action: 'escalate', 'dismiss', or 'needs-info'")
    note: str = Field(..., min_length=3, max_length=2000, description="Analyst justification note")
    alert_id: Optional[str] = Field(default=None, description="Optional alert ID if decision relates to an alert")
    incident_id: Optional[str] = Field(default=None, description="Optional incident ID if decision relates to an incident")


class UserResponse(BaseModel):
    id: int
    username: str
    role: str
    is_active: bool
    must_change_password: bool
    created_at: str


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str
    password: str


class LoginResponse(BaseModel):
    user: UserResponse
    csrf_token: str


class ChangePasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: str
    new_password: str


class AdminCreateUserRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str
    password: str
    role: str
    must_change_password: bool = False


class AdminUpdateUserRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Optional[str] = None
    is_active: Optional[bool] = None
    reset_password: Optional[str] = None


class AuditVerifyResponse(BaseModel):
    is_valid: bool
    records_evaluated: int
    head_hash: str
    error_message: Optional[str] = None
    decisions_valid: Optional[bool] = None
    assistant_valid: Optional[bool] = None
    decisions_records_evaluated: Optional[int] = None
    assistant_records_evaluated: Optional[int] = None
    assistant_head_hash: Optional[str] = None


class GroundingChecks(BaseModel):
    mandatory_phrase_present: bool
    banned_words_absent: bool
    cited_ids_valid: bool
    numeric_values_grounded: bool


class AssistantExplainRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: str = "template"
    user_notes: Optional[str] = ""


class AssistantExplainResponse(BaseModel):
    alert_id: str
    mode: str
    explanation: str
    grounding_checks: GroundingChecks
    validation_passed: bool
    validation_errors: List[str] = Field(default_factory=list)
    draft_sha256: str
    audit_event_id: Optional[int] = None


class AssistantSARDraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: str = "template"
    user_notes: Optional[str] = ""


class AssistantSARDraftResponse(BaseModel):
    incident_id: str
    mode: str
    sar_narrative: str
    grounding_checks: GroundingChecks
    validation_passed: bool
    validation_errors: List[str] = Field(default_factory=list)
    draft_sha256: str
    audit_event_id: Optional[int] = None


class AssistantMarkReviewedRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    notes: Optional[str] = ""
    draft_sha256: Optional[str] = ""


class AssistantMarkReviewedResponse(BaseModel):
    status: str
    target_id: str
    target_type: str
    user_id: int
    audit_event_id: int
    head_hash: str


