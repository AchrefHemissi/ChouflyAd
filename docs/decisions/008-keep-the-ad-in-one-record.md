# 008: Keep each ad in one record (don't split it into scenes)

- **Date:** 2026-12-07
- **Status:** Agreed

## The problem
Each ad is one record: the `state` JSON column of the `projects` table holds the script, the actor, every scene's
picture and clip. A job that saves its result takes the ad's key (`projects.edit`), so jobs on the same ad save one
after the other (see [limits-locks-and-cpu.md](../concepts/limits-locks-and-cpu.md#2-the-ads-lock-never-wait-for-a-provider-inside-projectsedit)).
The question: when all the scenes are made at once, does that line slow the generation down, and should the ad be
split into separate parts (one row per scene) so jobs don't wait for each other?

## What we decided
Keep one record per ad, because the line is far too short to matter. Measured on an ad with 12 scenes:

| | Time |
|---|---|
| one save (take the key, write, give it back) | 0.7 ms (SQLite, on a laptop) |
| 12 scenes finishing at the same instant, all saving | 12 ms in total, nothing lost |
| fal making one scene's picture or clip | 30–90 s |

The jobs wait for fal **together** and never hold the key while waiting (a test checks it). They line up only for
the last millisecond, to write their result. On PostgreSQL a save takes a few ms: still nothing next to fal.

What really limits "make all scenes":
1. how many requests fal accepts at once (`JOB_LIMITS`, set it to the account's real limit);
2. the first scene goes first on purpose: the others copy its place and clothes (a product rule);
3. inside a scene, the reference photos are uploaded and the result pictures downloaded one after another (a few
   seconds; can be done at the same time later).

## What we did not choose, and why
- **One row per scene and per line:** it would save about 12 ms out of 90 s. It needs a database migration of every
  ad, changes to almost every place that reads an ad and to the API, and multi-row locks for the changes that touch
  several scenes at once (a new first picture is copied to the talking scenes that share it). That's a lot of risk
  for no visible gain.

## What it means
Look at this again if one of these becomes true:
- the logs show jobs waiting for an ad's key for more than a few milliseconds;
- an ad grows very large (hundreds of scenes);
- several people edit the same ad at the same time.
