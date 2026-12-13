import os
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import TypedDict

import typer
from dotenv import load_dotenv
from pydantic_extra_types.language_code import LanguageAlpha2

from service.config import JWTConfig

app = typer.Typer(
    name="cli",
    help="Guide Me Service CLI",
    add_completion=False,
)


def _load_env_vars(load_project_env: bool) -> dict[str, str]:
    """Load environment variables, optionally including dev.env file."""
    env = os.environ.copy()

    if load_project_env:
        project_root = Path(__file__).parent.parent.parent
        env_file = project_root / "dev.env"

        if env_file.exists():
            typer.secho(f"Loading environment from {env_file}\n", fg=typer.colors.YELLOW)
            load_dotenv(env_file, override=True)
            # Merge loaded env vars with the copy
            env.update(os.environ)
        else:
            typer.secho(
                f"Warning: dev.env file not found at {env_file}",
                fg=typer.colors.YELLOW,
                bold=True,
            )
    else:
        typer.secho("Using system environment variables\n", fg=typer.colors.BLUE)

    return env


def _run_command(command: list[str], description: str, env: dict[str, str] | None = None) -> bool:
    typer.echo(f"\n{'=' * 60}")
    typer.echo(f"Running {description}...")
    typer.echo(f"{'=' * 60}\n")

    try:
        result = subprocess.run(
            command,
            check=False,
            cwd=Path(__file__).parent.parent.parent,
            env=env,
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
    names = [name, f"{name}-test"]
    for n in names:
        # First, check if database exists and create it if it doesn't
        check_result = subprocess.run(
            [  # noqa: S607
                "docker",
                "exec",
                CONTAINER_NAME,
                "psql",
                "-U",
                username,
                "-d",
                "postgres",
                "-p",
                str(port),
                "-tAc",
                f"SELECT 1 FROM pg_database WHERE datname='{n}';",  # noqa: S608
            ],
            capture_output=True,
            text=True,
            check=False,
        )

        if not check_result.stdout.strip():
            # Database doesn't exist, create it
            result = _run_command(
                [
                    "docker",
                    "exec",
                    CONTAINER_NAME,
                    "psql",
                    "-U",
                    username,
                    "-d",
                    "postgres",
                    "-p",
                    str(port),
                    "-c",
                    f'CREATE DATABASE "{n}";',
                ],
                f"create database {n}",
            )
            if not result:
                sys.exit(1)
        else:
            typer.secho(f"Database '{n}' already exists, skipping creation.", fg=typer.colors.YELLOW)

        # Then create the schema in the database
        result = _run_command(
            [
                "docker",
                "exec",
                CONTAINER_NAME,
                "psql",
                "-U",
                username,
                "-d",
                n,
                "-p",
                str(port),
                "-c",
                "SELECT 1;",  # Placeholder - replace with actual schema creation
            ],
            "create database schema",
        )
        if not result:
            sys.exit(1)
        typer.secho(f"Database '{n}' schema created! 🎉", fg=typer.colors.GREEN, bold=True)


@app.command(
    name="lint",
    help="Run lint checks (ty, mypy and ruff).",
)
def lint() -> None:
    typer.secho("Starting lint checks...\n", fg=typer.colors.BLUE, bold=True)

    results: dict[str, bool] = {}

    # Run ty (type checking)
    results["ty"] = _run_command(["uv", "run", "--no-sync", "ty", "check", "src"], "ty (type checking)")
    results["mypy"] = _run_command(["uv", "run", "--no-sync", "mypy"], "mypy (type checking)")

    # Run ruff check
    results["ruff check"] = _run_command(
        ["uv", "run", "--no-sync", "ruff", "check", "--no-fix", "src", "tests"], "ruff check"
    )

    # Run ruff format check
    results["ruff format"] = _run_command(
        ["uv", "run", "--no-sync", "ruff", "format", "--check", "src", "tests"],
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


# Alembic sub-commands
alembic_app = typer.Typer(
    name="alembic",
    help="Database migration commands using Alembic.",
    add_completion=False,
)
app.add_typer(alembic_app, name="alembic")


@alembic_app.command(
    name="upgrade",
    help="Run Alembic migrations to upgrade the database schema.",
)
def alembic_upgrade(
    revision: str = typer.Argument("head", help="Target revision (default: head)"),
    load_project_env: bool = typer.Option(
        True,
        "--load-env/--no-load-env",
        help="Load environment variables from dev.env (default: True for development, "
        "use --no-load-env for production)",
    ),
) -> None:
    typer.secho(f"Running Alembic upgrade to '{revision}'...\n", fg=typer.colors.BLUE, bold=True)

    if not _container_running():
        typer.secho(
            f"Warning: Container '{CONTAINER_NAME}' is not running.\n"
            "💡 Tip: Run 'cli db start' to start the container.",
            fg=typer.colors.YELLOW,
            bold=True,
        )

    env = _load_env_vars(load_project_env)
    result = _run_command(
        ["uv", "run", "--no-sync", "alembic", "-c", "src/alembic/alembic.ini", "upgrade", revision],
        f"alembic upgrade {revision}",
        env=env,
    )
    if not result:
        sys.exit(1)
    typer.secho(f"Alembic upgrade to '{revision}' completed! 🎉", fg=typer.colors.GREEN, bold=True)


@alembic_app.command(
    name="generate",
    help="Generate a new Alembic migration based on model changes.",
)
def alembic_generate(
    message: str = typer.Option(..., "--message", "-m", help="Migration message/description"),
    load_project_env: bool = typer.Option(
        True,
        "--load-env/--no-load-env",
        help="Load environment variables from dev.env (default: True for development, "
        "use --no-load-env for production)",
    ),
) -> None:
    typer.secho(f"Generating Alembic migration: '{message}'...\n", fg=typer.colors.BLUE, bold=True)

    if not _container_running():
        typer.secho(
            f"Warning: Container '{CONTAINER_NAME}' is not running.\n"
            "💡 Tip: Run 'cli db start' to start the container.",
            fg=typer.colors.YELLOW,
            bold=True,
        )

    env = _load_env_vars(load_project_env)
    result = _run_command(
        [
            "uv",
            "run",
            "--no-sync",
            "alembic",
            "-c",
            "src/alembic/alembic.ini",
            "revision",
            "--autogenerate",
            "-m",
            message,
        ],
        "alembic revision (autogenerate)",
        env=env,
    )
    if not result:
        sys.exit(1)
    typer.secho(f"Alembic migration '{message}' generated! 🎉", fg=typer.colors.GREEN, bold=True)


@alembic_app.command(
    name="downgrade",
    help="Downgrade the database schema to a previous revision.",
)
def alembic_downgrade(
    revision: str = typer.Argument("-1", help="Target revision (default: -1 for one step back)"),
    load_project_env: bool = typer.Option(
        True,
        "--load-env/--no-load-env",
        help="Load environment variables from dev.env (default: True for development, "
        "use --no-load-env for production)",
    ),
) -> None:
    typer.secho(f"Running Alembic downgrade to '{revision}'...\n", fg=typer.colors.BLUE, bold=True)

    if not _container_running():
        typer.secho(
            f"Warning: Container '{CONTAINER_NAME}' is not running.\n"
            "💡 Tip: Run 'cli db start' to start the container.",
            fg=typer.colors.YELLOW,
            bold=True,
        )

    env = _load_env_vars(load_project_env)
    result = _run_command(
        ["uv", "run", "--no-sync", "alembic", "-c", "src/alembic/alembic.ini", "downgrade", revision],
        f"alembic downgrade {revision}",
        env=env,
    )
    if not result:
        sys.exit(1)
    typer.secho(f"Alembic downgrade to '{revision}' completed! 🎉", fg=typer.colors.GREEN, bold=True)


@alembic_app.command(
    name="current",
    help="Show the current database migration revision.",
)
def alembic_current(
    load_project_env: bool = typer.Option(
        True,
        "--load-env/--no-load-env",
        help="Load environment variables from dev.env (default: True for development, "
        "use --no-load-env for production)",
    ),
) -> None:
    typer.secho("Getting current Alembic revision...\n", fg=typer.colors.BLUE, bold=True)

    if not _container_running():
        typer.secho(
            f"Warning: Container '{CONTAINER_NAME}' is not running.\n"
            "💡 Tip: Run 'cli db start' to start the container.",
            fg=typer.colors.YELLOW,
            bold=True,
        )

    env = _load_env_vars(load_project_env)
    result = _run_command(
        ["uv", "run", "--no-sync", "alembic", "-c", "src/alembic/alembic.ini", "current"],
        "alembic current",
        env=env,
    )
    if not result:
        sys.exit(1)


@alembic_app.command(
    name="history",
    help="Show the migration history.",
)
def alembic_history(
    load_project_env: bool = typer.Option(
        True,
        "--load-env/--no-load-env",
        help="Load environment variables from dev.env (default: True for development, "
        "use --no-load-env for production)",
    ),
) -> None:
    typer.secho("Getting Alembic migration history...\n", fg=typer.colors.BLUE, bold=True)

    env = _load_env_vars(load_project_env)
    result = _run_command(
        ["uv", "run", "--no-sync", "alembic", "-c", "src/alembic/alembic.ini", "history"],
        "alembic history",
        env=env,
    )
    if not result:
        sys.exit(1)


@app.command(
    name="start-service",
    help="Run database migrations and start the FastAPI service.",
)
def start_service(
    host: str = typer.Option("0.0.0.0", "--host", help="Host to bind the service to"),
    port: int = typer.Option(8000, "--port", help="Port to bind the service to"),
    reload: bool = typer.Option(False, "--reload", help="Enable auto-reload for development"),
    load_project_env: bool = typer.Option(
        True,
        "--load-env/--no-load-env",
        help="Load environment variables from dev.env (default: True for development, "
        "use --no-load-env for production)",
    ),
) -> None:
    typer.secho("Starting Guide Me Service...\n", fg=typer.colors.BLUE, bold=True)

    # Step 1: Run migrations
    typer.secho("Step 1: Running database migrations...\n", fg=typer.colors.CYAN, bold=True)
    env = _load_env_vars(load_project_env)

    migration_result = _run_command(
        ["uv", "run", "--no-sync", "alembic", "-c", "src/alembic/alembic.ini", "upgrade", "head"],
        "alembic upgrade head",
        env=env,
    )

    if not migration_result:
        typer.secho(
            "\n✗ Migration failed! Service will not start.\n",
            fg=typer.colors.RED,
            bold=True,
        )
        sys.exit(1)

    typer.secho("\n✓ Migrations completed successfully!\n", fg=typer.colors.GREEN, bold=True)

    # Step 2: Start the service
    typer.secho("Step 2: Starting FastAPI service...\n", fg=typer.colors.CYAN, bold=True)
    typer.secho(f"Service will be available at http://{host}:{port}\n", fg=typer.colors.GREEN)

    command = [
        "python",
        "-m",
        "fastapi",
        "run",
        "src/service/main.py",
        "--host",
        host,
        "--port",
        str(port),
    ]

    if reload:
        command.append("--reload")
        typer.secho("⚠️  Auto-reload enabled (development mode)\n", fg=typer.colors.YELLOW)

    # Run the service (this will block until service is stopped)
    try:
        subprocess.run(
            command,
            check=True,
            cwd=Path(__file__).parent.parent.parent,
            env=env,
        )
    except KeyboardInterrupt:
        typer.secho("\n\n✓ Service stopped by user\n", fg=typer.colors.YELLOW, bold=True)
    except subprocess.CalledProcessError as e:
        typer.secho(f"\n✗ Service failed with error: {e}\n", fg=typer.colors.RED, bold=True)
        sys.exit(1)


# Auth sub-commands
auth_app = typer.Typer(
    name="auth",
    help="Authentication and token management commands.",
    add_completion=False,
)
app.add_typer(auth_app, name="auth")


@auth_app.command(
    name="token",
    help="Generate a test JWT token for development and testing.",
)
def auth_token(
    email: str = typer.Option("test@example.com", "--email", "-e", help="User email for the token"),
    name: str = typer.Option("Test User", "--name", "-n", help="User name for the token"),
    google_id: str = typer.Option("test-google-id-12345", "--google-id", "-g", help="Google ID for the token"),
    user_id: int | None = typer.Option(None, "--user-id", "-u", help="Database user ID (optional)"),
    expiration_minutes: int = typer.Option(60, "--expiration", "-x", help="Token expiration in minutes (default: 60)"),
    load_project_env: bool = typer.Option(
        True,
        "--load-env/--no-load-env",
        help="Load environment variables from dev.env (default: True)",
    ),
) -> None:
    typer.secho("Generating test authentication token...\n", fg=typer.colors.BLUE, bold=True)

    # Load environment for JWT config
    _load_env_vars(load_project_env)

    # Import here to avoid loading dependencies for other CLI commands
    from service.logic.auth.jwt_handler import create_jwt_token  # noqa: PLC0415
    from service.models.auth import GoogleUserInfo  # noqa: PLC0415

    try:
        # Create JWT config - override expiration if specified
        jwt_config = JWTConfig(access_token_expiration_minutes=expiration_minutes)

        # Create fake user info
        user_info = GoogleUserInfo(
            email=email,
            name=name,
            google_id=google_id,
            picture=f"https://ui-avatars.com/api/?name={name.replace(' ', '+')}",
            email_verified=True,
        )

        # Generate the token
        token = create_jwt_token(user_info=user_info, jwt_config=jwt_config, user_id=user_id or 0)

        # Display the results
        typer.echo(f"\n{'=' * 60}")
        typer.secho("✓ Test Token Generated Successfully!", fg=typer.colors.GREEN, bold=True)
        typer.echo(f"{'=' * 60}\n")

        typer.secho("User Information:", fg=typer.colors.CYAN, bold=True)
        typer.echo(f"  Email:     {email}")
        typer.echo(f"  Name:      {name}")
        typer.echo(f"  Google ID: {google_id}")
        if user_id:
            typer.echo(f"  User ID:   {user_id}")
        typer.echo(f"  Expires:   {expiration_minutes} minutes\n")

        typer.secho("Access Token:", fg=typer.colors.CYAN, bold=True)
        typer.echo(f"{token}\n")

        typer.secho("Usage Example:", fg=typer.colors.YELLOW, bold=True)
        typer.echo('curl -H "Authorization: Bearer <token>" http://localhost:8000/api/endpoint\n')

        typer.secho("⚠️  WARNING: This token is for TESTING ONLY!", fg=typer.colors.RED, bold=True)
        typer.secho("   Do not use in production environments.\n", fg=typer.colors.RED)

    except Exception as e:
        typer.secho(f"\n✗ Error generating token: {e}\n", fg=typer.colors.RED, bold=True)
        sys.exit(1)


@app.command(
    name="seed",
    help="Seed the database with test data (users, places, and history).",
)
def seed(  # noqa: PLR0915
    load_project_env: bool = typer.Option(
        True,
        "--load-env/--no-load-env",
        help="Load environment variables from dev.env (default: True)",
    ),
) -> None:
    typer.secho("Seeding database with test data...\n", fg=typer.colors.BLUE, bold=True)

    # Load environment
    _load_env_vars(load_project_env)

    # Import here to avoid loading dependencies for other CLI commands
    import asyncio  # noqa: PLC0415

    from service.config import (  # noqa: PLC0415
        DBSettings,
        JWTConfig,
    )
    from service.db.places_dal import PlacesDAL  # noqa: PLC0415
    from service.db.places_history_dal import PlacesHistoryDAL  # noqa: PLC0415
    from service.db.users_dal import UsersDAL  # noqa: PLC0415
    from service.logic.auth.jwt_handler import create_jwt_token  # noqa: PLC0415
    from service.models.auth import GoogleUserInfo  # noqa: PLC0415
    from service.models.location import Coordinates, PlaceDetails, PlaceProvider  # noqa: PLC0415
    from service.utils.init_db import get_async_session  # noqa: PLC0415

    class SeedPlace(TypedDict):
        name: str
        category: str
        coordinates: Coordinates
        address: str
        vicinity: str
        types: list[str]

    async def seed_database() -> None:
        db_config = DBSettings()

        async with get_async_session(db_config) as session:
            users_dal = UsersDAL(session)
            places_dal = PlacesDAL(session)
            places_history_dal = PlacesHistoryDAL(session)

            typer.secho("Step 1: Creating test users...\n", fg=typer.colors.CYAN, bold=True)

            # Create the main test user (matches the token generation)
            test_user_info = GoogleUserInfo(
                email="test@example.com",
                name="Test User",
                google_id="test-google-id-12345",
                picture="https://ui-avatars.com/api/?name=Test+User",
                email_verified=True,
            )
            test_user = await users_dal.add_user(test_user_info)
            typer.secho(f"  ✓ Created test user: {test_user.email} (ID: {test_user.id})", fg=typer.colors.GREEN)
            jwt_config = JWTConfig(access_token_expiration_minutes=60)
            token = create_jwt_token(user_info=test_user_info, jwt_config=jwt_config, user_id=test_user.id)
            typer.secho(f"  ✓ Created test user token: {token}", fg=typer.colors.GREEN)
            # Create additional test users
            additional_users = [
                GoogleUserInfo(
                    email="alice@example.com",
                    name="Alice Johnson",
                    google_id="alice-google-id-67890",
                    picture="https://ui-avatars.com/api/?name=Alice+Johnson",
                    email_verified=True,
                ),
                GoogleUserInfo(
                    email="reubinoff@gmail.com",
                    name="Moshe",
                    google_id="bob-google-id-11223",
                    picture="https://ui-avatars.com/api/?name=Bob+Smith",
                    email_verified=True,
                ),
            ]

            created_users = [test_user]
            for user_info in additional_users:
                user = await users_dal.add_user(user_info)
                created_users.append(user)
                typer.secho(f"  ✓ Created user: {user.email} (ID: {user.id})", fg=typer.colors.GREEN)

            typer.secho(f"\n✓ Created {len(created_users)} users\n", fg=typer.colors.GREEN, bold=True)

            # Step 2: Create test places
            typer.secho("Step 2: Creating test places...\n", fg=typer.colors.CYAN, bold=True)

            # Base place templates
            base_places: list[SeedPlace] = [
                {
                    "name": "Sydney Opera House",
                    "category": "tourist_attraction",
                    "coordinates": Coordinates(latitude=-33.8567844, longitude=151.2152967),
                    "address": "Bennelong Point, Sydney NSW 2000, Australia",
                    "vicinity": "Sydney",
                    "types": ["tourist_attraction", "performing_arts_theater", "point_of_interest"],
                },
                {
                    "name": "Eiffel Tower",
                    "category": "tourist_attraction",
                    "coordinates": Coordinates(latitude=48.8583701, longitude=2.2944813),
                    "address": "Champ de Mars, 5 Avenue Anatole France, 75007 Paris, France",
                    "vicinity": "Paris",
                    "types": ["tourist_attraction", "point_of_interest"],
                },
                {
                    "name": "Statue of Liberty",
                    "category": "historical_landmark",
                    "coordinates": Coordinates(latitude=40.6892494, longitude=-74.0445004),
                    "address": "New York, NY 10004, United States",
                    "vicinity": "New York",
                    "types": ["tourist_attraction", "historical_landmark", "point_of_interest"],
                },
                {
                    "name": "Taj Mahal",
                    "category": "historical_landmark",
                    "coordinates": Coordinates(latitude=27.1751448, longitude=78.0421422),
                    "address": "Dharmapuri, Forest Colony, Tajganj, Agra, Uttar Pradesh 282001, India",
                    "vicinity": "Agra",
                    "types": ["tourist_attraction", "historical_landmark", "point_of_interest"],
                },
                {
                    "name": "Louvre Museum",
                    "category": "museum",
                    "coordinates": Coordinates(latitude=48.8606111, longitude=2.337644),
                    "address": "Rue de Rivoli, 75001 Paris, France",
                    "vicinity": "Paris",
                    "types": ["museum", "tourist_attraction", "point_of_interest"],
                },
            ]

            # Generate 50+ places by cycling through base places
            test_places = []
            for i in range(100):
                base = base_places[i % len(base_places)]
                place = PlaceDetails(
                    place_id=f"test-place-id-{i + 1:03d}",
                    provider=PlaceProvider.GOOGLE,
                    name=f"{base['name']} #{i + 1}",
                    category=base["category"],
                    coordinates=base["coordinates"],
                    address=base["address"],
                    rating=4.0 + (i % 10) / 10,
                    user_ratings_total=1000 + (i * 100),
                    distance_meters=0,
                    vicinity=base["vicinity"],
                    types=base["types"],
                    thumbnail_url=f"https://maps.googleapis.com/maps/api/place/photo?maxwidth=400&photoreference=SAMPLE{i + 1}",  # noqa: E501
                )
                test_places.append(place)

            created_places = await places_dal.add_new_places_bulk(test_places, LanguageAlpha2("en"))
            for row, translation in created_places:
                typer.secho(f"  ✓ Created place: {translation.name} (ID: {row.id})", fg=typer.colors.GREEN)

            typer.secho(f"\n✓ Created {len(created_places)} places\n", fg=typer.colors.GREEN, bold=True)

            # Step 3: Create place history
            typer.secho("Step 3: Creating place history...\n", fg=typer.colors.CYAN, bold=True)

            # Add 20+ history entries for each user
            history_count = 0
            for user_idx, user in enumerate(created_users):
                user_history_count = 0
                # Each user visits 20+ different places
                for place_idx, _ in enumerate(created_places[:25]):  # First 25 places
                    # Offset the places each user visits for variety
                    offset = (user_idx * 5) % len(created_places)
                    place_to_visit, _ = created_places[(place_idx + offset) % len(created_places)]

                    await places_history_dal.add_new_place(user.id, place_to_visit.id)
                    user_history_count += 1
                    history_count += 1

                typer.secho(
                    f"  ✓ Added {user_history_count} history entries for {user.name}",
                    fg=typer.colors.GREEN,
                )

            typer.secho(f"\n✓ Created {history_count} history entries total\n", fg=typer.colors.GREEN, bold=True)

    try:
        asyncio.run(seed_database())

        typer.echo(f"\n{'=' * 60}")
        typer.secho("✓ Database seeded successfully!", fg=typer.colors.GREEN, bold=True)
        typer.echo(f"{'=' * 60}\n")

        typer.secho("Test User Credentials:", fg=typer.colors.CYAN, bold=True)
        typer.echo("  Email:     test@example.com")
        typer.echo("  Name:      Test User")
        typer.echo("  Google ID: test-google-id-12345\n")

        typer.secho("💡 Tip: Generate a token for this user with:", fg=typer.colors.YELLOW, bold=True)
        typer.echo("  cli auth token\n")

    except Exception as e:
        typer.secho(f"\n✗ Error seeding database: {e}\n", fg=typer.colors.RED, bold=True)
        sys.exit(1)


if __name__ == "__main__":
    app()
