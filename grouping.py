"""Account-independent grouping using public project descriptions and topics."""
from collections import defaultdict
import re

# These are task vocabularies, not project names. A sequence needs distinct stages.
# First matching stage wins within a sequence. More specific roles precede broad ones.
SEQUENCES = {
    'Requirements and delivery': (
        ('Define requirements', r'requirements review|requirements elicitation|gather requirements|define requirements|testable acceptance criteria'),
        ('Choose a design', r'solution selection|solution design|design options|architecture decision'),
        ('Plan the handoff', r'project planning|project handoff|implementation plan|sprint planning'),
        ('Build and deliver', r'workflow design|workflow delivery|software delivery|implementation workflow')),
    'Code quality and performance': (
        ('Audit', r'build quality|static analysis|code audit|code scanning|linting'),
        ('Refactor', r'refactor(?:ing)?|clean code|code cleanup'),
        ('Measure performance', r'performance optimization|benchmarking|performance testing|profiling')),
    'Publishing and portfolio': (
        ('Audit the repository', r'repository audit|secret scanning|preflight checks'),
        ('Prepare documentation', r'readme generator|documentation generator|generate readmes?|github readme'),
        ('Organize the portfolio', r'profile readme|repository pins|portfolio generator'),
        ('Share the work', r'linkedin|social publishing|social media scheduling')),
    'Data pipeline': (
        ('Collect', r'data ingestion|data extraction|web scraping|ingest data'),
        ('Prepare', r'data cleaning|data transformation|data validation|clean datasets?'),
        ('Analyze', r'data analysis|statistical analysis|analytics engine'),
        ('Visualize', r'data visualization|analytics dashboard|visualize data')),
    'Machine learning': (
        ('Prepare features', r'feature engineering|feature extraction'),
        ('Train', r'model training|train models?'),
        ('Evaluate', r'model evaluation|model validation'),
        ('Serve', r'model serving|model deployment|inference server')),
    'Software delivery': (
        ('Build', r'build automation|continuous integration|build system'),
        ('Test', r'test automation|integration testing|end to end testing'),
        ('Release', r'release automation|continuous deployment|continuous delivery'),
        ('Monitor', r'application monitoring|service monitoring|observability')),
}

# Common languages, platforms and incidental words make poor standalone categories.
BROAD = set("""a an the and for or on of to with in by from using into their your this
that these all each other new its are before after based across between over through
python javascript typescript go rust java ruby php cpp shell bash linux windows macos
cli api tool tools git github developer developers development data projects project
repository repositories app apps desktop application web code source open files file
server client local public private software library framework simple work check review
test tests testing validation verification automation management implementation
workflow example examples system build create run use support documentation
quality performance integration security research recovery design processing
markdown utility utilities service services toolkit analysis demo ai build manage find read write save compare run audits audit handoff team shared
help simple automatically online offline dataset datasets library package projects tasks task
example sample generate collect extract monitor track easy import export turn build make view""".split())
RESERVED = {'proposed pins', 'more projects', 'workflow steps'}


def features(row):
    topics = {t for t in row['topics'] if re.fullmatch('[a-z0-9]+(?:-[a-z0-9]+)*', t)}
    description = ' '.join(re.findall('[a-z0-9]+', row['description'].lower()))
    return topics, description


def _stage(features, stages):
    topics, description = features
    for i, (label, pattern) in enumerate(stages):
        regex = re.compile(r'\b(?:' + pattern + r')\b')
        for topic in sorted(topics):
            if regex.fullmatch(topic.replace('-', ' ')):
                return i, label, topic
        hit = regex.search(description)
        if hit:
            return i, label, hit[0]


def sequences(info, available, pinned):
    """Include pinned steps in workflow evidence while keeping primary placement unique."""
    for title, stages in SEQUENCES.items():
        matches = {}
        for k in sorted(available | pinned):
            match = _stage(info[k], stages)
            if match:
                matches[k] = match
        if len({m[0] for m in matches.values()}) < 2:
            continue
        keys = sorted(matches, key=lambda k: (matches[k][0], k))
        yield title, {k: matches[k][1:] for k in keys}
        available.difference_update(keys)
        pinned.difference_update(keys)


def category_name(term, keys, info, rows):
    # Prefer a narrower shared subject when the descriptions corroborate it.
    if ' ' in term:
        return term.capitalize()
    shared = set.intersection(*(set(info[k][1].split()) for k in keys))
    candidates = sorted(w for w in shared - BROAD - {term} if len(w) >= 3 and w.isalpha())
    for word in candidates:
        acronym = all(word.upper() in re.findall(r'[A-Za-z]+', rows[k]['description']) for k in keys)
        if acronym or any(word in t.split('-') for k in keys for t in info[k][0]):
            return term.capitalize() + ' ' + (word.upper() if acronym else word)
    return term.capitalize()


def _subjects(info, pool):
    members = defaultdict(set)
    strong = defaultdict(set)
    for k in sorted(pool):
        topics, desc = info[k]
        tokens = desc.split()
        words = set(tokens)
        # Repeated, specific two-word subjects can also work without GitHub topics.
        for a, b in zip(tokens, tokens[1:]):
            if all(w.isalpha() and len(w) >= 4 and w not in BROAD for w in (a, b)):
                phrase = a + ' ' + b
                members[phrase].add(k)
                strong[phrase].add(k)
        for topic in topics:
            phrase = topic.replace('-', ' ')
            if '-' in topic and phrase not in RESERVED:
                members[phrase].add(k)
                if ' '+phrase+' ' in ' '+desc+' ':
                    strong[phrase].add(k)
            for word in topic.split('-'):
                if len(word) >= 3 and word.isalpha() and word not in BROAD and word in words:
                    members[word].add(k)
                    strong[word].add(k)
    return members, strong


def categories(info, pool, rows):
    """Find shared subject matter even outside known workflow vocabularies."""
    members, strong = _subjects(info, pool)
    # Resolve overlaps deterministically. Recheck minimum sizes after each selection.
    taken = RESERVED | {title.casefold() for title in SEQUENCES}
    for term in sorted(members, key=lambda t: (-len(strong[t]), ' ' not in t, t)):
        keys = members[term] & pool
        if len(keys) < 2:
            continue
        if len(keys & strong[term]) < 2:
            keys = {k for k in keys if rows[k]['score'] >= 40}
            if len(keys) < 3:
                continue
        title = category_name(term, keys, info, rows)
        if title.casefold() in taken:
            continue
        taken.add(title.casefold())
        yield title, sorted(keys, key=lambda k: (-rows[k]['score'], k)), term
        pool.difference_update(keys)
