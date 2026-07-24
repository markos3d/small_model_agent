ALTER TABLE artifacts
ADD COLUMN symbols_json TEXT NOT NULL DEFAULT '[]';

CREATE TABLE scan_fingerprints (
    scan_id TEXT NOT NULL,
    path TEXT NOT NULL,
    fingerprint_schema_version INTEGER NOT NULL,
    algorithm TEXT NOT NULL,
    algorithm_version INTEGER NOT NULL,
    digest TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    PRIMARY KEY (scan_id, path),
    FOREIGN KEY (scan_id) REFERENCES scans(id) ON DELETE CASCADE
);

INSERT INTO scan_fingerprints(
    scan_id,
    path,
    fingerprint_schema_version,
    algorithm,
    algorithm_version,
    digest,
    size_bytes
)
SELECT (
        SELECT scans.id
        FROM scans
        WHERE scans.repository_id = fingerprints.repository_id
          AND scans.status = 'completed'
        ORDER BY scans.completed_at DESC, scans.id DESC
        LIMIT 1
    ),
    path,
    fingerprint_schema_version,
    algorithm,
    algorithm_version,
    digest,
    size_bytes
FROM fingerprints
WHERE active = 1
  AND EXISTS (
      SELECT 1
      FROM scans
      WHERE scans.repository_id = fingerprints.repository_id
        AND scans.status = 'completed'
  );

CREATE INDEX scans_completed_repository
ON scans(repository_id, status, completed_at, id);

CREATE INDEX artifacts_scan_order
ON artifacts(scan_id, path, artifact_type, artifact_id);

CREATE INDEX relationships_scan_order
ON relationships(scan_id, source_id, kind, target_id, reason);

INSERT INTO schema_version(version) VALUES (3);
