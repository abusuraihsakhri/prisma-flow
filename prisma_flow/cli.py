"""
prisma_flow.cli
~~~~~~~~~~~~~~~
CLI entry point for prisma-flow.

Usage:
    prisma-flow --databases 5421 --duplicates 1203 --other 42 \
                --screened 4260 --excluded-screening 3890 \
                --retrieval 370 --not-retrieved 14 \
                --eligible 356 --included 28 \
                --reason "Wrong population:45" \
                --reason "Wrong outcome:38" \
                --reason "Duplicate:12" \
                --output diagram.svg

    prisma-flow --from-json config.json --output diagram.svg
    prisma-flow --from-json config.json --output diagram.png
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

import click

from prisma_flow.model import PRISMAData, PRISMAValidationError, ExclusionReason
from prisma_flow.renderer import render_svg


def _svg_to_png(svg_str: str, output_path: Path, width: int = 900) -> None:
    """
    Convert SVG → PNG using cairosvg if available, else raise with clear message.
    cairosvg is an optional dependency; SVG output never requires it.
    """
    try:
        import cairosvg  # type: ignore
        cairosvg.svg2png(bytestring=svg_str.encode(), write_to=str(output_path),
                         output_width=width)
    except ImportError:
        click.echo(
            "ERROR: PNG export requires 'cairosvg'. Install it with:\n"
            "  pip install cairosvg\n"
            "Alternatively, open the SVG in a browser and save as PNG.",
            err=True,
        )
        sys.exit(1)


def _parse_reason(value: str) -> ExclusionReason:
    """
    Parse a reason string of the form 'Label:count' into an ExclusionReason.
    Raises click.BadParameter with a helpful message on failure.
    """
    if ":" not in value:
        raise click.BadParameter(
            f"Exclusion reason must be in format 'Reason:count', got: {value!r}\n"
            "Example: --reason 'Wrong population:45'"
        )
    label, _, raw_count = value.rpartition(":")
    label = label.strip()
    raw_count = raw_count.strip()
    if not label:
        raise click.BadParameter(f"Reason label cannot be empty in: {value!r}")
    try:
        count = int(raw_count)
    except ValueError:
        raise click.BadParameter(
            f"Count must be an integer in reason '{value}', got: {raw_count!r}"
        )
    if count < 0:
        raise click.BadParameter(f"Count cannot be negative in reason: {value!r}")
    return ExclusionReason(reason=label, count=count)


@click.command(name="prisma-flow")
@click.option("--databases",  "-d",  type=int, default=None,
              help="Records identified from database searches.")
@click.option("--duplicates", "-D",  type=int, default=0,
              help="Duplicates removed from databases.")
@click.option("--other",      "-o",  type=int, default=0,
              help="Records from other sources.")
@click.option("--other-duplicates", type=int, default=0,
              help="Duplicates from other sources.")
@click.option("--screened",   "-s",  type=int, default=None,
              help="Records screened (title/abstract).")
@click.option("--excluded-screening", "-es", type=int, default=0,
              help="Records excluded at title/abstract screening.")
@click.option("--retrieval",  "-r",  type=int, default=None,
              help="Reports sought for retrieval.")
@click.option("--not-retrieved", "-nr", type=int, default=0,
              help="Reports not retrieved.")
@click.option("--eligible",   "-e",  type=int, default=None,
              help="Reports assessed for full-text eligibility.")
@click.option("--included",   "-i",  type=int, default=None,
              help="Studies included in review/meta-analysis.")
@click.option("--reason", "-R", "reasons", multiple=True,
              help="Full-text exclusion reason in format 'Label:count'. Repeatable.")
@click.option("--title",  "-t", default="PRISMA 2020 Flow Diagram",
              help="Diagram title.")
@click.option("--review-type", default="Systematic Review",
              help="Type of review (e.g. 'Meta-Analysis').")
@click.option("--from-json", "json_file", type=click.Path(exists=True, dir_okay=False),
              default=None,
              help="Load all inputs from a JSON config file.")
@click.option("--output", "-O", required=True,
              type=click.Path(dir_okay=False, writable=True),
              help="Output file path (.svg or .png).")
def cli(
    databases: Optional[int],
    duplicates: int,
    other: int,
    other_duplicates: int,
    screened: Optional[int],
    excluded_screening: int,
    retrieval: Optional[int],
    not_retrieved: int,
    eligible: Optional[int],
    included: Optional[int],
    reasons: tuple[str, ...],
    title: str,
    review_type: str,
    json_file: Optional[str],
    output: str,
) -> None:
    """
    Generate a publication-ready PRISMA 2020 flow diagram (SVG or PNG).

    \b
    Quick example:
      prisma-flow -d 5421 -D 1203 -s 4260 -es 3890 -r 370 -nr 14 \\
                  -e 356 -i 28 \\
                  -R "Wrong population:45" -R "Wrong outcome:38" \\
                  -O diagram.svg

    \b
    From JSON:
      prisma-flow --from-json config.json -O diagram.svg
    """
    output_path = Path(output)
    suffix = output_path.suffix.lower()
    if suffix not in (".svg", ".png"):
        click.echo("ERROR: Output file must have .svg or .png extension.", err=True)
        sys.exit(1)

    # ── Load from JSON or from flags ─────────────────────────────────────
    if json_file:
        try:
            raw = json.loads(Path(json_file).read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            click.echo(f"ERROR: Invalid JSON in '{json_file}': {exc}", err=True)
            sys.exit(1)
        try:
            data = PRISMAData.from_dict(raw)
        except PRISMAValidationError as exc:
            click.echo(f"ERROR: {exc}", err=True)
            sys.exit(1)
    else:
        required = {"databases": databases, "screened": screened,
                    "retrieval": retrieval, "eligible": eligible, "included": included}
        missing = [k for k, v in required.items() if v is None]
        if missing:
            click.echo(
                f"ERROR: Missing required options: {', '.join('--' + m for m in missing)}\n"
                "Use --from-json to load from a config file, or provide all flags.",
                err=True,
            )
            sys.exit(1)

        parsed_reasons: list[ExclusionReason] = []
        for r_str in reasons:
            try:
                parsed_reasons.append(_parse_reason(r_str))
            except click.BadParameter as exc:
                click.echo(f"ERROR: {exc}", err=True)
                sys.exit(1)

        try:
            data = PRISMAData(
                databases_n=databases,          # type: ignore[arg-type]
                databases_duplicates=duplicates,
                other_sources_n=other,
                other_duplicates=other_duplicates,
                screened=screened,              # type: ignore[arg-type]
                excluded_screening=excluded_screening,
                sought_retrieval=retrieval,     # type: ignore[arg-type]
                not_retrieved=not_retrieved,
                assessed_eligibility=eligible,  # type: ignore[arg-type]
                exclusion_reasons=parsed_reasons,
                included=included,              # type: ignore[arg-type]
                title=title,
                review_type=review_type,
            )
        except PRISMAValidationError as exc:
            click.echo(f"ERROR: {exc}", err=True)
            sys.exit(1)

    # ── Render ───────────────────────────────────────────────────────────
    svg_str = render_svg(data)

    if suffix == ".svg":
        output_path.write_text(svg_str, encoding="utf-8")
        click.echo(f"✓ SVG written to {output_path}")
    else:
        _svg_to_png(svg_str, output_path)
        click.echo(f"✓ PNG written to {output_path}")


def main() -> None:
    cli()


if __name__ == "__main__":
    main()
