-- Three tables. financials holds one row per company, metric and quarter,
-- and points to companies and metrics by id.
CREATE TABLE companies (
    company_id INTEGER PRIMARY KEY,
    ticker TEXT NOT NULL UNIQUE,
    name TEXT
);
CREATE TABLE metrics (
    metric_id INTEGER PRIMARY KEY,
    metric_name TEXT NOT NULL UNIQUE
);

CREATE TABLE financials (
    company_id INTEGER NOT NULL REFERENCES companies(company_id),
    metric_id INTEGER NOT NULL REFERENCES metrics(metric_id),
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    value_usd INTEGER,
    source_tag TEXT,
    filed TEXT,
    PRIMARY KEY (company_id, metric_id, period_end)
);
