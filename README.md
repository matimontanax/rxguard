# RxGuard v1.0 — biblioteka syntetycznych przypadków recept

RxGuard to lokalny prototyp edukacyjny w Streamlit. Łączy wcześniejsze funkcje przeglądu kandydatów mapowania z biblioteką syntetycznych przypadków, która pozwala porównać wynik istniejącego silnika z oczekiwanym wynikiem scenariusza.

> **Ważne:** RxGuard nie służy do obsługi prawdziwych recept ani podejmowania decyzji o ich realizacji. Nie jest deklarowany jako wyrób medyczny, system certyfikowany ani narzędzie potwierdzające zgodność prawną. Reguły pozostają w statusie przeglądu. Aplikacja nie uwierzytelnia recenzentów i nie zatwierdza mapowań. Nie wpisuj danych pacjentów ani treści prawdziwych recept.

## Zrzuty ekranu

Poniższe obrazy przedstawiają demonstracyjny interfejs aplikacji. Dane widoczne w trybie DEMO są fikcyjne.

### Przegląd projektu

![Dashboard RxGuard](docs/screenshots/przegl%C4%85d%20projektu.png)

### Biblioteka przypadków

![Biblioteka syntetycznych przypadków](docs/screenshots/biblioteka%20przypadkow.png)

### Katalog produktów i mapowania

![Katalog produktów i mapowania](docs/screenshots/produkty%20i%20mapowania.png)

### Laboratorium demonstracyjne

![Laboratorium demonstracyjne](docs/screenshots/laboratorium%20demonstracyjne.png)

### Audyt integralności

![Audyt integralności](docs/screenshots/audyt.png)


## Co zawiera wersja 1.0

- 11 syntetycznych scenariuszy w bibliotece przypadków; scenariusze są powiązane z identyfikatorami reguł i wersją rejestru.
- Walidację schematu biblioteki i danych wejściowych oraz uruchamianie pojedynczego przypadku albo całego zestawu.
- Kolejkę przeglądu kandydatów, historię rekomendacji, menedżer dowodów, panel audytu i eksporty.
- Katalog produktów oparty na lokalnej migawce RPL, pomocnicze mapowanie substancji i widoki jakości danych.
- Automatyczny tryb DEMO z co najmniej pięcioma fikcyjnymi produktami, gdy lokalna migawka RPL nie jest dostępna.
- Lokalny dziennik zdarzeń z kontrolą łańcucha SHA-256 i punktem kontrolnym.

Wynik przypadku mówi wyłącznie, czy aktualny kod zwrócił status zgodny z syntetycznym oczekiwaniem. Nie potwierdza wykładni prawa ani prawidłowości recepty.

## Uruchomienie

Wymagany jest Python 3.10 lub nowszy. Pierwsze uruchomienie wymaga dostępu do pakietów Python.

### Windows

1. Pobierz lub sklonuj repozytorium i rozpakuj cały folder.
2. Uruchom `start_rxguard.bat`. Skrypt tworzy lokalne środowisko `.venv`, instaluje zależności i uruchamia aplikację.

### Windows, macOS lub Linux — ręcznie

W katalogu projektu utwórz i aktywuj środowisko, a następnie zainstaluj zależności:

    python -m venv .venv
    # Windows PowerShell:
    .venv\Scripts\Activate.ps1
    # macOS / Linux:
    source .venv/bin/activate
    python -m pip install -r requirements.txt

Uruchom aplikację:

    python -m streamlit run app.py

Streamlit wyświetli adres lokalny i otworzy aplikację w przeglądarce. Nie wystawiaj jej publicznie jako systemu do pracy klinicznej.

## Katalog produktów: DEMO lub lokalny RPL

- Jeżeli `data/rpl_human_products.json` istnieje lokalnie, aplikacja korzysta z tej pełnej migawki.
- Jeżeli pliku nie ma, aplikacja automatycznie ładuje `data/demo_products.json`. Widoczny komunikat **TRYB DEMO** informuje, że wszystkie produkty są fikcyjne i nie pochodzą z RPL.
- `data/rpl_human_products.json` jest wykluczony przez `.gitignore` i nie powinien być dodawany do repozytorium. Aby skorzystać z niego lokalnie, umieść plik pod tą ścieżką. Po dodaniu lub usunięciu pliku odśwież aplikację.
- Migawka RPL przekazana do projektu ma niepotwierdzone warunki dalszego rozpowszechniania. Nie dodawaj jej do publicznego GitHub bez sprawdzenia praw.

