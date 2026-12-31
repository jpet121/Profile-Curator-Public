"""Use owner-authored profile text and public project titles as editorial evidence."""
from collections import Counter
from html import escape, unescape
import re

from grouping import BROAD, SEQUENCES

LINK = re.compile(r'(?<!!)\[([^\]\n]+)\]\(https://github\.com/([\w-]+/[\w.-]+)/?\)', re.I)
MINOR = {'and', 'the', 'or', 'to', 'of', 'a', 'for', 'in', 'on', 'with'}
GENERIC = {'more projects', 'other', 'other projects', 'miscellaneous', 'projects', 'tools'}


def heading(value):
    return ' '.join(w.lower() if i and w.lower() in MINOR else w[0].upper() + w[1:]
                    for i, w in enumerate(value.split()))


def useful(value):
    return (24 <= len(value) <= 260 and len(value.split()) >= 5
            and not re.search(r'https?://|[<>\[\]`]|\b(?:todo|placeholder|coming soon)\b', value, re.I))


def _short_summary(paragraph):
    """Prefer complete sentences within the card limit."""
    if len(paragraph) <= 160:
        return paragraph
    ends = list(re.finditer(r'[.!?](?=\s)', paragraph[:161]))
    if ends and ends[-1].end() >= 24:
        return paragraph[:ends[-1].end()]
    return (paragraph[:160].rpartition(' ')[0] or paragraph[:159]) + '…'


def readme_summary(doc):
    """Extract introductory prose only, stopping before unrelated sections."""
    text = doc[:32768].lstrip('\ufeff').replace('\r\n', '\n')
    text = re.sub(r'\A---\n.*?\n---(?:\n|$)', '', text, count=1, flags=re.S)
    text = re.sub(r'<!--.*?(?:-->|\Z)', '\n', text, flags=re.S)
    lines = []
    fence = ''
    for line in text.splitlines() + ['']:
        value = line.strip()
        if fence:
            if value.startswith(fence) and not value.strip(fence[0]):
                fence = ''
            continue
        marker = re.match(r'^\x60{3,}|^~{3,}', value)
        if marker:
            fence = marker[0]
        elif (value and not line.startswith(('    ', '\t'))
              and not re.match(r'[#<>!|]|^\[!|^[-*+] |^\d+[.)] |^[-=]+$', value)):
            lines.append(value)
            continue
        if lines:
            paragraph = ' '.join(lines)
            lines.clear()
            paragraph = re.sub(r'\[([^]]+)\]\([^)]+\)', r'\1', paragraph)
            paragraph = re.sub(r'\*\*|\x60', '', paragraph)
            if re.match(r'(?i)^(?:version +|v)?\d+\.\d+\b', paragraph) or paragraph.count('·') >= 2:
                continue
            if useful(paragraph[:260]) and not re.search(r'https?://|[<>\[\]]', paragraph):
                return _short_summary(paragraph)
        if value.startswith('##') and value.strip('# ').lower() not in {
                'overview', 'introduction', 'what it does', 'about', 'description'}:
            break
    return ''


def project_title(doc, name):
    """Accept a short title related to the slug, never arbitrary README markup."""
    match = re.search(r'(?m)^# +([^\n]+)', doc[:4096])
    if not match:
        return ''
    text = re.split(r'\s+[|—–-]\s+|: ', match[1])[0].strip(' #*\r')
    slug = lambda s: re.sub('[^a-z0-9]', '', s.lower())
    if (len(text) <= 80 and slug(text) and slug(text) in (slug(name), slug(re.sub('(?i)-public$', '', name)))
            and not re.search(r'[<>\[\]`\\]', text)):
        return text
    return ''


def previous(original, rows):
    sections, entries = [], {}
    current = None
    lines = original.splitlines()
    fence = None
    for i, raw in enumerate(lines):
        line = raw.strip()
        if line.startswith(('```', '~~~')):
            if not fence or fence == line[:3]:
                fence = None if fence else line[:3]
            continue
        if fence:
            continue
        if line == '---':
            current = None
            continue
        if line.startswith('## '):
            current = dict(title=line[3:].strip(), intro='', keys=[])
            sections.append(current)
            continue
        match = LINK.search(line)
        if match:
            key = match[2].lower()
            if key not in rows or key in entries:
                continue
            if current:
                current['keys'].append(key)
            text = line[match.end():].lstrip('* —–-:')
            if not text and i + 1 < len(lines):
                following = lines[i+1]
                if not following.strip().startswith(('#', '-', '*', '>', '|')):
                    text = following.strip()
            entries[key] = (unescape(match[1]), unescape(text) if useful(text) else '')
        elif current and not current['keys'] and not current['intro'] and useful(line):
            current['intro'] = unescape(line)
    return sections, entries


