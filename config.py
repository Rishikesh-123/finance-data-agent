"""Project settings in one place, so scripts and tests agree."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW_DIR = ROOT / "data" / "raw"
CLEAN_DIR = ROOT / "data" / "clean"
# The SEC facts that finance.db was built from. Committed, so the tests can compare the two.
SEC_FACTS_PATH = ROOT / "data" / "sec_facts.csv"
DB_PATH = ROOT / "finance.db"
CHART_DIR = ROOT / "outputs" / "charts"

# Peer group: ticker -> SEC CIK. Swap these for the companies you want to study.
COMPANIES = {
    "AAPL": 320193,
    "MSFT": 789019,
    "GOOGL": 1652044,
    "AMZN": 1018724,
    "META": 1326801,
    "NVDA": 1045810,
}

# XBRL tags to pull from SEC company facts. Companies don't all use the same tag
# for revenue, which is one of the things your cleaning log should cover.
METRIC_TAGS = {
    "revenue": [
        "Revenues",
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "SalesRevenueNet",
    ],
    "cost_of_revenue": ["CostOfRevenue", "CostOfGoodsAndServicesSold"],
    "operating_income": ["OperatingIncomeLoss"],
    "net_income": ["NetIncomeLoss"],
}

AGENT_ROW_LIMIT = 200
