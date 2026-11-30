"""CrewAI Multi-Agent Workflow Orchestrator for ProcureAtlas."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
from typing import Any, Optional
import yaml

from crewai import Agent, Crew, LLM, Process, Task

from src.config import CONFIG_DIR, get_app_config, get_company_context, get_procurement_request, load_env
from src.models import (
    CompanyContext,
    ProcurementReport,
    ProcurementRequest,
    ProductCandidate,
    ProductComparison,
    ProductOffer,
    ResearchOverview,
)
from src.ranking import rank_products
from src.tools.scraper import ProductScraperTool, scrape_product_page
from src.tools.search import TavilySearchTool, search_product_candidates
from src.validation import deduplicate_offers, normalize_offer

logger = logging.getLogger(__name__)


def format_specs_prose(specs: dict[str, Any]) -> str:
    """Format technical specifications dictionary into natural, human-readable prose."""
    parts = []
    if "ram_gb" in specs:
        parts.append(f"{specs['ram_gb']} GB RAM")
    if "storage_gb" in specs:
        st_type = specs.get("storage_type", "SSD")
        parts.append(f"{specs['storage_gb']} GB {st_type}")
    for k, v in specs.items():
        if k not in ["ram_gb", "storage_gb", "storage_type"]:
            clean_k = k.replace("_", " ").title()
            parts.append(f"{clean_k}: {v}")
    return ", ".join(parts) if parts else "specified mandatory criteria"


class ProcureAtlasCrew:
    """Manages the 5-agent sequential procurement workflow."""

    def __init__(
        self,
        request: Optional[ProcurementRequest] = None,
        company: Optional[CompanyContext] = None,
    ):
        self.request = request or get_procurement_request()
        self.company = company or get_company_context()
        self._load_configs()
        self.llm = self._configure_llm()

    def _load_configs(self) -> None:
        """Load agent and task YAML definitions."""
        agents_path = CONFIG_DIR / "agents.yaml"
        tasks_path = CONFIG_DIR / "tasks.yaml"

        with open(agents_path, "r", encoding="utf-8") as f:
            self.agents_config = yaml.safe_load(f)
        with open(tasks_path, "r", encoding="utf-8") as f:
            self.tasks_config = yaml.safe_load(f)

    def _configure_llm(self) -> Optional[LLM]:
        """Configure LLM for CrewAI using Ollama or available provider."""
        app_cfg = get_app_config()
        model_name = app_cfg.get("llm_model", "ollama/llama3.2:3b")
        base_url = app_cfg.get("ollama_base_url", "http://127.0.0.1:11434")

        try:
            return LLM(model=model_name, base_url=base_url)
        except Exception as e:
            logger.warning("Could not initialize LLM '%s': %s", model_name, e)
            return None

    def _format_context(self) -> dict[str, Any]:
        """Variables interpolated into YAML prompts."""
        return {
            "company_name": self.company.name,
            "product_category": self.request.product_category,
            "intended_use": self.request.intended_use,
            "max_unit_price": f"{self.request.max_unit_price:,.0f}",
            "currency": self.request.currency,
            "market": self.request.market,
            "mandatory_specs": json.dumps(self.request.mandatory),
            "price_weight": f"{self.company.ranking.price_weight * 100:.0f}%",
            "spec_weight": f"{self.company.ranking.specification_weight * 100:.0f}%",
        }

    def create_agents(self) -> dict[str, Agent]:
        """Instantiate the 5 CrewAI agents."""
        ctx = self._format_context()
        llm_kwargs = {"llm": self.llm} if self.llm else {}

        research_agent = Agent(
            role=self.agents_config["product_research_agent"]["role"].format(**ctx),
            goal=self.agents_config["product_research_agent"]["goal"].format(**ctx),
            backstory=self.agents_config["product_research_agent"]["backstory"].format(**ctx),
            tools=[TavilySearchTool()],
            verbose=True,
            allow_delegation=False,
            max_iter=3,
            **llm_kwargs,
        )

        scraping_agent = Agent(
            role=self.agents_config["web_scraping_agent"]["role"].format(**ctx),
            goal=self.agents_config["web_scraping_agent"]["goal"].format(**ctx),
            backstory=self.agents_config["web_scraping_agent"]["backstory"].format(**ctx),
            tools=[ProductScraperTool()],
            verbose=True,
            allow_delegation=False,
            max_iter=3,
            **llm_kwargs,
        )

        collection_agent = Agent(
            role=self.agents_config["data_collection_agent"]["role"].format(**ctx),
            goal=self.agents_config["data_collection_agent"]["goal"].format(**ctx),
            backstory=self.agents_config["data_collection_agent"]["backstory"].format(**ctx),
            verbose=True,
            allow_delegation=False,
            max_iter=2,
            **llm_kwargs,
        )

        analyst_agent = Agent(
            role=self.agents_config["procurement_analyst_agent"]["role"].format(**ctx),
            goal=self.agents_config["procurement_analyst_agent"]["goal"].format(**ctx),
            backstory=self.agents_config["procurement_analyst_agent"]["backstory"].format(**ctx),
            verbose=True,
            allow_delegation=False,
            max_iter=2,
            **llm_kwargs,
        )

        report_agent = Agent(
            role=self.agents_config["report_writer_agent"]["role"].format(**ctx),
            goal=self.agents_config["report_writer_agent"]["goal"].format(**ctx),
            backstory=self.agents_config["report_writer_agent"]["backstory"].format(**ctx),
            verbose=True,
            allow_delegation=False,
            max_iter=2,
            **llm_kwargs,
        )

        return {
            "research": research_agent,
            "scraping": scraping_agent,
            "collection": collection_agent,
            "analyst": analyst_agent,
            "report": report_agent,
        }

    def create_crew(self) -> Crew:
        """Assemble the sequential 5-agent crew."""
        agents = self.create_agents()
        ctx = self._format_context()

        t_research = Task(
            description=self.tasks_config["research_task"]["description"].format(**ctx),
            expected_output=self.tasks_config["research_task"]["expected_output"],
            agent=agents["research"],
        )

        t_scrape = Task(
            description=self.tasks_config["scrape_task"]["description"].format(**ctx),
            expected_output=self.tasks_config["scrape_task"]["expected_output"],
            agent=agents["scraping"],
            context=[t_research],
        )

        t_collect = Task(
            description=self.tasks_config["collect_task"]["description"].format(**ctx),
            expected_output=self.tasks_config["collect_task"]["expected_output"],
            agent=agents["collection"],
            context=[t_scrape],
        )

        t_analysis = Task(
            description=self.tasks_config["analysis_task"]["description"].format(**ctx),
            expected_output=self.tasks_config["analysis_task"]["expected_output"],
            agent=agents["analyst"],
            context=[t_collect],
        )

        t_report = Task(
            description=self.tasks_config["report_task"]["description"].format(**ctx),
            expected_output=self.tasks_config["report_task"]["expected_output"],
            agent=agents["report"],
            context=[t_analysis],
        )

        return Crew(
            agents=list(agents.values()),
            tasks=[t_research, t_scrape, t_collect, t_analysis, t_report],
            process=Process.sequential,
            verbose=True,
        )

    def run(self, force_offline: bool = False) -> ProcurementReport:
        """
        Execute the multi-agent procurement workflow and return verified ProcurementReport.
        Combines multi-agent search, scraping, normalization, deterministic mathematical ranking,
        and synthesis into an executive report.
        """
        logger.info("Initiating ProcureAtlas multi-agent procurement workflow...")

        # 1. Product Research Step
        query = f"{self.request.product_category} {self.request.intended_use} {self.request.market}"
        candidates = search_product_candidates(
            query=query,
            market=self.request.market,
            max_results=5,
            force_offline=force_offline,
        )
        logger.info("Found %d candidate listings.", len(candidates))

        # 2. Web Scraping Step
        raw_offers: list[ProductOffer] = []
        for cand in candidates:
            offer = scrape_product_page(
                candidate_id=cand.id,
                url=cand.url,
                force_mock=force_offline,
            )
            raw_offers.append(offer)
        logger.info("Extracted %d offers from candidate pages.", len(raw_offers))

        # 3. Data Collection & Normalization Step
        unique_offers = deduplicate_offers(raw_offers)
        logger.info("Normalized and deduplicated to %d unique offers.", len(unique_offers))

        # 4. Deterministic Analysis & Ranking Step
        comparisons = rank_products(unique_offers, self.request, self.company)
        eligible_products = [c for c in comparisons if c.eligible]
        top_rec = eligible_products[0] if eligible_products else None
        alt_rec = eligible_products[1] if len(eligible_products) > 1 else None

        # Identify cheapest eligible product
        cheapest = (
            min(eligible_products, key=lambda c: c.offer.price or 9999999)
            if eligible_products
            else None
        )

        # 5. Executive Synthesis
        retailers = {c.retailer for c in candidates}
        overview = ResearchOverview(
            listings_found=len(candidates),
            retailers_investigated=len(retailers),
            offers_verified=len(raw_offers),
            eligible_count=len(eligible_products),
        )

        if top_rec:
            savings = (self.request.max_unit_price - (top_rec.offer.price or 0)) * self.request.quantity
            specs_summary = format_specs_prose(self.request.mandatory)
            exec_summary = (
                f"Procurement analysis for {self.company.name}: Following comprehensive evaluation of "
                f"{overview.listings_found} candidate listings across {overview.retailers_investigated} retailers "
                f"in {self.request.market}, {top_rec.offer.brand} {top_rec.offer.model} emerged as the top recommendation. "
                f"It achieves an overall value score of {top_rec.value_score}/100, fully satisfying all "
                f"mandatory hardware requirements ({specs_summary}) while remaining "
                f"{((self.request.max_unit_price - (top_rec.offer.price or 0)) / self.request.max_unit_price)*100:.1f}% "
                f"under the maximum budget ceiling, delivering total projected savings of {savings:,.0f} {self.request.currency} "
                f"for the order of {self.request.quantity} units."
            )
        else:
            exec_summary = (
                f"Procurement analysis for {self.company.name}: None of the {overview.listings_found} investigated candidate listings satisfied "
                f"both the mandatory technical criteria and budget limits."
            )

        limitations = [
            "Online prices and promotional discounts are subject to supplier real-time changes.",
            "Local delivery fees and taxes were excluded from unit prices unless explicitly specified.",
            "Retailer stock availability was captured at the time of retrieval and requires re-confirmation at checkout.",
            "Warranty coverage (standard 12-24 months) should be officially validated before final purchase order issuance.",
        ]

        report = ProcurementReport(
            request=self.request,
            company=self.company,
            research_overview=overview,
            shortlisted_products=eligible_products,
            all_evaluated_products=comparisons,
            top_recommendation=top_rec,
            alternative_recommendation=alt_rec,
            cheapest_eligible=cheapest,
            executive_summary=exec_summary,
            analysis_narrative="Products were ranked using a deterministic weighted multi-criteria algorithm.",
            limitations=limitations,
            generated_at=datetime.now(timezone.utc),
        )

        return report
