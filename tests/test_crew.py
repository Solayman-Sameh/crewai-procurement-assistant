"""Unit and integration tests for CrewAI setup and workflow execution."""

from src.config import get_company_context, get_procurement_request
from src.crew import ProcureAtlasCrew
from src.models import ProcurementReport


def test_crewai_agents_and_tasks_instantiation():
    """Verify that all 5 CrewAI agents and tasks are properly defined and configured."""
    crew_orchestrator = ProcureAtlasCrew()
    agents = crew_orchestrator.create_agents()

    assert len(agents) == 5
    assert "research" in agents
    assert "scraping" in agents
    assert "collection" in agents
    assert "analyst" in agents
    assert "report" in agents

    # Verify agent roles match expectations
    assert "Market Research" in agents["research"].role
    assert "Extraction" in agents["scraping"].role
    assert "Quality" in agents["collection"].role
    assert "Value Analysis" in agents["analyst"].role
    assert "Report Specialist" in agents["report"].role

    # Verify crew assembly
    crew = crew_orchestrator.create_crew()
    assert len(crew.agents) == 5
    assert len(crew.tasks) == 5


def test_procureatlas_workflow_run_mock():
    """Verify end-to-end execution of ProcureAtlas workflow producing structured ProcurementReport."""
    crew_orchestrator = ProcureAtlasCrew()
    report = crew_orchestrator.run(force_offline=True)

    assert isinstance(report, ProcurementReport)
    assert report.research_overview.listings_found >= 3
    assert report.research_overview.offers_verified >= 3
    assert report.research_overview.eligible_count >= 1

    # Check that top recommendation exists and is eligible
    assert report.top_recommendation is not None
    assert report.top_recommendation.eligible is True
    assert report.top_recommendation.offer.price is not None
    assert report.top_recommendation.offer.price <= report.request.max_unit_price

    # Check total cost calculation
    expected_total = report.top_recommendation.offer.price * report.request.quantity
    assert report.top_recommendation.estimated_total_cost == expected_total

    # Verify executive summary
    assert len(report.executive_summary) > 50
    assert report.company.name in report.executive_summary

    # Verify research limitations
    assert len(report.limitations) >= 3
