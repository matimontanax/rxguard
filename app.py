from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from rxguard.case_library import load_case_library
from rxguard.review_analytics import dashboard_metrics
from rxguard.review_workflow import load_review_events, verify_review_files
from rxguard.rpl_catalog import load_product_catalog
from rxguard.rule_registry import get_status_counts, load_rule_registry
from rxguard.substance_mapping import load_mapping_candidates
from rxguard.ui.audit import render_audit_dashboard
from rxguard.ui.case_library import render_case_library
from rxguard.ui.catalog import render_catalog_page
from rxguard.ui.dashboard import render_dashboard
from rxguard.ui.evidence import render_evidence_manager
from rxguard.ui.exports import render_export_center
from rxguard.ui.governance import render_data_quality, render_rule_registry
from rxguard.ui.labs import render_demo_labs
from rxguard.ui.review_queue import render_review_queue

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
PRODUCTS_FILE = DATA_DIR / "rpl_human_products.json"
DEMO_PRODUCTS_FILE = DATA_DIR / "demo_products.json"
METADATA_FILE = DATA_DIR / "source_metadata.json"
RULES_FILE = DATA_DIR / "rules_registry.json"
RULE_TEMPLATE_FILE = DATA_DIR / "rule_template.json"
MAPPING_FILE = DATA_DIR / "controlled_substance_mapping_candidates.json"
LEGAL_SOURCES_FILE = DATA_DIR / "legal_sources.json"
REVIEW_LOG_FILE = DATA_DIR / "mapping_review_events.jsonl"
CASE_LIBRARY_FILE = DATA_DIR / "test_cases.json"

