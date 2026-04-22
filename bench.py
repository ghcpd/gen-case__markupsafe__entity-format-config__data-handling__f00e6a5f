import argparse
import subprocess
import sys
import time
from dataclasses import dataclass

from markupsafe import Markup
from markupsafe import escape
from markupsafe import get_entity_format
from markupsafe import set_entity_format


@dataclass
class BenchmarkScenario:
    """Defines a single benchmark scenario with input expression and label."""

    name: str
    setup_expr: str
    stmt: str = "escape(s)"


@dataclass
class BenchmarkResult:
    """Stores outcome of a single benchmark run."""

    scenario_name: str
    implementation: str
    returncode: int
    elapsed: float


# Default benchmark scenarios matching the original set.
SCENARIOS: list[BenchmarkScenario] = [
    BenchmarkScenario("short escape", '"<strong>Hello, World!</strong>"'),
    BenchmarkScenario("long escape", '"Hello, World!" * 1000'),
    BenchmarkScenario("short plain", '"Hello, World!"'),
    BenchmarkScenario("long plain", '"Hello, World!" * 1000'),
    BenchmarkScenario(
        "long suffix", '"<strong>Hello, World!</strong>" + "x" * 100_000'
    ),
]

IMPLEMENTATIONS = ("native", "speedups")


def _build_setup_code(scenario: BenchmarkScenario, impl: str) -> str:
    """Build the setup string executed before each pyperf timing loop."""
    return (
        "import markupsafe\n"
        f"from markupsafe._{impl} import _escape_inner\n"
        "markupsafe._escape_inner = _escape_inner\n"
        "from markupsafe import escape\n"
        f"s = {scenario.setup_expr}"
    )


def _build_command(scenario: BenchmarkScenario, impl: str) -> list[str]:
    """Assemble the full pyperf command-line invocation."""
    return [
        sys.executable,
        "-m",
        "pyperf",
        "timeit",
        "--name",
        f"{scenario.name} {impl}",
        "-s",
        _build_setup_code(scenario, impl),
        scenario.stmt,
    ]


def run_scenario(
    scenario: BenchmarkScenario, impl: str, *, verbose: bool = False
) -> BenchmarkResult:
    """Execute a single benchmark scenario and return the result."""
    cmd = _build_command(scenario, impl)
    start = time.monotonic()
    proc = subprocess.run(cmd, capture_output=not verbose)
    elapsed = time.monotonic() - start
    return BenchmarkResult(
        scenario_name=scenario.name,
        implementation=impl,
        returncode=proc.returncode,
        elapsed=elapsed,
    )


def run_all(
    scenarios: list[BenchmarkScenario] | None = None,
    implementations: tuple[str, ...] = IMPLEMENTATIONS,
    *,
    verbose: bool = False,
) -> list[BenchmarkResult]:
    """Run every combination of scenario × implementation."""
    if scenarios is None:
        scenarios = SCENARIOS
    results: list[BenchmarkResult] = []
    for scenario in scenarios:
        for impl in implementations:
            results.append(run_scenario(scenario, impl, verbose=verbose))
    return results


def format_results_text(results: list[BenchmarkResult]) -> str:
    """Render results as aligned plain-text columns."""
    lines = ["Benchmark Results", "=" * 62]
    for r in results:
        status = "OK" if r.returncode == 0 else "FAIL"
        lines.append(
            f"  {r.scenario_name:20s} {r.implementation:10s}"
            f" [{status:4s}] {r.elapsed:.2f}s"
        )
    return "\n".join(lines)


def format_results_html(results: list[BenchmarkResult]) -> Markup:
    """Render results as an HTML table, using Markup for safe interpolation."""
    header = Markup(
        "<table>\n<thead><tr>"
        "<th>Scenario</th><th>Impl</th><th>Status</th><th>Time</th>"
        "</tr></thead>\n<tbody>\n"
    )
    rows: list[Markup] = []
    for r in results:
        status_cls = "ok" if r.returncode == 0 else "fail"
        status_label = escape(status_cls.upper())
        row = Markup(
            '<tr><td>{}</td><td>{}</td><td class="{}">{}</td>'
            "<td>{:.2f}s</td></tr>"
        ).format(
            r.scenario_name,
            r.implementation,
            status_cls,
            status_label,
            r.elapsed,
        )
        rows.append(row)
    footer = Markup("</tbody>\n</table>")
    return header + Markup("\n").join(rows) + Markup("\n") + footer


def validate_implementations() -> bool:
    """Check that native and speedups produce identical output for sample inputs."""
    test_inputs = [
        "<strong>Hello!</strong>",
        "Hello, World!",
        "\"quotes\" & 'apostrophes'",
        '<script>alert("xss")</script>',
        "",
        "&amp; pre-escaped",
    ]
    try:
        from markupsafe._native import _escape_inner as native_fn
    except ImportError:
        return True

    try:
        from markupsafe._speedups import _escape_inner as speedups_fn
    except ImportError:
        return True

    all_match = True
    for s in test_inputs:
        if native_fn(s) != speedups_fn(s):
            print(f"MISMATCH: {s!r}")
            print(f"  native:   {native_fn(s)!r}")
            print(f"  speedups: {speedups_fn(s)!r}")
            all_match = False
    return all_match


def validate_entity_formats() -> None:
    """Show escape output under each entity format for visual comparison."""
    samples = ['"double"', "'single'", "<tag>&amp;</tag>"]
    original = get_entity_format()
    try:
        for fmt in ("html", "xml"):
            set_entity_format(fmt)
            print(f"\n[{fmt}]")
            for s in samples:
                print(f"  {s!r:30s} -> {escape(s)!r}")
    finally:
        set_entity_format(original)


def main() -> None:
    parser = argparse.ArgumentParser(description="MarkupSafe escape benchmarks")
    parser.add_argument(
        "--format",
        choices=["text", "html"],
        default="text",
        help="Output format (default: text)",
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Validate native/speedups consistency and exit",
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true", help="Show pyperf output"
    )
    parser.add_argument(
        "--scenario",
        action="append",
        dest="scenarios",
        help="Run only the named scenario (repeatable)",
    )
    args = parser.parse_args()

    if args.validate:
        ok = validate_implementations()
        print("OK" if ok else "MISMATCH")
        validate_entity_formats()
        raise SystemExit(0 if ok else 1)

    scenarios = SCENARIOS
    if args.scenarios:
        allowed = set(args.scenarios)
        scenarios = [s for s in SCENARIOS if s.name in allowed]

    results = run_all(scenarios, verbose=args.verbose)

    if args.format == "html":
        print(format_results_html(results))
    else:
        print(format_results_text(results))


if __name__ == "__main__":
    main()
