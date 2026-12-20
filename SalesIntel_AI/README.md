# SalesIntel AI — AI Sales Analysis Workbench

**Student:** Rehan Kazi  
**Course:** PFTP Artificial Intelligence — Final Project, Option 1

SalesIntel AI is a small decision-support application for a fictional U.S. hobby shop. It uses uploaded order data and saved sales rules to compare shipped sales across months and product lines. National retail information is optional and separate from calculated company data.

## Architecture

```text
CSV + question + Search the web option
             |
       Streamlit web form
             |
       Python HTTP backend
             |
       Langflow Chat Input (JSON)
             |
       Sales Question extractor
             |                    \
       Knowledge Retrieve          \
             |                      \
       Reference Parser ----------> Prompt
                                      |
                             Gemini action selector
                                      |
Original JSON rows -----------------> Sales Analysis Tools
Retrieved excerpts -----------------> (Python calculation + optional Exa)
                                      |
                               Chat Output (JSON)
                                      |
                          Backend -> chart/table/findings
                                    + market sources
```

The model selects an action, dates and optional market month. The deterministic tool validates these inputs, applies the rules and returns calculations without another model generation. One web request is permitted only when the checkbox is enabled; the search query is constructed from public U.S. Census retail terminology and a validated month, never the original question or rows. Embedding requests for RAG are distinct from generation requests. The intended design uses one model generation and zero or one search per Analyze button click. Provider request logs should be checked during live demonstration.

## Contents

- `langflow/SalesIntel_AI_Submission.json`: importable canvas derived from the student's existing working flow.
- `langflow/question_extractor.py`, `langflow/sales_tools.py`: component source (also embedded in the JSON).
- `frontend/app.py`: Streamlit dashboard, validated CSV upload, AI form, calculated chart and result table, references and market context.
- `backend/langflow_api.py`: single Langflow HTTP request and structured response.
- `data/sample_sales.csv`, `data/test_sales.csv`: fictional data.
- `knowledge/sales_rules.txt`, `knowledge/analysis_guidelines.txt`: REF-001 and REF-002.
- `tests/test_sales_tools.py`: offline component tests with mocked Langflow I/O and Exa.
- `requirements.txt`: main package versions from the original environment.
- `requirements-full-original.txt`: original environment's dependency snapshot.

## Installation and quick start (Windows)

If you already have Langflow and Streamlit installed, use that environment; do not reinstall before the deadline. Otherwise create an isolated environment and install the main dependencies:

```cmd
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

### 1. Run Langflow and import

Keep your original working flow unchanged. In the terminal used to run Langflow, set your own keys (do not take screenshots of them):

```cmd
set EXA_API_KEY=YOUR_EXA_KEY
set GOOGLE_API_KEY=YOUR_GOOGLE_KEY
langflow run
```

Open the Langflow interface (normally http://127.0.0.1:7860). Import `langflow/SalesIntel_AI_Submission.json` as a new flow. This export contains no required credentials; enter your Gemini credential into the Language Model component if not already resolved by your environment/global variable. Save.

The Retrieve node refers to `SalesIntel_Knowledge`. If it already exists with both reference notes, reuse it. If it is missing or empty, use the separate Read File -> Knowledge Ingest branch: select/upload both files in `knowledge/`, configure the existing embedding provider/key, and run ingestion. Confirm Retrieve uses the same knowledge base. Do not re-ingest duplicates unless necessary. A downloaded flow does not carry the knowledge database or credentials.

Open the new flow's Playground. The Chat Input's sample request demonstrates the expected JSON format. To test from the app, use the sample CSV provided. Obtain the **new imported flow ID** from Share / API access (or the flow's URL) and generate/use your Langflow API key.

### 2. Start Streamlit in a second CMD window

Change to the extracted project folder. Replace the values with your own flow ID and Langflow key, without quotes or placeholders remaining:

```cmd
cd /d E:\SalesIntel_AI
set LANGFLOW_URL=http://127.0.0.1:7860
set LANGFLOW_FLOW_ID=YOUR_NEW_IMPORTED_FLOW_ID
set LANGFLOW_API_KEY=YOUR_LANGFLOW_API_KEY
set LANGFLOW_API_VERSION=v1
python -m streamlit run frontend\app.py
```

Use the browser address displayed by Streamlit, normally http://localhost:8501.

The v1 request matches the instructor's specified endpoint. If your previously tested installation uses v2 and v1 does not work, stop Streamlit, run `set LANGFLOW_API_VERSION=v2`, then restart. The backend makes only one HTTP request per submission, and does not retry automatically.

## Demonstration

1. Open the sample dashboard. Expected shipped sales: USD 8,800; 14 shipped rows; 2 cancelled rows; USD 500 cancelled sales.
2. Search unchecked: ask “Which product line lost the most shipped sales from September to October 2025?” Expected: Classic Cars, USD 300 decline; 0 web requests.
3. Ask “Show monthly sales trend for September, October and November 2025.” Expected USD 3,000, USD 2,650, USD 3,150.
4. Check Search the web. Ask “Compare September and October 2025 shipped sales by product line and find the official October 2025 US retail report.” The local result must stay unchanged, with up to one search and sources separately displayed. External figures are national context, not inputs to the chart.
5. Uncheck search and ask “What was profit?” Expected: missing COST column explanation.
6. Ask for December 2025. Expected: missing month explanation.
7. Upload `data/test_sales.csv`; ask for January and February 2026 monthly sales. Expected USD 3,000 and USD 4,500, total USD 7,500, +50%.
8. Evidence: capture dashboard, local comparison, market context with source URL, upload test, missing cost and Langflow canvas; never include credentials.

## Test results and limitations

Run `python tests/test_sales_tools.py`. Nine offline tests verify monthly sums, comparison, changed data, missing columns/month/profit cost, disabled search, one mocked successful public query and mocked search failure. These tests do not execute the actual Langflow runtime, Gemini provider or live Exa API. The updated flow must be imported and tested locally before claiming end-to-end verification. If import or configuration fails, keep the original functioning flow as a backup; do not overwrite it. A local knowledge base needs to be populated separately. CSV date inputs use calendar months and USD amounts. The prototype accepts up to 5,000 rows; product comparisons use the first and last selected months (month-over-month percentage is N/A if previous revenue is zero).

## References

- REF-001 — Sales Metrics and Calculation Rules (bundled).
- REF-002 — Sales Analysis and Reporting Guidelines (bundled).
- U.S. Census Bureau, Advance Monthly Sales for Retail and Food Services, October 2025: https://www2.census.gov/retail/releases/historical/marts/adv2510.pdf (example official public reference).
- Langflow, Gemini, Exa, Streamlit, pandas and Plotly are external tools/dependencies.

## Submission

Publish the code and supporting files to a public GitHub repository owned by the student. Do not publish .env files, API keys, Langflow databases or screenshots showing credentials. The PFTP assignment requires one PDF, Word or TXT file containing the student's full name and full public GitHub repository URL.
