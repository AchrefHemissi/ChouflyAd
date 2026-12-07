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

## Words to know
| Word | Meaning |
|---|---|
| Commit | a saved set of changes with a message |
| Push / pull | send your commits to GitHub / get others' commits |
| Base / head | the branch a PR merges **into** / the branch it comes **from** |
| Rebase | replay your commits on top of another branch's latest state |
| Fast-forward | updating a branch by moving it ahead, with no merge commit (`git pull --ff-only`) |
