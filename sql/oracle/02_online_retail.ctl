-- ============================================================================
-- Oracle SQL*Loader Control File for STG_ONLINE_RETAIL
-- Usage: sqlldr userid=user/pass@db control=02_online_retail.ctl
-- ============================================================================
OPTIONS (SKIP=1, ERRORS=1000)
LOAD DATA
INFILE '../../data/raw/online_retail_transactions.csv'
BADFILE 'stg_online_retail.bad'
DISCARDFILE 'stg_online_retail.dsc'
TRUNCATE INTO TABLE stg_online_retail
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    invoice_no      CHAR(20),
    stock_code      CHAR(20),
    description     CHAR(200),
    category        CHAR(60),
    quantity        INTEGER EXTERNAL,
    invoice_date    CHAR(30),
    unit_price      DECIMAL EXTERNAL,
    customer_id     CHAR(20),
    country         CHAR(60),
    channel         CHAR(40)
)
