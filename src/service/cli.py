import subprocess
import sys
from pathlib import Path

import typer

app = typer.Typer(
    name="cli",
    help="Guide Me Service CLI",
    add_completion=False,
)


def _run_command(command: list[str], description: str) -> bool:
    typer.echo(f"\n{'=' * 60}")
    typer.echo(f"Running {description}...")
    typer.echo(f"{'=' * 60}\n")

    try:
        result = subprocess.run(
            command,
            check=False,
            cwd=Path(__file__).parent.parent.parent,
        )

        if result.returncode == 0:
            typer.secho(f"\n✓ {description} passed\n", fg=typer.colors.GREEN, bold=True)
            return True
        else:
            typer.secho(f"\n✗ {description} failed\n", fg=typer.colors.RED, bold=True)
            return False

    except Exception as e:
        typer.secho(
            f"\n✗ Error running {description}: {e}\n", fg=typer.colors.RED, bold=True
        )
        return False


@app.command()
def lint() -> None:
    typer.secho("Starting lint checks...\n", fg=typer.colors.BLUE, bold=True)

    results: dict[str, bool] = {}

    # Run ty (type checking)
    results["mypy"] = _run_command(
        ["uv", "run", "--no-sync", "mypy", "src/service"], "mypy (type checking)"
    )

    # Run ruff check
    results["ruff check"] = _run_command(
        ["uv", "run", "--no-sync", "ruff", "check", "src"], "ruff check"
    )

    # Run ruff format check
    results["ruff format"] = _run_command(
        ["uv", "run", "--no-sync", "ruff", "format", "src", "tests"],
        "ruff format",
    )

    # Summary
    typer.echo(f"\n{'=' * 60}")
    typer.echo("SUMMARY")
    typer.echo(f"{'=' * 60}\n")

    all_passed = True
    for check, passed in results.items():
        status = "✓ PASSED" if passed else "✗ FAILED"
        color = typer.colors.GREEN if passed else typer.colors.RED
        typer.secho(f"{check:20s} {status}", fg=color, bold=True)
        if not passed:
            all_passed = False

    typer.echo()

    if all_passed:
        typer.secho("All checks passed! 🎉", fg=typer.colors.GREEN, bold=True)
        sys.exit(0)
    else:
        typer.secho(
            "Some checks failed. Please fix the issues above.",
            fg=typer.colors.RED,
            bold=True,
        )
        sys.exit(1)


if __name__ == "__main__":
    app()
