from dataclasses import replace

from smc.adapters.parsers.planning_regions import TreeSitterPlanningRegions
from smc.application.planning_evidence import compact_planning_evidence, retrieve_planning_evidence


def test_typescript_pipeline_preserves_failure_branch_in_small_context():
    text = "\n".join(
        [
            "import { Upload, Retry } from './runtime';",
            "const handlers = {",
            "  retry$: events.on(requests.retry).pipe(",
            "    mergeMap(request => service.send(request).pipe(",
            "      map(value => completed(value)),",
            "      catchError(() => of(failed())),",
            "    )),",
            "  ),",
            "};",
            *[f"// retry {i}" for i in range(40)],
        ]
    )
    regions = TreeSitterPlanningRegions().regions("handlers.ts", text)
    assert len(regions) == 1
    assert regions[0].name == "retry$"
    evidence = retrieve_planning_evidence({"handlers.ts": text}, ("retry",))[0]
    result = compact_planning_evidence(replace(evidence, regions=regions), 6)
    assert result.lines() == {i: line for i, line in enumerate(text.splitlines(), 1) if 3 <= i <= 8}


def test_java_method_uses_body_boundary_and_preserves_unicode_line_numbers():
    text = "\n".join(
        [
            "// čuvanje",
            "class Service {",
            "  public int transfer(",
            "      int amount",
            "  ) {",
            "    if (amount < 0) {",
            '      throw new IllegalArgumentException("amount");',
            "    }",
            "    return amount;",
            "  }",
            "}",
            *["// transfer amount" for _ in range(30)],
        ]
    )
    regions = TreeSitterPlanningRegions().regions("Service.java", text)
    assert len(regions) == 1
    assert (regions[0].start_line, regions[0].body_start_line, regions[0].end_line) == (3, 5, 10)
    evidence = retrieve_planning_evidence({"Service.java": text}, ("transfer", "amount"))[0]
    result = compact_planning_evidence(replace(evidence, regions=regions), 5)
    assert result.lines() == {i: line for i, line in enumerate(text.splitlines(), 1) if 5 <= i <= 9}


def test_unknown_language_and_invalid_syntax_do_not_supply_invented_regions():
    provider = TreeSitterPlanningRegions()
    assert provider.regions("settings.yaml", "key: value") == ()
    assert provider.regions("broken.ts", "function broken( {") == ()


def test_typescript_top_level_constants_and_arrow_functions_are_named_regions():
    text = "\n".join(
        [
            "export const NO_DATA = '--';",
            "export const DECIMALS = 2;",
            "export const fmtValue = (value: number) => {",
            "  const temporary = value;",
            "  return temporary.toFixed(DECIMALS);",
            "};",
        ]
    )
    regions = TreeSitterPlanningRegions().regions("format.ts", text)
    by_name = {region.name: region for region in regions}
    assert set(by_name) == {"NO_DATA", "DECIMALS", "fmtValue"}
    assert (by_name["NO_DATA"].start_line, by_name["NO_DATA"].end_line) == (1, 1)
    assert (by_name["fmtValue"].start_line, by_name["fmtValue"].end_line) == (3, 6)
