# Proving the UI didn't change

How the React port was checked against the old app (decision [002](../decisions/002-one-to-one-port-proven-by-tests.md)).
The scripts were temporary and are not in the repository. This page describes the method so it can be reused.

## The setup
- **Two copies side by side, on the same data:**
  - the old app (the backend serving `web/`);
  - the new app (`vite preview`, the built React files).

  Both talk to the same backend and database, in test mode (`MOCK_MODE=1`: no paid AI calls; fake images and clips).
- **A browser controlled by a script: Playwright.** It opens a page, clicks, types and takes screenshots,
  exactly the same way on both copies.
- **Real videos without paying:** a static ffmpeg (from the `imageio-ffmpeg` Python package) lets test mode make
  real clips and final videos.

## The four kinds of check
1. **Pixel comparison:** a screenshot of the same screen on both sides, compared pixel by pixel (the `pixelmatch`
   tool). It catches a changed color, a moved button, a missing icon.
2. **Accessibility tree:** the structure a screen reader sees (headings, buttons and their names, fields, labels).
   If it's the same, the content and the controls are the same, even where a few pixels differ for harmless reasons
   (a video frame, text smoothing).
3. **Behaviour flows:** the same sequence of actions on both sides, each with a fresh account: make an actor, a
   place, a brand, a whole ad up to the final video. A snapshot after each step is compared.
4. **HTTP checks:** the same URLs as a visitor, a user and an admin, comparing the status code, the redirect target
   and the headers.

## Two traps we hit
- **Things that move on their own:** playing videos and autoplaying reels change every frame. They were hidden
  during screenshots, or ignored when the accessibility tree was the same.
- **A check that passes even with the bug:** each bug fix was checked on the build **before** the fix too. A check
  that passes on both proves nothing. (Our first "actor names" check passed on both, because the library page
  reloaded the actor list and hid the bug. It was changed to make a *place* instead.)