## Testy

Instalacja z `requirements.txt` zawiera również pytest. Uruchom cały zestaw z katalogu projektu:

    python -m pytest -q

Opis zakresu i ograniczeń testów znajduje się w [TESTING.md](TESTING.md).

## Dane i prywatność

- `data/test_cases.json` zawiera scenariusze oznaczone jako syntetyczne. Nie dodawaj prawdziwych danych do biblioteki.
- `data/demo_products.json` zawiera co najmniej pięć całkowicie fikcyjnych rekordów demonstracyjnych.
- `data/rpl_human_products.json`, jeśli jest dostępny lokalnie, to migawka katalogu produktów z datą 2026-11-27, przygotowana z pliku przekazanego do projektu. Metadane źródłowe opisują 20 395 rekordów produktów dla ludzi. To plik lokalny, nie połączenie na żywo z URPL.
- Warunki ponownego rozpowszechniania konkretnej migawki RPL nie zostały potwierdzone. Przed publicznym dodaniem pliku sprawdź warunki jego źródła i prawa do udostępnienia. [Wpis wykazu w portalu Otwarte Dane](https://dane.gov.pl/pl/dataset/397/resource/65521,wykaz-produktow-leczniczych-plik-w-formacie-xlsx).
- Recenzje i źródła są zapisywane lokalnie w `data/mapping_review_events.jsonl`. Dziennik może zawierać ręcznie podany kod recenzenta oraz tekst uzasadnienia. Plik jest wykluczony przez `.gitignore`; sprawdź `git status` przed publikacją.
- Dziennik i jego punkt kontrolny są lokalnymi plikami ignorowanymi przez Git. W świeżym klonie brak obu oznacza pusty dziennik; jeżeli brakuje tylko jednego pliku, aplikacja zgłosi problem integralności. Usunięcia obu plików po zapisaniu historii nie da się wykryć bez zewnętrznej kopii punktu kontrolnego.
- Skan wzorców poufnych danych nie wykazał haseł, tokenów ani pól z danymi pacjentów w kopii przygotowanej do publikacji. Skan automatyczny nie zastępuje ręcznego przeglądu zmian i historii Git.

## Ograniczenia prototypu

- Reguły prawne mają ograniczony zakres i status `in_review`; wymagają niezależnego przeglądu ekspertów przed jakimkolwiek użyciem zawodowym.
- Nie ma uwierzytelniania, potwierdzania kwalifikacji recenzentów ani zarządzania dostępem.
- Rekomendacje są zapisami opinii. Nie zmieniają statusu mapowania, nie zatwierdzają go i nie aktywują reguł.
- Dziennik i migawki są plikami lokalnymi. Łańcuch hashy pomaga wykryć niespójności, ale bez zewnętrznego, podpisanego punktu zaufania nie stanowi gwarancji odporności na celową modyfikację.
- Aplikacja nie ma wdrożonej architektury produkcyjnej, kopii zapasowych, wieloużytkownikowego magazynu ani monitoringu.
- Brak pliku `LICENSE` oznacza, że repozytorium nie ma jeszcze wybranej licencji open source. Dodaj ją dopiero po podjęciu decyzji o prawach do kodu i danych.

## Struktura projektu

- `app.py` — konfiguracja i nawigacja aplikacji Streamlit.
- `rxguard/` — logika domenowa, walidacja, analityka, eksport i moduły interfejsu.
- `data/` — rejestry JSON, kandydaci, dane katalogowe, biblioteka przypadków i lokalny dziennik.
- `tests/` — automatyczne testy jednostkowe i walidacyjne.
- `ARCHITECTURE.md` — opis przepływów i granic modułów.
- `TESTING.md` — zakres testów oraz instrukcje uruchomienia.
- `PUBLICATION_CHECKLIST.md` — checklista przed utworzeniem publicznego repozytorium.
- `.github/workflows/tests.yml` — uruchamia pytest przy każdym pushu i pull requeście.
