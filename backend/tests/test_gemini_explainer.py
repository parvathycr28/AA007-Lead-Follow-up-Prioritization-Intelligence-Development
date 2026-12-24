
from datetime import datetime, timezone

import pytest

from app.models.lead import LeadRecord
from app.services.context_builder import ContextBuilder
from app.services.explanation_service import ExplanationService
from app.services.gemini_explainer import GeminiExplainer


@pytest.fixture
def workflow_context():
    lead = LeadRecord(
        lead_id="LEAD-GEMINI-001",
        source="Website",
        created_at=datetime(2026, 11, 10, tzinfo=timezone.utc),
        last_contact_at=datetime(2026, 11, 12, tzinfo=timezone.utc),
        declared_need="Enterprise software",
        stage="Qualified",
        contact_available=True,
        pending_follow_up=True,
    )

    context = ContextBuilder.build(lead)

    context.final_recommendation = {
        "action": "FOLLOW_UP_NOW",
        "priority_score": 95,
        "triggered_rules": ["OVERDUE_FOLLOW_UP"],
        "reasons": ["Follow-up is overdue"],
    }

    ExplanationService.build(context)

    return context
from types import SimpleNamespace


def test_gemini_success_returns_valid_summary(
    workflow_context,
    monkeypatch,
):
    expected_summary = (
        "FOLLOW_UP_NOW with a priority score of 95/100."
    )

    class MockModels:
        @staticmethod
        def generate_content(**kwargs):
            return SimpleNamespace(text=expected_summary)

    class MockClient:
        def __init__(self, **kwargs):
            self.models = MockModels()

    monkeypatch.setattr(
        "app.services.gemini_explainer.genai.Client",
        MockClient,
    )

    monkeypatch.setattr(
        "app.services.llm_config.LLMConfig.is_configured",
        classmethod(lambda cls: True),
    )

    result = GeminiExplainer.enhance(workflow_context)

    assert result["status"] == "completed"
    assert result["provider"] == "gemini"
    assert result["summary"] == expected_summary
    assert result["reason"] == "none"
    assert result["latency_ms"].isdigit()
def test_gemini_provider_error_uses_deterministic_fallback(
    workflow_context,
    monkeypatch,
):
    class MockModels:
        @staticmethod
        def generate_content(**kwargs):
            raise RuntimeError("Simulated provider failure")

    class MockClient:
        def __init__(self, **kwargs):
            self.models = MockModels()

    monkeypatch.setattr(
        "app.services.gemini_explainer.genai.Client",
        MockClient,
    )

    monkeypatch.setattr(
        "app.services.llm_config.LLMConfig.is_configured",
        classmethod(lambda cls: True),
    )

    original_summary = workflow_context.explanation["summary"]

    result = GeminiExplainer.enhance(workflow_context)

    assert result["status"] == "fallback"
    assert result["reason"] == "provider_error"
    assert result["summary"] == original_summary
    assert workflow_context.final_recommendation["action"] == "FOLLOW_UP_NOW"
    assert workflow_context.final_recommendation["priority_score"] == 95
def test_gemini_timeout_uses_deterministic_fallback(
    workflow_context,
    monkeypatch,
):
    class MockModels:
        @staticmethod
        def generate_content(**kwargs):
            raise TimeoutError("Simulated Gemini timeout")

    class MockClient:
        def __init__(self, **kwargs):
            self.models = MockModels()

    monkeypatch.setattr(
        "app.services.gemini_explainer.genai.Client",
        MockClient,
    )

    monkeypatch.setattr(
        "app.services.llm_config.LLMConfig.is_configured",
        classmethod(lambda cls: True),
    )

    original_summary = workflow_context.explanation["summary"]

    result = GeminiExplainer.enhance(workflow_context)

    assert result["status"] == "fallback"
    assert result["reason"] == "timeout"
    assert result["summary"] == original_summary
    assert workflow_context.final_recommendation["action"] == "FOLLOW_UP_NOW"
    assert workflow_context.final_recommendation["priority_score"] == 95
