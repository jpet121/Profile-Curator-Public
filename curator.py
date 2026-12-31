#!/usr/bin/env python3
"""Build a local portfolio proposal for a GitHub username."""
from functools import partial
import argparse
import base64
from collections import Counter
import concurrent.futures
import difflib
import http.client
import io
import json
import re
import secrets
import shutil
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from itertools import chain, count
from pathlib import Path

import editorial
from grouping import categories, features, sequences

HOME = Path(__file__).resolve().parent
FLOW = 'Workflow steps'
PINS = 'Proposed pins'
OTHER = 'More projects'
PIN_LIMIT = 6
PRIORITY_SCORE = 60

def get(url, *, encoding='utf-8-sig'):
    request = urllib.request.Request(url, headers={'User-Agent': 'Profile-Curator/1'})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.read().decode(encoding)
    except http.client.HTTPException as error:
        raise OSError("Invalid or incomplete HTTP response.") from error


def _check_record(repo):
    if (not isinstance(repo, dict) or not isinstance(repo.get("full_name"), str)
            or not isinstance(repo.get("name"), str) or not re.fullmatch(r'[A-Za-z0-9_.-]+', repo["name"])
            or repo["name"] in ('.', '..')
            or not isinstance(repo.get("private"), bool)):
        raise ValueError("Invalid repository record.")


def username(value):
    name = value.strip().removeprefix('@')
    if not re.fullmatch(r'[A-Za-z0-9](?:-?[A-Za-z0-9])*', name) or len(name) > 39:
        raise ValueError('Enter a GitHub username (1-39 letters, digits or single internal hyphens).')
    return name.lower()


DATA = Path.home() / '.local' / 'share' / 'profile-curator'


def default_account():
    try:
        return (DATA / 'account.txt').read_text(encoding='utf-8').strip()
    except FileNotFoundError:
        return ''


def ask_username():
    while True:
        print('GitHub username (Enter to cancel): ', file=sys.stderr, end='', flush=True)
        raw = sys.stdin.readline()
        if not raw.strip():
            return None
        try:
            return username(raw)
        except ValueError as error:
            print(error, file=sys.stderr)


def inventory(user):
    repos = {}
    for page in count(1):
        batch = json.loads(get(f'https://api.github.com/users/{user}/repos?per_page=100&page={page}&sort=full_name'))
        if not isinstance(batch, list):
            raise ValueError('Invalid inventory.')
        for repo in batch:
            _check_record(repo)
            key = repo['full_name'].lower()
            if key != user + '/' + repo['name'].lower() or repo['private'] or key in repos:
                raise ValueError('Inventory changed. Retry.')
            repos[key] = repo
        if len(batch) < 100:
            return repos


def readme(repo, *, preserve_bom=False, strict=False):
    encoding = 'utf-8' if preserve_bom else 'utf-8-sig'
    branch = urllib.parse.quote(repo['default_branch'])
    try:
        return get(f"https://raw.githubusercontent.com/{repo['full_name']}/{branch}/README.md", encoding=encoding)
    except urllib.error.HTTPError as error:
        if error.code in (403, 429):
            raise ValueError('GitHub limited access. Retry later.') from error
    except (OSError, UnicodeError):
        pass
    try:
        data = json.loads(get(f"https://api.github.com/repos/{repo['full_name']}/readme"))
        content = data.get('content') if isinstance(data, dict) else None
        if not isinstance(content, str):
            raise ValueError('Missing README data.')
        return base64.b64decode(''.join(content.split()), validate=True).decode(encoding)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return ''
        raise ValueError(f"Cannot read {repo['name']} (HTTP {error.code}). Retry later.") from error
    except (OSError, ValueError) as error:
        if strict:
            raise ValueError(f"Cannot verify README for {repo['name']}. Retry later.") from error
        return ''


