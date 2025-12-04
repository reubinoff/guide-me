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


# Database sub-commands
db_app = typer.Typer(
    name="db",
    help="Database management commands.",
    add_completion=False,
)
app.add_typer(db_app, name="db")

CONTAINER_NAME = "guideme-postgres"
DB_PORT = 5452
DB_USERNAME = "guideme"
DB_PASSWORD = "guideme"  # noqa: S105
DB_NAME = "guide-me"


def _container_exists() -> bool:
    """Check if the database container exists."""
    result = subprocess.run(
        ["docker", "container", "inspect", CONTAINER_NAME],  # noqa: S607
        capture_output=True,
        check=False,
    )
    return result.returncode == 0


def _container_running() -> bool:
    """Check if the database container is running."""
    result = subprocess.run(
        ["docker", "container", "inspect", "-f", "{{.State.Running}}", CONTAINER_NAME],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode == 0 and result.stdout.strip() == "true"


@db_app.command(
    name="start",
    help="Start the PostgreSQL database container.",
)
def db_start(
    username: str = typer.Option(DB_USERNAME, "--username", "-u", help="Database username"),
    password: str = typer.Option(DB_PASSWORD, "--password", "-p", help="Database password"),
    name: str = typer.Option(DB_NAME, "--name", "-n", help="Database name"),
    port: int = typer.Option(DB_PORT, "--port", help="Database port"),
) -> None:
    typer.secho("Starting PostgreSQL database container...\n", fg=typer.colors.BLUE, bold=True)

    if _container_running():
        typer.secho(
            f"Container '{CONTAINER_NAME}' is already running! ✓",
            fg=typer.colors.GREEN,
            bold=True,
        )
        sys.exit(0)

    if _container_exists():
        typer.secho(
            f"Container '{CONTAINER_NAME}' exists but is stopped. Starting it...\n",
            fg=typer.colors.YELLOW,
            bold=True,
        )
        result = _run_command(["docker", "start", CONTAINER_NAME], "docker start")
        if not result:
            sys.exit(1)
        typer.secho("Docker PostgreSQL container started! 🎉", fg=typer.colors.GREEN, bold=True)
        sys.exit(0)

    result = _run_command(
        [
            "docker",
            "run",
            "-d",
            "--name",
            CONTAINER_NAME,
            "-p",
            f"{port}:5432",
            "-e",
            f"POSTGRES_USER={username}",
            "-e",
            f"POSTGRES_PASSWORD={password}",
            "-e",
            f"POSTGRES_DB={name}",
            "postgres:18",
        ],
        "docker postgres",
    )
    if not result:
        sys.exit(1)
    typer.secho("Docker PostgreSQL container started! 🎉", fg=typer.colors.GREEN, bold=True)


@db_app.command(
    name="stop",
    help="Stop the PostgreSQL database container.",
)
def db_stop(
    clean: bool = typer.Option(False, "--clean", "-c", help="Remove the container and its volumes after stopping"),
) -> None:
    typer.secho("Stopping PostgreSQL database container...\n", fg=typer.colors.BLUE, bold=True)

    if not _container_exists():
        typer.secho(
            f"Container '{CONTAINER_NAME}' does not exist.\n💡 Tip: Run 'cli db start' first to create the container.",
            fg=typer.colors.YELLOW,
            bold=True,
        )
        sys.exit(0)

    if not _container_running():
        typer.secho(
            f"Container '{CONTAINER_NAME}' is already stopped.",
            fg=typer.colors.YELLOW,
            bold=True,
        )
        if clean:
            typer.secho("Removing container and volumes...\n", fg=typer.colors.BLUE, bold=True)
            result = _run_command(["docker", "rm", "-v", CONTAINER_NAME], "docker rm")
            if not result:
                sys.exit(1)
            typer.secho("Container and volumes removed! 🧹", fg=typer.colors.GREEN, bold=True)
        sys.exit(0)

    result = _run_command(["docker", "stop", CONTAINER_NAME], "docker stop")
    if not result:
        sys.exit(1)

    if clean:
        typer.secho("Removing container and volumes...\n", fg=typer.colors.BLUE, bold=True)
        result = _run_command(["docker", "rm", "-v", CONTAINER_NAME], "docker rm")
        if not result:
            sys.exit(1)
        typer.secho("Container and volumes removed! 🧹", fg=typer.colors.GREEN, bold=True)
    else:
        typer.secho("Docker PostgreSQL container stopped! 🛑", fg=typer.colors.GREEN, bold=True)


@db_app.command(
    name="create-db",
    help="Create the database schema.",
)
def db_create_db(
    username: str = typer.Option("guideme", "--username", "-u", help="Database username"),
    name: str = typer.Option("guide-me", "--name", "-n", help="Database name"),
    port: int = typer.Option(5432, "--port", help="Database port"),
) -> None:
    typer.secho("Creating database schema...\n", fg=typer.colors.BLUE, bold=True)

    if not _container_exists():
        typer.secho(
            f"Container '{CONTAINER_NAME}' does not exist.\n💡 Tip: Run 'cli db start' first to create the container.",
            fg=typer.colors.RED,
            bold=True,
        )
        sys.exit(1)

    if not _container_running():
        typer.secho(
            f"Container '{CONTAINER_NAME}' is not running.\n💡 Tip: Run 'cli db start' to start the container.",
            fg=typer.colors.RED,
            bold=True,
        )
        sys.exit(1)

    result = _run_command(
        [
            "docker",
            "exec",
            CONTAINER_NAME,
            "psql",
            "-U",
            username,
            "-d",
            name,
            "-p",
            str(port),
            "-c",
            "SELECT 1;",  # Placeholder - replace with actual schema creation
        ],
        "create database schema",
    )
    if not result:
        sys.exit(1)
    typer.secho("Database schema created! 🎉", fg=typer.colors.GREEN, bold=True)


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
