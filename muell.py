"""Sends a Telegram message if the Stadtreinigung Hamburg picks up waste tomorrow."""
import html
import os
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

MONTHS = {m: i for i, m in enumerate(
    ['januar', 'februar', 'märz', 'april', 'mai', 'juni', 'juli', 'august',
     'september', 'oktober', 'november', 'dezember'], 1)}
DATE_RE = re.compile(r'(\d{1,2})\.\s*([A-Za-zÄÖÜäöü]+)\s+(\d{4})')
WEEKDAYS = ['Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag', 'Sonntag']


def parse_pickups(html):
    """Returns {date: [container, ...]}. Raises instead of guessing if the page looks different."""
    table = BeautifulSoup(html, 'html.parser').find('table')
    if table is None:
        raise ValueError('Keine Tabelle auf der Seite gefunden – Layout geändert?')
    pickups = {}
    for row in table.find_all('tr'):
        cells = row.find_all('td')
        if len(cells) < 2:
            continue  # header row
        raw = cells[0].get_text(' ', strip=True)
        m = DATE_RE.search(raw)
        if not m or m.group(2).lower() not in MONTHS:
            raise ValueError(f'Unbekanntes Datumsformat: {raw!r}')
        day = date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))
        names = [li.find('p').get_text(' ', strip=True) for li in cells[1].find_all('li') if li.find('p')]
        names = [n for n in names if n]
        if not names:
            raise ValueError(f'Keine Behälter für {day} gefunden')
        pickups.setdefault(day, []).extend(names)
    if not pickups:
        raise ValueError('Tabelle enthält keine Termine – Layout geändert?')
    return pickups


BINS = [('rest', '⚫ Restmüll'), ('wert', '🟡 Wertstoff'), ('gelb', '🟡 Wertstoff'), ('bio', '🟢 Bio'),
        ('papier', '🔵 Papier'), ('laub', '🍂 Laubsäcke'), ('weihnacht', '🎄 Weihnachtsbäume')]
MONTH_NAMES = [m.capitalize() for m in MONTHS]


def short(name):
    """Short label with icon; unknown containers keep their full page name."""
    return next((s for key, s in BINS if key in name.lower()), f'🗑️ {html.escape(name)}')


def build_message(day, containers, next_day=None, next_containers=()):
    """Telegram HTML message. The bins come first so the phone's notification preview shows them."""
    lines = ['<b>' + ' · '.join(short(c) for c in containers) + '</b>',
             f'Morgen rausstellen – {WEEKDAYS[day.weekday()]}, {day.day}. {MONTH_NAMES[day.month - 1]}']
    if next_day:
        nxt = ' · '.join(short(c) for c in next_containers)
        lines.append(f'\n⏭️ Danach: {WEEKDAYS[next_day.weekday()][:2]}., {next_day:%d.%m.} – {nxt}')
    return '\n'.join(lines)


def send(token, chat_id, text):
    r = requests.post(f'https://api.telegram.org/bot{token}/sendMessage', timeout=30,
                      json={'chat_id': chat_id, 'text': text, 'parse_mode': 'HTML'})
    r.raise_for_status()  # ponytail: no retry, Jenkins shows the failure; add retry if Telegram flakes


def main():
    token, chat_id, url = (os.environ[k] for k in ('YOUR_BOT_TOKEN', 'YOUR_CHAT_ID', 'URL_STADTREINIGUNG'))
    # Berlin time, not container time (UTC): a run shortly after midnight must not see "tomorrow" as today.
    tomorrow = datetime.now(ZoneInfo('Europe/Berlin')).date() + timedelta(days=1)

    page = requests.get(url, timeout=30, headers={'User-Agent': 'Mozilla/5.0 HH-Muell-Bot'})
    page.raise_for_status()
    pickups = parse_pickups(page.text)

    if tomorrow not in pickups:
        print(f'Keine Abholung am {tomorrow}. Termine auf der Seite: {sorted(pickups)[0]} bis {sorted(pickups)[-1]}')
        return
    later = sorted(d for d in pickups if d > tomorrow)
    nxt = later[0] if later else None
    text = build_message(tomorrow, pickups[tomorrow], nxt, pickups.get(nxt, ()))
    print(text)
    send(token, chat_id, text)


if __name__ == '__main__':
    main()
