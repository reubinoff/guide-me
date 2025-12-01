import subprocess
import sys
import tomllib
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
        typer.secho(f"\n✗ Error running {description}: {e}\n", fg=typer.colors.RED, bold=True)
        return False


@app.command(
    name="pre-commit",
    help="Run pre-commit checks with all files.",
)
def pre_commit() -> None:
    result = _run_command(["uv", "run", "--no-sync", "pre-commit", "run", "--all-files"], "pre-commit")
    if not result:
        sys.exit(1)
    else:
        typer.secho("Pre-commit checks passed! 🎉", fg=typer.colors.GREEN, bold=True)
        sys.exit(0)


@app.command(
    name="test",
    help="Run tests.",
)
def test() -> None:
    result = _run_command(["uv", "run", "--no-sync", "pytest", "tests"], "pytest")
    if not result:
        sys.exit(1)
    else:
        typer.secho("Tests passed! 🎉", fg=typer.colors.GREEN, bold=True)
        sys.exit(0)


@app.command(
    name="lint",
    help="Run lint checks (ty and ruff).",
)
def lint() -> None:
    typer.secho("Starting lint checks...\n", fg=typer.colors.BLUE, bold=True)

    results: dict[str, bool] = {}

    # Run ty (type checking)
    results["ty"] = _run_command(["uv", "run", "--no-sync", "ty", "check", "src"], "ty (type checking)")

    # Run ruff check
    results["ruff check"] = _run_command(["uv", "run", "--no-sync", "ruff", "check", "src"], "ruff check")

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


@app.command()
def get_version() -> None:
    project_root = Path(__file__).parent.parent.parent
    pyproject_path = project_root / "pyproject.toml"

    try:
        with open(pyproject_path, "rb") as f:
            pyproject_data = tomllib.load(f)

        version = pyproject_data.get("project", {}).get("version", "unknown")
        name = pyproject_data.get("project", {}).get("name", "guide-me")
        description = pyproject_data.get("project", {}).get("description", "")

        typer.secho(f"{name}", fg=typer.colors.BLUE, bold=True)
        typer.echo(f"Version: {version}")
        if description:
            typer.echo(f"Description: {description}")

    except FileNotFoundError:
        typer.secho("Error: pyproject.toml not found", fg=typer.colors.RED, bold=True)
        sys.exit(1)
    except Exception as e:
        typer.secho(f"Error reading version: {e}", fg=typer.colors.RED, bold=True)
        sys.exit(1)


if __name__ == "__main__":
    app()
