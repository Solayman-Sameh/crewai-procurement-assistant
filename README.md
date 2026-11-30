# ProcureAtlas

A multi-agent procurement assistant that searches retailer websites, validates specifications, ranks products by price and suitability, and writes HTML reports.

## What it does

ProcureAtlas automates market research for company hardware purchasing. You hand it a target item, quantity, unit budget, and required hardware specifications, and five CrewAI agents search Egyptian retailer listings, scrape product pages, filter out unqualified options, and calculate a value score. It finishes by rendering a standalone HTML procurement brief with ranked alternatives and clickable source links, so nobody has to spend three hours manually pasting laptop specs into a spreadsheet.

## Demo

![ProcureAtlas Gradio Dashboard](media/dashboard_execution.png)

![Generated HTML Procurement Report Header](media/report_preview.png)

![Scored Comparison Matrix and Recommendation Cards](media/comparison_matrix.png)

## Installation

Requirements:

- Python 3.11
- Conda or virtualenv
- Ollama with `llama3.2:3b` (optional, for local model inference)

Clone the repository and install the dependencies:

```bash
git clone <repo-url>
cd Project05-multi-agent-procurement
pip install -r requirements.txt
```

If you use conda, you can also use the included environment file:

```bash
conda env create -f environment.yml
conda activate procureatlas
```

## Quick start

Start the Gradio interface:

```bash
python -m src.app
```

Open `http://127.0.0.1:7860` in your browser. Under **Advanced Options (Nice-to-Have Specs & Data Source)**, `Use Sample Data (Instant Demo Mode)` is enabled by default so you can test the five-agent pipeline without an external API key. Pick a quick-fill preset or customize the specs, then click **Find Best Laptops** to evaluate five candidate laptops and render a downloadable HTML report.

To run the automated tests:

```bash
pytest tests/ -v
```

## Project structure

```text
Project05-multi-agent-procurement/
├── config/
│   ├── agents.yaml             # roles, goals, and backstories for the 5 agents
│   ├── tasks.yaml              # task descriptions and expected outputs
│   ├── company.yaml            # buyer profile, market, and ranking weights
│   └── example_request.json    # sample laptop procurement request
├── media/                      # captured screenshots of the dashboard and report
├── src/
│   ├── __init__.py             # package marker
│   ├── app.py                  # Gradio web interface
│   ├── config.py               # environment and YAML loaders
│   ├── crew.py                 # sequential CrewAI orchestrator
│   ├── models.py               # Pydantic data schemas
│   ├── ranking.py              # deterministic price and spec scoring
│   ├── report.py               # Jinja2 HTML renderer (outputs to reports/)
│   ├── validation.py           # unit normalization and eligibility checks
│   └── tools/
│       ├── __init__.py         # tool exports
│       ├── scraper.py          # page scraper with fallback heuristics
│       └── search.py           # Tavily search wrapper with offline data
├── templates/
│   └── procurement_report.html # standalone report template
├── tests/
│   ├── fixtures/               # synthetic retailer listings and offers
│   ├── conftest.py             # shared pytest setup
│   ├── test_app.py             # UI structure and callback tests
│   ├── test_crew.py            # agent assembly and mock run tests
│   ├── test_models_and_config.py # schema and YAML loader checks
│   ├── test_ranking.py         # scoring math verification
│   ├── test_report.py          # HTML report rendering tests
│   ├── test_scraper.py         # spec extraction and fallback tests
│   ├── test_search.py          # search wrapper tests
│   ├── test_validation.py      # unit normalization and eligibility tests
│   └── test_workflow.py        # full pipeline integration test
├── .env.example                # template for optional API and model env vars
├── .gitignore
├── LICENSE
├── environment.yml             # conda package definition
├── pytest.ini                  # keeps pytest from forgetting where src lives
└── requirements.txt            # python dependencies
```

## Configuration

Copy `.env.example` to `.env` and fill in your keys if you want to run live web queries:

| Variable | What it does | Default |
|---|---|---|
| `GRADIO_SERVER_PORT` | Local port bound by `src/app.py` | `7860` |
| `TAVILY_API_KEY` | API key for web search queries | empty (falls back to offline fixture data) |
| `OLLAMA_BASE_URL` | Endpoint for local Ollama service | `http://127.0.0.1:11434` |
| `LLM_MODEL` | Model string passed to CrewAI | `ollama/llama3.2:3b` |

## Approach

ProcureAtlas models a five-stage sequential procurement pipeline (defined as CrewAI `Agent` and `Task` objects in `create_crew()`, and executed deterministically by `ProcureAtlasCrew.run()`):

1. Product Research queries retailer domains via Tavily (or built-in sample listings in demo mode) for candidates matching the category and market.
2. Web Scraping pulls raw prices, stock status, and hardware strings from candidate URLs.
3. Data Collection normalizes RAM to GB, converts storage to SSD or HDD equivalents, and removes duplicate listings.
4. Procurement Analysis checks candidates against mandatory thresholds and applies a fixed scoring formula: 45% price score relative to the cheapest eligible candidate, and 55% specification score based on mandatory and preferred targets.
5. Report Synthesis generates the executive summary and highlights the top candidate alongside budget-friendly alternatives.

Keeping scraping heuristics, unit conversions, disqualifications, and scoring in pure Python prevents the model from hallucinating prices or giving an 8 GB laptop a high score because it liked the brand.

## Results

The test suite contains 24 automated tests across 9 test files, with all 24 passing (`pytest tests/ -v`).

Running the default demo request (5 development laptops for Vertex Technologies in Cairo, 35,000 EGP budget ceiling, minimum 16 GB RAM and 512 GB SSD) in Sample Data mode produced the following:

- 5 candidate listings evaluated across 5 retailers.
- 3 candidates met all mandatory specifications.
- 2 candidates were disqualified: one for exceeding the budget ceiling (ASUS ExpertBook B1 B1502 at 38,500 EGP), and one for failing the RAM requirement (Acer Aspire 5 A515 with 8 GB RAM).
- Top recommendation: Dell Vostro 3520 at 28,499 EGP (value score 83.5/100, saving 32,505 EGP across the order of 5 units).
- Secondary alternative: Lenovo ThinkPad E15 Gen 4 at 31,500 EGP (value score 79.2/100).

## What I learned

Letting an LLM do arithmetic or decide eligibility produces unreliable procurement decisions, especially when currency formats and RAM descriptions vary across retailers. Moving normalization and scoring into pure Python made the pipeline deterministic and easy to test. The hardest part was handling CSS bleed when embedding the standalone report into Gradio, which required isolating the preview inside an iframe so Gradio styles stopped breaking table borders and header contrast.

## License

MIT License, see [LICENSE](LICENSE).
