"""Integration test for Docker Compose config — Sprint 1 Task 1.6.

We validate the compose file's structure and required services without actually
starting the stack (that takes 5+ min for Doris). Full E2E spin-up is in
Sprint 4 Task 4.6.
"""
import subprocess
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]  # backend/tests/integration -> repo root
COMPOSE_FILE = REPO_ROOT / "docker-compose.yml"


def test_compose_file_exists():
    assert COMPOSE_FILE.exists(), f"missing {COMPOSE_FILE}"


def test_compose_yaml_parses():
    """docker-compose.yml must be valid YAML."""
    data = yaml.safe_load(COMPOSE_FILE.read_text(encoding="utf-8"))
    assert "services" in data
    assert "version" in data or True  # 'version' is optional in Compose v2+


def test_compose_has_required_services():
    """All 4 services must be declared."""
    data = yaml.safe_load(COMPOSE_FILE.read_text(encoding="utf-8"))
    services = set(data["services"].keys())
    required = {"doris", "postgres", "api", "web"}
    missing = required - services
    assert not missing, f"missing services: {missing}"


def test_compose_api_service_uses_local_dockerfile():
    data = yaml.safe_load(COMPOSE_FILE.read_text(encoding="utf-8"))
    api = data["services"]["api"]
    assert "build" in api, "api must build from local Dockerfile"
    assert "docker/api" in str(api["build"]), f"api build should reference docker/api; got {api['build']}"


def test_compose_api_depends_on_doris_and_pg():
    data = yaml.safe_load(COMPOSE_FILE.read_text(encoding="utf-8"))
    deps = data["services"]["api"].get("depends_on", {})
    assert "doris" in deps and "postgres" in deps


def test_compose_doris_exposes_9030():
    data = yaml.safe_load(COMPOSE_FILE.read_text(encoding="utf-8"))
    doris = data["services"]["doris"]
    ports = " ".join(doris.get("ports", []))
    assert "9030" in ports, f"Doris MySQL protocol port 9030 not exposed; got: {ports}"


def test_compose_pg_exposes_5432():
    data = yaml.safe_load(COMPOSE_FILE.read_text(encoding="utf-8"))
    pg = data["services"]["postgres"]
    ports = " ".join(pg.get("ports", []))
    assert "5432" in ports


def test_compose_api_exposes_8000():
    data = yaml.safe_load(COMPOSE_FILE.read_text(encoding="utf-8"))
    api = data["services"]["api"]
    ports = " ".join(api.get("ports", []))
    assert "8000" in ports


def test_compose_validates_via_docker_cli():
    """`docker compose -f <file> config` must exit 0 (no compose installed → skip)."""
    try:
        r = subprocess.run(
            ["docker", "compose", "-f", str(COMPOSE_FILE), "config", "--quiet"],
            capture_output=True, text=True, timeout=30,
        )
    except FileNotFoundError:
        pytest.skip("docker CLI not installed")
    if r.returncode != 0 and "not found" in (r.stderr + r.stdout).lower():
        pytest.skip("docker compose plugin not installed")
    assert r.returncode == 0, f"docker compose config failed:\n{r.stderr}"


def test_api_dockerfile_exists():
    p = REPO_ROOT / "docker" / "api" / "Dockerfile"
    assert p.exists(), f"missing {p}"


def test_docker_api_dockerfile_runs_uvicorn():
    """The API Dockerfile should expose the FastAPI app via uvicorn."""
    p = REPO_ROOT / "docker" / "api" / "Dockerfile"
    text = p.read_text(encoding="utf-8")
    assert "uvicorn" in text
    assert "app.main" in text