def apply_copy(rows, entries, edits):
    for key, row in rows.items():
        name = row['name']
        label, text = entries.get(key, ('', ''))
        title = row.get('readme_title', '')
        if label.lower() in {'link', 'here', 'repo'}:
            label = ''
        if not label or label.lower() == name.lower():
            label = title or label or name.replace('-', ' ')
        row['label'] = label
        if 'readme_summary' in row:
            row['copy_source'] = ('Current README' if row['readme_summary'] else
                                  'Review needed: no usable README introduction')
        elif text:
            row['profile_copy'] = text
    concise_labels(rows)


def specific_title(row, fallback=False):
    """Prefer a descriptive topic also present in the project summary."""
    words = {w.lower(): w for w in re.findall('[a-zA-Z0-9]+', row['description'])}
    options, related = [], []
    for topic in row.get('topics', []):
        if not re.fullmatch('[a-z0-9]+(?:-[a-z0-9]+){1,3}', topic):
            continue
        tokens = topic.split('-')
        if any(w in words and w not in BROAD for w in tokens):
            related.append(' '.join(words.get(w, w) for w in tokens))
        if all(w in words for w in tokens) and any(w not in BROAD for w in tokens):
            options.append(' '.join(words[w] for w in tokens))
    if options:
        return min(options, key=lambda v: (-len(v.split()), v))
    if fallback and related:
        return min(related, key=lambda v: (len(v.split()), v))
    return ''


def introduction(title, stages, rows, keys):
    if stages:
        tasks = {stage['task'].lower() for stage in stages}
        if len(tasks) == len(SEQUENCES.get(title, ())):
            full = {
                'Requirements and delivery': 'Use these tools to agree on scope, choose a design and carry the work through delivery.',
                'Code quality and performance': 'Find quality issues, simplify the code and measure the effect of your changes against a baseline.',
                'Publishing and portfolio': 'Check a repository, prepare its documentation and use the published work to update your portfolio.',
                'Data pipeline': 'Collect and clean data, analyze it and present the results visually.',
                'Machine learning': 'Prepare features, train and evaluate a model, then serve it for predictions.',
                'Software delivery': 'Build and test software, release it and monitor it in use.',
            }
            if title in full:
                return full[title]
        return 'Suggested order: ' + ' → '.join(dict.fromkeys(s['task'] for s in stages)) + '.'
    return _independent_intro(title, rows, keys)


def _independent_intro(title, rows, keys):
    if len(keys) < 2:
        return ''
    subjects = list(dict.fromkeys(specific_title(rows[k], True) for k in keys))
    if len(subjects) == len(keys) == 2 and all(subjects):
        actions = [rows[k]['description'].split()[0] for k in keys]
        if all(verb.lower() in {'compare', 'audit', 'manage', 'build', 'plan', 'check', 'analyze',
                                'find', 'track', 'edit', 'review', 'test', 'measure', 'create'}
               for verb in actions):
            return f'{actions[0].capitalize()} {subjects[0]} or {actions[1].lower()} {subjects[1]}.'
    subjects = [s for s in subjects if s]
    if len(subjects) >= 2:
        return 'Choose a tool for ' + ', '.join(subjects[:-1]) + ' or ' + subjects[-1] + '.'
    return f'Explore independent projects for {title}.'


def _matching_section(old, keys):
    wanted = set(keys)
    for section in old:
        title = section['title']
        if (set(section['keys']) == wanted and title.lower() not in GENERIC
                and len(title) <= 90 and not re.search(r'[<>\[\]`*]', title)):
            return section


def _remaining_title(rows, keys, fallback):
    titles = {specific_title(rows[key]) for key in keys}
    if len(titles) == 1:
        return titles.pop() or fallback
    return 'Other Independent Projects'


