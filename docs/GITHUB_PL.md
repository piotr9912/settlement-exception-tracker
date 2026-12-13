# Uruchomienie i dodanie na GitHub

## 1. Uruchom na Windowsie
1. Rozpakuj ZIP.
2. W VS Code wybierz Plik → Otwórz folder. Wskaż folder zawierający README.md i katalog tracker.
3. Wybierz Terminal → New Terminal.
4. Wpisz:

```powershell
python -m tracker --as-of 2026-12-13 serve --demo
```

Jeśli polecenie python nie działa, użyj py. Otwórz http://127.0.0.1:8000. Terminal pozostaw uruchomiony; Ctrl+C kończy serwer.

## 2. Sprawdź projekt
- Review otwiera sprawę; wpisz właściciela, swoje imię i notatkę.
- Save change zapisuje zmianę i historię.
- Include resolved cases pokazuje rozwiązane sprawy i pozwala je ponownie otworzyć.
- As-of date zmienia dzień analizy; Refresh queue odświeża wynik.
- Validate & import przyjmuje nowe dane albo odrzuca cały plik.
- Export full queue eksportuje pełną kolejkę dla daty i opcji resolved, niezależnie od wyszukiwania i filtrów listy.

Testy:

```powershell
python -m unittest discover -s tests -v
```

## 3. Dodaj na GitHub bez terminala Git
1. Zaloguj się na GitHub i wybierz New repository.
2. Nazwa: settlement-exception-tracker.
3. Opis: Python and SQLite workbench for settlement exception triage, ownership and reporting.
4. Wybierz widoczność repozytorium i utwórz je.
5. Użyj Upload files (lub Add file → Upload files).
6. Prześlij zawartość rozpakowanego folderu, tak aby README.md i katalog tracker znalazły się w głównym katalogu repozytorium. Nie przesyłaj samego ZIP-a.
7. Sprawdź, że trafiły też .gitignore i .github/workflows/tests.yml. Nie dodawaj plików .db, __pycache__, swoich danych ani haseł. Przy użyciu przesyłania przez przeglądarkę .gitignore nie zastępuje ręcznej kontroli plików.
8. Zapisz commit, np. Add settlement exception tracker demo.
9. W zakładce Actions sprawdź wynik testów. Jeśli GitHub poprosi o włączenie workflow, włącz je dla tego repozytorium.

Alternatywnie użyj Gita w terminalu, po utworzeniu pustego repozytorium. Zastąp TWOJ_LOGIN własnym loginem:

```powershell
git init
git add .
git commit -m "Add settlement exception tracker demo"
git branch -M main
git remote add origin https://github.com/TWOJ_LOGIN/settlement-exception-tracker.git
git push -u origin main
```

## 4. Naucz się go wyjaśniać
Zacznij od core.py: parse_csv, classify i summarize. Następnie przeczytaj store.py i testy. Dodaj samodzielnie jedną regułę, test i zmianę interfejsu. Opisz swój wkład i korzystanie z AI zgodnie z prawdą. Projekt jest demonstracją — nie opisuj go jako wdrożenia w banku.
