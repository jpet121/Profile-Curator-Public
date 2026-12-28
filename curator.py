#!/usr/bin/env python3
"""Build a local portfolio proposal for a public GitHub account."""
import argparse
import base64
from collections import Counter
import concurrent.futures
import difflib
import http.client
import json
import re
import secrets
import shutil
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import webbrowser
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from itertools import chain, count
from pathlib import Path

HOME = Path(__file__).resolve().parent
USER = SITE = ''


def configure(username):
    global USER, SITE
    username = username.strip().removeprefix('@')
    if not re.fullmatch(r'(?!.*--)[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?', username):
        raise ValueError('Enter a GitHub username, for example octocat.')
    USER = username.lower()
    SITE = 'https://github.com/' + USER



FLOW = 'AI-Assisted Solution Build Workflow'
CODEX = 'Codex Context and Skill Tools'
PINS = 'Proposed pins'
OTHER = 'More projects'
ORDER = ['requirements-tasker', 'simplest-solution-tasker', 'human-workflow-tasker',
         'build-quality-and-cleanup', '100x-quality-speed', 'clean-code-docs']
GROUPS = {
    'Oracle Cloud and HCM': r'\boracle\b',
    'Data engineering': r'\b(etl|data pipeline|data warehouse|apache spark)\b',
    'AI evaluation and governance': r'\b(ai governance|model evaluation|ai safety|ai audit)\b',
    'Developer tools for GitHub': r'\bgithub (actions|profile|readme|api)\b',
    'Document processing': r'\b(pdf|ocr|document conversion)\b',
}


def get(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'Profile-Curator/1'})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.read().decode("utf-8-sig")
    except http.client.HTTPException as error:
        raise OSError("Invalid or incomplete HTTP response.") from error


def _check_record(repo):
    if (not isinstance(repo, dict) or not isinstance(repo.get("full_name"), str)
            or not isinstance(repo.get("name"), str) or not re.fullmatch(r'[A-Za-z0-9_.-]+', repo["name"])
            or repo["name"] in ('.', '..')
            or not isinstance(repo.get("private"), bool)):
        raise ValueError("Invalid repository record.")


def inventory():
    repos = {}
    for page in count(1):
        batch = json.loads(get(f'https://api.github.com/users/{USER}/repos?per_page=100&page={page}&sort=full_name'))
        if not isinstance(batch, list):
            raise ValueError('Invalid inventory.')
        for repo in batch:
            _check_record(repo)
            key = repo['full_name'].lower()
            if key != USER + '/' + repo['name'].lower() or repo['private'] or key in repos:
                raise ValueError('Inventory changed. Retry.')
            repos[key] = repo
        if len(batch) < 100:
            return repos


def readme(repo):
    branch = urllib.parse.quote(repo['default_branch'])
    try:
        return get(f"https://raw.githubusercontent.com/{repo['full_name']}/{branch}/README.md")
    except (OSError, UnicodeError):
        pass
    try:
        data = json.loads(get(f"https://api.github.com/repos/{repo['full_name']}/readme"))
        content = data.get('content') if isinstance(data, dict) else None
        if not isinstance(content, str):
            return ''
        return base64.b64decode(''.join(content.split()), validate=True).decode('utf-8-sig')
    except (OSError, ValueError, KeyError):
        return ''


def live_pins():
    try:
        page = get(SITE)
    except (OSError, UnicodeError):
        return None
    heading = re.search(r"(?m)^[ \t]*Pinned[ \t\r]*$", page)
    if not heading:
        return None
    page = page[heading.end():].partition('</ol>')[0]
    links = re.findall(rf'href="/{USER}/([\w.-]+)"[^>]*>\s*<span\b[^>]*?\sclass="([^"]*)"', page, re.I)
    return [name for name, classes in links if 'repo' in classes.split()] or None


