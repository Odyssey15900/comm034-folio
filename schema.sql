CREATE TABLE IF NOT EXISTS files (
    sha VARCHAR PRIMARY KEY, filename VARCHAR, analysed VARCHAR,
    bytes BIGINT, words BIGINT, sentences BIGINT, average DOUBLE,
    median_words DOUBLE, sd DOUBLE
);
CREATE TABLE IF NOT EXISTS ranks (
    sha VARCHAR, kind VARCHAR, position INTEGER, term VARCHAR,
    occurrences BIGINT, PRIMARY KEY (sha, kind, position)
);
CREATE TABLE IF NOT EXISTS runs (
    published VARCHAR, trigger_type VARCHAR,
    added INTEGER, total INTEGER
);
