# Profile Curator

Review a proposed GitHub profile README and up to six repository pins side by side. Nothing is published. You need Python 3.10+, internet access and a browser. No token or extra packages are required.

## Start

Run `python3 curator.py --open` in this folder and enter your GitHub username. On Windows use `python` or double-click Start.cmd. Keep the terminal open while reviewing.

To save a review, run `python3 curator.py octocat --open --output reviews` with your own username. Each run creates a folder containing the review, original README, draft, diff and scores. Without --output the preview is temporary.

## Review before publishing

The draft replaces the entire README. Keep your introduction, badges and any links you still want. Without a public repository matching your username, the comparison starts from an empty page.

Scores reflect documentation, engineering, audience and project summaries. They are estimates. Shared topics group projects first. Remaining active projects with descriptions and readable READMEs can become pins. Proposed pins stay out of the draft to avoid repetition. If all projects are pinned, the draft links to your repositories.

Check pins on GitHub yourself. Rate limits or missing READMEs can affect rankings. Optionally edit copy.json to override summaries by repository name, for example `{"example": "Explore weather data."}`. Keep local changes and saved reviews private.

Run `python3 -B -m unittest discover -v` for offline tests.
