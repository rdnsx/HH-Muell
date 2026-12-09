from datetime import date
from muell import parse_pickups, build_message

def row(d, *names):
    lis = ''.join(f'<li><p><svg></svg>{n}</p><p>14-täglich</p></li>' for n in names)
    return f'<tr><td><span>Mi.</span> {d}</td><td><ul>{lis}</ul></td></tr>'

HTML = '<table><tr><th>Datum</th></tr>' + row('09. Dezember 2026', 'Schwarze Restmülltonne', 'Gelbe Wertstofftonne/-sack') \
     + row('19. Dezember 2026', 'Blaue Papiertonne') + row('04. März 2027', 'Grüne Biotonne') + '</table>'

p = parse_pickups(HTML)
assert p[date(2026, 12, 9)] == ['Schwarze Restmülltonne', 'Gelbe Wertstofftonne/-sack']
assert date(2026, 12, 19) in p and date(2026, 12, 4) not in p   # old bug: "9. Dezember" matched the 19th
assert p[date(2027, 3, 4)] == ['Grüne Biotonne']                 # umlaut month
m = build_message(date(2026, 12, 9), p[date(2026, 12, 9)], date(2026, 12, 19), p[date(2026, 12, 19)])
assert m.split('\n')[0] == '<b>⚫ Restmüll · 🟡 Wertstoff</b>'  # bins first: visible in notification preview
assert 'Mittwoch, 9. Dezember' in m and m.endswith('Sa., 19.12. – 🔵 Papier')
assert '&lt;b&gt;' in build_message(date(2026, 12, 9), ['<b>'])  # page text can't break Telegram HTML
for bad in ['<p>kein table</p>', '<table><tr><th>x</th></tr></table>', '<table>' + row('09. Dez 2026', 'X') + '</table>']:
    try: parse_pickups(bad); raise AssertionError(bad)
    except ValueError: pass
print('ok')