def live_pins(user):
    try:
        page = get('https://github.com/' + user)
    except (OSError, UnicodeError):
        return None
    heading = re.search(r"(?m)^[ \t]*Pinned[ \t\r]*$", page)
    if not heading:
        return None
    page = page[heading.end():].partition('</ol>')[0]
    links = re.findall(rf'href="/{re.escape(user)}/([\w.-]+)"[^>]*>\s*<span\b[^>]*?\sclass="([^"]*)"', page, re.I)
    return [name for name, classes in links if 'repo' in classes.split()] or None


# Each rule contributes at most once, regardless of repetition.
TESTS = re.compile(r'\b(pytest|unittest|(?:run|unit|integration|automated) tests?|'
                   r'tests? (?:pass(?:ed)?|suite|results)|[1-9]\d* tests?)\b')
VERIFICATION = re.compile(r'\b(verification|verified|benchmarks?|benchmarking|measured baseline)\b')
AI_FOCUS = re.compile(r'\b(ai|llm|codex|gpt|machine learning)\b')
AI_WORK = re.compile(r'\b(codex|llm|gpt|ai (?:assistant|workflow|agent)|language model|prompt engineering)s?\b')
AUDIENCE = re.compile(r'\b(who it helps|intended for|who should|target audience)\b')
PROBLEM = re.compile(r'\b(why it matters|business value|problems?|use cases?)\b')
CONTROL = re.compile(r'\b(check|audit|review|automate|batch|resume|recover|approve|approval|automation|recovery)s?\b')
SETUP = re.compile(r'\b(quick ?start|examples?|demos?|demonstrations?|getting started|install(?:ation)?)\b')
ABSENT = re.compile(
    r'\b(?:no|without|missing|zero|0) (?:automated |unit )?(?:tests?|verification|benchmarks?)\b'
    r'|\b(?:tests?|verification|benchmarks?) (?:are )?(?:missing|planned|pending|todo|not implemented)\b'
)


def assess(repo, doc):
    desc = repo.get('description') or ''
    topics = repo.get('topics', [])
    focus = ' '.join([repo['name'].replace('-', ' '), desc, *topics]).lower()
    body = doc.lower()
    if '<!--' in body:
        body = re.sub(r'<!--.*?-->', ' ', body, flags=re.S)
    body = ABSENT.sub(' ', body)
    signals = {
        'Engineering': [(10, 'tests', TESTS.search(body)),
                        (10, 'verification', VERIFICATION.search(body)),
                        (5, 'language', repo.get('language'))],
        'AI relevance': [(15, 'AI focus', AI_FOCUS.search(focus)),
                         (10, 'AI workflow', AI_WORK.search(body))],
        'Business': [(10, 'audience', AUDIENCE.search(body)),
                     (10, 'problem', PROBLEM.search(body)),
                     (5, 'control or efficiency', CONTROL.search(focus))],
        'Recruiter': [(10, 'summary', len(' '.join(desc.split())) >= 31),
                      (10, 'example or setup', SETUP.search(body)),
                      (5, 'topics', any(topics))],
    }
    ratings = {}
    score = 0
    for label, checks in signals.items():
        subtotal = 0
        reasons = []
        for points, reason, matched in checks:
            if matched:
                subtotal += points
                reasons.append(reason)
        ratings[label] = [subtotal, ', '.join(reasons)]
        score += subtotal
    return dict(name=repo['name'], focus=focus, topics=topics, description=desc, ratings=ratings,
                readme_title=editorial.project_title(doc, repo['name']), score=score, missing=not doc.strip(),
                inactive=repo['archived'] or repo['fork'])


def place(rows, order=()):
    return organize(rows, order)[0]


def _group_candidates(rows, pool, priority, manual, groups, explanations):
    remaining = set(pool)
    info = {k: features(rows[k]) for k in remaining.union(priority)}
    for title, stages in sequences(info, remaining, set(priority) - set(manual)):
        keys = [k for k in stages if k in pool]
        while title in groups:
            title += " (automatic)"
        groups[title] = keys
        explanations[title] = dict(stages=[
            dict(key=k, task=task, evidence=evidence, pinned=k in priority)
            for k, (task, evidence) in stages.items()])
    for title, keys, term in categories(info, remaining, rows):
        while title in groups:
            title += " (automatic)"
        groups[title] = keys
        explanations[title] = dict(subject=term)
    return remaining


