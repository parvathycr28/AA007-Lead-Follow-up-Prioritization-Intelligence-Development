
from typing import List

from app.models.lead import EngagementEvent, LeadRecord
from app.models.workflow import WorkflowContext
from app.services.workflow_graph import build_workflow_graph


class WorkflowService:

    @staticmethod
    def execute(
        lead_record: LeadRecord,
        engagement_events: List[EngagementEvent] | None = None,
        record_demo_audit: bool = True,
        enable_gemini_explanation: bool = True,
    ) -> WorkflowContext:

        workflow = build_workflow_graph()

        result = workflow.invoke({
            "lead_record": lead_record,
            "engagement_events": engagement_events or [],
            "record_demo_audit": record_demo_audit,
            "enable_gemini_explanation": enable_gemini_explanation,
        })

        return result["context"]