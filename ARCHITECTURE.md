# Architektura RxGuard v1.0

## Przegląd

RxGuard jest jedną lokalną aplikacją Streamlit. `app.py` ładuje dane, buduje nawigację i przekazuje dane do funkcji widoków w `rxguard/ui/`. Logika domenowa znajduje się głównie w modułach `rxguard/`, dzięki czemu jest testowana bez uruchamiania interfejsu.

    Użytkownik
       │
       ▼
    app.py ──► rxguard/ui/* ──► funkcje domenowe w rxguard/*
       │                             │
       └──────── odczyt danych ◄─────┘
                  data/*.json
       │
       └──────── zapis zdarzeń ──► mapping_review_events.jsonl

## Warstwy i odpowiedzialności

- **Aplikacja (`app.py`)** — inicjuje stronę, przygotowuje wspólne dane, wybiera stronę i wywołuje renderer. Nie jest magazynem reguł ani implementacją całej logiki.
- **Interfejs (`rxguard/ui/`)** — renderuje dashboard, kolejkę, dowody, audyt, eksport, katalog, governance, laboratoria i bibliotekę przypadków. Moduły widoków wywołują usługi domenowe.
- **Logika domenowa (`rxguard/`)** — realizuje wyszukiwanie katalogu (`rpl_catalog.py`), identyfikację produktów, mapowanie substancji, ewaluację ograniczonego zestawu reguł recept, walidację rejestru reguł, rekomendacje, dowody, analitykę, eksporty i audyt.
- **Biblioteka przypadków (`case_library.py`)** — waliduje strukturę pliku scenariuszy, wiązanie z istniejącym rejestrem i pola wejściowe, a następnie uruchamia istniejący evaluator. Wykonanie jest odczytowe i nie zapisuje rekomendacji ani nie zmienia rejestru.
- **Dane (`data/`)** — lokalne pliki JSON i JSONL. Oddzielają migawki oraz rejestry od kodu, ale nie zapewniają transakcyjnej bazy danych.
- **Testy (`tests/`)** — sprawdzają logikę domenową, walidację danych i integralność dziennika.

## Dane i przepływy

### Katalog i reguły

`app.py` odczytuje katalog produktów, kandydatów mapowania, rejestr reguł, źródła prawne i bibliotekę przypadków. `load_product_catalog()` wybiera lokalny plik `rpl_human_products.json`, jeśli istnieje; w przeciwnym razie ładuje `demo_products.json`. Tryb katalogu jest elementem klucza cache Streamlit, więc dodanie lub usunięcie pełnego pliku zmienia tryb po następnym rerunie. Rejestr RPL jest lokalną migawką, a nie aktualizowanym połączeniem z usługą URPL.

`demo_products.json` zawiera pięć fikcyjnych rekordów. W trybie DEMO interfejs pokazuje ostrzeżenie, a metadane przekazywane do eksportu oznaczają dane jako demonstracyjne, nie jako RPL.

Ewaluator w `prescription_rules.py` zwraca statusy dla ograniczonego zakresu danych wejściowych. Rejestr reguł opisuje podstawę i status, ale obecne wpisy pozostają w `in_review`. Wynik nie zatwierdza mapowania ani nie wyznacza sposobu realizacji recepty.

### Przypadki testowe

`data/test_cases.json` zawiera syntetyczne dane i oczekiwane statusy. `case_library.py` odrzuca błędne lub nieznane pola i sprawdza powiązanie przypadku z rejestrem reguł. UI pokazuje wynik porównania; nie modyfikuje wejściowego rejestru i nie dopisuje zdarzeń do dziennika.

### Recenzje, źródła i audyt

Rekomendacje i zmiany źródeł dowodowych są zapisywane jako zdarzenia w `data/mapping_review_events.jsonl`. Zapis dopisuje nowe zdarzenie zamiast nadpisywać poprzednią historię. `review_workflow.py` oblicza SHA-256 łańcucha zdarzeń, obsługuje blokadę zapisu i sprawdza dziennik względem pliku punktu kontrolnego `mapping_review_events.jsonl.head.json`. Dziennik i punkt kontrolny są ignorowane przez Git. Gdy oba nie istnieją i nie ma wpisów, aplikacja traktuje stan jako świeżą pustą historię; jeśli brakuje jednego z plików przy istniejącej historii, kontrola zgłasza problem. To mechanizm wykrywania niespójności w lokalnym pliku, a nie podpis cyfrowy ani zewnętrzny rejestr zaufania. Usunięcie obu plików nie jest wykrywalne bez zewnętrznej kopii.

Eksporty powstają na żądanie użytkownika jako CSV lub JSON/JSONL. Użytkownik odpowiada za bezpieczne przechowywanie pobranych plików.

## Pakiety i zależności

`requirements.txt` zawiera Streamlit (interfejs) i pytest (testy). Zakres wersji dopuszcza nowsze wydania w zadanych granicach; nie ma pliku blokady wersji. Workflow `.github/workflows/tests.yml` instaluje te zależności i uruchamia pytest po pushu i pull requeście. Uruchomienie `start_rxguard.bat` tworzy `.venv`, instaluje zależności i uruchamia `streamlit run app.py`.

## Granice architektury

- Aplikacja jest przeznaczona do lokalnego prototypowania; nie ma uwierzytelniania, autoryzacji, wielu użytkowników ani współbieżnego magazynu bazodanowego.
- Pliki dziennika można edytować lokalnie. Punkt kontrolny pomaga wykryć zmianę, lecz osoba mogąca zmienić oba pliki może odtworzyć spójny lokalny stan.
- Nie ma automatycznego zatwierdzania mapowań ani automatycznego przełączania wersji prawa.
- Przed udostępnieniem migawki RPL publicznie trzeba potwierdzić jej warunki rozpowszechniania. Kod i dane wymagają osobnego wyboru licencji.
- System nie jest certyfikowany, nie stanowi porady prawnej ani medycznej i nie jest walidowany do pracy klinicznej.