def local_groups(directory):
    path = directory / 'groups.json'
    if not path.exists():
        return FLOW, []
    data = json.loads(path.read_text(encoding='utf8'))
    if not isinstance(data, dict) or not isinstance(data.get('categories', []), list):
        raise ValueError('Expected an object with a categories list in groups.json.')
    title = data.get('workflow', FLOW)
    rules = data.get('categories', [])
    if not isinstance(title, str) or not title.strip():
        raise ValueError('Provide a workflow title.')
    names = {FLOW, PINS, OTHER, title}
    for rule in rules:
        if not isinstance(rule, dict) or not isinstance(rule.get('title'), str) or not rule['title'].strip() or rule['title'] in names:
            raise ValueError('Use unique category names in groups.json.')
        names.add(rule['title'])
        for terms in (rule.get('all', []), rule.get('any')):
            if not isinstance(terms, list) or not all(isinstance(t, str) and t.strip() for t in terms):
                raise ValueError('Use lists of search terms in groups.json.')
        if not rule['any'] or not isinstance(rule.get('minimum', 2), int) or rule.get('minimum', 2) < 1 or not isinstance(rule.get('score', 0), int):
            raise ValueError('Check category terms, score and minimum in groups.json.')
    return title, rules


def _custom_categories(rows, pool, groups, rules):
    for rule in rules:
        keys = []
        for key in pool:
            row = rows[key]
            text = row['focus'].casefold()
            if (row['score'] >= rule.get('score', 0)
                    and all(t.casefold() in text for t in rule.get('all', []))
                    and any(t.casefold() in text for t in rule['any'])):
                keys.append(key)
        if len(keys) >= rule.get('minimum', 2):
            groups[rule['title']] = keys
            for key in keys:
                del pool[key]


def organize(rows, order=(), rules=()):
    explanations = {}
    groups = {}
    ranked = sorted(rows, key=lambda k: (-rows[k]['score'], k))
    pool = dict.fromkeys(filter(lambda k: not rows[k]['inactive'], ranked))

    def eligible(key):
        return rows[key]['description'].strip() and not rows[key]['missing']

    # Reserve strong candidates before grouping. Keep lower-scoring groups intact.
    priority = [k for k in pool if rows[k]['score'] >= PRIORITY_SCORE and eligible(k)][:PIN_LIMIT]
    for key in priority:
        del pool[key]
    manual = [k for k in ranked if not rows[k]['inactive'] and k.split('/')[1] in order]
    if manual:
        manual.sort(key=lambda k: order.index(k.split('/')[1]))
        groups[FLOW] = [k for k in manual if k in pool]
        if len(groups[FLOW]) != len(manual):
            explanations[FLOW] = dict(stages=[dict(key=k, task='Manual step', evidence='workflow.json',
                                                    pinned=k in priority) for k in manual])
        for k in manual:
            pool.pop(k, None)
    _custom_categories(rows, pool, groups, rules)
    remaining = _group_candidates(rows, pool, priority, manual, groups, explanations)
    pins = priority + [k for k in pool if k in remaining and eligible(k)][:PIN_LIMIT - len(priority)]
    if pins:
        groups[PINS] = pins
        remaining.difference_update(pins)
    extra = list(filter(lambda k: k in remaining or rows[k]['inactive'], ranked))
    if extra:
        groups[OTHER] = extra
    if Counter(chain.from_iterable(groups.values())) != Counter(rows.keys()):
        raise ValueError('Placement check failed.')
    return groups, explanations


def copy_for(row, edits):
    if row['name'] not in edits and row.get('profile_copy'):
        return row['profile_copy']
    text = ' '.join(edits.get(row['name'], row['description']).split())
    text = re.sub(r' *\u2014 *', '. ', text)
    if len(text) > 160:
        text = (text[:160].rpartition(' ')[0] or text[:159]) + '…'
    return text or 'See the repository for project details.'


