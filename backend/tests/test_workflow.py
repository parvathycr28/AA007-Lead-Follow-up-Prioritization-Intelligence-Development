from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.data.seed_leads import get_seed_scenarios
from app.services.workflow_service import WorkflowService
from app.services.audit_service import AuditService
from app.models.lead import LeadRecord
from app.services.gemini_explainer import GeminiExplainer
from app.services.llm_config import LLMConfig

client = TestClient(app)
@pytest.fixture(autouse=True)
def prevent_live_gemini_calls(monkeypatch):
    def mock_enhance(context):
        return {
            "summary": context.explanation["summary"],
            "status": "fallback",
            "provider": "gemini",
            "model": LLMConfig.MODEL,
            "reason": "test_fallback",
        }

    monkeypatch.setattr(
        GeminiExplainer,
        "enhance",
        staticmethod(mock_enhance),
    )

@pytest.mark.parametrize(
    "scenario_name, expected_action, expected_score, expected_route, expected_condition",
    [
        (
            "hot",
            "FOLLOW_UP_NOW",
            95,
            "overdue_follow_up",
            "OVERDUE_FOLLOW_UP",
        ),
        (
            "warm",
            "FOLLOW_UP_SOON",
            65,
            "follow_up_soon",
            "MODERATE_PRIORITY_SCORE",
        ),
        (
            "stale",
            "NURTURE",
            0,
            "nurture",
            "LOW_PRIORITY_SCORE",
        ),
    ],
)
def test_seed_scenario_workflow(
    scenario_name,
    expected_action,
    expected_score,
    expected_route,
    expected_condition,
):
    scenarios = get_seed_scenarios()
    scenario = scenarios[scenario_name]

    context = WorkflowService.execute(
        scenario["lead"],
        scenario["engagement_events"],
        enable_gemini_explanation=True,
    )

    assert context.final_recommendation["action"] == expected_action
    assert context.final_recommendation["priority_score"] == expected_score

    assert len(context.agent_outputs) == 5
    assert context.explanation is not None
    assert context.audit_reference is not None
    audit_record = AuditService.get(context.audit_reference)
    assert audit_record is not None
    assert audit_record.execution_trace == context.execution_trace
    gemini_audit_entry = next(
        item
        for item in audit_record.execution_trace
        if item["node"] == "gemini_explanation"
    )

    assert gemini_audit_entry["status"] == "fallback"
    assert gemini_audit_entry["provider"] == "gemini"
    assert gemini_audit_entry["model"] == LLMConfig.MODEL
    assert gemini_audit_entry["reason"] == "test_fallback"
    assert gemini_audit_entry["latency_ms"] == "0"
    assert any(
        item["node"] == "intake_router"
        and item.get("route") == "recency"
        and item.get("condition") == "INTAKE_VALID"
        for item in audit_record.execution_trace
    )

    assert any(
        item["node"] == "priority_router"
        and item.get("route") == expected_route
        and item.get("condition") == expected_condition
        for item in audit_record.execution_trace
    )

    assert audit_record.execution_trace[-1] == {
        "node": "explanation_audit",
        "status": "completed",
    }

    assert context.errors == []

    actual_nodes = [
        item["node"]
        for item in context.execution_trace
    ]

    assert actual_nodes == [
        "build_context",
        "lead_intake",
        "intake_router",
        "recency",
        "engagement",
        "fit_sla",
        "priority_decision",
        "priority_router",
        expected_route,
        "build_explanation",
        "gemini_explanation",
        "explanation_audit",
    ]
    intake_route = next(
        item
        for item in context.execution_trace
        if item["node"] == "intake_router"
    )

    assert intake_route["route"] == "recency"
    assert intake_route["condition"] == "INTAKE_VALID"

    priority_route = next(
        item
        for item in context.execution_trace
        if item["node"] == "priority_router"
    )

    assert priority_route["route"] == expected_route
    assert priority_route["condition"] == expected_condition

    assert all(
        item["status"] in ("completed", "selected", "fallback")
        for item in context.execution_trace
    )

def test_scenario_listing_api():
    response = client.get("/api/leads/scenarios")

    assert response.status_code == 200

    data = response.json()

    assert set(data.keys()) == {"hot", "warm", "stale"}


