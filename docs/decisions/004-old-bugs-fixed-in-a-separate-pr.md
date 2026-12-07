# 004: Keep the old app's bugs during the port, fix them in a separate PR

- **Date:** 2026-12-07
- **Status:** Done (PR #2, brought into `main` by PR #3)

## The problem
While porting, we found bugs in the old app. Fixing them inside the migration would have broken the
"no behaviour change" rule ([002](002-one-to-one-port-proven-by-tests.md)) and the side-by-side comparison.

## What we decided
Port them as they were, write them down, and fix them right after, in their own branch and PR
(`fix/old-app-quirks`). Each fix got a browser check that **fails on the build before the fix and passes after**,
so we know the check really sees the bug.

| Bug | Before | After |
|---|---|---|
| Voice cards on phones | only the record buttons, no number, type or words | the full card |
| Actor names on the timeline | disappeared after making a place, until reload | they stay |
| "Make the video" button | stayed in the top bar on the Product and Video steps | only where the timeline is shown |
| Script hints | "too long", "make them one" and Split changed only after another action | they follow the typing |
| Seconds of a silent shot (found in review) | could show 3 while 8 would be saved | shows what will be saved |

## What we did not choose, and why
Fixing them inside the migration: one PR would then mix "same behaviour" and "new behaviour", and a reviewer
can't tell which is which.

## What it means
**A lesson about stacked PRs:** PR #2 targeted the migration branch. It was merged right after PR #1, so its
commits landed on the migration branch, not on `main`, and PR #3 was needed to bring them in. See
[concepts/git-github-prs.md](../concepts/git-github-prs.md) for the right order.
