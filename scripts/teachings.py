"""Enseignements validés : données distinctes des discours immuables."""
from datetime import date
from html import escape
from pathlib import Path
import json, re

PATH = Path(__file__).with_name('teachings.json')

def validate_message(value):
    if (not isinstance(value, str) or not 20 <= len(value) <= 500
            or value != value.strip() or any(ord(c) < 32 for c in value)
            or not value.endswith(('.', '!', '?'))
            or re.search(r'https?://|www\.|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|BEGIN (?:RSA )?PRIVATE KEY', value, re.I)):
        raise ValueError('message essentiel invalide ou privé')
    return value

def unique_pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError('enseignement dupliqué')
        obj[key] = value
    return obj

def load_teachings(path=PATH):
    if not path.exists():
        return {}
    values = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_pairs)
    if not isinstance(values, dict):
        raise ValueError('registre des enseignements invalide')
    for day, message in values.items():
        if date.fromisoformat(day).isoformat() != day:
            raise ValueError('date d’enseignement invalide')
        validate_message(message)
    return values

def write_teaching(path, day, message):
    if date.fromisoformat(day).isoformat() != day:
        raise ValueError('date d’enseignement invalide')
    validate_message(message)
    values = load_teachings(path)
    if day in values:
        if values[day] != message:
            raise ValueError('enseignement déjà enregistré différent')
        return False
    values[day] = message
    path.write_text(json.dumps(values, ensure_ascii=False, indent=2, sort_keys=True)+'\n', encoding='utf-8')
    return True

def render_teachings(editions, messages, months):
    html = '<section id="archive-teachings" aria-labelledby="teachings-title"><h2 id="teachings-title">Les enseignements du Général</h2>'
    month = None
    for e in editions:
        day = e['date']
        if day not in messages:
            continue
        if day[:7] != month:
            if month is not None:
                html += '</tbody></table>'
            month = day[:7]
            d = date.fromisoformat(day)
            html += f'<table class="teaching-month"><caption>{months[d.month-1].capitalize()} {d.year}</caption><colgroup><col class="teaching-date-column"><col></colgroup><thead class="reading-sr-only"><tr><th scope="col">Date</th><th scope="col">Discours et message essentiel</th></tr></thead><tbody>'
        html += f'<tr><td><time datetime="{day}">{day[8:10]}/{day[5:7]}</time></td><td><a class="teaching-title" href="/archives/{day}.html#contenu">{escape(e["title"])}</a><p class="teaching-message">{escape(messages[day])}</p></td></tr>'
    if month is not None:
        html += '</tbody></table>'
    else:
        html += '<p>Aucun enseignement publié pour le moment.</p>'
    return html + '</section>'
