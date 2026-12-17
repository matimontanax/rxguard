# Testy RxGuard v1.0

## Uruchomienie

W katalogu projektu utwórz środowisko i zainstaluj zależności:

    python -m venv .venv
    # Windows PowerShell:
    .venv\Scripts\Activate.ps1
    # macOS / Linux:
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python -m pytest -q

Na Windowsie można również uruchomić `start_rxguard.bat`; testy należy wywołać osobno poleceniem pytest.

## Zakres istniejącego zestawu

Repozytorium zawiera 82 testy w 15 plikach. Dwa testy dotyczące konkretnych rekordów pełnej migawki RPL są pomijane, gdy tej lokalnej bazy nie ma; pozostałe testy korzystają z danych fikcyjnych lub własnych fixture'ów. Testy obejmują:

- walidację i uruchamianie biblioteki przypadków (`test_case_library.py`);
- wyszukiwanie katalogu i kontrolę kompletności danych (`test_rpl_catalog.py`, `test_catalog_audit.py`, `test_product_identity.py`);
- evaluator i obliczenia ilości (`test_prescription_rules.py`, `test_engine.py`);
- strukturę rejestru reguł i mapowania substancji (`test_rule_registry.py`, `test_substance_mapping.py`);
- rekomendacje, analitykę kolejki, źródła dowodowe, eksporty i audyt dziennika (`test_review_workflow.py`, `test_review_analytics.py`, `test_evidence_manager.py`, `test_exports_v09.py`, `test_v09_review_audit.py`);
- zachowane kontrole danych wcześniejszej wersji (`test_v06_data.py`).
- wybór lokalnego RPL lub danych DEMO, rzeczywiste przełączanie trybów w `AppTest`, świeży pusty dziennik oraz sprawdzanie reguł `.gitignore` przy użyciu `git check-ignore` (`test_publication_data.py`).

Pełny zestaw uruchomiony w środowisku roboczym z lokalną bazą RPL: **82 passed**. Dodatkowy przebieg w kopii bez lokalnej migawki RPL i dziennika, zgodnej z czystym checkoutem CI: **80 passed, 2 skipped**. Środowisko: Python 3.15.2, Streamlit 1.67.0 i pytest 9.2.0. Uruchom ponownie zestaw przed każdym tagiem wydania.

GitHub Actions uruchamia `python -m pytest -q` po każdym pushu i pull requeście, na czystym checkoutcie bez prywatnej migawki RPL ani lokalnego dziennika.

## Co testy potwierdzają

Testy sprawdzają zachowanie funkcji domenowych dla kontrolowanych danych testowych: walidację struktur i wartości, wyniki scenariuszy syntetycznych, agregację rekomendacji, kompletność dowodów, format eksportów oraz wykrywanie niespójności łańcucha zdarzeń.

## Czego testy nie potwierdzają

- Nie potwierdzają poprawności interpretacji prawa ani aktualności reguł.
- Nie oceniają prawdziwych recept, decyzji o wydaniu leku ani skutków klinicznych.
- Nie potwierdzają kwalifikacji użytkownika, bo aplikacja nie uwierzytelnia recenzentów.
- Nie zastępują testów bezpieczeństwa wdrożenia, testów obciążeniowych, kopii zapasowych ani testów wieloużytkownikowych.
- Nie gwarantują odporności dziennika na celowe zmiany dokonane przez osobę mającą dostęp do plików i punktu kontrolnego.

## Zasady danych testowych

Przypadki w `data/test_cases.json` są syntetyczne. Do testów, przykładów i zrzutów ekranu nie dodawaj danych pacjentów, identyfikatorów recept ani treści prawdziwych dokumentów. Jeśli test lokalny dopisze zdarzenia, sprawdź `git status`; lokalny dziennik jest ignorowany przez `.gitignore`.
