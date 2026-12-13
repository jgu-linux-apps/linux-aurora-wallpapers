"""English source strings, Polish translation. Language: AURORA_WALLPAPERS_LANG=pl|en, else the system."""
import locale
import os

PL = {
    "Aurora Wallpapers": "Aurora Wallpapers",
    "Library": "Biblioteka",
    "Favorites": "Ulubione",
    "History": "Historia",
    "On your desktop": "Na pulpicie",
    "Nothing set yet": "Jeszcze nic nie ustawiono",
    "Previous wallpaper": "Poprzednia tapeta",
    "Next wallpaper": "Następna tapeta",
    "Change now": "Zmień teraz",
    "Add photos": "Dodaj zdjęcia",
    "Add photos…": "Dodaj zdjęcia…",
    "Main menu": "Menu główne",
    "About Aurora Wallpapers": "O programie Aurora Wallpapers",
    "Images": "Obrazy",
    "Start your library": "Zacznij swoją bibliotekę",
    "Add your own photos. Photo sources such as Wikimedia Commons and NASA come in the next version.":
        "Dodaj własne zdjęcia. Źródła zdjęć, takie jak Wikimedia Commons i NASA, pojawią się w następnej wersji.",
    "No favorites yet": "Brak ulubionych",
    "Mark a photo with the star to keep it here.": "Oznacz zdjęcie gwiazdką, aby trafiło tutaj.",
    "No history yet": "Historia jest pusta",
    "Wallpapers you set will be listed here.": "Tu pojawią się ustawione tapety.",
    "Set as wallpaper": "Ustaw jako tapetę",
    "Set as wallpaper again": "Ustaw ponownie",
    "Add to favorites": "Dodaj do ulubionych",
    "Remove from favorites": "Usuń z ulubionych",
    "Remove from library": "Usuń z biblioteki",
    "Remove this photo?": "Usunąć to zdjęcie?",
    "The photo is deleted from the library folder. The original file you imported is not touched.":
        "Zdjęcie zostanie usunięte z folderu biblioteki. Oryginalny plik, który zaimportowano, pozostanie nietknięty.",
    "Cancel": "Anuluj",
    "Remove": "Usuń",
    "The photo on your desktop can't be removed": "Nie można usunąć zdjęcia, które jest na pulpicie",
    "Author": "Autor",
    "License": "Licencja",
    "Source": "Źródło",
    "Resolution": "Rozdzielczość",
    "Added": "Dodano",
    "Unknown": "Nieznany",
    "Your own photo": "Twoje zdjęcie",
    "Your own file": "Twój plik",
    "Lower than {w}×{h} – may look soft on your screen": "Poniżej {w}×{h} – na ekranie może być nieostre",
    "Wallpaper set": "Ustawiono tapetę",
    "Added {n} photos": "Dodano zdjęcia: {n}",
    "Already in the library": "Już jest w bibliotece",
    "Skipped {n} files that are not images": "Pominięto pliki, które nie są obrazami: {n}",
    "Couldn't add the photos": "Nie udało się dodać zdjęć",
    "No other photo in the library": "W bibliotece nie ma innego zdjęcia",
    "The photo file is missing": "Brakuje pliku zdjęcia",
    "Couldn't change the wallpaper": "Nie udało się zmienić tapety",
    "{names} also changes the wallpaper. The two will overwrite each other.":
        "{names} też zmienia tapetę. Będą się nawzajem nadpisywać.",
    "Open Extensions": "Otwórz Rozszerzenia",
    "Photos": "Zdjęcia",
    "{n} photos": "Zdjęcia: {n}",
    "Set {date}": "Ustawiono {date}",
    "Photo": "Zdjęcie",
    "Photos for your desktop, with author and license": "Zdjęcia na pulpit, z autorem i licencją",
    "Back": "Wstecz",
}


def _detect():
    forced = os.environ.get("AURORA_WALLPAPERS_LANG")
    if forced in ("pl", "en"):
        return forced
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(var, "")
        if value:
            return "pl" if value.split(":")[0].startswith("pl") else "en"
    try:
        return "pl" if (locale.getlocale()[0] or "").startswith("pl") else "en"
    except ValueError:
        return "en"


LANG = _detect()


def _(text, **kw):
    out = PL.get(text, text) if LANG == "pl" else text
    return out.format(**kw) if kw else out
