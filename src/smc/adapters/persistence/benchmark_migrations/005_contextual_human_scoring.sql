INSERT INTO schema_version(version) VALUES (5);

CREATE TABLE contextual_completed_human_scoring_sheets (
    baseline_identity TEXT NOT NULL CHECK (
        baseline_identity IN ('agents_md', 'manually_selected_files', 'smc_context_packet')
    ),
    run_id TEXT NOT NULL CHECK (length(run_id) > 0),
    document BLOB NOT NULL CHECK (length(document) > 0),
    PRIMARY KEY (baseline_identity, run_id)
) STRICT, WITHOUT ROWID;

CREATE TABLE contextual_human_scorer_provenance (
    baseline_identity TEXT NOT NULL CHECK (
        baseline_identity IN ('agents_md', 'manually_selected_files', 'smc_context_packet')
    ),
    run_id TEXT NOT NULL CHECK (length(run_id) > 0),
    document BLOB NOT NULL CHECK (length(document) > 0),
    PRIMARY KEY (baseline_identity, run_id)
) STRICT, WITHOUT ROWID;
