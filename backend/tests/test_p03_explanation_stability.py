from app.data.seed_leads import get_seed_scenarios
from app.services.workflow_service import WorkflowService


def test_identical_inputs_preserve_p02_explanation_and_decision():
    scenario = get_seed_scenarios()["hot"]

    first = WorkflowService.execute(
        scenario["lead"],
        scenario["engagement_events"],
        record_demo_audit=False,
        enable_gemini_explanation=False,
    )

    second = WorkflowService.execute(
        scenario["lead"],
        scenario["engagement_events"],
        record_demo_audit=False,
        enable_gemini_explanation=False,
    )

    assert first.final_recommendation == second.final_recommendation
    assert first.explanation == second.explanation

    assert first.final_recommendation["action"] == "FOLLOW_UP_NOW"
    assert first.final_recommendation["priority_score"] == 95
    assert "OVERDUE_FOLLOW_UP" in (
        first.final_recommendation["triggered_rules"]
    )

    assert first.explanation["summary"] == second.explanation["summary"]
    assert first.explanation["score_breakdown"] == (
        second.explanation["score_breakdown"]
    )
    assert first.explanation["triggered_rules"] == (
        second.explanation["triggered_rules"]
    )
    assert first.explanation["reasons"] == second.explanation["reasons"]

    assert first.errors == second.errors == []
