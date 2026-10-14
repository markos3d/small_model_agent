from smc.application.planning_evidence import (
    PlanningEvidence,
    compact_planning_evidence,
    evidence_projection,
    expand_planning_evidence,
    retrieve_planning_evidence,
)


def test_named_stylesheet_is_retrievable_without_query_words_in_its_body():
    path = "src/components/price-import/price-import.component.scss"
    result = retrieve_planning_evidence(
        {path: ".action { outline: 2px solid var(--accent); }"},
        ("price", "import", "focus"),
    )
    assert [item.path for item in result] == [path]
    assert result[0].lines() == {1: ".action { outline: 2px solid var(--accent); }"}
    assert result[0].path_matched_terms == ("import", "price")


def test_path_matches_are_boundary_aware_and_empty_sources_provide_no_evidence():
    result = retrieve_planning_evidence(
        {"customization.scss": "body {}", "customer.scss": ""}, ("customer",)
    )
    assert result == []


def test_path_only_excerpt_is_bounded_and_preserves_real_source_line_numbers():
    contents = {"PriceImport.scss": "\n".join(f".line{i} {{}}" for i in range(120))}
    result = retrieve_planning_evidence(contents, ("price", "import"))
    assert result[0].path_matched_terms == ("import", "price")
    assert result[0].lines() == {i + 1: f".line{i} {{}}" for i in range(90)}


def test_repeated_path_segments_do_not_inflate_rank_and_input_order_is_irrelevant():
    contents = {"price/price.scss": "body {}", "price.scss": "body {}"}
    result = retrieve_planning_evidence(contents, ("price",))
    assert result == retrieve_planning_evidence(dict(reversed(list(contents.items()))), ("price",))
    assert result[0].score == result[1].score


def test_followup_and_projection_retain_path_match_provenance():
    contents = {"price-import.scss": "body {}"}
    original = retrieve_planning_evidence(contents, ("price",))
    additional = retrieve_planning_evidence(contents, ("import",))
    combined = expand_planning_evidence(original, additional)
    assert combined[0].path_matched_terms == ("import", "price")
    assert evidence_projection(combined)[0]["path_matched_terms"] == ("import", "price")


def test_followup_flood_keeps_cited_backend_and_new_sources_within_file_cap():
    original = [
        PlanningEvidence(f"original/{index}.ts", 20 - index, ("forecast",), ("1: forecast",))
        for index in range(16)
    ]
    backend = PlanningEvidence("backend/Service.java", 1, ("forecast",), ("8: reject(offset);",))
    original[-1] = backend
    additional = [
        PlanningEvidence(f"new/{index}.ts", 100 - index, ("offset",), ("2: offset",))
        for index in range(30)
    ]
    # Overlapping results must enrich the anchor without crowding out new sources.
    additional.insert(0, PlanningEvidence(original[0].path, 200, ("offset",), ("3: offset",)))
    combined = expand_planning_evidence(original, additional, cited_paths=(backend.path,))
    selected = combined[:16]
    assert selected[:2][0].path == original[0].path
    assert backend in selected
    assert sum(item.path.startswith("new/") for item in selected) == 13
    assert len({item.path for item in combined}) == len(combined) == 46
    assert selected[0].lines() == {1: "forecast", 3: "offset"}
    assert combined == expand_planning_evidence(original, additional, cited_paths=(backend.path,))


def test_followup_reserves_new_source_even_when_every_initial_file_is_cited():
    original = [
        PlanningEvidence(f"old/{index}.java", 1, ("read",), ("1: read();",)) for index in range(16)
    ]
    additional = [PlanningEvidence("new.java", 1, ("write",), ("2: write();",))]
    result = expand_planning_evidence(
        original, additional, cited_paths=tuple(item.path for item in original)
    )
    assert result[2].path == "new.java"
    assert len(result) == 17
    assert result[:2] == original[:2]


def test_followup_without_new_paths_keeps_every_original_and_enriches_existing_lines():
    original = [PlanningEvidence("service.java", 2, ("read",), ("1: read();",))]
    additional = [PlanningEvidence("service.java", 3, ("write",), ("4: write();",))]
    result = expand_planning_evidence(original, additional)
    assert [item.path for item in result] == ["service.java"]
    assert result[0].lines() == {1: "read();", 4: "write();"}


