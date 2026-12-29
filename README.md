# eNews

Pagina di notizie da Italia, Europa e mondo, raccolte dai feed ufficiali di testate italiane e straniere.
Titoli e sommari delle testate straniere sono tradotti in automatico con il servizio gratuito di Google Traduttore
(senza chiave e senza garanzie: le notizie non ancora tradotte non vengono mostrate).

## Provarla sul computer

    python3 serve.py

Poi aprire http://localhost:8765. Le notizie si aggiornano ogni 10 minuti finché il comando resta attivo.

## Magazine mensile

Pagina `magazine.html` (tasto "Magazine"): copertina, indice, un capitolo per tema e i video.
Si compone da solo con le notizie più riprese del mese, conservate in `archivio/`: parte dal giorno in cui
si comincia a raccogliere. "Stampa o salva PDF" produce il file da mandare (attivare la grafica di sfondo).
Esce un numero al mese e, dal 29 dicembre, uno speciale sull'anno. La cartella `speciali/` contiene testi
scritti a mano (`AAAA-MM.json` si unisce alle notizie automatiche, `AAAA.json` è lo speciale annuale):
novembre, dicembre e 2026 sono ricostruiti dalle cronologie di Wikipedia.
Per aggiungere articoli vostri, copiare `articoli/_esempio.md`.

## Organizzazione e Strategia

Pagina `strategia.html`: analisi e tendenze degli ultimi 90 giorni, con le fonti in `strategia.py`.
Sono escluse le testate con paywall (HBR.org, The Economist, SSIR, MIT Sloan).

## File

- `magazine.py`: archivio e composizione del mensile.

- `build.py`: scarica i feed e scrive `site/data.json`. Le fonti sono nelle liste `FEEDS` e `VIDEO_FEEDS`.
- `serve.py`: anteprima locale.
- `site/`: la pagina.
- `.github/workflows/enews.yml`: pubblica su GitHub Pages e aggiorna circa ogni 15 minuti.

## Pubblicazione

GitHub Pages, con sorgente "GitHub Actions". La pagina è pubblica per chiunque abbia il link.
Il ramo `dati` conserva l'archivio del mese e le traduzioni. GitHub può ritardare le esecuzioni
programmate e le sospende dopo 60 giorni senza modifiche al repository.

## Fonti

Solo testate gratuite il cui `robots.txt` non vieta l'accesso ai programmi di Claude. Il meteo è di
[Open-Meteo](https://open-meteo.com/); il nome del luogo di BigDataCloud.

## Come funziona

- I sommari sono quelli pubblicati dalle testate (accorciati), non riscritti da un'intelligenza artificiale.
- "2 fonti" e i video collegati si basano sulle parole in comune fra i titoli: qualche abbinamento può sfuggire o essere impreciso.
- Si mostrano le notizie degli ultimi 3 giorni.
- Niente articoli a pagamento: per le testate miste (lista `CHECK_PAYWALL`) si controlla ogni articolo.