def assess(repo, doc):
    desc = repo.get('description') or ''
    topics = repo.get('topics', [])
    focus = ' '.join([repo['name'].replace('-', ' '), desc, *topics]).lower()
    body = doc.lower()
    signals = {
        'Engineering': [(10, 'tests', r'\b(tests?|pytest|unittest)\b', body),
                        (10, 'verification', r'verif|benchmark|baseline', body),
                        (5, 'language', '.', repo.get('language') or '')],
        'AI relevance': [(15, 'AI focus', r'\b(ai|llm|codex|gpt|machine learning)\b', focus),
                         (10, 'AI workflow', r'\b(agent|prompt|codex|ai assistant|model|ai workflow)s?\b', body)],
        'Business': [(10, 'audience', r'who it helps|intended for|who should', body),
                     (10, 'problem', r'why it matters|business value|problem|use case', body),
                     (5, 'control or efficiency', r'check|audit|review|automate|batch|resum|recover|approv', focus)],
        'Recruiter': [(10, 'summary', r'\S.{30}', desc),
                      (10, 'example or setup', r'quick start|example|\bdemo(s|nstrat\w*)?\b|getting started|(?<!un)install', body),
                      (5, 'topics', '.', ' '.join(topics))]}
    ratings = {}
    score = 0
    for label, checks in signals.items():
        subtotal = 0
        reasons = []
        for points, reason, pattern, source in checks:
            if re.search(pattern, source):
                subtotal += points
                reasons.append(reason)
        ratings[label] = [subtotal, ', '.join(reasons)]
        score += subtotal
    return dict(name=repo['name'], focus=focus, topics=topics, description=desc, ratings=ratings,
                score=score, missing=not doc.strip(),
                inactive=repo['archived'] or repo['fork'])


def place(rows):
    groups = {}
    ranked = sorted(rows, key=lambda k: (-rows[k]['score'], k))
    pool = dict.fromkeys(filter(lambda k: not rows[k]['inactive'], ranked))

    def take(title, predicate, minimum=1, limit=None, source=pool):
        keys = list(filter(predicate, source))[:limit]
        if len(keys) >= minimum and title not in groups:
            groups[title] = keys
            for key in keys:
                del pool[key]

    take(FLOW, lambda k: k.split('/')[1] in ORDER)
    groups.get(FLOW, []).sort(key=lambda k: ORDER.index(k.split('/')[1]))
    take(CODEX, lambda k: re.search(r'\bcodex\b', rows[k]['focus'])
         and re.search('context|skill|instruction|token|detox|session', rows[k]['focus']))
    for title, pattern in GROUPS.items():
        take(title, lambda k: rows[k]['score'] >= 40 and re.search(pattern, rows[k]['focus']), 2)
    topics = {}
    for k in pool:
        for topic in rows[k]['topics']:
            topics.setdefault(topic, {})[k] = None
    valid = re.compile('[a-z0-9]+(-[a-z0-9]+)+').fullmatch
    for topic in sorted(filter(valid, topics)):
        title = topic.replace('-', ' ').capitalize()
        if title not in (OTHER, PINS):
            take(title, lambda k: k in pool and rows[k]['score'] >= 40, 3, source=topics[topic])
    take(PINS, lambda k: rows[k]['description'].strip() and not rows[k]['missing'], limit=6)
    extra = list(filter(lambda k: k in pool or rows[k]['inactive'], ranked))
    if extra:
        groups[OTHER] = extra
    if Counter(chain.from_iterable(groups.values())) != Counter(rows.keys()):
        raise ValueError('Placement check failed.')
    return groups


def copy_for(row, edits):
    text = ' '.join(edits.get(row['name'], row['description']).split())
    text = re.sub(r' *\u2014 *', '. ', text)
    if len(text) > 160:
        text = (text[:160].rpartition(' ')[0] or text[:159]) + '…'
    return text or 'See the repository for project details.'


def markdown(groups, rows, edits):
    lines = []
    for title, keys in groups.items():
        if title == PINS:
            continue
        lines.extend(['## ' + title, ''])
        if title == FLOW:
            lines.extend(['Use each tool separately or follow these steps to build and test a solution.', ''])
        if title == 'Oracle Cloud and HCM':
            lines.extend(['Check proposals and calendar changes for Oracle Human Capital Management (HCM) and Enterprise Resource Planning (ERP).', ''])
        for i, key in enumerate(keys, 1):
            row = rows[key]
            name = row['name']
            label = {'100x-quality-speed': '100X Quality & Speed',
                     'K12-Calendar-Launcher': 'K–12 Calendar Launcher'}.get(name, name.replace('-', ' '))
            label = label.replace('_', r'\_')
            text = escape(copy_for(row, edits), quote=False)
            text = re.sub(r'([\\*_\[\]`~])', r'\\\1', text)
            # Escape Markdown block markers.
            text = re.sub(r'^(\d{1,9})([.)])(?= |$)', r'\1\\\2', text)
            text = re.sub(r'^([#+-])', r'\\\1', text)
            lines.extend([f'{i}. **[{label}]({SITE}/{name})**  \n   {text}', ''])
    return '\n'.join(lines)


