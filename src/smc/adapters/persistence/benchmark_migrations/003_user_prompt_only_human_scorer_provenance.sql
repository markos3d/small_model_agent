INSERT INTO schema_version(version) VALUES (3);

CREATE TABLE user_prompt_only_human_scorer_provenance (
    run_id TEXT NOT NULL PRIMARY KEY CHECK (length(run_id) > 0),
    document BLOB NOT NULL CHECK (length(document) > 0),
    FOREIGN KEY (run_id)
        REFERENCES user_prompt_only_completed_human_scoring_sheets(run_id)
        ON UPDATE RESTRICT ON DELETE RESTRICT
) STRICT, WITHOUT ROWID;