def describe(note, review=False):
    if 'subject' in note:
        return 'Shared topic or description term: ' + note['subject'] if review else ''
    parts = []
    for stage in note.get('stages', []):
        label = stage['task']
        if stage['pinned']:
            label += ' (pinned)'
        if review:
            label += ' [' + stage['key'].split('/', 1)[-1] + ' · ' + stage['evidence'] + ']'
        if not parts or parts[-1] != label:
            parts.append(label)
    return ' → '.join(parts)


def _markdown_fields(row, edits):
    name = row['name']
    label = row.get('label', name.replace('-', ' '))
    label = re.sub(r'([\\*_\[\]`~])', r'\\\1', label.replace('<', '&lt;').replace('>', '&gt;'))
    text = escape(copy_for(row, edits), quote=False)
    text = re.sub(r'([\\*_\[\]`~])', r'\\\1', text)
    # Escape Markdown block markers.
    text = re.sub(r'^(\d{1,9})([.)])(?= |$)', r'\1\\\2', text)
    text = re.sub(r'^([#+-])', r'\\\1', text)
    if text and not text.strip('='):
        text = '\\' + text
    return label, text


def markdown(user, groups, rows, edits, explanations=None, sections=None, opening=None):
    lines = []
    if sections is None:
        sections = editorial.plan(groups, rows, explanations or {}, [], PINS, OTHER, FLOW)
    if opening is None:
        opening = editorial.overview('', sections, explanations or {})
    if opening:
        lines.extend([opening, ''])
    compact_started = False
    for section in sections:
        keys = section['keys']
        compact = section.get('compact', False)
        if compact:
            if not compact_started:
                lines.extend(['---', ''])
                compact_started = True
        else:
            lines.extend(['## ' + section['title'], ''])
        if section['intro']:
            lines.extend([escape(section['intro'], quote=False), ''])
        for i, key in enumerate(keys, 1):
            row = rows[key]
            name = row['name']
            label, text = _markdown_fields(row, edits)
            marker = f'{i}.' if section['ordered'] else '-'
            if compact:
                marker = '**Standalone project** ·'
            lines.extend([f'{marker} **[{label}](https://github.com/{user}/{name})**  \n   {text}', ''])
    return '\n'.join(lines)


def _card(user, row, edits):
    name = row['name']
    details = ''.join(f'<li>{label} · {points}/25 · {reason or "No matching evidence"}</li>'
                      for label, (points, reason) in row['ratings'].items())
    topics = escape(', '.join(row['topics']))
    source = escape(row['description'])
    summary = escape(copy_for(row, edits))
    flags = (
        'README unavailable. Check the score.' if row['missing'] else '',
        'Fork or archive.' if row['inactive'] else '',
        row.get('copy_source', 'Repository description') + '.',
    )
    return f"""<article><b>{row['score']}/100</b><a href="https://github.com/{user}/{name}">{name}</a>
<p>{summary}</p><small>{' '.join(filter(None, flags))}</small>
<details><summary>Scoring evidence</summary><ul>{details}</ul>
{source}<p>{topics}</p></details></article>"""


def cards_for(user, groups, rows, edits, explanations=None):
    sections = []
    for title, keys in groups.items():
        cards = [_card(user, rows[k], edits) for k in keys]
        why = describe((explanations or {}).get(title, {}), review=True)
        intro = f"<p>{escape(why)}</p>" if why else ""
        sections.append(f"<h2>{escape(title)}</h2>" + intro + ''.join(cards))
    return sections


