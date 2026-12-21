-- TODO (you): design 3 to 5 tables with keys. A starting idea, not the answer:
--
--   companies(company_id PK, ticker UNIQUE, name, cik, sector)
--   periods(period_id PK, fiscal_year, fiscal_quarter, period_end)
--   financials(company_id FK, period_id FK, metric, value_usd, source_tag, filed,
--              PRIMARY KEY (company_id, period_id, metric))
--
-- Be ready to explain each key and how the tables join.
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