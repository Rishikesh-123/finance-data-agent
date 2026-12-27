-- financials holds one row per company, metric and quarter,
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

-- Which SEC filing each value can be read in. A reported quarter has one row. A fourth quarter
-- worked out from the full year has four: the year (sign 1) and the three other quarters (sign -1),
-- so SUM(sign * value_usd) always gives the value in financials.
-- The dashboard uses this for its links. agent/ask.py keeps it out of the model's prompt.
CREATE TABLE filings (
    company_id INTEGER NOT NULL REFERENCES companies(company_id),
    metric_id INTEGER NOT NULL REFERENCES metrics(metric_id),
    period_end TEXT NOT NULL,
    sign INTEGER NOT NULL,
    part_start TEXT NOT NULL,
    part_end TEXT NOT NULL,
    value_usd INTEGER NOT NULL,
    accession TEXT NOT NULL,
    form TEXT NOT NULL,
    filed TEXT NOT NULL,
    PRIMARY KEY (company_id, metric_id, period_end, part_end, sign)
);
