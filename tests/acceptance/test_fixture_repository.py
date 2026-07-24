from pathlib import Path

FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures/angular_spring_repository"


def test_fixture_covers_phase_zero_roles_and_relationship_examples() -> None:
    expected_paths = {
        "src/app/customer/customer-table.component.ts",
        "src/app/customer/customer-table.component.html",
        "src/app/customer/customer-table.component.scss",
        "src/app/customer/customer-table.component.spec.ts",
        "src/app/customer/customer-table.component.stories.ts",
        "src/app/customer/customer-summary.component.ts",
        "src/app/customer/customer-summary.component.scss",
        "src/app/customer/customer-summary.component.css",
        "src/app/customer/customer.module.ts",
        "src/app/customer/broken.component.ts",
        "src/app/customer/unresolved.component.ts",
        "src/app/customer/mocks/customer.mock.ts",
        "src/app/customer/demo/customer-demo.component.ts",
        "src/app/generated/api.ts",
        "src/app/legacy/legacy-customer.component.ts",
        "src/main/java/example/customer/CustomerController.java",
        "src/main/java/example/customer/CustomerService.java",
    }
    actual_paths = {
        path.relative_to(FIXTURE_ROOT).as_posix()
        for path in FIXTURE_ROOT.rglob("*")
        if path.is_file()
    }
    assert expected_paths <= actual_paths