def cards_for(groups, rows, edits):
    sections = []
    for title, keys in groups.items():
        cards = []
        for key in keys:
            row = rows[key]
            name = row['name']
            details = ''.join(f'<li>{label} · {points}/25 · {reason or "No matching evidence"}</li>'
                              for label, (points, reason) in row['ratings'].items())
            topics = escape(', '.join(row['topics']))
            source = escape(row['description'])
            summary = escape(copy_for(row, edits))
            flags = (
                'README unavailable. Check the score.' if row['missing'] else '',
                'Fork or archive.' if row['inactive'] else '',
                'Uncertain. Check the source.' if name not in edits else '',
            )
            cards.append(f"""<article><b>{row['score']}/100</b><a href="{SITE}/{name}">{name}</a>
<p>{summary}</p><small>{' '.join(filter(None, flags))}</small>
<details><summary>Scoring evidence</summary><ul>{details}</ul>
{source}<p>{topics}</p></details></article>""")
        sections.append(f"<h2>{title}</h2>" + ''.join(cards))
    return sections


def report(groups, rows, edits, pins, delta):
    proposed = [rows[k]['name'] for k in groups.get(PINS, [])]
    current = ', '.join(pins or ['Unknown. Check GitHub.'])
    changes = ''
    if pins:
        for action, first, second in [('Unpin', pins, proposed), ('Pin', proposed, pins)]:
            changes += f'<p>{action} · {escape(", ".join(sorted(set(first)-set(second))) or "None")}</p>'
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Profile Curator · {USER}</title><style>
body{{font:16px/1.5 system-ui;background:#f2f6f6;color:#183645;margin:4% auto;padding:0 5%;max-width:850px}}
h1{{font-size:2.4rem;margin-bottom:0}}h2{{margin-top:2em}}a,summary{{color:#006557;font-weight:650}}
article,header{{padding:20px;background:white;border:1px solid #d6e4e1;border-radius:12px;margin:10px 0}}
header{{border-top:5px solid #087566}}b{{float:right;color:#006557}}small{{color:#8b4800}}
summary{{cursor:pointer}}pre{{white-space:pre-wrap}}body{{overflow-wrap:anywhere}}</style>
<header>{USER} / LOCAL REVIEW<h1>Profile Curator</h1>
<p>{len(rows)} projects · {len(rows)-len(proposed)} README entries · {len(proposed)} proposed pins</p>
<p>Profile excluded.</p>
<strong>Nothing changed on GitHub.</strong> Check the full replacement for lost links.
<p><a href="README.md">Open draft</a> · <a href="original.md">Open original</a></p>
<details><summary>Compare changes</summary><pre>{escape(delta) or 'No changes'}</pre></details></header>
<h2>Pin changes</h2><p>Current · {escape(current)}</p>{changes}
<p>Proposed · {escape(', '.join(proposed) or 'None')}</p>
<p>Update pins and README together to avoid duplicates.</p>
<h2>Project review</h2>Estimates from public text.
{''.join(cards_for(groups, rows, edits))}</html>"""


def _valid_metadata(repo):
    topics = repo.get('topics', [])
    return (isinstance(topics, list) and all(isinstance(t, str) for t in topics)
            and isinstance(repo.get('description'), str | None)
            and isinstance(repo.get('language'), str | None)
            and isinstance(repo.get('archived'), bool)
            and isinstance(repo.get('fork'), bool))


def _diff(original, draft):
    lines = difflib.unified_diff(original.splitlines(True), draft.splitlines(True),
                                 'original.md', 'README.md')
    return ''.join(line if line.endswith('\n') else line + '\n\\ No newline at end of file\n'
                    for line in lines)


def load_edits():
    try:
        edits = json.loads((HOME / 'copy.json').read_text(encoding='utf8'))
    except FileNotFoundError:
        return {}
    if not isinstance(edits, dict) or not all(isinstance(v, str) for v in edits.values()):
        raise ValueError('Use a JSON object with text summaries in copy.json.')
    return edits


def _load_projects():
    repos = inventory()
    profile = repos.pop(f"{USER}/{USER}", None)
    for repo in ([profile] if profile else []) + list(repos.values()):
        branch = repo.get('default_branch')
        if not isinstance(branch, str) or not branch.strip():
            raise ValueError('Invalid default branch.')
    if not all(map(_valid_metadata, repos.values())):
        raise ValueError('Invalid repository metadata.')
    return profile, repos


def scan():
    edits = load_edits()
    profile, repos = _load_projects()
    original = readme(profile) if profile else ''
    if profile and not original.strip():
        raise ValueError('Cannot compare the profile. Retry later.')
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        docs = pool.map(readme, repos.values())
        pending = pool.submit(live_pins) if len(repos) > 1 else None
        rows = {k: assess(repos[k], doc) for k, doc in zip(repos, docs)}
    groups = place(rows)
    draft = markdown(groups, rows, edits)
    if not draft.strip():
        draft = f'# {USER}\n\nSee my [public repositories]({SITE}?tab=repositories).\n'
    delta = _diff(original, draft)
    pins = pending.result() if pending else live_pins()
    page = report(groups, rows, edits, pins, delta)
    data = dict(groups=groups, rows=rows, current_pins=pins)
    return {'original.md': original, 'README.md': draft, 'changes.diff': delta,
            'scores.json': json.dumps(data, indent=2), 'review.html': page}


def run(root):
    """Export one review to a directory chosen by the caller."""
    files = scan()
    root.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='review-', dir=root))
    try:
        for name, value in files.items():
            (folder / name).write_bytes(value.encode('utf8'))
    except (Exception, KeyboardInterrupt):
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return folder / 'review.html'


class Review(BaseHTTPRequestHandler):
    timeout = 4

    def log_message(self, *args):
        pass

    def do_GET(self):
        text = self.server.files.get(self.path)
        if text is None:
            return self.send_error(404)
        self.server.last = time.monotonic()
        self.reply(text, 'text/html' if self.path.endswith('/review.html') else 'text/plain')

    def do_POST(self):
        if self.path != self.server.prefix + 'finish':
            return self.send_error(404)
        self.server.finished = True
        self.reply('Review closed. Close any remaining preview tabs.', 'text/plain')

    def reply(self, text, mime):
        body = text.encode('utf8')
        self.send_response(200)
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)


def preview(files, idle=900):
    controls = ('<form method="post" action="finish"><button>End review</button></form>'
                '<small>Temporary review. Closes after 15 minutes of inactivity.</small>')
    with HTTPServer(('127.0.0.1', 0), Review) as server:
        server.prefix = '/' + secrets.token_urlsafe(24) + '/'
        page = server.prefix + 'review.html'
        server.files = {server.prefix + name: text for name, text in files.items()}
        server.files[page] = files['review.html'].replace('</header>', controls + '</header>', 1)
        server.timeout = 0.5
        server.finished = False
        server.last = time.monotonic()
        url = f'http://127.0.0.1:{server.server_port}{page}'
        print(url, flush=True)
        webbrowser.open(url)
        while not server.finished and time.monotonic() - server.last < idle:
            server.handle_request()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='Export five files here.')
    parser.add_argument('--open', action='store_true', help='Open the browser preview.')
    parser.add_argument('username', nargs='?', help='Public GitHub username')
    args = parser.parse_args()
    try:
        configure(args.username if args.username is not None else input('GitHub username: '))
    except (EOFError, ValueError, KeyboardInterrupt):
        parser.error('Enter a valid GitHub username.')
    try:
        if args.output:
            result = run(args.output.resolve())
            try:
                print(result)
            except UnicodeEncodeError:
                # Legacy Windows code page.
                sys.stdout.buffer.write(f"{result}\n".encode("utf8"))
            if args.open:
                webbrowser.open(result.as_uri())
        elif args.open:
            preview(scan())
        else:
            sys.stdout.buffer.write(scan()['review.html'].encode('utf8'))
    except KeyboardInterrupt:
        parser.exit(130, 'Review stopped.\n')
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f'Scan failed. Check GitHub and local access. {error}\n')
