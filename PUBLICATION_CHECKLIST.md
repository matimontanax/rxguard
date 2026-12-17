# Checklista przed publikacją RxGuard

## Wykonane przy przygotowaniu kopii portfolio

- [x] Utworzono osobną kopię `RxGuard-v1.0-GitHub`; oryginalny folder v1.0 pozostał bez zmian.
- [x] Dodano README po polsku i angielsku, opis architektury oraz opis testów.
- [x] Uzupełniono `.gitignore` o środowiska, cache, sekrety i lokalny dziennik recenzji.
- [x] Porównano pliki aplikacji, danych i testów z bazową v1.0: nie znaleziono nieoczekiwanych różnic.
- [x] Skan wzorców sekretów i danych osobowych nie wykazał trafień w plikach projektu.
- [x] Potwierdzono brak katalogów `__pycache__`, `.pytest_cache` i `.venv` w przygotowanej kopii.
- [x] Dodano fikcyjny katalog demonstracyjny i automatyczny fallback, gdy lokalny RPL nie istnieje.
- [x] Dodano workflow pytest dla push i pull request oraz testy prywatności i przełączania trybów.
- [x] Uruchomiono testy z lokalnym RPL (82 passed) i bez lokalnego RPL ani dziennika (80 passed, 2 skipped).

## Do wykonania przed publicznym repozytorium

- [ ] Potwierdź warunki rozpowszechniania migawki RPL z 2026-11-27. Jeśli nie są jasne, nie dodawaj `data/rpl_human_products.json` do publicznego repozytorium; opisz skąd pobrać lub jak lokalnie dostarczyć dane.
- [ ] Wybierz licencję dla kodu i danych, do których masz prawa, i dodaj odpowiedni plik `LICENSE`. Obecnie licencja nie została wybrana.
- [ ] Uruchom `python -m pytest -q` w świeżym środowisku przed tagiem wydania.
- [ ] Uruchom aplikację po czystym klonowaniu i sprawdź podstawową nawigację oraz bibliotekę syntetycznych przypadków.
- [ ] Przed commitem sprawdź `git status` i upewnij się, że nie ma `data/rpl_human_products.json`, dziennika ani punktu kontrolnego, eksportów, `.env`, sekretów Streamlit ani lokalnych zrzutów ekranu.
- [ ] Jeśli repozytorium ma historię Git, przeskanuj również wszystkie commity, nie tylko bieżący katalog.
- [ ] Sprawdź podgląd README na GitHubie i upewnij się, że zrzuty ekranu nie zawierają danych poufnych.
- [ ] Zachowaj jasne oznaczenie prototypu edukacyjnego. Nie deklaruj certyfikacji, weryfikacji ekspertów ani zgodności prawnej bez niezależnego potwierdzenia.
