# mac-settings

Lokálny Tkinter prehliadač úložiska na macOS. Ukáže, kde mizne miesto, čo sa dá bezpečne upratať a od čoho závisia Homebrew balíky.

## Čo vie

- **Sprievodca** — krátka prehliadka sekcií a skratiek
- **Úložisko** — voľné / obsadené miesto, Home, Library, veľké súbory a zmena od minulého skenu
- **Môžeš zmazať** — cache a logy podľa aplikácie, DerivedData, npm cache a návrh `brew cleanup`
- **Nesmieš zmazať** — systém, kľúčenky, Mail, Fotky, Predvoľby
- **Závislosti** — Homebrew, pip, npm, nainštalované aplikácie a skladací strom závislostí

## Požiadavky

- macOS
- Python 3 s Tkinterom. Na tomto projekte funguje Python z python.org (`/Library/Frameworks/Python.framework`). Systémový `/usr/bin/python3` Tk často nespustí.
- Voliteľne Homebrew, pip a npm, ak chceš vidieť závislosti

Žiadne ďalšie balíky netreba. `requirements.txt` je prázdny zámerne.

## Spustenie

```bash
cd mac-settings
python3 app.py
```

Ak `python3` nemá Tk, použi plnú cestu:

```bash
/Library/Frameworks/Python.framework/Versions/3.14/bin/python3 app.py
```

## Skratky

| Skratka | Akcia |
| --- | --- |
| `⌘R` | nový sken |
| `⌘F` | filter |
| `⌘0` | Sprievodca |
| `⌘1` … `⌘4` | Úložisko, Môžeš zmazať, Nesmieš zmazať, Závislosti |
| `↑` `↓` | ďalší riadok v tabuľke, v strome závislostí ďalšia vetva |
| medzerník | označí alebo odznačí riadok |
| Enter | otvorí položku vo Finderi |
| klik na hlavičku | zoradí stĺpec |
| dvojklik | otvorí položku vo Finderi |

## Mazanie

Aplikácia **nemaže natvrdo**. Presúva len cesty zo zoznamu bezpečných cache a logov, a až po potvrdení.

- Súbory idú do Koša. Miesto na disku sa uvoľní až po vyprázdnení Koša vo Finderi.
- `Library/Caches`, `Library/Logs` a Safari cache macOS nenechá zmazať ako celok, preto sa do Koša presúva ich obsah.
- Kôš aplikácia nevyprázdňuje.
- Veľké súbory v Stiahnutých, na Plochu a v Dokumentoch aplikácia len ukáže. Do Koša ich neposiela.
- `brew cleanup -n` a staré Xcode archívy sú len odhad. Aplikácia ich sama nemaže.
- Stránka **Nesmieš zmazať** je len na kontrolu.

## Testy

Testy sú v `tests/` a používajú len štandardnú knižnicu. Nesahejú na tvoje cache ani do skutočného Koša: presun sa skúša v dočasnom priečinku.

```bash
python3 -m unittest discover -s tests -v
```

## Štruktúra

```
app.py
scan/     storage · classify · breakdown · files · advice · history · deps · trash · control
ui/       theme · widgets · window · errors · fonts
tests/    unit testy
```

Písma sú súčasťou aplikácie: IBM Plex Sans, IBM Plex Mono a Libre Bodoni. Licencie sú v `ui/fonts/`. Ak sa súbory nenačítajú, použije sa systémový fallback.

## Git

Pred prvým commitom skontroluj, že v strome nie sú `__pycache__` ani `.DS_Store`. Tie zachytí `.gitignore`.
