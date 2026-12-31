# Profile Curator

Run a local GitHub profile review, compare proposed pins and preview a new profile README.

## What it does

Profile Curator suggests up to six pins and groups related projects into workflows and categories. It flags possible omissions before you publish.

Use it when choosing which public repositories to feature on GitHub. Replacing a profile README can remove useful links and personal notes.

## Quick start

You need Python 3.10 or newer, internet access and a browser. Extract the whole project. Keep the launchers beside `curator.py`, `editorial.py`, `grouping.py` and `copy.json`.

- **Windows** - Double-click `Start.cmd`. If needed, [install Python](https://www.python.org/downloads/windows/) and enable the launcher or add Python to PATH.
- **Linux** - Choose **Run in Terminal** for `Start.sh` or run `sh Start.sh`.
- **macOS** - Run `sh Start.command` from Terminal.

1. Enter your GitHub username or `@username` at the prompt. Press Enter without a name to cancel.
2. Keep the terminal open until you finish. Wait for the review to open in your browser. If needed, open the local URL printed in the terminal.
3. Check **Pin changes**, scores and descriptions against the repositories. Open **Review possible omissions** and **Compare changes**. The draft replaces the entire profile README.

## Check the result

Use **Open original** and **Open draft** to compare the two versions. Keep your original if the draft is empty or incomplete. Select **End review** or press Ctrl+C when finished.

## Limitations

The scan reads public GitHub data. Nothing is published. Launchers save no review folder. Your browser may keep history. Closing a tab leaves the preview running until 15 idle minutes pass.

## Requirements and troubleshooting

If GitHub limits requests, try again later. Without a matching public profile repository, the review starts from an empty original. An existing profile repository needs a readable, nonempty README.

<a id="command-line-and-saved-reviews"></a>
<details>
<summary>Command line and saved reviews</summary>

Run these commands in the project folder. On Windows, use `python` instead of `python3`.

- `python3 -B curator.py --open` prompts for a username and opens a temporary preview.
- `python3 -B curator.py --username NAME --open` skips the prompt. A positional username also works.
- `python3 -B curator.py --output Reviews` saves five files in a new `Reviews/review-…` folder.
- Omit both `--open` and `--output` to print HTML and exit.

Open `review.html` and compare `original.md` with `README.md` using `changes.diff`.
Inspect the scores, grouping, draft sections and changes in `scores.json`. Publish manually after checking the pins and README together.

</details>

<a id="review-wording-and-omissions"></a>
<details>
<summary>Review wording and omissions</summary>

Check removed links, changed labels, replaced headings and unmatched text. **Compare changes** shows the full diff.
Profile Curator matches standard Markdown repository links. Check complex HTML, tables and heavily formatted text manually.

Local overrides take priority over substantive profile descriptions, followed by repository metadata.
The draft keeps custom labels and checks repository titles. A unique shorter label can drop a trailing Public suffix.
Links still use the complete repository name.

The draft keeps a short plain-text opening when possible. Otherwise, it summarizes detected workflows and subjects.
Introductions can carry over when section membership and order match. Check generated wording before publishing.

</details>

<a id="customize-descriptions-and-order"></a>
<details>
<summary>Customize descriptions and order</summary>

Keep local edits and saved reviews private. Do not commit personalized configuration.
In `copy.json`, use exact repository names as keys and quoted descriptions as values. The distributed file contains `{}`.
Save your own file under `~/.local/share/profile-curator/accounts/<lowercase-username>/`.
Scans read overrides only from the selected account's directory. Move existing
customizations out of the checkout before upgrading.
Start with an action, state the result and include a natural search phrase within 160 characters.
Use short sentences and avoid em dashes.

For manual ordering, save a JSON array of repository names in `workflow.json` in the same account directory.
Priority pins keep their places. Manual ordering takes precedence over inferred workflows.

</details>

<a id="interpret-scores"></a>
<details>
<summary>Interpret scores</summary>

Scores measure documented signals, each counted once. A test command earns credit even when tests fail. Verify claims separately.

- Engineering — Test commands or results 10, verification 10, language 5.
- AI relevance — AI focus 15, related README terms 10.
- Business — Audience 10, problem 10, control or efficiency 5.
- Recruiter — Summary 10, example or setup 10, topics 5.

The six highest eligible scores of 60 or more get priority. Ties go by repository name.
Candidates need a description and a nonempty README. Other eligible projects can fill unused slots.

</details>

<a id="how-grouping-works"></a>
<details>
<summary>How grouping works</summary>

Descriptions and topics suggest workflows when at least two stages match.
Patterns cover requirements, code quality, publishing, data pipelines, machine learning and software delivery.
Check the evidence in the review or the `grouping` field of `scores.json`. Suggested order does not guarantee tool compatibility.

Numbered workflows can include pinned projects. Independent collections use bullets. Each project appears at most once in the draft.
A shared phrase or a subject confirmed by topics and descriptions can form a category.
A multiword topic alone requires three projects scoring at least 40 each.
Unmatched entries use descriptive topics where possible, with More Projects as a fallback.
A lone independent project without an introduction can appear below the main groups.

Run `python3 -B -m unittest discover -v` for offline tests in a Git checkout.

</details>

## Optional local account

Save one public GitHub username in `~/.local/share/profile-curator/account.txt`
under your home folder (on Windows, start at `%USERPROFILE%`). Launching
without a username uses this setting. A command-line username overrides it.
Remove the file to restore the prompt. Never put credentials in this file.

For custom sections, add `groups.json` next to the account's `workflow.json`.
For example, `{"workflow":"Build order","categories":[{"title":"Maps","any":["atlas","map"],"minimum":2}]}`.
Each category can also require every term in an `all` list and a minimum `score`.
Rules apply in order to available projects after priority pins and manual steps.
