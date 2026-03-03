# OCR Clicker Automation

Prosta aplikacja okienkowa do automatyzacji klikania z wykorzystaniem wykrywania tekstu (OCR).

## Wymagania

1. **Python 3.x**
2. **Tesseract OCR** (Wymagane do działania funkcji rozpoznawania tekstu)

### Instalacja Tesseract OCR

Aplikacja wymaga zainstalowanego silnika Tesseract OCR.
1. Pobierz instalator dla Windows (np. z [UB-Mannheim](https://github.com/UB-Mannheim/tesseract/wiki)).
2. Zainstaluj program (domyślna ścieżka `C:\Program Files\Tesseract-OCR` jest wykrywana automatycznie).
3. Jeśli zainstalujesz w innej lokalizacji, upewnij się, że dodałeś folder instalacyjny do zmiennej środowiskowej PATH.

## Instalacja Bibliotek Python

Uruchom poniższą komendę w terminalu, aby zainstalować wymagane biblioteki:

```bash
pip install -r requirements.txt
```

## Uruchomienie

```bash
python ocr_clicker.py
```

## Instrukcja Obsługi

1. **Konfiguracja Stop String**: Wpisz tekst, którego pojawienie się na ekranie ma zatrzymać automatyzację.
2. **Ustaw zakres (Set Range)**: Kliknij przycisk, a następnie zaznacz myszką prostokątny obszar na ekranie, w którym aplikacja ma szukać tekstu.
3. **Nagraj kliknięcia (Set Clickings)**:
    * Kliknij przycisk nagrywania.
    * Wykonaj sekwencję kliknięć w wybranych miejscach.
    * Po zakończeniu sekwencji wciśnij klawisz **'S'** na klawiaturze, aby zapisać.
4. **Edycja Interwałów**: W tabeli pojawi się lista kroków. Kliknij dwukrotnie na wiersz, aby zmienić czas oczekiwania (pauzę) po danym kliknięciu (domyślnie 1000ms).
5. **START**: Rozpoczyna pętlę automatyzacji. Aplikacja będzie wykonywać sekwencję kliknięć i sprawdzać tekst, dopóki nie znajdzie "Stop String".
6. **FAILSAFE**: Wciśnij klawisz **'Z'** w dowolnym momencie, aby natychmiast przerwać działanie pętli.
