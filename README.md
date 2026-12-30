# Profile Curator

Review a proposed GitHub profile README and up to six pins together. Catch missing links before publishing.

## Quick start

You need Python 3.10 or newer, internet access and a browser. Extract the whole project before launching it.
Keep `curator.py`, `editorial.py`, `grouping.py` and `copy.json` beside the launchers.

- **Windows** — Double-click `Start.cmd`. If needed, [install Python](https://www.python.org/downloads/windows/) and enable the launcher or add Python to PATH.
- **Linux** — Choose **Run in Terminal** for `Start.sh`, or run `sh Start.sh` in the project folder.
- **macOS** — Run `sh Start.command` from Terminal.

1. Enter a GitHub username or `@username`. Press Enter without a name to cancel.
2. Keep the terminal open. If the browser stays closed, open the local URL printed there.
3. Check pins, descriptions and scoring evidence against the repositories.
4. Open **Review possible omissions** and **Compare changes**. The draft replaces the entire profile README.
5. Select **End review** or press Ctrl+C. Closing a tab leaves the preview running until 15 idle minutes pass.

The scan reads public GitHub data. Nothing is published. The launchers save no review folder. Your browser may keep history.
If GitHub limits requests, try again later. Without a matching public profile repository, the CLI starts from an empty original.
If that repository exists, it needs a readable, nonempty README. Keep your original if the draft is empty or incomplete.

## Command line and saved reviews

Run these commands in the project folder. On Windows, use `python` instead of `python3`.

- `python3 -B curator.py --open` prompts for a username and opens a temporary preview.
- `python3 -B curator.py --username NAME --open` skips the prompt. A positional username also works.
- `python3 -B curator.py --output Reviews` saves five files in a new `Reviews/review-…` folder.
- Omit both `--open` and `--output` to print HTML and exit.

Open `review.html` and compare `original.md` with `README.md` using `changes.diff`.
Inspect the scores, grouping, draft sections and changes in `scores.json`. Publish manually after checking the pins and README together.

## Review wording and omissions

Check removed links, changed labels, replaced headings and unmatched text. **Compare changes** shows the full diff.
Profile Curator matches standard Markdown repository links. Check complex HTML, tables and heavily formatted text manually.

Local overrides take priority over substantive profile descriptions, followed by repository metadata.
The draft keeps custom labels and checks repository titles. A unique shorter label can drop a trailing Public suffix.
Links still use the complete repository name.

The draft keeps a short plain-text opening when possible. Otherwise, it summarizes detected workflows and subjects.
Introductions can carry over when section membership and order match. Check generated wording before publishing.

## Customize descriptions and order

Keep local edits and saved reviews private. Do not commit personalized configuration.
In `copy.json`, use exact repository names as keys and quoted descriptions as values. The distributed file contains `{}`.
Scans preserve this file. Overrides apply to matching names across accounts.
Start with an action, state the result and include a natural search phrase within 160 characters.
Use short sentences and avoid em dashes.

For manual ordering, save a JSON array of repository names in `workflow.json` beside `curator.py`.
Priority pins keep their places. Manual ordering takes precedence over inferred workflows.

## Interpret scores

Scores measure documented signals, each counted once. A test command earns credit even when tests fail. Verify claims separately.

- Engineering — Test commands or results 10, verification 10, language 5.
- AI relevance — AI focus 15, related README terms 10.
- Business — Audience 10, problem 10, control or efficiency 5.
- Recruiter — Summary 10, example or setup 10, topics 5.

The six highest eligible scores of 60 or more get priority. Ties go by repository name.
Candidates need a description and a nonempty README. Other eligible projects can fill unused slots.

## How grouping works

Descriptions and topics suggest workflows when at least two stages match.
Patterns cover requirements, code quality, publishing, data pipelines, machine learning and software delivery.
Check the evidence in the review or the `grouping` field of `scores.json`. Suggested order does not guarantee tool compatibility.

Numbered workflows can include pinned projects. Independent collections use bullets. Each project appears at most once in the draft.
A shared phrase or a subject confirmed by topics and descriptions can form a category.
A multiword topic alone requires three projects scoring at least 40 each.
Unmatched entries use descriptive topics where possible, with More Projects as a fallback.
A lone independent project without an introduction can appear below the main groups.

Run `python3 -B -m unittest discover -v` for offline tests in a Git checkout.
