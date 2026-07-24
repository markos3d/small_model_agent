ALTER TABLE fingerprints
ADD COLUMN fingerprint_schema_version INTEGER NOT NULL DEFAULT 1;

INSERT INTO schema_version(version) VALUES (2);
