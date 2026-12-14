"""English source strings, Polish translation.

Language: AURORA_WALLPAPERS_LANG=pl|en (tests) wins; then the "language" setting (system, pl, en);
"system" follows the desktop language."""
import locale
import os

PL = {
    'Menu in the top bar': 'Menu na górnym pasku',
    'Quit in that menu hides it until you open the app again': '„Zakończ” w tym menu chowa je do następnego otwarcia aplikacji',
    'Your own…': 'Własny…',
    'Your own limit': 'Własny limit',
    'In megabytes; 1 GB = 1024 MB': 'W megabajtach; 1 GB = 1024 MB',
    'Quit': 'Zakończ',
    'Language': 'Język',
    'System language': 'Język systemu',
    'The app and the panel menu': 'Aplikacja i menu w panelu',
    'Blur': 'Rozmycie',
    'GNOME uses strongly blurred': 'GNOME domyślnie: mocno rozmyta',
    'The lock screen shows your wallpaper, blurred. Choose how much.': 'Ekran blokady pokazuje Twoją tapetę, rozmytą. Wybierz, jak bardzo.',
    'Turn off…': 'Wyłącz…',
    'Turn off {names}?': 'Wyłączyć {names}?',
    'It stops changing the wallpaper, so it no longer overwrites the photos set here. You can turn it on again in Extensions.': 'Przestanie zmieniać tapetę i nie będzie nadpisywać zdjęć ustawionych tutaj. Możesz je włączyć z powrotem w Rozszerzeniach.',
    'Turn off': 'Wyłącz',
    'Could not turn off {names}': 'Nie udało się wyłączyć: {names}',
    'The wallpaper was changed outside Aurora Wallpapers': 'Tapetę zmieniono poza Aurora Wallpapers',
    'Lock screen': 'Ekran blokady',
    'Sharp': 'Ostra',
    'Slightly blurred': 'Lekko rozmyta',
    'Blurred': 'Rozmyta',
    'Strongly blurred': 'Mocno rozmyta',
    'Turn on the Aurora Wallpapers panel menu in Extensions to change the blur.': 'Aby zmienić rozmycie, włącz menu Aurora Wallpapers w Rozszerzeniach.',
    'Bing photo of the day, in 4K. The photos belong to their authors: only for your own wallpaper.': 'Zdjęcie dnia Bing w 4K. Zdjęcia należą do autorów: tylko jako Twoja tapeta.',
    'Bing photo of the day, from the last two weeks. The photos belong to their authors and may only be used as your own wallpaper.': 'Zdjęcie dnia Bing z ostatnich dwóch tygodni. Zdjęcia należą do autorów i można ich używać tylko jako własnej tapety.',
    'Bing photos may only be used as your own wallpaper. Not affiliated with Microsoft.': 'Zdjęć Bing można używać tylko jako własnej tapety. Aplikacja nie jest powiązana z Microsoft.',
    'Personal wallpaper use only': 'Tylko jako własna tapeta',
    'Last check': 'Ostatnie sprawdzenie',
    'today at {time}': 'dziś o {time}',
    'tomorrow at {time}': 'jutro o {time}',
    'automatic change was off': 'automatyczna zmiana była wyłączona',
    "today's change is done; next {when}": 'dzisiejsza zmiana już zrobiona; następna {when}',
    "you set a wallpaper yourself, it counts as today's change; next {when}": 'tapeta ustawiona ręcznie liczy się jako dzisiejsza zmiana; następna {when}',
    'the wallpaper was changed; next {when}': 'tapeta zmieniona; następna {when}',
    'changing the wallpaper…': 'zmiana tapety w toku…',
    'no new photo (no internet or the sources failed); trying again {when}': 'brak nowego zdjęcia (brak internetu lub źródła zawiodły); kolejna próba {when}',
    'waiting after a failed try; trying again {when}': 'przerwa po nieudanej próbie; kolejna próba {when}',
    'All': 'Wszystko',
    'System timer': 'Harmonogram systemowy',
    'Not installed – install the app package to use the daily change': 'Niezainstalowany – zainstaluj pakiet aplikacji, aby działała codzienna zmiana',
    'On · next check at {time}': 'Włączony · następne sprawdzenie o {time}',
    'Off – nothing wakes up': 'Wyłączony – nic nie działa w tle',
    'Black': 'Czarny',
    'Aurora': 'Aurora',
    'System': 'Systemowy',
    'Aurora and System follow the light or dark mode of the system': 'Aurora i Systemowy są jasne lub ciemne jak system',
    'No limit': 'Bez limitu',
    '{n} MB': '{n} MB',
    'Disk space': 'Miejsce na dysku',
    'When downloaded photos take more space than this, the least recently used are removed. Favorites, your own photos, the current wallpaper and the last five of the history are kept.': 'Gdy pobrane zdjęcia zajmą więcej miejsca, najdawniej używane zostaną usunięte. Ulubione, własne zdjęcia, aktualna tapeta i pięć ostatnich z historii zostają.',
    'Downloaded photos': 'Pobrane zdjęcia',
    'Open the folder': 'Otwórz folder',
    'Cache': 'Pamięć podręczna',
    'Clear': 'Wyczyść',
    'Downloaded: {down} · your own: {own}': 'Pobrane: {down} · własne: {own}',
    '{size} – previews and source answers, downloaded again when needed': '{size} – podglądy i odpowiedzi źródeł, pobierane ponownie w razie potrzeby',
    'Removed {n} old downloaded photos': 'Usunięto stare pobrane zdjęcia: {n}',
    'Freed {size}': 'Zwolniono {size}',
    "A wallpaper I set myself counts as today's change": 'Tapeta ustawiona ręcznie liczy się jako dzisiejsza zmiana',
    'Active wallpaper': 'Aktywna tapeta',
    'Add your own photos': 'Dodaj własne zdjęcia',
    'All sources': 'Wszystkie źródła',
    'Any shape': 'Dowolny kształt',
    'Appearance': 'Wygląd',
    'Astronomy': 'Astronomia',
    'Auroras': 'Zorze',
    'Automatic change': 'Automatyczna zmiana',
    'Automatic change: off': 'Automatyczna zmiana: wyłączona',
    'Automatic change: {time}': 'Automatyczna zmiana: {time}',
    'Centered': 'Wyśrodkowane',
    'Change the wallpaper every day': 'Zmieniaj tapetę codziennie',
    'Check your internet connection and try again.': 'Sprawdź połączenie z internetem i spróbuj ponownie.',
    'Coasts': 'Wybrzeża',
    "Couldn't download the photo": 'Nie udało się pobrać zdjęcia',
    "Couldn't load the photos": 'Nie udało się wczytać zdjęć',
    'Credit': 'Podziękowania',
    'Daily': 'Codzienna',
    'Date': 'Data',
    'Description': 'Opis',
    'Discover': 'Odkrywaj',
    'Download': 'Pobierz',
    'Downloading the photo…': 'Pobieranie zdjęcia…',
    'Downloads': 'Pobrane',
    'Earth': 'Ziemia',
    'Favorite': 'Ulubione',
    'Featured photo': 'Polecane zdjęcie',
    'Featured photos': 'Polecane zdjęcia',
    'Featured pictures chosen by the Commons community. Each photo keeps its own license.': 'Wyróżnione zdjęcia wybrane przez społeczność Commons. Każde zdjęcie ma własną licencję.',
    'Fill the screen (crop)': 'Wypełnij ekran (przytnij)',
    'Find a photo for your desktop.': 'Znajdź zdjęcie na swój pulpit.',
    'Fit inside (no crop)': 'Dopasuj (bez przycinania)',
    'Forests': 'Lasy',
    'Full HD and more': 'Full HD i więcej',
    'QHD and more': 'QHD i więcej',
    'Galaxies': 'Galaktyki',
    'General': 'Ogólne',
    'In favorites': 'W ulubionych',
    'LIBRARY': 'BIBLIOTEKA',
    'SOURCES': 'ŹRÓDŁA',
    'Lakes': 'Jeziora',
    'Landscape': 'Poziome',
    'Landscapes': 'Krajobrazy',
    'Loading photos…': 'Wczytywanie zdjęć…',
    'Mark a photo with the heart to keep it here.': 'Oznacz zdjęcie serduszkiem, aby trafiło tutaj.',
    'Minimum resolution': 'Minimalna rozdzielczość',
    'Mountains': 'Góry',
    'NASA does not endorse this app. The NASA logo is not used.': 'NASA nie rekomenduje tej aplikacji. Logo NASA nie jest używane.',
    'Natural phenomena': 'Zjawiska natury',
    'Nebulae': 'Mgławice',
    'New photos come from the sources that are on, in this order.': 'Nowe zdjęcia pochodzą z włączonych źródeł, w tej kolejności.',
    'No internet connection': 'Brak połączenia z internetem',
    'No internet connection and no other photo in the library': 'Brak internetu i brak innego zdjęcia w bibliotece',
    'The photo sources gave no new photo': 'Źródła nie dały nowego zdjęcia',
    'Nothing found. Try other words or filters.': 'Nic nie znaleziono. Spróbuj innych słów lub filtrów.',
    'Once a day, at the time you choose. If the computer is off, the change happens soon after it starts.': 'Raz dziennie, o wybranej godzinie. Jeśli komputer był wyłączony, zmiana nastąpi wkrótce po jego uruchomieniu.',
    'Only when it is set after the chosen time': 'Tylko gdy ustawiono ją po wybranej godzinie',
    'Panoramas': 'Panoramy',
    'Photo sources': 'Źródła zdjęć',
    'Photos from the NASA Image and Video Library. NASA is credited; no endorsement is implied.': 'Zdjęcia z NASA Image and Video Library. Podajemy NASA jako źródło; nie oznacza to rekomendacji.',
    'Photos saved in your library, downloaded or added from your computer.': 'Zdjęcia zapisane w bibliotece – pobrane lub dodane z komputera.',
    'Photos you marked with the heart.': 'Zdjęcia oznaczone serduszkiem.',
    'Picture': 'Obraz',
    'Picture of the day': 'Zdjęcie dnia',
    'Position': 'Ułożenie',
    'Preferences': 'Ustawienia',
    'Saved in your library': 'Zapisano w bibliotece',
    'Search in {source}': 'Szukaj w {source}',
    'Search photos, e.g. aurora, mountains, nebula': 'Szukaj zdjęć, np. zorza, góry, mgławica',
    'See all →': 'Zobacz wszystkie →',
    'Selected photos from Wikimedia Commons and NASA.': 'Wybrane zdjęcia z Wikimedia Commons i NASA.',
    'Selected photos from Wikimedia Commons, NASA and Bing.': 'Wybrane zdjęcia z Wikimedia Commons, NASA i Bing.',
    'Set or download a photo from Discover, or add your own with +.': 'Ustaw lub pobierz zdjęcie w Odkrywaj albo dodaj własne przyciskiem +.',
    'No photos yet': 'Brak zdjęć',
    'Show file': 'Pokaż plik',
    'Smaller photos are not offered': 'Mniejsze zdjęcia nie są proponowane',
    'Span all screens': 'Rozciągnij na wszystkie ekrany',
    'Style': 'Motyw',
    'Time': 'Godzina',
    'Try again': 'Spróbuj ponownie',
    'Wallpapers you set, newest first.': 'Ustawione tapety, od najnowszej.',
    'Waterfalls': 'Wodospady',
    'Wikimedia Commons picture of the day, from the last two weeks.': 'Zdjęcie dnia Wikimedia Commons z ostatnich dwóch tygodni.',
    'or more': 'lub więcej',
    "Aurora Wallpapers": "Aurora Wallpapers",
    "Library": "Biblioteka",
    "Favorites": "Ulubione",
    "History": "Historia",
    "On your desktop": "Na pulpicie",
    "Previous wallpaper": "Poprzednia tapeta",
    "Next wallpaper": "Następna tapeta",
    "Change now": "Zmień teraz",
    "Main menu": "Menu główne",
    "About Aurora Wallpapers": "O programie Aurora Wallpapers",
    "Images": "Obrazy",
    "No favorites yet": "Brak ulubionych",
    "No history yet": "Historia jest pusta",
    "Wallpapers you set will be listed here.": "Tu pojawią się ustawione tapety.",
    "Set as wallpaper": "Ustaw jako tapetę",
    "Set as wallpaper again": "Ustaw ponownie",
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
    "Photos for your desktop, with author and license": "Zdjęcia na pulpit, z autorem i licencją",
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


_SYSTEM = _detect()
LANG = _SYSTEM


def set_language(choice):
    """Apply the "language" setting: "pl", "en", or "system". Strings are looked up at call time."""
    global LANG
    forced = os.environ.get("AURORA_WALLPAPERS_LANG")
    if forced in ("pl", "en"):
        LANG = forced
    elif choice in ("pl", "en"):
        LANG = choice
    else:
        LANG = _detect() if forced else _SYSTEM


def lang():
    return LANG


def _(text, **kw):
    out = PL.get(text, text) if LANG == "pl" else text
    return out.format(**kw) if kw else out
