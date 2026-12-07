# 002: Port the frontend one-to-one, and prove nothing changed

- **Date:** 2026-12-06
- **Status:** Done

## The problem
A rewrite of 2,000+ lines of UI code can break things nobody notices for weeks: a button that lost its style, a
message that no longer shows, a field that keeps an old value. The rule for the migration was: **only the
architecture changes; no UI, UX, text, URL or logic change.**

## What we decided
- **A one-to-one port:** same HTML structure and CSS classes, same texts, same URLs (including `#settings`, not
  `#/settings`), same behaviour, even the odd parts of the old code.
- **Proof by comparison, not by eye:** the old app and the new app ran side by side on the same data, and scripts
  compared them:
  - **Screenshots, pixel by pixel**, for every screen: French, English and Arabic, desktop and phone.
  - **Accessibility trees:** the structure a screen reader sees (buttons, labels, headings). The same tree means
    the same content and controls, even where pixels differ for harmless reasons.
  - **Behaviour flows:** the same clicks on both sides with fresh accounts (make an actor, a place, a brand, a whole
    ad up to the final video), compared step by step.
  - **HTTP checks:** the same URLs as a visitor, a user and an admin, with the same status, redirect and headers.
  - **The usual tests:** 159 backend tests (pytest) and the frontend tests (vitest).
- **The old app's quirks were kept**, on purpose, and fixed afterwards in their own PR
  (see [004](004-old-bugs-fixed-in-a-separate-pr.md)).

## Results
| Check | Result |
|---|---|
| Screens, pixel-identical | 183 / 196 |
| Screens, same accessibility tree | 196 / 196 (the 13 pixel differences were inside a playing video tile or text smoothing) |
| Library and home flows | every checkpoint the same (except the new ad's id, which contains its creation time) |
| Full ad flow through the Docker stack | 35 / 35 steps, no page errors |
| Status, redirect and headers (15 URLs × visitor, user, admin) | identical |

## What we did not choose, and why
- **Checking by hand:** too slow, and people stop seeing small differences after a few screens.
- **Fixing bugs during the port:** a fix changes behaviour, so the comparison would show "different" and we could
  not tell a fix from a mistake.

## What it means
How the comparison works is explained in
[concepts/visual-comparison-testing.md](../concepts/visual-comparison-testing.md). The same method can check any
future refactor that should not change what users see.