@pytest.mark.parametrize(
    "scenario_name, expected_action",
    [
        ("hot", "FOLLOW_UP_NOW"),
        ("warm", "FOLLOW_UP_SOON"),
        ("stale", "NURTURE"),
    ],
)
def test_scenario_execution_api(scenario_name, expected_action):
    response = client.post(
        f"/api/leads/scenarios/{scenario_name}/run"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["recommendation"]["action"] == expected_action
    assert data["explanation"] is not None
    assert data["audit_reference"] is not None
    assert data["errors"] == []


def test_unknown_scenario_returns_404():
    response = client.post(
        "/api/leads/scenarios/unknown/run"
    )

    assert response.status_code == 404


def test_missing_contact_returns_request_data():
    lead = LeadRecord(
        lead_id="LEAD-TEST-INVALID",
        source="Website",
        created_at="2026-11-08T10:00:00Z",
        stage="New",
        contact_available=False,
    )

    context = WorkflowService.execute(
        lead,
        enable_gemini_explanation=True,
    )

    assert context.final_recommendation["action"] == "REQUEST_DATA"
    assert context.explanation is not None
    assert context.audit_reference is not None
    assert context.errors

    actual_trace = context.execution_trace

    assert [
        (item["node"], item["status"])
        for item in actual_trace
    ] == [
        ("build_context", "completed"),
        ("lead_intake", "completed"),
        ("intake_router", "selected"),
        ("request_data", "completed"),
        ("build_explanation", "completed"),
        ("gemini_explanation", "fallback"),
        ("explanation_audit", "completed"),
    ]
    intake_route = next(
        item
        for item in actual_trace
        if item["node"] == "intake_router"
    )

    assert intake_route["route"] == "request_data"
    assert intake_route["condition"] == "MISSING_MANDATORY_DATA"

    assert list(context.agent_outputs.keys()) == ["lead_intake"]

def test_high_priority_score_uses_high_priority_route():
    from datetime import datetime, timezone, timedelta

    from app.models.lead import EngagementEvent

    now = datetime.now(timezone.utc)

    lead = LeadRecord(
        lead_id="LEAD-TEST-HIGH",
        source="Website",
        created_at=now - timedelta(days=2),
        last_contact_at=now - timedelta(days=1),
        declared_need="Enterprise software",
        stage="Qualified",
        contact_available=True,
        pending_follow_up=False,
    )

    events = [
        EngagementEvent(
            event_id=f"HIGH-E{i}",
            event_type=event_type,
            occurred_at=now - timedelta(hours=i),
        )
        for i, event_type in enumerate(
            [
                "inquiry",
                "email_response",
                "meeting_attended",
                "follow_up_response",
            ],
            start=1,
        )
    ]

    context = WorkflowService.execute(
        lead,
        events,
        enable_gemini_explanation=True,
    )

    assert context.final_recommendation["action"] == "FOLLOW_UP_NOW"
    assert context.final_recommendation["priority_score"] == 100
    assert context.final_recommendation["triggered_rules"] == [
        "HIGH_PRIORITY_SCORE"
    ]

    priority_route = next(
        item
        for item in context.execution_trace
        if item["node"] == "priority_router"
    )

    assert priority_route["route"] == "high_priority"
    assert priority_route["condition"] == "HIGH_PRIORITY_SCORE"

    assert any(
        item["node"] == "high_priority"
        and item["status"] == "completed"
        for item in context.execution_trace
    )

    assert context.explanation is not None
    assert context.audit_reference is not None
    assert context.errors == []
    gemini_trace = next(
        item
        for item in context.execution_trace
        if item["node"] == "gemini_explanation"
    )

    assert gemini_trace["status"] == "fallback"
    assert gemini_trace["provider"] == "gemini"
    assert gemini_trace["reason"] == "test_fallback"

def test_missing_contact_is_not_a_workflow_failure():
    lead = LeadRecord(
        lead_id="LEAD-STATUS-INVALID",
        source="Website",
        created_at="2026-11-08T10:00:00Z",
        stage="New",
        contact_available=False,
    )

    context = WorkflowService.execute(
        lead,
        record_demo_audit=False,
    )

    assert context.workflow_status == "completed"
    assert context.final_recommendation["action"] == "REQUEST_DATA"
    assert context.audit_reference is None


def test_agent_exception_marks_workflow_as_failed(monkeypatch):
    from app.agents.recency_agent import RecencyAgent

    def raise_agent_error(context):
        raise RuntimeError("Simulated agent failure")

    monkeypatch.setattr(
        RecencyAgent,
        "run",
        staticmethod(raise_agent_error),
    )

    scenario = get_seed_scenarios()["hot"]

    context = WorkflowService.execute(
        scenario["lead"],
        scenario["engagement_events"],
        record_demo_audit=False,
    )

    assert context.workflow_status == "failed"
    assert "Simulated agent failure" in context.errors
    assert context.final_recommendation is None
    assert any(
        item["node"] == "workflow_error"
        for item in context.execution_trace
    )
    assert context.audit_reference is None


def test_recency_agent_uses_workflow_started_at_as_fixed_as_of():
    from datetime import datetime, timezone, timedelta

    from app.agents.recency_agent import RecencyAgent
    from app.models.workflow import WorkflowContext

    as_of = datetime(2026, 11, 26, 12, 0, tzinfo=timezone.utc)

    lead = LeadRecord(
        lead_id="LEAD-AS-OF-TEST",
        source="Website",
        created_at=as_of - timedelta(days=20),
        last_contact_at=as_of - timedelta(days=8),
        stage="Qualified",
    )

    context = WorkflowContext(
        lead_record=lead,
        started_at=as_of,
    )

    result = RecencyAgent.run(context)

    assert result.days_since_last_contact == 8
    assert result.score == 20
    assert context.recency_score == 20


@pytest.mark.parametrize(
    "due_offset, expected_flag",
    [
        (timedelta(0), False),
        (timedelta(microseconds=-1), True),
    ],
)
def test_follow_up_due_boundary_uses_workflow_started_at(
    due_offset,
    expected_flag,
):
    from datetime import datetime, timezone, timedelta

    from app.agents.fit_sla_agent import FitSLAAgent
    from app.models.workflow import WorkflowContext

    as_of = datetime(2026, 11, 26, 12, 0, tzinfo=timezone.utc)

    lead = LeadRecord(
        lead_id="LEAD-DUE-BOUNDARY",
        source="Website",
        created_at=as_of - timedelta(days=1),
        stage="Qualified",
        pending_follow_up=True,
        follow_up_due_at=as_of + due_offset,
    )

    context = WorkflowContext(
        lead_record=lead,
        started_at=as_of,
    )

    result = FitSLAAgent.run(context)

    assert ("FOLLOW_UP_OVERDUE" in result.sla_flags) is expected_flag


def test_workflow_defaults_to_gemini_disabled(monkeypatch):
    def fail_if_called(context):
        raise AssertionError(
            "Gemini must not be called when explanation is disabled by default."
        )

    monkeypatch.setattr(
        GeminiExplainer,
        "enhance",
        staticmethod(fail_if_called),
    )
    monkeypatch.setattr(LLMConfig, "EXPLANATION_ENABLED", False)
    monkeypatch.setattr(LLMConfig, "PROVIDER", "gemini")
    monkeypatch.setattr(LLMConfig, "API_KEY", "test-key")

    scenario = get_seed_scenarios()["hot"]

    context = WorkflowService.execute(
        scenario["lead"],
        scenario["engagement_events"],
        record_demo_audit=False,
    )

    assert context.workflow_status == "completed"
    assert context.final_recommendation["action"] == "FOLLOW_UP_NOW"
    assert context.explanation is not None

    gemini_trace = [
        item
        for item in context.execution_trace
        if item["node"] == "gemini_explanation"
    ]

    assert len(gemini_trace) == 1
    assert gemini_trace[0]["status"] == "skipped"
    assert gemini_trace[0]["reason"] == "disabled_by_configuration"


def test_deterministic_workflow_skips_gemini(monkeypatch):
    from app.data.seed_leads import get_seed_scenarios

    def fail_if_called(context):
        raise AssertionError(
            "Gemini must not be called during deterministic evaluation."
        )

    monkeypatch.setattr(
        GeminiExplainer,
        "enhance",
        staticmethod(fail_if_called),
    )

    scenario = get_seed_scenarios()["hot"]

    context = WorkflowService.execute(
        scenario["lead"],
        scenario["engagement_events"],
        record_demo_audit=False,
        enable_gemini_explanation=False,
    )

    assert context.workflow_status == "completed"
    assert context.final_recommendation is not None
    assert context.final_recommendation["action"] == "FOLLOW_UP_NOW"

    gemini_trace = [
        item
        for item in context.execution_trace
        if item["node"] == "gemini_explanation"
    ]

    assert len(gemini_trace) == 1
    assert gemini_trace[0]["status"] == "skipped"
    assert (
        gemini_trace[0]["reason"]
        == "disabled_by_configuration"
    )
    assert context.audit_reference is None