def report(user, groups, rows, edits, pins, delta, explanations=None, losses=None, count_entries=None):
    proposed = [rows[k]['name'] for k in groups.get(PINS, [])]
    current = ', '.join(pins or ['Unknown. Check GitHub.'])
    if count_entries is None:
        count_entries = len(rows) - len(proposed)
    warning = ('<p><strong>Empty draft. Keep your existing README.</strong></p>'
               if not count_entries else '')
    changes = ''
    if pins and not warning:
        for action, first, second in [('Unpin', pins, proposed), ('Pin', proposed, pins)]:
            changes += f'<p>{action} · {escape(", ".join(sorted(set(first)-set(second))) or "None")}</p>'
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Profile Curator · {user}</title><style>
body{{font:16px/1.5 system-ui;background:#f2f6f6;color:#183645;margin:4% auto;padding:0 5%;max-width:850px}}
h1{{font-size:2.4rem;margin-bottom:0}}h2{{margin-top:2em}}a,summary{{color:#006557;font-weight:650}}
article,header{{padding:20px;background:white;border:1px solid #d6e4e1;border-radius:12px;margin:10px 0}}
header{{border-top:5px solid #087566}}b{{float:right;color:#006557}}small{{color:#8b4800}}
summary,button{{cursor:pointer}}button{{font:inherit;background:#006557;color:white;border:0;border-radius:6px;padding:.45em 1em;margin:1em 0 .25em}}
:focus-visible{{outline:3px solid #a74d00;outline-offset:3px}}b{{margin-left:1em}}pre{{white-space:pre-wrap}}body{{overflow-wrap:anywhere}}</style>
<header>{user} / LOCAL REVIEW<h1>Profile Curator</h1>
<p>{len(rows)} projects · {count_entries} README entries · {len(proposed)} proposed pins</p>
<p>The profile repository is excluded.</p>{warning}
<strong>Nothing changed on GitHub.</strong> The draft replaces your entire README. Check for removed links and notes.
<p><a href="README.md">Open draft</a> · <a href="original.md">Open original</a></p>
{editorial.review_html(losses) if losses is not None else ''}
<details><summary>Compare changes</summary><pre>{escape(delta) or 'No changes'}</pre></details></header>
<h2>Pin changes</h2><p>Current · {escape(current)}</p>{changes}
<p>Proposed · {escape(', '.join(proposed) or 'None')}</p>
<p>Workflow links can also appear in the pinned row. Check both before publishing.</p>
<h2>Project review</h2>Scores reflect README text and repository details. Check claims before publishing.
{''.join(cards_for(user, groups, rows, edits, explanations))}</html>"""


def _valid_metadata(repo):
    topics = repo.get('topics', [])
    return (isinstance(topics, list) and all(isinstance(t, str) for t in topics)
            and isinstance(repo.get('description'), str | None)
            and isinstance(repo.get('language'), str | None)
            and isinstance(repo.get('archived'), bool)
            and isinstance(repo.get('fork'), bool))


def _diff(original, draft):
    lines = difflib.unified_diff(io.StringIO(original).readlines(), io.StringIO(draft).readlines(),
                                 'original.md', 'README.md')
    return ''.join(line if line.endswith('\n') else line + '\n\\ No newline at end of file\n'
                    for line in lines)


def _load_descriptions(directory):
    path = directory / 'copy.json'
    if not path.exists():
        return {}
    edits = json.loads(path.read_text(encoding='utf8'))
    if not isinstance(edits, dict) or not all(isinstance(v, str) for v in edits.values()):
        raise ValueError('Use a JSON object with text descriptions in copy.json.')
    return edits


def _load_projects(user, allow_new=False):
    try:
        repos = inventory(user)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise ValueError('GitHub account not found. Check the username.') from error
        raise
    profile = repos.pop(f"{user}/{user}", None)
    if profile is None and not allow_new:
        raise ValueError('A public profile repository with the same name as the username is required.')
    for repo in chain([profile] if profile else [], repos.values()):
        branch = repo.get('default_branch')
        if not isinstance(branch, str) or not branch.strip():
            raise ValueError('Invalid default branch.')
    if not all(map(_valid_metadata, repos.values())):
        raise ValueError('Invalid repository metadata.')
    return profile, repos


def workflow(directory=None):
    path = (directory or HOME) / 'workflow.json'
    if not path.exists():
        return []
    names = json.loads(path.read_text(encoding='utf8'))
    if not isinstance(names, list) or not all(isinstance(n, str) and n.strip() for n in names):
        raise ValueError('Use a list of repository names in workflow.json.')
    return [n.strip().lower() for n in names]


def scan(user, *, allow_new=False):
    user = username(user)
    directory = DATA / 'accounts' / user
    edits = _load_descriptions(directory)
    profile, repos = _load_projects(user, allow_new)
    original = readme(profile, preserve_bom=True) if profile else ''
    if profile and not original.removeprefix('\ufeff').strip():
        raise ValueError('A readable, nonempty profile README is required. Check GitHub and retry.')
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        docs = pool.map(partial(readme, strict=True), repos.values())
        pending = pool.submit(live_pins, user) if len(repos) > 1 else None
        rows = {k: assess(repos[k], doc) for k, doc in zip(repos, docs)}
    if len(rows) > 1 and all(row['missing'] for row in rows.values()):
        raise ValueError('No project READMEs available. Check GitHub and retry.')
    title, rules = local_groups(directory)
    groups, explanations = organize(rows, workflow(directory), rules)
    old, entries = editorial.previous(original, rows)
    editorial.apply_copy(rows, entries, edits)
    sections = editorial.plan(groups, rows, explanations, old, PINS, OTHER, FLOW)
    for section in sections:
        if section['title'] == editorial.heading(FLOW) and title != FLOW:
            section['title'] = editorial.heading(title)
    links = list(chain.from_iterable(section['keys'] for section in sections))
    if len(links) != len(set(links)) or set(links).union(groups.get(PINS, [])) != set(rows):
        raise ValueError('Draft coverage check failed.')
    opening = editorial.overview(original, sections, explanations)
    draft = markdown(user, groups, rows, edits, explanations, sections, opening)
    if not profile and not draft.strip():
        draft = f'# {user}\n\nSee my [public repositories](https://github.com/{user}?tab=repositories).\n'
    losses = editorial.changes(original, draft)
    delta = _diff(original, draft)
    pins = pending.result() if pending else live_pins(user)
    page = report(user, groups, rows, edits, pins, delta, explanations, losses, len(links))
    data = dict(opening=opening, sections=sections, changes=losses, groups=groups, grouping=explanations, rows=rows, current_pins=pins)
    return {'original.md': original, 'README.md': draft, 'changes.diff': delta,
            'scores.json': json.dumps(data, indent=2), 'review.html': page}


def run(user, root):
    """Export one review to a directory chosen by the caller."""
    return _export(scan(user), root)


def _export(files, root):
    if root.resolve().is_relative_to(HOME):
        raise ValueError('Save reviews outside the application folder.')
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
    account = parser.add_mutually_exclusive_group()
    account.add_argument('account', nargs='?', type=username, help='Public GitHub username')
    account.add_argument('--username', type=username, help='Skip the prompt for this run.')
    parser.add_argument('--output', type=Path, help='Export five files here.')
    parser.add_argument('--open', action='store_true', help='Open the browser preview.')
    args = parser.parse_args()
    try:
        user = args.username or args.account or default_account() or ask_username()
        if user is None:
            parser.exit(0, 'Cancelled.\n')
        files = scan(user, allow_new=True)
        if args.output:
            result = _export(files, args.output.resolve())
            try:
                print(result)
            except UnicodeEncodeError:
                # Legacy Windows code page.
                sys.stdout.buffer.write(f"{result}\n".encode("utf8"))
            if args.open:
                webbrowser.open(result.as_uri())
        elif args.open:
            preview(files)
        else:
            sys.stdout.buffer.write(files['review.html'].encode('utf8'))
    except KeyboardInterrupt:
        parser.exit(130, 'Review stopped.\n')
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f'Scan failed. Check GitHub and local access. {error}\n')
