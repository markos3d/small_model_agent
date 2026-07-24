CREATE TABLE parse_results (
    scan_id TEXT NOT NULL,
    path TEXT NOT NULL,
    result_json TEXT NOT NULL,
    PRIMARY KEY (scan_id, path),
    FOREIGN KEY (scan_id) REFERENCES scans(id) ON DELETE CASCADE
);

CREATE INDEX parse_results_scan_order
ON parse_results(scan_id, path);

INSERT INTO schema_version(version) VALUES (4);
