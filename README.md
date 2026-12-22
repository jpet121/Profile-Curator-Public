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

## Help

For setup, limitations and tests, see the [user guide](GUIDE.md).
