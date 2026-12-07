# Git, GitHub and pull requests

## Connecting to GitHub with an SSH key
An **SSH key** is a pair of files: a **private** key that stays on your computer, never shared, and a **public**
key you give to GitHub. When you push, your computer proves it holds the private key, with no password.

```bash
ssh-keygen -t ed25519 -C "your-email"     # makes ~/.ssh/id_ed25519 (private) and id_ed25519.pub (public)
cat ~/.ssh/id_ed25519.pub                  # copy this line
# GitHub → Settings → SSH and GPG keys → New SSH key → paste
ssh -T git@github.com                      # "Hi <name>! You've successfully authenticated"
```

The repository's address then starts with `git@github.com:` (this one is `git@github.com:AchrefHemissi/ChouflyAd.git`).

## The `gh` tool
`gh` is GitHub's command-line tool: it opens pull requests, reads their state, and so on. It needs its own login:

```bash
gh auth login --web    # shows a one-time code; open github.com/login/device, enter it, click Authorize
gh auth status         # check
gh auth logout         # remove the access from this computer
```

## Branches and pull requests
- A **branch** is a separate line of work. `main` is what's live; each change gets its own branch
  (`restructure/two-layers`, `fix/old-app-quirks`, `docs/notes`).
- A **pull request (PR)** asks to merge a branch into another, usually `main`. People review the changes, then
  someone clicks **Merge**.
- **One subject per PR:** the migration and the bug fixes were separate PRs, so each could be checked on its own.
- **Commit messages** say what changed and why. Never commit generated or secret files
  (see [decision 007](../decisions/007-small-rules.md)).

## Stacked PRs and merge order (what happened with #1, #2, #3)
A PR can target another PR's branch instead of `main`. This is a **stacked PR**, and it keeps the diff small: PR #2
targeted `restructure/two-layers`, so it showed only the bug fixes.

The trap:
1. PR #1 (`restructure/two-layers` → `main`) was merged.
2. PR #2 still targeted `restructure/two-layers`. GitHub only switches it to `main` on its own **if the merged
   branch is deleted**, and the branch had been kept.
3. PR #2 was merged into `restructure/two-layers`, so its commits never reached `main`.
4. PR #3 (`restructure/two-layers` → `main`) was needed to bring them in.

**The rule:** after merging the bottom PR, either delete its branch (GitHub then switches the next PR to `main`) or
change the next PR's base to `main` yourself ("Edit" next to the PR title) **before** merging it.

## Splitting a PR with a force push (what happened with #5 and #6)
PR #5 (async jobs) had the code **and** the docs. To give the docs their own PR (#6), the branch was rebuilt with
the code only and sent to GitHub with a **force push**: it replaces the branch on GitHub instead of adding to it.

- **`--force-with-lease`**, not `--force`: it refuses to overwrite the branch if GitHub has a commit you haven't
  seen (someone else's push), so nobody's work is erased by accident.
- **Keep a copy first:** `git branch backup/<name> <name>` before rebuilding, deleted once everything is merged.
- **Wait for the PR to show the new commit before merging.** GitHub updates a PR's page in the background after a
  force push, sometimes minutes later. PR #5 was merged while its page still showed the **old** commit, so it merged
  the version with the docs. Nothing was lost (the same docs, then #6 changed nothing), but the split didn't happen.
  Check the commit id at the top of the PR's "Commits" tab. If it stays old, close and reopen the PR to make GitHub
  read the branch again.

## Words to know
| Word | Meaning |
|---|---|
| Commit | a saved set of changes with a message |
| Push / pull | send your commits to GitHub / get others' commits |
| Base / head | the branch a PR merges **into** / the branch it comes **from** |
| Rebase | replay your commits on top of another branch's latest state |
| Fast-forward | updating a branch by moving it ahead, with no merge commit (`git pull --ff-only`) |
| Force push | replace a branch on GitHub with your version instead of adding to it (`--force-with-lease` to do it safely) |
| Cherry-pick | copy one commit onto another branch (it gets a new id, the same changes) |
