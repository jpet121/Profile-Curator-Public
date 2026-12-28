# Profile Curator

Review a proposed GitHub profile README and up to six repository pins together to catch missing links before publishing.

**Who it helps**

Developers organizing their public GitHub projects.

## Why it matters

Rewriting a profile can bury projects or repeat the same links in the README and pins.

Compare your original and draft side by side with the proposed pin changes and scoring evidence.

## Quick start

Python 3.10 or later, internet access and a desktop browser. On Windows, use `python` instead of `python3`.

1. Run `python3 curator.py --open` from this folder.
2. Enter your GitHub username.
3. Open the draft and compare it with the original before deciding what to keep.

**Expected result**

A local review shows project scores, proposed pins and a README diff.

## Limits

Nothing is published. Missing READMEs and GitHub rate limits can affect scores.

## Save a review

The browser preview is temporary. Keep the terminal open during your review. On Windows you can also double-click `Start.cmd`.

To save a review, run `python3 curator.py octocat --open --output reviews` with your own username. Each run creates a folder containing the review, original README, draft, diff and scores. Without --output the preview is temporary.

## Review before publishing

The draft replaces the entire README. Keep your introduction, badges and any links you still want. Without a public repository matching your username, the comparison starts from an empty page.

Scores reflect engineering, AI relevance, business value and recruiter information. They are estimates. Profile Curator groups matching workflow, Codex and domain projects before shared topics. Remaining active projects with descriptions and readable READMEs can become pins. Proposed pins stay out of the draft to avoid repetition. If all projects are pinned, the draft links to your repositories.

Check pins on GitHub yourself. Rate limits or missing READMEs can affect rankings. Optionally create a local `copy.json` beside `curator.py` to override summaries by repository name, for example `{"example": "Explore weather data."}`. Keep local changes and saved reviews private.

## Check the scores

Verify claims separately. Scores estimate public evidence. Missing details can lower scores.

- Engineering. Tests 10, verification 10, language 5.
- AI relevance. Artificial intelligence focus 15, related README terms 10.
- Business. Audience 10, problem 10, control or efficiency 5.
- Recruiter. Summary 10, example or setup 10, topics 5.

The curator groups workflow projects first, then Codex tools.
Other sections need two projects in one domain or three sharing a multiword topic.
Only projects scoring at least 40 qualify for these additional sections.
Pin up to six remaining projects with descriptions and README files.
Break ties by name. Find archives, forks and overflow under More projects.

In a Git clone, run `python3 -B -m unittest -v` for offline tests.
