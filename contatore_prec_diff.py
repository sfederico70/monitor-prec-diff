#!/usr/bin/env python3
"""Verifica le mappe orarie prec_diff e genera un rapporto HTML e CSV.

Uso: python contatore_prec_diff.py
Opzioni: --days 365 --workers 8 --base-url http://meteo.artov.isac.cnr.it/grafici_wrf
"""
import argparse
import calendar
import csv
import html
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def url_for(start, base, folder_date='start'):
    end = start + timedelta(hours=1)
    folder = start if folder_date == 'start' else end
    return (f"{base.rstrip('/')}/{folder:%Y}/{folder:%m}/"
            f"prec_diff_{start:%Y%m%d%H}_{end:%Y%m%d%H}.png")


def check(item, timeout):
    start, url = item
    try:
        req = Request(url, method='HEAD', headers={'User-Agent': 'Mozilla/5.0 (compatible; PrecDiffMonitor/1.0)'})
        with urlopen(req, timeout=timeout) as response:
            code = response.status
        return start, url, 'presente' if code == 200 else 'errore', str(code)
    except HTTPError as exc:
        if exc.code in (403, 405, 501):
            try:
                req = Request(url, headers={'Range': 'bytes=0-0', 'User-Agent': 'Mozilla/5.0 (compatible; PrecDiffMonitor/1.0)'})
                with urlopen(req, timeout=timeout) as response:
                    code = response.status
                return start, url, 'presente' if code in (200, 206) else 'errore', str(code)
            except HTTPError as e:
                return start, url, 'mancante' if e.code == 404 else 'errore', str(e.code)
            except (URLError, TimeoutError, OSError) as e:
                return start, url, 'errore', str(e)
        return start, url, 'mancante' if exc.code == 404 else 'errore', str(exc.code)
    except (URLError, TimeoutError, OSError) as exc:
        return start, url, 'errore', str(exc)


def main():
    p = argparse.ArgumentParser(description='Contatore mappe orarie prec_diff')
    p.add_argument('--days', type=int, default=365)
    p.add_argument('--workers', type=int, default=8)
    p.add_argument('--timeout', type=float, default=12)
    p.add_argument('--base-url', default='http://meteo.artov.isac.cnr.it/grafici_wrf')
    p.add_argument('--folder-date', choices=['start', 'end'], default='start',
                   help='Data usata per la cartella YYYY/MM')
    p.add_argument('--output', default='report_prec_diff.html')
    args = p.parse_args()
    if not 1 <= args.days <= 3660 or not 1 <= args.workers <= 32 or not 1 <= args.timeout <= 120:
        p.error('Parametri fuori intervallo')
    # Solo ore complete; evita di segnalare come mancante la mappa dell'ora in corso.
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    starts = [now - timedelta(hours=i) for i in range(args.days * 24, 0, -1)]
    items = [(s, url_for(s, args.base_url, args.folder_date)) for s in starts]
    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(check, item, args.timeout) for item in items]
        for n, future in enumerate(as_completed(futures), 1):
            results.append(future.result())
            if n % 500 == 0 or n == len(futures):
                print(f'Controllate {n}/{len(futures)} mappe', flush=True)
    results.sort(key=lambda r: r[0])
    counts = Counter(r[2] for r in results)
    months = {}
    for start, url, status, detail in results:
        key = start.strftime('%Y-%m')
        if key not in months:
            months[key] = Counter()
        months[key][status] += 1
    out = Path(args.output)
    csv_path = out.with_suffix('.csv')
    with csv_path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['inizio_utc', 'fine_utc', 'stato', 'http', 'url'])
        for s, u, state, detail in results:
            writer.writerow([s.isoformat(), (s + timedelta(hours=1)).isoformat(), state, detail, u])
    total = len(results)
    pct = 100 * counts['presente'] / total if total else 0
    rows = ''.join(f'<tr><td>{m}</td><td>{sum(c.values())}</td><td>{c["presente"]}</td><td>{c["mancante"]}</td><td>{c["errore"]}</td></tr>' for m, c in sorted(months.items(), reverse=True))
    missing = ''.join(f'<li>{s:%d/%m/%Y %H}:00 UTC → <a href="{html.escape(u, quote=True)}">immagine</a></li>' for s, u, state, _ in results if state == 'mancante')
    errors = ''.join(f'<li>{s:%d/%m/%Y %H}:00 UTC ({html.escape(detail)})</li>' for s, _, state, detail in results if state == 'errore')
    document = f'''<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Contatore mappe prec_diff</title><style>
    body{{font-family:system-ui,Arial,sans-serif;max-width:1050px;margin:32px auto;padding:0 16px;background:#f5f7fb;color:#17263a}}
    .cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}}.card{{background:white;padding:20px;border-radius:12px;box-shadow:0 1px 6px #ccd4e0}}.num{{font-size:2rem;font-weight:750}}
    table{{width:100%;border-collapse:collapse;background:white}}th,td{{padding:10px;border-bottom:1px solid #e2e6eb;text-align:left}}th{{background:#e6edf7}}details{{background:white;padding:16px;margin-top:16px;border-radius:10px}}li{{margin:5px 0;overflow-wrap:anywhere}}
    </style></head><body><h1>Mappe di pioggia prec_diff</h1><p>Intervallo: {starts[0]:%d/%m/%Y %H}:00 – {now:%d/%m/%Y %H}:00 UTC (ultimi {args.days} giorni, ore complete). Generato il {datetime.now(timezone.utc):%d/%m/%Y %H:%M} UTC.</p>
    <div class="cards"><div class="card">Attese<div class="num">{total}</div></div><div class="card">Presenti<div class="num">{counts['presente']}</div></div><div class="card">Mancanti (404)<div class="num">{counts['mancante']}</div></div><div class="card">Non verificabili<div class="num">{counts['errore']}</div></div><div class="card">Disponibilità verificata<div class="num">{pct:.1f}%</div></div></div>
    <p><strong>Nota:</strong> solo HTTP 404 indica una mappa mancante. Errori 403, timeout e altri problemi di rete sono classificati come non verificabili, non come mappe mancanti. Il rapporto è una fotografia al momento dell'esecuzione.</p>
    <h2>Riepilogo mensile</h2><table><thead><tr><th>Mese UTC</th><th>Attese</th><th>Presenti</th><th>Mancanti</th><th>Non verificabili</th></tr></thead><tbody>{rows}</tbody></table>
    <details><summary>Elenco mappe mancanti ({counts['mancante']})</summary><ul>{missing or '<li>Nessuna assenza accertata</li>'}</ul></details>
    <details><summary>Controlli non riusciti ({counts['errore']})</summary><ul>{errors or '<li>Nessun errore</li>'}</ul></details>
    <p>Dettagli completi nel file CSV generato accanto al rapporto.</p></body></html>'''
    out.write_text(document, encoding='utf-8')
    print(f'Presenti: {counts["presente"]}; mancanti: {counts["mancante"]}; non verificabili: {counts["errore"]}')
    print(f'Rapporti: {out} e {csv_path}')

if __name__ == '__main__':
    main()
