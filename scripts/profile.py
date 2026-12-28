"""Generate both profile SVGs from public GitHub data. Run with Python 3.10+."""
import json
import os
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

USER = 'irvinezhao'
ASSETS = Path(__file__).resolve().parents[1] / 'assets'


def api(path, **params):
    url = 'https://api.github.com/' + path
    if params:
        url += '?' + urlencode(params)
    headers = {'Accept': 'application/vnd.github+json', 'User-Agent': 'irvinezhao-profile'}
    if token := os.getenv('PROFILE_GITHUB_TOKEN'):
        headers['Authorization'] = f'Bearer {token}'
    for delay in (2, 6, None):
        try:
            with urlopen(Request(url, headers=headers), timeout=20) as response:
                result = json.load(response)
            if result.get('incomplete_results'):
                raise ValueError('Incomplete GitHub search results')
            return result
        except HTTPError as error:
            if delay is None or error.code not in (429, 500, 502, 503, 504):
                raise
        except (TimeoutError, URLError, ValueError):
            if delay is None:
                raise
        time.sleep(delay)


def search(terms, resource='issues'):
    response = api('search/' + resource, q=f'is:public {terms}', per_page=1)
    if response['incomplete_results'] is not False:
        raise ValueError('Incomplete search')
    return response['total_count']


def metrics():
    profile = api('users/' + USER)
    if profile['login'] != USER:
        raise ValueError('Unexpected GitHub account')
    joined = date.fromisoformat(profile['created_at'][:10])
    today = datetime.now(timezone.utc).date()
    years = today.year - joined.year - ((today.month, today.day) < (joined.month, joined.day))
    merged = f'is:pr is:merged author:{USER}'
    data = dict(
        years=years, repos=profile['public_repos'], followers=profile['followers'],
        commits=search(f'author:{USER}', 'commits'),
        merged=search(merged),
        outside=search(f'{merged} -user:{USER}'),
        reviews=search(f'is:pr reviewed-by:{USER} -author:{USER}'),
        issues=search(f'is:issue author:{USER}'),
    )
    if any(type(n) is not int or n < 0 for n in data.values()) or data['outside'] > data['merged']:
        raise ValueError('Inconsistent profile metrics')
    return data


def label(x, y, content, size, color='#f4f8ff', weight=650):
    return (f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
            f'font-weight="{weight}">{escape(str(content))}</text>')


def card(title, height, items):
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="720" height="{height}" viewBox="0 0 720 {height}" role="img">
<title>{escape(title)}</title>
<defs>
  <linearGradient id="panel" x2="1" y2="0.65">
    <stop stop-color="#132a47"/><stop offset="1" stop-color="#101928"/>
  </linearGradient>
</defs>
<rect width="720" height="{height}" rx="17" fill="url(#panel)"/>
<g font-family="system-ui, -apple-system, Segoe UI, sans-serif" text-anchor="middle">
{chr(10).join(items)}
</g>
</svg>
'''
    if len(ET.fromstring(svg).findall('.//{http://www.w3.org/2000/svg}text')) != 8:
        raise ValueError('Expected four complete columns')
    return svg


def stats(data):
    columns = [('commits', 'Commits'), ('merged', 'PRs merged'),
               ('reviews', 'PRs reviewed'), ('issues', 'Issues opened')]
    items = ['<path d="M180 24v62M360 24v62M540 24v62" stroke="#36506b"/>']
    for i, (key, name) in enumerate(columns):
        x = 90 + 180 * i
        items.append(label(x, 56, f'{data[key]:,}', 36, '#80d9ff', 700))
        items.append(label(x, 86, name, 18, '#d5e3f6', 500))
    return card('Public GitHub activity · @' + USER, 110, items)


def trophy(x, color, emblem):
    # Original cup, laurel leaves and a different inset symbol for each milestone.
    return f'''<g transform="translate({x} 47)" fill="{color}">
  <circle r="38" opacity=".07"/>
  <g fill="none" stroke="{color}" stroke-width="3" stroke-linejoin="round">
    <path d="M-16-14h-10q0 17 17 18M16-14h10q0 17-17 18M0 10v11M-12 25h24"/>
  </g>
  <path d="M-18-21H18L16-5Q15 8 0 13Q-15 8-16-5Z M-7 18h14l3 5h-20Z"/>
  <path fill="#12243b" d="{emblem}"/>
  <g opacity=".78">
    <path id="leaf{x}" d="M-17 26q-9 2-14-7 10 0 14 7M-26 17q-9-1-11-11 9 4 11 11M-31 6q-9-6-6-15 7 7 6 15"/>
    <use href="#leaf{x}" transform="scale(-1 1)"/>
  </g>
</g>'''


def trophies(data):
    awards = [
        ('years', 'Years on GitHub', '#ffcb66', 'M0-16l3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1Z'),
        ('outside', 'External PRs', '#65e0c9', 'M-10-6l3-3 5 5 9-10 3 3-12 13Z'),
        ('repos', 'Public repos', '#82bfff', 'M0-16l10 6v9L0 4l-10-5v-9Z'),
        ('followers', 'Followers', '#c5a7ff', 'M0 2L-9-7C-13-14-4-18 0-12C4-18 13-14 9-7Z'),
    ]
    items = []
    for i, (key, name, color, symbol) in enumerate(awards):
        x = 90 + 180 * i
        items.append(trophy(x, color, symbol))
        items.append(label(x, 116, f'{data[key]:,}', 29, color, 700))
        items.append(label(x, 143, name, 18, '#d5e3f6', 500))
    return card('Personal milestones · @' + USER, 164, items)


def main():
    data = metrics()
    images = {'stats.svg': stats(data), 'trophies.svg': trophies(data)}
    ASSETS.mkdir(exist_ok=True)
    for filename, svg in images.items():
        (ASSETS / filename).write_text(svg, encoding='utf-8')


if __name__ == '__main__':
    main()