def test_gemini_invalid_response_uses_deterministic_fallback(
    workflow_context,
    monkeypatch,
):
    class MockModels:
        @staticmethod
        def generate_content(**kwargs):
            return SimpleNamespace(
                text="This lead may be worth reviewing."
            )

    class MockClient:
        def __init__(self, **kwargs):
            self.models = MockModels()

    monkeypatch.setattr(
        "app.services.gemini_explainer.genai.Client",
        MockClient,
    )

    monkeypatch.setattr(
        "app.services.llm_config.LLMConfig.is_configured",
        classmethod(lambda cls: True),
    )

    original_summary = workflow_context.explanation["summary"]

    result = GeminiExplainer.enhance(workflow_context)

    assert result["status"] == "fallback"
    assert result["reason"] == "unsupported_output"
    assert result["summary"] == original_summary
    assert workflow_context.final_recommendation["action"] == "FOLLOW_UP_NOW"
    assert workflow_context.final_recommendation["priority_score"] == 95
def test_gemini_missing_configuration_uses_fallback(
    workflow_context,
    monkeypatch,
):
    def unexpected_client_call(**kwargs):
        raise AssertionError(
            "Gemini client should not be created when unconfigured"
        )

    monkeypatch.setattr(
        "app.services.gemini_explainer.genai.Client",
        unexpected_client_call,
    )

    monkeypatch.setattr(
        "app.services.llm_config.LLMConfig.is_configured",
        classmethod(lambda cls: False),
    )

    original_summary = workflow_context.explanation["summary"]

    result = GeminiExplainer.enhance(workflow_context)

    assert result["status"] == "fallback"
    assert result["reason"] == "not_configured"
    assert result["summary"] == original_summary
def test_gemini_prompt_excludes_lead_identifier(
    workflow_context,
    monkeypatch,
):
    captured_prompt = {}

    expected_summary = (
        "FOLLOW_UP_NOW with a priority score of 95/100."
    )

    class MockModels:
        @staticmethod
        def generate_content(**kwargs):
            captured_prompt["contents"] = kwargs["contents"]
            return SimpleNamespace(text=expected_summary)

    class MockClient:
        def __init__(self, **kwargs):
            self.models = MockModels()

    monkeypatch.setattr(
        "app.services.gemini_explainer.genai.Client",
        MockClient,
    )

    monkeypatch.setattr(
        "app.services.llm_config.LLMConfig.is_configured",
        classmethod(lambda cls: True),
    )

    workflow_context.explanation["reasons"] = [
        "SENSITIVE-REASON-SENTINEL-DO-NOT-SEND"
    ]

    result = GeminiExplainer.enhance(workflow_context)

    assert result["status"] == "completed"
    assert "FOLLOW_UP_NOW" in captured_prompt["contents"]
    assert "95" in captured_prompt["contents"]
    assert "OVERDUE_FOLLOW_UP" in captured_prompt["contents"]
    assert "LEAD-GEMINI-001" not in captured_prompt["contents"]
    assert "SENSITIVE-REASON-SENTINEL-DO-NOT-SEND" not in captured_prompt["contents"]
def test_gemini_preserves_request_data_recommendation(
    monkeypatch,
):
    lead = LeadRecord(
        lead_id="LEAD-MISSING-CONTACT",
        source="Website",
        created_at=datetime(2026, 11, 10, tzinfo=timezone.utc),
        stage="New",
        contact_available=False,
    )

    context = ContextBuilder.build(lead)

    context.final_recommendation = {
        "action": "REQUEST_DATA",
        "priority_score": 0,
        "triggered_rules": [],
        "reasons": ["Mandatory contact information is missing"],
    }

    ExplanationService.build(context)

    expected_summary = (
        "REQUEST_DATA with a priority score of 0/100."
    )

    class MockModels:
        @staticmethod
        def generate_content(**kwargs):
            return SimpleNamespace(text=expected_summary)

    class MockClient:
        def __init__(self, **kwargs):
            self.models = MockModels()

    monkeypatch.setattr(
        "app.services.gemini_explainer.genai.Client",
        MockClient,
    )

    monkeypatch.setattr(
        "app.services.llm_config.LLMConfig.is_configured",
        classmethod(lambda cls: True),
    )

    result = GeminiExplainer.enhance(context)

    assert result["status"] == "completed"
    assert result["summary"] == expected_summary
    assert context.final_recommendation["action"] == "REQUEST_DATA"
    assert context.final_recommendation["priority_score"] == 0

