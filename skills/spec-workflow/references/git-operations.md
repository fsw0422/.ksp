# Git operations

Use these steps for work chosen by [Spec Workflow](../SKILL.md). The goal: saved work stays recoverable, and only what the user approved in the [guided review](guided-review.md) gets merged.

## Prepare or branch

Read the repository's instructions. Inspect worktrees, branches, HEADs, staged and unstaged edits, untracked files, and saved recovery refs. Check the recorded paths and name collisions. Reuse the correct worktree, and don't force a branch that's checked out elsewhere. A folder name alone doesn't prove which branch is its parent.

**Why:** a branch created on top of a misunderstood state carries that mistake into every later step.

Choose the parent as described in [Where should a worktree go?](../SKILL.md#where-should-a-worktree-go), then verify it against Git and the work record in every affected repository. Create the branch from the parent's current head:

- for a child that builds on unfinished work, the parent branch right after its checkpoint commit
- for a sibling or a new root change, the branch where its result belongs: usually an integration branch such as `001-initial`, or `main` for a new root

Record the parent's worktree path, branch, base SHA, and why the change belongs there. Explain the choice before creating anything.

Name branches as described in [Name the branch and folder](../SKILL.md#name-the-branch-and-folder). Check branch and path lengths before creating them. If a name is too long, choose one shared replacement for every repository.

If commit messages must be corrected later, keep the old tips, verify that the trees are unchanged, and update affected review SHAs. Don't force-push as part of a local correction. Never correct a message that is on `main`: it's the record of its decisions, so a correction goes into a new commit's message.

Check `git config core.commentChar` in each repository. It must be `;`, so that no path removes a line that starts with `#` from a commit message. Set it once where it isn't, as [Write it so that Git keeps it](writing-specs.md#write-it-so-that-git-keeps-it) describes. A repository's worktrees share that setting.

### Save a checkpoint

Include intended new files, renames, deletions, and executable bits. If some edits are staged and others aren't, keep that split visible: commit the staged edits first and the rest second, as two checkpoint commits. A child can inherit unfinished work, but its review doesn't approve that work.

**Why:** uncommitted files don't appear in a new worktree. Without the checkpoint, the child can't see the work it builds on.

> Example: `initial-retained-audio` has two new files and one staged rename, and a codec fix must build on them. Commit all three as `initial-retained-audio: Save draft before codec fix`. The child branches from that commit and sees all of it.

If `main` or an integration branch has uncommitted development edits, keep them and move them into the right child. Don't add a WIP commit to that branch just to make it clean. Keep unrelated user work recoverable on its own.

Git checkpoints don't save external databases, devices, or ignored files. If one of those is needed and can't be recreated, ask the user how to keep it; see [Keep recovery data in Git](#keep-recovery-data-in-git).

### Set up the new worktree

Create the worktree with the [git-worktrees](../../git-worktrees/SKILL.md) script. Pass the parent branch as `--from`, so the script records it as the parent and its `sync` keeps the new branch on that head. Pass the parent's recorded worktree path as `--env-from`, so the `.env` comes from the parent. Record the start commit the script prints as the base, and whether the `.env` was copied or skipped. Only [project setup](project-setup.md) creates a `.code-workspace` file.

Start the branch's own flow map from each map that its parent has, one per platform, as [A change's map](../../flow-tests/SKILL.md#a-changes-map) says. Name its folder after the branch, with any `/` as `-`, as the worktree's folder is:

```sh
python3 -I <flow-tests folder>/scripts/flow_map.py <workspace>/flow-map/001-initial-pause-limit/android --parent <workspace>/flow-map/001-initial/android --tests <workspace>/shop-frontend-001-initial-pause-limit
```

`--tests` names the branch's worktree of the repository that holds the flow tests: the frontend's for a story on a mock, or the e2e repository's for a story without one, such as in a `--from-code` run. The map's table of runs then names the commit of that repository that each run walked, as flow-tests' [Compare two maps](../../flow-tests/SKILL.md#compare-two-maps) describes.

**Why:** each branch's runs then go into its own map, so a run on one branch never replaces or removes another branch's flows.

If the parent has no map yet, the branch draws into a map with no parent for now. Once the parent has one, start the branch's map again in that folder: move the old one to the Trash, start it with `--parent`, and walk every flow into it, as [before the review](#freeze-the-review-inputs) asks anyway. If the parent still has no map at the squash, move the branch's map folder into the parent's place instead of landing it.

### If the actual parent changes

A new parent commit or a priority change doesn't rename anything. A change to the actual parent branch does.

1. Pause writers and save the current state.
2. Rename the branches consistently across the family, including any children, because their names start with the old name. A branch's recorded parent and base follow its rename, but its children still name the old one.
3. Record the new parent with the git-worktrees `parent` command, for the moved branch and for each child whose parent was renamed. Then run `sync`: it rebases the moved branch onto the new parent from its recorded base, so only its own commits move.
4. Move the worktrees with `git worktree move`, and update the paths in the work record and `.code-workspace`.
5. Check the result with `git worktree list --porcelain`.

Record which repositories were updated so a partial rename can resume safely. Reopen affected reviews when their recorded branch or path changes.

> Example: `initial-retained-audio-codec-fix` turns out not to need the audio work. In every repository it becomes `initial-codec-fix`, is rebased onto `initial` using its recorded base, and its folder moves from `backend-initial-retained-audio-codec-fix` to `backend-initial-codec-fix`.

## Freeze the review inputs

Complete the [cleanup pass](../SKILL.md#clean-up-code-before-merging) and the [bug review](bug-review.md) first. Record their scope, results, checks, and input versions. Any edits they led to belong in the snapshot below.

Save the complete child change in a commit, within the user's authorization. Record the exact base and the head to review:

```text
git diff <base> <head>
```

Check `git status` so intended uncommitted or untracked files aren't left out. Then run the [test merges](#test-merge-with-open-branches) on the committed head.

Then walk every flow test on the committed heads, [draw its clips](../../flow-tests/SKILL.md#draw-the-clips-and-sheets), and draw it into the change's own map, with `--all` and `--code` for each checkout that the tests run on, as [A change's map](../../flow-tests/SKILL.md#a-changes-map) says. This is the walk that [lands](#land-the-flow-map) in the parent's map after the squash.

**Why every flow:** the map knows only which flows were walked. A change can alter a flow that it never walked, such as through a shared button or a text.

Draft each repository's squash message, as [Fold the messages at each squash](writing-specs.md#fold-the-messages-at-each-squash) describes. Keep each draft in a file beside the work record, outside every repository, such as `.squash-messages/<change>/backend.md`.

Start the [guided review](guided-review.md) with the brief that [Fill the brief](guided-review.md#fill-the-brief) lists. A checkpoint doesn't approve a merge. If the work is already committed, don't create an empty commit to mark it approved.

**Why:** the review must cover exact commits. Anything uncommitted, or changed afterwards, isn't what the user reviewed.

Before merging, verify that:

- the [review record](guided-review.md#the-review-record) covers the current inputs and destination
- each squash message is the one the user approved, and still says what the change does
- the cleanup result covers the same inputs and merge scope, or records why no code cleanup applies
- the bug review covers the current code, or records why it was skipped
- the parent is clean, and every child below the merging branch is resolved and removed
- every required repository is current, checked, and approved, or verified unaffected
- the test merges cover the current heads of this change and of every branch it was tested against, or were run again
- every flow was walked on the current heads into the change's map, and its report names no flow to walk again
- the map's architecture page and sequence pages, if it has any, name the current heads, and their check passes, as [Rebuild only what changed](spec-from-code.md#rebuild-only-what-changed) says

Unexpected changes to the parent, the child, or the accepted stories need a fresh cleanup assessment of the affected work, and they cancel affected approvals. Update and check the work, then review the changed version. Never put a newer tip under an old approval.

## Test-merge with open branches

Run this on the committed head of the change, in each repository it touches. [Check for conflicts before review](../SKILL.md#check-for-conflicts-before-review) says which branches to test and what to do with a conflict. For each branch:

```text
git merge-tree --write-tree --name-only <change-head> <other-branch>
```

Git does the merge in memory. It writes only Git objects and changes no branch, index, or working tree, so it's safe to run against a paused branch. It needs Git 2.38 or later.

- **Exit code 0:** they merge cleanly, and Git prints only the merged tree ID.
- **Exit code 1:** they conflict. Git prints the tree ID, the conflicting files, and a message for each conflict:

  ```text
  e47a903c70102d49021eb00fbc54d8e6568c68fa
  .env.example

  Auto-merging .env.example
  CONFLICT (content): Merge conflict in .env.example
  ```

- **Any other exit code:** the command failed, for example on a misspelled branch. Fix it and run it again.

When a branch conflicts, test it against the parent alone too:

```text
git merge-tree --write-tree --name-only <parent> <other-branch>
```

If that also conflicts, the conflict isn't caused by this change.

**Why:** a branch that's behind its parent can already conflict with commits merged earlier. Changing this branch wouldn't fix that.

Record the result for each repository in the work record, such as "test merge with 6 open branches: clean", or the branch, the files, and what was done: adjusted, left for that branch's rebase, or a decision asked of the user. For a conflict left for a rebase, add the files to that branch's `Needs rebase` line, so whoever rebases it knows what to expect.

At merge time, run the test merges again if this change, its parent, or a tested branch has moved since. If a new conflict means adjusting the change after approval, the affected chunks go back to review.

## Squash into the immediate parent

A **squash merge** puts the child's approved changes into one new commit on the parent, and keeps the parent's earlier history.

```text
Before:  initial ── P
                    └── initial-storage-fix: a ── b ── c
After:   initial ── P ── S          S holds a + b + c as one commit
```

**Why:** the parent's history gets one reviewed commit per change, and reverting a change takes one step.

Save the child tip under a durable recovery ref in `refs/recovery/`, so it stays reachable after the child is removed. Pause other writers to the branches being merged. In the clean parent worktree, run:

```text
git merge --squash <approved-child-sha>
```

Inspect the staged result, then create **one** commit, with the message that the user approved, from its file:

```text
git commit -F <workspace>/.squash-messages/<change>/<repo>.md
```

Never commit a squash through Git's editor, as [Write it so that Git keeps it](writing-specs.md#write-it-so-that-git-keeps-it) explains. Delete the message's file once the squash is checked.

The commit's only parent must be the parent HEAD recorded before the merge. It must contain the whole approved child change, including changes merged into the child earlier from its own children. Don't fast-forward, and don't copy the child's WIP commits into the parent. If the approved diff is empty, record that no change was needed instead of creating a dummy commit.

For a child based on the exact current parent, check that:

- the resulting tracked files match the reviewed child tree
- the staged change was the approved change, and exactly one new commit was added
- `git log -1 --format=%B` shows the approved message whole, with each `## Decision:` heading
- relevant checks pass on the combined result

Record the parent-before, original-child, and squash-result SHAs, what was checked, and the recovery refs.

### Push the parent

If the parent has a copy on the remote, push it right after the squash, with a plain `git push` in its worktree. The merge approval covers this push. Never force-push a parent. Record the pushed SHA.

**Why:** until the push, the squash exists only on this machine. The git-worktrees `remove` won't delete the child's copy on the remote before then, and children rebased onto the unpushed squash would show it in their own pull requests.

If the push is rejected, the remote parent has commits you don't have yet, such as a teammate's. Run `git pull --rebase` in the parent's worktree, which replays only the unpushed squash on top of them, check the result, and push again. If that rebase conflicts, `git rebase --abort` puts the parent back as it was. Resolve the conflict within accepted decisions, and show the user any part of the approved change that the resolution altered.

If a push to that branch starts a deployment, such as a release pipeline on `main`, ask before pushing: deploying needs its own approval.

### Merge across repositories

Before starting, freeze every ready repository's inputs and the merge order. Merge the backend first by default, then the frontend, so a route is in the parent before the screen that calls it. Record each successful squash and push right away.

Squashing creates new commit IDs. When the approved content is verified unchanged, those expected new IDs don't cancel the remaining approvals in the batch. Unexpected changes to content or inputs do.

A partly finished batch is still incomplete. When resuming, continue from the recorded results without repeating a successful squash.

**Why:** one repository's squash can succeed while the next one fails. Recording each success lets a retry continue instead of repeating it.

If a squash fails, keep what you need in Git before resolving or resetting anything. The recorded parent HEAD and child SHA are enough to run the same squash again. If you've started resolving conflicts, commit the partial resolution, conflict markers included, and keep it as a ref under `refs/recovery/` first. Don't rely on `git merge --abort`: a squash doesn't record a merge in progress, so there is nothing to abort. Review any materially different conflict resolution, and check the result before dependent work continues.

### Land the flow map

Once every repository is squashed, land each of the change's maps in its parent's map, with `--code` for each of the parent's checkouts:

```sh
python3 -I <flow-tests folder>/scripts/flow_map.py <workspace>/flow-map/001-initial-pause-limit/android --land --code <workspace>/shop-frontend-001-initial
```

It puts the change's flows into the parent's map, takes out the flows that the change removed, and draws the parent's page again. A squash keeps the reviewed files, so the walk from [before the review](#freeze-the-review-inputs) counts for the parent too.

If the map has an architecture page or sequence pages, run their check before landing, with `--code` for each of the parent's checkouts. A page that names the reviewed heads passes, because a squash keeps their files. If it fails, correct each page that it names in the change's map, on the parent's checkouts, draw the pages, then land.

If it refuses, it says why, and lands nothing. For example, `Not landed:` and then `Walked on other code than the checkouts hold now: Pause.` means the code changed after that walk. Walk every flow again on the parent's checkouts, into the change's map, then land again.

**Why:** the parent's map then shows the merged code, and every other branch takes it in at its next draw.

## Remove the child, then rebase the survivors

1. Check the squash result in the parent, that its push went through, and that the change's flow maps landed.
2. Remove the completed child with the git-worktrees `remove`, which also deletes its branch here and on the remote.
3. Move the child's map folder, such as `<workspace>/flow-map/001-initial-pause-limit/`, to the Trash.
4. Run the git-worktrees `sync`, which rebases the remaining siblings and their children.
5. Check the results and reopen affected reviews.
6. Choose the next task.

Remove a child only when its approved changes are verified in the parent, all its descendants are resolved and removed, and no unique edits, untracked files, commits, or other needed files are unaccounted for. Keep source and checkpoint history reachable through recorded recovery refs.

A paused, blocked, or merged-but-not-removed child still keeps its parent from merging or being removed. Canceling work, or moving it elsewhere, needs an authorized decision about who owns it and how to recover it. A canceled change's map goes to the Trash without landing, so nothing of it reaches the parent's map. Never remove `main` as part of child removal.

Remove the worktree with the [git-worktrees](../../git-worktrees/SKILL.md) script. It uses `git worktree remove`, which respects dirty state and locks; never force it. Once the parent has all the branch's work, the script also deletes the branch here and its copy on the remote, after saving its tip under `refs/recovery/removed/`. Its check doesn't replace the ones above: prove the approved content is in the parent first. Recovery-only refs aren't active child tasks.

The script stops before removing anything when deleting the child's copy on the remote would lose work or close an open pull request, and says why. Show the user any pull requests it lists. Its `--close-prs` option deletes the copy anyway, and needs the user's OK.

### Rebase recursively, from parent to child

[Keep children on their parent's head](../SKILL.md#keep-children-on-their-parents-head) says when to sync. The git-worktrees [`sync`](../../git-worktrees/SKILL.md#keep-children-on-their-parents-head) command does the rebasing: parents first, at every depth, each branch inside its own worktree, replaying only its own commits from its recorded base. It saves each old tip and base under `refs/recovery/sync/<time>/`, compares each branch's own commits before and after, undoes a rebase that conflicts, and pushes each rebased branch over its copy on the remote, with a lease.

After a sync:

- Record the new heads, and the recovery refs it printed, in the work record.
- Read each rebased branch's summary. "Unchanged" means every one of its own commits has the same diff as before. Look at any commit it calls changed or dropped.
- Check changed stories, contracts, callers, and relevant tests separately, before more work, a review, or a merge on that branch.
- Reopen affected reviews: new heads, new bases, or newly accepted stories make earlier approvals stale.
- Record each branch it left behind as needing a rebase, with its reason.

To resolve a conflict, run the command sync printed, in that branch's worktree. If it can't be resolved within accepted decisions, leave the branch as it was, record it as blocked, and hold dependent merges until it's updated and checked.

Record the pushes sync reports. Beyond the parent's push after a squash, and what `sync` and `remove` push, this workflow doesn't authorize pushing or force-pushing.

## Recovery and verification

Before removing or replacing content, verify that the saved refs or commits can recover it. A successful command alone isn't proof. When bringing in older work, inspect each source and restore only the intended changes, checked against current decisions. Keep the sources until their content is verified elsewhere and their removal is authorized. [Keep recovery data in Git](#keep-recovery-data-in-git) says when the workflow's own recovery data can go.

Stashes may hold older saved work, but they aren't part of the normal worktree flow. Honor an explicit instruction not to create checkpoint commits, and explain any dependent step this prevents.

Use checks that fit the change: focused behavior tests, relevant type, lint, and build checks, then the flow tests of the affected paths while you work, and of every path [before the review](#freeze-the-review-inputs). Report what actually ran. Keep local checks, emulator runs, and what the user tried by hand apart in the report. Testing a child doesn't test all the parent work it inherited, and a clean rebase doesn't prove that the code still matches the stories.

Record evidence when a repository is unaffected instead of creating an empty counterpart commit. Keep source and result SHAs and actual results for each repository through the final release merge and worktree removal.

### Keep recovery data in Git

Recovery points live in Git, and their status lives in the work record. Don't copy files into a separate folder.

- Save old tips, old bases, and failed attempts as refs under `refs/recovery/`. They cost almost nothing, and Git keeps them safe. `sync` and `remove` save their own under `refs/recovery/sync/` and `refs/recovery/removed/`.
- Commit uncommitted edits as checkpoints instead of copying them.
- Record review inputs as commit SHAs in the work record. Nothing else needs to be frozen.
- If something Git can't hold is needed and can't be recreated, such as a local test database, ask the user how to keep it. Never copy credentials, dependency folders such as `node_modules`, build output, or caches; an install or a build brings those back.

**Why:** Git already stores every version of the code compactly. Copies outside Git only grow: one workspace collected 16 GB of saved folders, mostly dependency and build folders that a reinstall would have recreated.

List each change's recovery refs in its work record entry. Delete the refs this workflow, or a `sync` or `remove` it ran, created for a change once all of these hold:

1. Its content is in the integration branch, or in `main`.
2. Checks there have passed.
3. Its worktrees are removed.

Note the deletion in the change's history summary. Ask the user before deleting anything else: refs or files this workflow didn't create, anything not listed in the work record, or anything that belongs to a change that is paused, blocked, or still in review.

More examples: [Recovery data](worked-examples.md#recovery-data).
