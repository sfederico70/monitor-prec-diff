# Monitoraggio automatico delle mappe prec_diff

Controlla una mappa di pioggia ogni ora per gli ultimi 365 giorni e pubblica il rapporto tramite GitHub Pages.

## Installazione

1. Crea un account su https://github.com se necessario.
2. Crea un repository **pubblico** chiamato `monitor-prec-diff` con ramo predefinito `main`.
3. Carica nel repository `contatore_prec_diff.py`, `README.md` e `.github/workflows/monitor.yml` mantenendo esattamente le cartelle. Puoi usare **Add file > Upload files** oppure Git.
4. Vai su **Settings > Pages > Build and deployment > Source** e seleziona **GitHub Actions**.
5. Vai su **Actions > Monitoraggio prec_diff > Run workflow** per avviare il primo controllo manuale.
6. Dopo il completamento, apri `https://TUO-UTENTE.github.io/monitor-prec-diff/`.

## Automazione

Il workflow viene richiesto ogni giorno alle 06:17 UTC; GitHub può ritardare o saltare alcune esecuzioni pianificate. Puoi lanciarlo anche manualmente dalla scheda Actions.

## Interpretazione

- **Presente**: HTTP 200 o 206.
- **Mancante**: HTTP 404.
- **Non verificabile**: HTTP 403, timeout o altro errore.

L'URL atteso è `/grafici_wrf/YYYY/MM/prec_diff_YYYYMMDDHH_YYYYMMDDHH.png`. La cartella viene derivata dall'ora iniziale. Se il server usa l'ora finale per la cartella ai cambi di mese, modifica il comando aggiungendo `--folder-date end`.

**Attenzione**: non è stato possibile verificare dall'esterno l'accessibilità delle immagini dal runner GitHub. Se compaiono molti errori 403 o timeout, non interpretarli come mappe mancanti. Il sito potrebbe limitare richieste automatizzate. Verifica inoltre che le mappe siano effettivamente archiviate per tutti i 365 giorni e che non vi siano più cicli di previsione da distinguere.

Per ridurre il carico sul server, usa `--workers 2` se richiesto dall'amministratore. Non è necessario scaricare i file completi quando il server supporta HEAD.