st.set_page_config(
    page_title="RxGuard · Test Library v1.0",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_data(show_spinner="Wczytywanie katalogu produktów…")
def get_products(full_catalog_available: bool) -> tuple[list[dict], str]:
    # File availability is part of the cache key so adding/removing the local
    # snapshot switches modes on the next Streamlit rerun.
    return load_product_catalog(
        PRODUCTS_FILE,
        DEMO_PRODUCTS_FILE,
        prefer_rpl=full_catalog_available,
    )


@st.cache_data(show_spinner="Wczytywanie metadanych i rejestrów…")
def get_static_data() -> tuple[dict, dict, dict, dict, dict]:
    metadata = json.loads(METADATA_FILE.read_text(encoding="utf-8"))
    mapping = load_mapping_candidates(MAPPING_FILE)
    rules = load_rule_registry(RULES_FILE)
    rule_template = json.loads(RULE_TEMPLATE_FILE.read_text(encoding="utf-8"))
    legal_sources = json.loads(LEGAL_SOURCES_FILE.read_text(encoding="utf-8"))
    return metadata, mapping, rules, rule_template, legal_sources


st.markdown(
    """
    <style>
      .block-container { padding-top: 1.8rem; padding-bottom: 3rem; max-width: 1480px; }
      [data-testid="stSidebar"] { border-right: 1px solid rgba(100, 116, 139, 0.18); }
      div[data-testid="stMetric"] { padding: 0.25rem 0; }
      h1 { letter-spacing: -0.035em; }
    </style>
    """,
    unsafe_allow_html=True,
)

try:
    products, catalog_mode = get_products(PRODUCTS_FILE.is_file())
    demo_mode = catalog_mode == "demo"
    metadata, mapping, registry, rule_template, legal_sources = get_static_data()
    if demo_mode:
        metadata = {
            **metadata,
            "source_file": DEMO_PRODUCTS_FILE.name,
            "source_snapshot_date": "DEMO",
            "source_origin": "Fikcyjne dane demonstracyjne RxGuard",
            "source_total_rows_excluding_header": len(products),
            "source_human_rows": len(products),
            "source_veterinary_rows_excluded": 0,
            "source_type_filter": "synthetic_demo_only",
            "notes": [
                "Wszystkie rekordy są fikcyjnymi produktami demonstracyjnymi.",
                "Dane nie pochodzą z rejestru RPL i nie opisują prawdziwych produktów leczniczych.",
            ],
        }
except (OSError, json.JSONDecodeError, ValueError) as exc:
    st.error(f"Nie udało się wczytać danych RxGuard: {exc}")
    st.stop()

try:
    case_library = load_case_library(CASE_LIBRARY_FILE, registry)
    case_library_error = None
except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
    # A damaged new fixture set should not disable the preserved v0.9.1 pages.
    case_library = {"cases": [], "library_version": "unknown"}
    case_library_error = str(exc)

try:
    review_events = load_review_events(REVIEW_LOG_FILE)
    audit_report = verify_review_files(REVIEW_LOG_FILE)
except (OSError, ValueError) as exc:
    review_events = []
    audit_report = {
        "valid": False,
        "checked_events": 0,
        "event_count": 0,
        "problem_event": None,
        "head_hash": "nieznany",
        "checkpoint_present": False,
        "reason": str(exc),
    }

candidates = mapping.get("candidates", [])
metrics = dashboard_metrics(candidates, review_events, products)
candidate_rows = metrics["candidate_rows"]

st.warning(
    "PROTOTYP EDUKACYJNY. Nie używaj RxGuard do decyzji o realizacji recept. Nie wpisuj danych pacjentów ani prawdziwych recept. "
    "Recenzenci nie są uwierzytelniani, a rekomendacje nie zatwierdzają mapowań.",
    icon="⚠️",
)
if demo_mode:
    st.warning(
        "TRYB DEMO — katalog zawiera wyłącznie fikcyjne produkty demonstracyjne. "
        "Pełna lokalna migawka RPL nie została znaleziona.",
        icon="🧪",
    )

with st.sidebar:
    st.markdown("# 🛡️ RxGuard")
    st.caption("v1.0 · Synthetic Prescription Test Library")
    st.markdown("---")
    page = st.radio(
        "Nawigacja",
        [
            "Przegląd projektu",
            "Biblioteka przypadków",
            "Kolejka recenzji",
            "Menedżer dowodów",
            "Audyt integralności",
            "Centrum eksportu",
            "Produkty i mapowania",
            "Jakość danych RPL",
            "Rejestr reguł i źródeł",
            "Laboratorium demonstracyjne",
        ],
        label_visibility="collapsed",
        key="rxguard_navigation",
    )
    st.markdown("---")
    st.metric(
        "Produkty demonstracyjne" if demo_mode else "Produkty dla ludzi",
        f"{len(products):,}".replace(",", " "),
    )
    if demo_mode:
        st.caption("TRYB DEMO · dane fikcyjne")
    else:
        st.caption(f"Migawka RPL · {metadata.get('source_snapshot_date', 'nieznana data')}")
    st.metric("Kandydaci mapowania", len(candidates))
    st.metric("Reguły zatwierdzone", get_status_counts(registry)["approved"])
    if audit_report.get("valid"):
        st.success(f"Dziennik · {audit_report.get('event_count', 0)} wpisów")
    else:
        st.error("Dziennik wymaga sprawdzenia")
    st.link_button("Otwórz oficjalny RPL", "https://rejestry.ezdrowie.gov.pl/rpl/search/public")

if page == "Przegląd projektu":
    render_dashboard(metrics, review_events, audit_report)
elif page == "Kolejka recenzji":
    render_review_queue(
        candidates=candidates,
        candidate_rows=candidate_rows,
        events=review_events,
        mapping=mapping,
        metadata=metadata,
        review_log_path=REVIEW_LOG_FILE,
        audit_report=audit_report,
    )
elif page == "Menedżer dowodów":
    render_evidence_manager(
        candidates=candidates,
        events=review_events,
        review_log_path=REVIEW_LOG_FILE,
        audit_report=audit_report,
    )
elif page == "Audyt integralności":
    render_audit_dashboard(events=review_events, audit_report=audit_report, review_log_path=REVIEW_LOG_FILE)
elif page == "Centrum eksportu":
    render_export_center(
        candidates=candidates,
        products=products,
        events=review_events,
        metadata=metadata,
        rules=registry,
        legal_sources=legal_sources,
        audit_report=audit_report,
        review_log_path=REVIEW_LOG_FILE,
    )
elif page == "Biblioteka przypadków":
    if case_library_error:
        st.error(f"Nie udało się wczytać biblioteki przypadków: {case_library_error}")
        st.info("Pozostałe funkcje RxGuard pozostają dostępne.")
    else:
        render_case_library(case_library)
elif page == "Produkty i mapowania":
    render_catalog_page(products, mapping, metadata)
elif page == "Jakość danych RPL":
    render_data_quality(products)
elif page == "Rejestr reguł i źródeł":
    render_rule_registry(registry, rule_template, legal_sources)
else:
    render_demo_labs()
