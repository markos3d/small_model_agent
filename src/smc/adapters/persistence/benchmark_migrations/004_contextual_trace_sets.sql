INSERT INTO schema_version(version) VALUES (4);

CREATE TABLE agents_md_trace_sets (
    run_id TEXT NOT NULL PRIMARY KEY CHECK (length(run_id) > 0),
    document BLOB NOT NULL CHECK (length(document) > 0)
) STRICT, WITHOUT ROWID;

CREATE TABLE manually_selected_files_trace_sets (
    run_id TEXT NOT NULL PRIMARY KEY CHECK (length(run_id) > 0),
    document BLOB NOT NULL CHECK (length(document) > 0)
) STRICT, WITHOUT ROWID;

CREATE TABLE smc_context_packet_trace_sets (
    run_id TEXT NOT NULL PRIMARY KEY CHECK (length(run_id) > 0),
    document BLOB NOT NULL CHECK (length(document) > 0)
) STRICT, WITHOUT ROWID;