def plan(groups, rows, evidence, old, pins, other, manual):
    result = []
    for title, members in groups.items():
        if title == pins:
            continue
        stages = evidence.get(title, {}).get('stages', [])
        keys = [s['key'] for s in stages] or list(members)
        if not keys:
            continue
        ordered = bool(stages) or title == manual
        prior = _matching_section(old, keys)
        if prior and not ordered:
            keys = prior['keys']
        name = prior['title'] if prior else title
        if not prior and title == other:
            name = _remaining_title(rows, keys, title)
        intro = prior['intro'] if prior and prior['keys'] == keys else ''
        if not intro and title != other:
            intro = introduction(title, stages, rows, keys)
        if title == manual:
            intro = 'Follow these projects in the listed order.'
        elif stages and not prior:
            separate = any(len(set(section['keys']).intersection(keys)) >= 2 and
                           re.search(r'\b(independently|standalone|separately)\b', section['intro'], re.I)
                           for section in old)
            if separate:
                intro += ' The order is a suggestion. Choose only the steps you need.'
        result.append(dict(title=heading(name), keys=keys, intro=intro, ordered=ordered))
    # Keep a meaningful owner-written section, even for a single project.
    if len(result) > 1:
        for section in result:
            if len(section['keys']) == 1 and not section['ordered'] and not section['intro']:
                section['compact'] = True
        result.sort(key=lambda section: section.get('compact', False))
    return result


def changes(original, draft):
    """Highlight possible losses. The full unified diff remains authoritative."""
    def urls(text):
        return set(re.findall(r'https?://[^\s<>)]+', text))
    def headings(text):
        return set(re.findall(r'^#{1,6} +(.+)$', text, re.M))
    def prose(text):
        values = set()
        for line in text.splitlines():
            match = LINK.search(line)
            text_only = line[match.end():].lstrip('* —–-:') if match else line.strip()
            if text_only and not text_only.startswith('#'):
                values.add(unescape(text_only))
        return values
    def names(text):
        return {m[2].lower(): m[1] for m in LINK.finditer(text)}
    before, after = names(original), names(draft)
    return {'Changed labels': sorted(before[k] + ' → ' + after[k] for k in before.keys() & after.keys()
                                     if before[k] != after[k]),
            'Links removed': sorted(urls(original) - urls(draft)),
            'Headings replaced or removed': sorted(headings(original) - headings(draft)),
            'Other wording changed or removed': sorted(prose(original) - prose(draft))}


def review_html(losses):
    parts = ['<details><summary>Review possible omissions</summary>']
    for label, lines in losses.items():
        parts.append(f'<h3>{escape(label)} ({len(lines)})</h3>')
        parts.extend('<p>' + escape(line) + '</p>' for line in lines)
    return ''.join(parts) + '</details>'


def concise_labels(rows):
    """Drop visibility suffixes only on slug-derived labels that stay distinct."""
    def canonical(text):
        return re.sub(r'[\s._-]+', '', text.casefold())

    names = {canonical(r['name']) for r in rows.values()}
    names.update(canonical(r['label']) for r in rows.values())
    candidates = {}
    for key, row in rows.items():
        if not re.search(r'[-_.]public$', row['name'], re.I):
            continue
        label = row['label']
        short = re.sub(r'[ ._-]+public$', '', label, flags=re.I).strip()
        if short and short != label and canonical(label) == canonical(row['name']):
            candidates[key] = short.replace('-', ' ') if label == row['name'] else short
    counts = Counter(map(canonical, candidates.values()))
    for key, short in candidates.items():
        token = canonical(short)
        if counts[token] == 1 and token not in names:
            rows[key]['label'] = short


def joined(items):
    if len(items) < 3:
        return ' and '.join(items)
    return ', '.join(items[:-1]) + ', and ' + items[-1]


def overview(original, sections, evidence):
    """Prefer a short existing opening. Otherwise summarize evidenced tasks only."""
    if not sections:
        return ''
    lead = re.split(r'(?m)^##\s+', original, maxsplit=1)[0].strip()
    if lead and len(lead) <= 320 and all(
            useful(line) or re.fullmatch(r'# [\w .&+–-]{1,80}', line) or not line
            for line in lead.splitlines()) and not LINK.search(lead):
        return lead
    goals = {
        'Requirements and delivery': 'plan software projects',
        'Code quality and performance': 'improve code quality',
        'Publishing and portfolio': 'publish their work',
        'Data pipeline': 'prepare and analyze data',
        'Machine learning': 'develop machine learning models',
        'Software delivery': 'test and release software',
    }
    tasks = [goal for name, goal in goals.items() if evidence.get(name, {}).get('stages')]
    subjects = [name for name, note in evidence.items() if note.get('subject') and len(name) <= 48]
    sentences = []
    if tasks:
        sentences.append('These tools help teams ' + joined(tasks[:3]) + '.')
    if subjects:
        prefix = 'The collection also covers ' if tasks else 'This collection covers '
        sentences.append(prefix + joined(subjects[:3]) + '.')
    if not sentences and len(sections) > 1:
        titles = [s['title'] for s in sections if not s.get('compact')]
        if titles:
            sentences.append('Explore projects in ' + joined(titles[:3]) + '.')
    return ' '.join(sentences)