@pytest.mark.parametrize(
    "provider_text, expected_reason",
    [
        ("", "malformed_response"),
        ("```json\n{}\n```", "malformed_response"),
        ('{"action":"FOLLOW_UP_NOW"}', "malformed_response"),
        ("FOLLOW_UP_NOW without the required score", "unsupported_output"),
        (None, "malformed_response"),
    ],
)
def test_gemini_rejects_malformed_or_unsupported_output(
    workflow_context,
    monkeypatch,
    provider_text,
    expected_reason,
):
    class MockModels:
        @staticmethod
        def generate_content(**kwargs):
            return SimpleNamespace(text=provider_text)

    class MockClient:
        def __init__(self, **kwargs):
            self.models = MockModels()

    monkeypatch.setattr(
        "app.services.gemini_explainer.genai.Client",
        MockClient,
    )
    monkeypatch.setattr(
        "app.services.llm_config.LLMConfig.is_configured",
        classmethod(lambda cls: True),
    )

    original_summary = workflow_context.explanation["summary"]
    original_recommendation = workflow_context.final_recommendation.copy()

    result = GeminiExplainer.enhance(workflow_context)

    assert result["status"] == "fallback"
    assert result["reason"] == expected_reason
    assert result["summary"] == original_summary
    assert workflow_context.final_recommendation == original_recommendation


@pytest.mark.parametrize(
    "mode, provider_text, provider_error, configured, expected_status, expected_reason",
    [
        ("provider_off", None, None, False, "fallback", "not_configured"),
        ("valid_mock", "FOLLOW_UP_NOW with a priority score of 95/100.", None, True, "completed", "none"),
        ("timeout", None, TimeoutError("simulated timeout"), True, "fallback", "timeout"),
        ("malformed", "", None, True, "fallback", "malformed_response"),
        ("unsupported", "This lead may be worth reviewing.", None, True, "fallback", "unsupported_output"),
    ],
)
def test_p07_v01_provider_modes_preserve_deterministic_evidence(
    workflow_context, monkeypatch, mode, provider_text, provider_error,
    configured, expected_status, expected_reason,
):
    original_recommendation = workflow_context.final_recommendation.copy()
    evidence_keys = ("score_breakdown", "triggered_rules", "reasons", "executed_agents")
    original_evidence = {
        key: workflow_context.explanation[key]
        for key in evidence_keys
        if key in workflow_context.explanation
    }

    monkeypatch.setattr(
        "app.services.llm_config.LLMConfig.is_configured",
        classmethod(lambda cls: configured),
    )

    class MockModels:
        @staticmethod
        def generate_content(**kwargs):
            if provider_error is not None:
                raise provider_error
            return SimpleNamespace(text=provider_text)

    class MockClient:
        def __init__(self, **kwargs):
            self.models = MockModels()

    if configured:
        monkeypatch.setattr(
            "app.services.gemini_explainer.genai.Client", MockClient
        )
    else:
        def unexpected_client_call(**kwargs):
            raise AssertionError("Provider-off mode must not create a Gemini client")
        monkeypatch.setattr(
            "app.services.gemini_explainer.genai.Client",
            unexpected_client_call,
        )

    result = GeminiExplainer.enhance(workflow_context)

    assert result["status"] == expected_status, mode
    assert result["reason"] == expected_reason, mode
    assert result["latency_ms"].isdigit(), mode
    assert workflow_context.final_recommendation == original_recommendation
    assert {
        key: workflow_context.explanation[key]
        for key in original_evidence
    } == original_evidence

    if expected_status == "fallback":
        assert result["summary"] == workflow_context.explanation["summary"]
    else:
        assert result["summary"] == provider_text
