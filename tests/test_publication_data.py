from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess

from streamlit.testing.v1 import AppTest

from rxguard.rpl_catalog import load_product_catalog, load_products
from rxguard.review_workflow import verify_review_files


ROOT = Path(__file__).resolve().parents[1]
DEMO_PATH = ROOT / "data" / "demo_products.json"
IGNORE_PATHS = [
    "data/rpl_human_products.json",
    "data/mapping_review_events.jsonl",
    "data/mapping_review_events.jsonl.head.json",
    "data/mapping_review_events.jsonl.lock",
    "data/reference.xlsx",
    "data/reference.xls",
    "data/reference.csv",
    "data/reference.xml",
    "data/REFERENCE.XLSX",
    "data/REFERENCE.XLS",
    "data/REFERENCE.CSV",
    "data/REFERENCE.XML",
    "exports/reviews.csv",
    ".env",
    ".streamlit/secrets.toml",
]


def test_demo_catalog_contains_at_least_five_fictional_records():
    products = load_products(DEMO_PATH)

    assert len(products) >= 5
    assert all(product["product_id"].startswith("DEMO-") for product in products)
    assert all(product["product_type"] == "Demonstracyjny" for product in products)
    assert all("DEMO" in product["authorization_number"] for product in products)


def test_missing_full_rpl_uses_demo_products(tmp_path):
    products, mode = load_product_catalog(tmp_path / "rpl_human_products.json", DEMO_PATH)

    assert mode == "demo"
    assert products == load_products(DEMO_PATH)


def test_available_local_rpl_takes_precedence(tmp_path):
    local_rpl = tmp_path / "rpl_human_products.json"
    local_products = [{"product_id": "LOCAL-RPL-ONLY", "name": "Lokalny katalog"}]
    local_rpl.write_text(json.dumps(local_products), encoding="utf-8")

    products, mode = load_product_catalog(local_rpl, DEMO_PATH)

    assert mode == "rpl"
    assert products == local_products


def test_catalog_switches_between_demo_and_local_rpl(tmp_path):
    local_rpl = tmp_path / "rpl_human_products.json"

    demo_products, demo_mode = load_product_catalog(local_rpl, DEMO_PATH)
    assert demo_mode == "demo"

    local_rpl.write_text(json.dumps([{"product_id": "LOCAL-RPL", "name": "Lokalny katalog"}]), encoding="utf-8")
    local_products, local_mode = load_product_catalog(local_rpl, DEMO_PATH)
    assert local_mode == "rpl"
    assert local_products[0]["product_id"] == "LOCAL-RPL"

    local_rpl.unlink()
    fallback_products, fallback_mode = load_product_catalog(local_rpl, DEMO_PATH)
    assert fallback_mode == "demo"
    assert fallback_products == demo_products


def test_streamlit_app_runs_and_switches_catalog_modes(tmp_path):
    project = tmp_path / "rxguard"
    ignored_names = shutil.ignore_patterns(
        ".git", ".venv", "venv", "__pycache__", ".pytest_cache",
        "rpl_human_products.json", "mapping_review_events.jsonl*", "*.xlsx", "*.xls", "*.csv", "*.xml",
    )
    shutil.copytree(ROOT, project, ignore=ignored_names)
    app_path = project / "app.py"

    app = AppTest.from_file(str(app_path)).run(timeout=30)
    assert not app.exception
    assert any("TRYB DEMO" in element.value for element in app.warning)

    local_products = load_products(project / "data" / "demo_products.json")
    (project / "data" / "rpl_human_products.json").write_text(json.dumps(local_products), encoding="utf-8")
    app.run(timeout=30)
    assert not app.exception
    assert not any("TRYB DEMO" in element.value for element in app.warning)
    assert any("Migawka RPL" in element.value for element in app.caption)

    (project / "data" / "rpl_human_products.json").unlink()
    app.run(timeout=30)
    assert not app.exception
    assert any("TRYB DEMO" in element.value for element in app.warning)


def test_empty_uninitialized_review_journal_is_valid_without_local_files(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    shutil.copyfile(ROOT / "data" / "review_integrity_policy.json", data_dir / "review_integrity_policy.json")

    report = verify_review_files(data_dir / "mapping_review_events.jsonl")

    assert report["valid"] is True
    assert report["fresh_empty_journal"] is True
    assert report["checkpoint_present"] is False


def test_gitignore_excludes_private_local_files_and_status_omits_them(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    shutil.copyfile(ROOT / ".gitignore", repo / ".gitignore")
    subprocess.run(["git", "init", "-q", str(repo)], check=True)

    for relative_path in IGNORE_PATHS:
        target = repo / Path(relative_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("local-only test fixture", encoding="utf-8")

    ignored = subprocess.run(
        ["git", "-C", str(repo), "check-ignore", "-z", "--stdin"],
        input="\0".join(IGNORE_PATHS).encode("utf-8") + b"\0",
        capture_output=True,
        check=True,
    )
    assert set(ignored.stdout.decode("utf-8").split("\0")[:-1]) == set(IGNORE_PATHS)

    subprocess.run(["git", "-C", str(repo), "add", ".gitignore"], check=True)
    status = subprocess.run(
        ["git", "-C", str(repo), "status", "--short", "--untracked-files=all"],
        text=True,
        capture_output=True,
        check=True,
    )
    assert all("mapping_review_events" not in line for line in status.stdout.splitlines())
    assert all("reference." not in line for line in status.stdout.splitlines())

    demo_status = subprocess.run(
        ["git", "-C", str(repo), "check-ignore", "-q", "--", "data/demo_products.json"],
        text=True,
        capture_output=True,
    )
    assert demo_status.returncode == 1