def test_specific_host_validation_evidence_outranks_repeated_generic_task_words():
    contents = {
        f"noise/{index}.ts": "\n".join(["// edit files with missing"] * 5) for index in range(12)
    }
    contents["validator.ts"] = "const valid = ipv4(value) || hostname(value);"
    result = retrieve_planning_evidence(
        contents, ("edit", "files", "with", "missing", "ipv4", "hostname")
    )
    assert result[0].path == "validator.ts"


def test_words_find_snake_case_sql_names_without_losing_exact_identifier_matches():
    contents = {"db/001.sql": "CREATE TABLE energy_price (plant_id bigint);"}
    words = retrieve_planning_evidence(contents, ("energy", "price"))
    assert [item.path for item in words] == ["db/001.sql"]
    exact = retrieve_planning_evidence(contents, ("energy_price",))
    assert [item.path for item in exact] == ["db/001.sql"]
    assert exact[0].score > words[0].score


def test_acronym_boundary_in_camel_case_is_searchable():
    result = retrieve_planning_evidence({"reader.java": "class CSVParser {}"}, ("csv",))
    assert [item.path for item in result] == ["reader.java"]


def test_snake_case_query_finds_equivalent_camel_case_source_identifier():
    result = retrieve_planning_evidence(
        {"scope.java": "return threshold.getPlantId() != null && threshold.getDeviceId() != null;"},
        ("plant_id", "device_id"),
    )
    assert [item.path for item in result] == ["scope.java"]
    assert result[0].matched_terms == ("device_id", "plant_id")


def test_identifier_components_must_be_contiguous_and_complete():
    result = retrieve_planning_evidence(
        {"scope.java": "plant.getId(); plantIds(); implantId(); // plant unrelated id"},
        ("plant_id",),
    )
    assert result == []


def test_equivalent_identifier_spellings_count_once_per_line():
    result = retrieve_planning_evidence(
        {"a.java": "plantId", "b.sql": "plant_id", "c.txt": "plant_id plantId"},
        ("plant_id",),
    )
    assert len(result) == 3
    assert len({item.score for item in result}) == 1


def test_snake_case_query_can_match_camel_case_filename_without_body_hits():
    result = retrieve_planning_evidence({"PlantId.java": "class Value {}"}, ("plant_id",))
    assert [item.path for item in result] == ["PlantId.java"]
    assert result[0].path_matched_terms == ("plant_id",)
    assert result[0].score == result[0].path_score


def test_blank_line_padding_does_not_change_body_rank():
    result = retrieve_planning_evidence(
        {"a.ts": "window resolution", "b.ts": "\n" * 100 + "window resolution"},
        ("window", "resolution"),
    )
    assert result[0].score == result[1].score


def test_whitespace_only_files_supply_no_evidence_and_do_not_change_corpus_scores():
    contents = {"window.ts": "window resolution"}
    expected = retrieve_planning_evidence(contents, ("window", "resolution"))
    actual = retrieve_planning_evidence(
        contents | {"window-empty.ts": " \n\t\n"}, ("window", "resolution")
    )
    assert actual == expected


def test_compaction_keeps_late_explicit_identifier_and_exact_source_lines():
    lines = [f"// availability {index}" for index in range(200)]
    lines[149] = "int POLL_INTERVAL_SECONDS = 900;"
    original = retrieve_planning_evidence(
        {"source.java": "\n".join(lines)}, ("availability", "poll_interval_seconds")
    )[0]
    compact = compact_planning_evidence(original, 15)
    assert compact.lines()[150] == lines[149]
    assert len(compact.lines()) == 15
    assert compact.lines().items() <= original.lines().items()
    assert compact.score == original.score
    assert (
        evidence_projection([compact])[0]["excerpt_sha256"]
        != evidence_projection([original])[0]["excerpt_sha256"]
    )


def test_compaction_of_path_only_evidence_preserves_real_initial_line_numbers():
    original = retrieve_planning_evidence(
        {"price.scss": "\n".join(f".rule{index} {{}}" for index in range(120))}, ("price",)
    )[0]
    compact = compact_planning_evidence(original, 45)
    assert compact.lines() == {number: f".rule{number - 1} {{}}" for number in range(1, 46)}
