# Worked examples

This file explains Spec Workflow's rules in more detail, with several examples for each one. [SKILL.md](../SKILL.md) states the rules; read the matching section here when a rule's meaning, or how it applies to an unusual case, isn't clear.

The examples use a made-up language-class app. Its repositories are `frontend` and `backend`, and its integration branch is `initial`. A **Class** is one speaking lesson, a **Pause** stops a Class for a while, and the app saves each Class's audio.

## Choosing the mode

The mode answers one question: does anything released depend on the old behavior? If something does, a change has to keep the old behavior working while it moves to the new one; that's live mode. If nothing does, the change can simply replace the old behavior; that's `--breaking`. Guessing wrong in the `--breaking` direction can break real users, so the mode always comes from the user, and the default is live.

```mermaid
flowchart TD
    Flag{Does the request say --breaking?} -->|Yes| Breaking[Use --breaking]
    Flag -->|No| Default{Does a standing user or project instruction set a default?}
    Default -->|Yes| UseDefault[Use that default]
    Default -->|No| Live[Use live]
```

**Example: the project sets a default.** The workspace `AGENTS.md` says "use Spec Workflow with `--breaking` by default". The user asks, "add a retention period to Class", without a flag. The mode is `--breaking`, and the work record says where it came from: `Mode: --breaking, from the project default`. The new rule is agreed in plain words and becomes the title of a backend test, the code adds the field, and no migration is written for old Classes.

**Example: no default.** In another project with no default, the user asks to rename the API field `duration` to `lengthSeconds`. The mode is live, so released clients that still send or read `duration` must keep working. The change adds `lengthSeconds`, keeps `duration` as a deprecated alias, and the contract records when the alias will be removed.

**Example: a child keeps its family's mode.** While building the `--breaking` audio feature, the agent finds that the storage layer needs a fix and gives it its own branch. The fix stays `--breaking`. If it switched to live, it would start writing migrations for data shapes that the parent feature is replacing anyway.

**Example: old test data.** The audio feature changes how Pause data is saved. The test phone still has Classes saved in the old shape, and they can no longer resume. Under `--breaking` there is no migration, but the agent may not delete those records on its own either. So the change says what happens to them, for example "old paused Classes show as ended", or the agent asks, "Reset the local test database? This deletes 3 test Classes," and waits for a yes.

**Example: going live.** The app ships. The user tags each repository `release-1` and changes the default in the workspace `AGENTS.md` to live. A month later, a change wants to rename a field that `release-1` defines. Live mode applies now: the old name keeps working until a planned removal, because the released app still uses it.

## Deciding where a change starts

A decision is any choice about what the product does, what an API promises, or what a shared word means. Code shouldn't make those choices on its own, because whatever the code does first tends to become the rule without anyone deciding it. What a user sees is decided on the mock, and what another system sees is decided in the contract. Everything else, such as how the code is organized inside, is code-only work.

| Request | What happens | Why |
| --- | --- | --- |
| "The Pause button stays enabled after the third Pause" | A code-only fix. `PAUSE-002` already says the button can't be tapped then | The decision exists; the code just doesn't follow it |
| "Show remaining Pauses on Home" | The mock first: Home gets it, with a new ID and a description, and the user accepts the map. Then it's built in both repositories | It's new behavior the user will see |
| "Let schools list their learners' Classes through the API" | The contract first: the operation is drafted, with an example of each answer | The callers will see only the contract |
| "Rename `ClassRepo` to `ClassRepository`" | Code-only | It aligns the code with the word that the stories already use |
| "Call a Class a Lesson from now on" | Decided with the user first. Then the words on the screens, their descriptions, and the code change together | Every screen, API, and table uses that word |
| "Delete `formatLegacyPause()`, nothing uses it" | Code-only, after checking for dynamic uses | Removing unused internals changes nothing users see |

**Example: a story is unclear.** `PAUSE-001` says "A Class allows a few Pauses", and the code allows three. The agent doesn't pick a number. It shows the code that enforces three, names the step, and asks:

> `PAUSE-001` doesn't say how many Pauses a Class allows. The code allows three (`PauseService.ts`, line 41). Option A: write "A Class allows three Pauses" into `PAUSE-001`. Option B: choose a different number and change the code. Which do you want?

Code that depends on the answer waits. Unrelated work, such as a cleanup in another branch, can continue.

**Example: where the reason goes.** Every reason goes into a squash commit's message. Clearing a request timer once headers arrive affects one function, so a few lines are enough:

```text
initial-request-timeout: Clear the timer when headers arrive

A slow response body was being cut off by the request timer even though
the server had already answered. The timer now only covers the wait for headers.
```

Keeping recorded Class audio for later replay affects recording, recovery, history, and storage, and it's expensive to undo. So its squash message carries a decision record:

```text
initial-retained-audio: Keep recorded Class audio for replay

Reopening a Class now plays its recording, and deleting an account
deletes its recordings.

## Decision: keep a Class's audio until the learner deletes the Class

**Why:** learners asked to hear a Class again. Until now, the audio
was deleted when the Class ended.

**What it costs:** storage grows by about 15 MB for each 30-minute
Class, and deleting an account must now delete its audio too.

**Rejected:**

- Keep it for 30 days: a learner can't tell which Classes they'll
  want later.
```

**Example: a decision that changed on the way.** The branch's first commit said "keep the audio for 30 days". A later commit changed that to "until the learner deletes the Class". At the squash, the agent folds both messages into one record of what holds now, and shows it with the merge review. Nothing in it says that the decision was ever another one. The user corrects one sentence, and approves it with the merge.

**Example: one choice, two repositories.** Keeping the audio changes the backend and the Player. Both squashes of `initial-retained-audio` carry the record, with the same title and the same reasons. The backend's message says that the audio is no longer deleted when a Class ends. The frontend's says that the Player now offers a replay. Both subjects start with `initial-retained-audio:`, so the two commits are easy to pair.

**Example: the first release.** `initial` holds the squashes of 35 children. Its squash into `main` is one commit. Its message has each decision that still holds, once, in its latest state. It has no list of the 35 changes, and nothing about a decision that a later child replaced.

**Example: finding a decision later.** A year on, someone asks why audio is never deleted. `git log --grep='^## Decision' --format='%h %ad %s' --date=short` lists the commits that decided something, and `git log -1 --format=%B a1b2c3d` shows that one's record. In a chat, "show the record of `a1b2c3d`" gives the same text with its headings drawn.

**Example: a decision is replaced.** Next spring, a change deletes audio after a year, because storage got expensive. The old message on `main` stays as it is. The new squash's record says `Replaces "keep a Class's audio until the learner deletes the Class" (a1b2c3d)`, and why.

**Example: a heading that Git removed.** The agent amended a message in Git's editor, and the `## Decision` line was gone. It writes the message into a file again, commits with `git commit --amend -F`, checks `core.commentChar`, and reads the result back with `git log -1 --format=%B`.

## Sketching on a mock

A mock is the cheapest thing a user can walk. Its screens are plain, its data is made up, and a flow test walks every path through it, so the flow map shows the whole story.

**Example: an edge case that a real product can't show on demand.** A sign-in link stops working after 15 minutes. On the mock, the scenario "the link has expired" answers at once, so a flow test walks to "This link has expired", `VERIFY-004`, and the map shows that screen. A backend test with a made-up clock proves the 15 minutes, and names the same ID.

**Example: a description in plain words.** The first draft says "On a 409, the Pause button is disabled". The user wouldn't know what a 409 is, and "disabled" says how the button is built. It becomes: "After the third Pause, the Pause button can't be tapped, and the screen says "No Pauses left"."

**Example: the user changes the journey on the map.** The map shows the Player's failed state with **Try again**. The user says, "after a second failure, offer to go back to History instead." The agent adds the scenario "the audio fails twice", a step `AUDIO-004` with its description, and a third flow test, and draws the map again. The user accepts that map.

**Example: what was chosen without being asked.** With the map, the agent says: "Chosen without being asked: Try again starts the loading from the beginning. Open: should History show a Class whose audio never loaded?" The user answers the open question before accepting, and the answer becomes a step.

**Example: no look yet.** The user asks why the screens are plain text and plain buttons. The agent explains that the journey is decided first, and offers the look as the next step once the stories are accepted. The flow tests find **Try again** by its words, so they'll pass unchanged when it gets its colour.

## The two sides and the contract

One agent works in both repositories, and the two sides meet at the contract.

**Example: what each screen needs.** After the stories for reopening a Class are accepted, the agent lists what the screens ask of their interface: "load a Class's audio: it sends the Class's ID, and gets the audio's address, or a failure that the learner can try again". It writes that into the contract as one operation with two answers, and the fake's two scenarios are checked against it.

**Example: one change in two repositories.** The agent creates `frontend-initial-class-recovery` and `backend-initial-class-recovery` with the git-worktrees skill. It writes the contract and builds the backend, then calls the backend where the fake stood. While building, a question comes up: "should a Class that was never saved count as failed, or as empty?" The agent asks the user, and the code that depends on the answer waits.

**Example: a shape must change.** While building the backend, the agent finds that the audio comes in several parts, not at one address. It doesn't change the route alone. The contract changes first, and the fake's answers follow it. The Player's story stays as it was, because the learner sees no difference.

**Example: a change in one repository.** A slow query gets an index. Only the backend changes, in `backend-initial-history-index`. The work record says "Unaffected: frontend: no screen and no shape changes".

## Testing the backend

Each service is tested alone, and each adapter alone. Nothing tests them all together.

**Example: a service alone.** `PAUSE-003` says the fourth Pause is refused. The test builds `PauseService` with `InMemoryClassRepository`, pauses three times, and expects the fourth to be refused. It needs no database, and it runs in milliseconds.

**Example: an adapter alone.** `SqlClassRepository` is tested against the local database that the test's own container starts: a saved Class reads back the same, and of two saves of one Class, the newer stays. No service is involved.

**Example: a third party's adapter.** A Pause's recap comes from an AI model. The adapter has no test. `PauseRecapService` chooses what goes into the recap, and a test proves that with a stub model. If the adapter grew a rule, such as "leave out the last unfinished sentence", that rule would move into the service.

**Example: no test of the whole backend.** Someone proposes a test that starts the server with its real store and calls `POST /classes/{id}/pause`. It isn't written. The controller's test proves the route's shapes against the contract, the service's test proves the rule, and the adapter's test proves the saving.

**Example: a speed target.** The contract says `listClasses` answers in 300 ms at P95. No load test is written. The operation reports its time, and the number is read from the product's dashboard while the release goes out to a tenth of the learners first.

## The e2e repository

The e2e repository starts the real product on this machine, with every service, so the user can try it by hand. For a `--from-code` run, its flow tests walk the real product.

**Example: trying a change on a phone.** Before the merge review of the call feature, the agent offers a local run. The user says yes, and connects their phone. `./run.sh setup 001-initial-call-feature` starts the local stand-ins and the backend, and puts the app on the phone. The user makes a call and finds that the ring is too quiet. That goes back into the change.

**Example: no phone connected.** The start script finds no device. For a try by hand, it doesn't start an emulator instead. It says that no device is connected, and how to connect one.

**Example: the scripts' own tests.** A change adds a queue to the local stand-ins. A test checks that the setup script asks for the queue, with the real start replaced by a stub. Running those tests starts nothing.

**Example: many services at once.** A shop has a web app, an admin app, and three backend services. `./run.sh setup checkout` starts the stand-ins, then the three services in the order they need each other, then both apps, each from the change's worktree where it has one.

## An API's spec, as text

An API that other systems call has no screen, so its spec is text in the backend repository: the contract, and a step for each thing a caller can meet.

**Example: one call, three ways it can go.** "List a school's Classes" has three route tests. Each records the call, `GET /schools/{id}/classes`, and then its answer, as text. The flow map shows the call once, with an arrow to each answer: `SCHOOL-001` with two Classes, `SCHOOL-002` for a school that doesn't exist, and `SCHOOL-003` for another school's key.

**Example: a description for a developer.** "Returns 404" says how the answer is built, and not what it means. The description becomes: "A caller that asks for a school that doesn't exist is told that there's no such school." The box under it shows the real answer, `404` with its body.

**Example: a rule that no answer shows.** A school never gets another school's learners. No single answer can show that, so it's `SCHOOL-004`, the title of a service test.

## Understanding existing code

`--from-code` rebuilds what this workflow would have left behind, and draws the calls behind each flow.

**Example: the first run.** The user asks for `--from-code the Class screens`. The agent maps the scope, walks "Start a Class" on the emulator, and opens the flow map with plain step names. One story at a time, each step gets its ID and its description, the agent reads each step's calls from the code, and the map draws them under the screens. Then each finding is decided, and the user accepts the story.

**Example: a sandbox in production.** The user asks for `--from-code the checkout` of a shop that is live. Before any walk, the agent lists what a walk could touch: the card payment, the order emails, the stock count, and the fraud check. The user gets a dummy card from the bank, and names an inbox and a test product. The fraud check has no fix, so the agent marks the declined-card paths and asks. The user sends them to staging.

**Example: falling back.** In staging, the payment stand-in declines one card number, so "Card declined" is walked there, and the run makes its own customer and order on the way. "The provider timed out" has no switch in staging. The e2e repository starts the shop on this machine, with a stub for that one call, and the path is walked there. "A refund after 30 days" can't be brought up anywhere, so it's read from the code, and the table says why.

**Example: two environments disagree.** In staging, the Pay screen offers "Pay later". In production, it doesn't. The run doesn't pick one. It shows both pictures as a question, and the user says that the flag isn't live yet.

**Example: no production yet.** A product before its launch has only a staging environment. The run walks there, makes the data it needs on the way, and designs no sandbox.

**Example: a product with a suite of its own.** A web app's repository holds 40 browser tests, 3 of them about Pause. The run writes its 9 Pause flow tests in the e2e repository, from the code and the walks, and takes only the test account from the suite's framework. It reads the 3 tests afterwards. Two are covered by a step. The third checks that a paused Class stays paused after a restart, which the run didn't show, so the run walks that as a tenth flow. None of the 3 tests changes.

**Example: a test that is out of date.** The suite's "refuses a fourth Pause" has been skipped for a year, and the walk showed 5 pauses. The run copies nothing from it. The row joins the finding that the Player still says "3 pauses left", and the user decides which one is right.

**Example: reading a flow's calls.** The user picks "Reopen a Class: the audio loads". Under the map, the calls light up from the Player's screen, through `loadAudio` and `GET /classes/{id}/audio`, to `AudioService.load` and the audio store. A click on the name of the loading screen leaves only that step's parts lit.

**Example: a call nobody could read.** The Player hands the audio to a native module, and the agent can't follow the call into it. The chain ends at the module's name, and the story's list of parts that nobody read names it.

**Example: only what changed.** In the worktree of `001-initial-call-feature`, two files differ from the parent. Two of the map's 14 flows pass through one of them, and the other file is new. The run walks those two flows again, writes flows for the new code, and says that twelve flows stayed as they were.

**Example: a reason from the history.** A Class allows five Pauses. The commit that set the number says "raise the Pause limit from 3 to 5 for long Classes". The run quotes that, with the commit. For the 24-hour limit of a paused Class, the history says nothing, so the run names the reason as unknown.

**Example: no page is written.** The user asks for an overview of the backend's layers. The agent writes no page into a repository. It draws the calls of the flows in question, and says in the chat where they differ from the hexagonal structure.

## Choosing a parent

A child branch starts from its parent's unfinished work, and it can only reach the integration branch after its parent does. So the question is never "which worktree did I use last?" It's "what does this work need, and where should its result land?"

**Example: the same change.** While building `initial-retained-audio`, the user asks to rename a button label in the same feature. That's a small revision of the same change, so it happens in the existing worktree.

**Example: a child.** The codec used by the new audio code needs a fix, and the fix changes that new code. The fix can't exist without the unfinished audio work, so it becomes a child, built on a checkpoint:

```text
initial
└── initial-retained-audio                 paused at a checkpoint
    └── initial-retained-audio-codec-fix   builds on the checkpoint
```

**Example: a sibling.** The audio work needs a storage fix, but the fix doesn't touch any audio code. As a child, it would have to wait for the whole audio feature. As a sibling, it can merge into `initial` as soon as it's reviewed, and the audio work then rebases onto it:

```text
initial
├── initial-retained-audio   paused, waits for the fix
└── initial-storage-fix      merges first; audio then rebases onto initial
```

**Example: a shared prerequisite.** Both the audio work and the history work need a new storage API. Neither should own it, because whichever owned it would hold the other back. It becomes a sibling of both, branched from `initial`, and both rebase onto `initial` after it merges.

**Example: the re-check before review.** The codec fix was created as a child, but by the time it's done, it only changes a shared helper and nothing in the audio code. Before review, the agent asks the question again and moves the branch: it renames it to `initial-codec-fix` in every repository, rebases it onto `initial` using its recorded base, and moves its folders. The fix can now merge without waiting for the audio work.

## Planning chunks

A chunk is one behavior or decision that the user can understand and judge on its own. The chunk map lists the chunks in build order before building starts. That way the user knows the plan, the riskiest part is built first, and the review later follows a map the user has already seen.

**Example: a chunk map.** For Class recovery, partway through building:

```text
✓ Save audio during a Class          REC-010, REC-011   backend
▶ Restore saved audio on reopen      REC-012            backend, frontend
○ Offer a retry when loading fails   REC-013            frontend
```

`✓` is built, `▶` is being built, and `○` is planned. Saving audio is the riskiest chunk, because the saved format is hard to change later.

**Example: splitting a chunk off.** The team isn't sure about the saved format yet. Instead of building restore and retry on a format that might change, the agent makes "save audio" its own child branch. It's reviewed and merged first, and the rest builds on a settled format.

**Example: the plan changes.** While building, "offer a retry" turns out to need a backend endpoint too. The agent updates the map so the retry chunk lists `backend, frontend`. When the review starts, it says, "The map changed in one place: retry also needed a backend endpoint, because the frontend can't restart a load on its own."

## Handling interruptions

Interruptions are normal. The rule is to keep everything recoverable, and to handle the new request without mixing it into unrelated work.

**Example: a question during review.** The review is at chunk 2 when the user asks, "what's the status of the audio work?" The agent answers from the work record and Git, for example, "The storage fix is merged, and audio is in review at 'Restore audio'. Nothing is blocked." Then it returns to chunk 2 without changing anything.

**Example: an unrelated change.** While audio is being built, the user decides that Review exercises should allow two retries instead of one. That has nothing to do with audio, so it doesn't go into the audio branch. It starts its own family from the accepted `initial`, for example `initial-review-retries`.

**Example: a prerequisite.** See [Choosing a parent](#choosing-a-parent). Whether it becomes a child or a sibling depends on whether it needs the current unfinished work.

## The cleanup pass

The cleanup pass runs before the guided review, so the review sees the final code. It may only make the code easier to read and change; it never changes what the code does.

**Example: nothing to clean.** The change only edits a README. The agent records "no code cleanup applies: docs-only change" in the work record and moves on. It doesn't create an empty commit.

**Example: a helper left behind.** The change replaced every use of `saveTmp()` with the new audio store, so `saveTmp()` is now unused. The agent checks for dynamic uses, such as configuration, reflection, and dependency injection, finds none, removes the helper, and reruns the tests. In the review, the removal appears inside the chunk that stopped using it, so the user sees both together.

**Example: a bug found during cleanup.** While tidying `restoreClass()`, the agent notices that the last saved chunk is never loaded. Fixing that changes behavior, so it isn't cleanup. The agent reports it, fixes it as part of the implementation with a new test in the restore chunk, and then finishes the cleanup pass.

## Bug review

The bug review runs once on the whole change, after the cleanup pass and before the guided review. It's the one step that hunts for bugs, because the cleanup pass may not change behavior.

**Example: a confirmed bug.** The bug review confirms that `resumeClass()` releases the device lock before the save finishes, so a second phone can open the same Class. The agent fixes it, adds a test that resumes from two devices, reruns the affected tests, and checks the fix's lines in the cleanup pass. In the guided review, the resume chunk shows the fix: "Bug review: confirmed and fixed in `4f2c1a9`."

**Example: the same code breaks twice.** The bug review confirms that two quick saves can overwrite each other in `saveChunk()`. The agent adds a lock and a test, then re-reviews only `saveChunk.ts`, once. The re-review finds a new case: a save retried after a timeout can still land after a newer one. That's the same code breaking again, so the agent doesn't add a second patch. It asks: "Locks keep missing write orders here. Should I give each chunk a revision number, so the store rejects stale writes? Or keep the lock, and you judge the retry case in the save chunk?" Without this stop, each patch can expose one more rare order, and the fix and review loop goes on round after round.

**Example: a saved level of `max`.** The user once typed `/code-review max` for another project, and the tool remembers that level. Spec Workflow asks for the level first and passes the user's pick, `high` by default, so this change's review doesn't quietly run at `max`. If the user answers "low, it's a one-line fix", the agent passes `low` for this change only.

**Example: a plausible issue.** The bug review says `retryUpload()` might send the same chunk twice when the first reply arrives after the 10-second limit, and marks it plausible. The agent doesn't touch the code. Once the user understands the retry chunk, its first suggestion explains the upload and its timeout, tells how a slow server leads to a double upload, and shows the proposed diff: send the chunk ID, so the server ignores a duplicate. The user says "yes". After the chunk's last suggestion, the agent makes the edit and re-reviews `retryUpload.ts` once. Had the user said "leave it", the record would note that they kept the current code.

**Example: a docs-only change.** `initial-repo-guides` only removes guide files and adds README sections. There's no code to check, so the agent records "Bug review: skipped, docs only". The checks in [Before merging](writing-specs.md#before-merging) still run.

**Example: a finding outside the change.** The bug review also flags old code in `AudioStore` that this change didn't touch. The agent doesn't fix it here. It records the finding under findings outside scope and tells the user, who can make it a change of its own.

## Test merges before review

A test merge shows, before the review, what this merge will do to the branches that are still open. Each example starts after the cleanup pass, with the change committed.

**Example: a section that can move.** This change adds a "Production build check" section to the backend README, right before "Local setup". The paused `initial-production-config` adds a "Production release" section in the same spot. The test merge exits with 1 and names the file:

```text
$ git merge-tree --write-tree --name-only <change-head> initial-production-config
e47a903c70102d49021eb00fbc54d8e6568c68fa
README.md

Auto-merging README.md
CONFLICT (content): Merge conflict in README.md
```

Where the new section sits doesn't matter much, so the agent moves it to the end of the README and tests again. Now Git prints only the tree ID and exits with 0. The review reports "test merge with 6 open branches: clean", and the paused branch will rebase later without a conflict.

**Example: both edits are needed.** This change, `initial-storage-fix`, adds a size check at the start of `saveChunk()`. The sibling `initial-retained-audio` rewrites the same first lines to keep a copy for replay. Moving either edit would make the code worse, and the two don't contradict each other. So the agent keeps this change as it is, and records in the sibling's entry: `Needs rebase: onto <sha>, after initial-storage-fix merged; expect a conflict in saveChunk.ts`. The review says so too. When the sibling rebases, the agent combines both edits by hand and reruns its tests.

**Example: two answers to one question.** This change sets `PAUSE-001` to three Pauses per Class. The sibling `initial-short-classes`, which is in review, changes the same step's description to two. The test merge conflicts on that line. That isn't a merge problem but a product decision, so the agent asks the user which rule wins before either branch merges.

**Example: not this change's conflict.** The paused `initial-profile-settings` conflicts with this change, but it also conflicts with `initial` alone, because of a commit that merged last week. Changing this branch wouldn't help. The agent adds the conflict to that branch's `Needs rebase` line and leaves this change as it is.

## Review and merge

Approval is for exact commits. That's why the review comes after the cleanup pass, and why any later change to those commits sends the affected part back to review.

The [guided-review](../../guided-review/SKILL.md) skill shows what a chunk looks like, and its [examples](../../guided-review/references/examples.md) cover which code goes in the chat, a prose chunk, and "looks good" in the middle. The examples below are Spec Workflow's own.

**Example: a merge that fails halfway.** The approved change touches the backend and the frontend. The backend squash succeeds and is recorded, then the frontend squash hits a conflict. The agent saves the conflict state and resolves it. If the resolution changed anything the user approved, it shows that part again. When it resumes, it continues with the frontend, because the backend is already done.

**Example: an approval goes stale.** The user approves the backend change, but before the merge, a sibling merges into the same parent and the backend branch is rebased. The rebase changed two lines in the approved diff. The agent reopens only the chunk with those lines and asks again for that part.

**Example: pushing the parent.** The approved backend change is squashed into `initial`, which has a copy on `origin`. The agent pushes `initial` right away, with a plain `git push`. Then `remove` deletes `origin/initial-pause-limit`, and `sync` moves the siblings onto the pushed head. Without the push, `remove` would stop with `Push initial, then run remove again.`, and a sibling's pull request into `initial` would show the Pause limit change as part of its own work.

**Example: an open pull request.** `remove` stops and lists `#12 Add the Pause limit (from it)`. The change was reviewed here and squashed locally, so GitHub never merged that pull request, and deleting the branch would show it as "Closed" rather than "Merged". The agent shows the user the link. The user closes it with a comment naming the squash commit, or approves `--close-prs`, and `remove` runs again.

## Keeping children on their parent's head

Whenever a parent gets new commits, its children rebase onto them, so they build on what's really there. The git-worktrees `sync` command does it, and leaves a branch alone only when a rebase isn't safe.

```text
initial                                   ← the initial-storage-fix squash lands here
├── initial-storage-fix                   merged, then removed
├── initial-retained-audio                rebased
│   └── initial-retained-audio-codec-fix  rebased right after its parent
└── initial-profile-settings              paused by the user: rebased too
```

**Example: a paused sibling.** The user paused `initial-profile-settings` last week. After the storage fix merges, sync rebases it too. Its own commits come out unchanged, so nothing in the paused work moves. When the user resumes it, it's already current.

**Example: the user commits directly.** The user fixes a typo on `initial` and pushes it, outside any session. The next time the agent starts work in that repository, sync moves every child of `initial` onto the fix.

**Example: a checkpoint.** The agent saves a checkpoint on `initial-retained-audio` to start the codec fix. Its other child, `initial-retained-audio-waveform`, rebases onto the checkpoint. If the draft doesn't compile yet, the waveform tests fail until the audio work is fixed. The waveform work would land on that draft anyway when it merges.

**Example: someone else's commit.** A teammate pushed a commit to `origin/initial-retained-audio`. Sync leaves the local branch alone and says its remote copy has 1 commit it lacks. The agent asks the user before pulling it in, because a rebase followed by a force-push would erase the teammate's commit.

**Example: a conflict that needs a decision.** Rebasing the history branch onto the new storage format conflicts: history expects one audio file per Class, but storage now saves several chunks. Sync undoes the rebase and reports the files. How history should handle chunks is a product decision, so the agent records the branch as blocked and explains, "History needs to know whether to replay the chunks in sequence or join them into one file. Which do you want?"

## Picking the next task

The agent decides what's next by reading the work record and checking it against Git, in a fixed order. The answer then comes from the recorded priorities, not from whatever happened most recently.

**Example.** The work record shows:

| Change | State |
| --- | --- |
| Class recovery | The user's top priority; waits for the storage fix |
| Storage fix | Approved; backend merged, frontend merge not done yet |
| Search improvements | Ready to build; lower priority |

Nothing is paused, and no review is waiting. The storage fix has a partial merge, and it blocks Class recovery, so finishing it comes first. Then Class recovery resumes. Search waits.

The next-task summary:

> **What:** Finish merging the storage fix into `initial`. The frontend squash is still missing.
>
> **Why next:** Class recovery, your top priority, can't continue until the fix is in `initial`. The backend part has already merged.
>
> **Example:** Today the backend on `initial` already saves a Class's audio in chunks, but the app on `initial` still asks for one file. After the merge it asks for chunks, which recovery needs to restore a Class after the app closes.
>
> **Next action:** Squash the approved frontend commit `a1b2c3d` into `initial`, run the frontend's flow tests, and record the result.
>
> Change `initial-storage-fix` · folder `frontend-initial-storage-fix` · repository frontend · branch `initial-storage-fix` · path `/work/app/frontend-initial-storage-fix`

## The work record

The work record holds the current state only, so the agent can read it quickly and trust it. When something changes, the entry is rewritten, not added to.

**Example: an entry in review.**

```markdown
## initial-class-recovery
- **State:** in review
- **Goal:** reopening a Class restores its saved audio
- **Mode:** --breaking, from the project default
- **Authorized:** build within the accepted stories; the merge isn't approved yet
- **Parent:** `initial`, because it needs no unfinished work from other branches
- **Stories:** accepted at `9c1e2f0`, in the frontend
- **Chunk map:** ✓ Save audio (backend) · ✓ Restore audio (backend, frontend) · ▶ Retry on failure (frontend)
- **Review:** chunks "Save audio" and "Restore audio" accepted; "Retry on failure" open
- **Needs rebase:** no
- **Next action:** finish reviewing "Retry on failure", then ask for approval for `initial`
```

**Example: after the merge.** The entry is deleted from `WORK_RECORD.md`, and one line goes into `WORK_HISTORY.md`:

```text
2026-11-03  initial-class-recovery → initial  backend 9ff41d0, frontend 64c9f9d  recovery refs deleted 2026-11-05
```

## Recovery data

Recovery data exists so nothing is lost if a step fails. It lives in Git, as refs and checkpoint commits, and it goes away once the change is safely in the integration branch.

**Example: what to save.** Before a risky rebase, the agent saves the old branch tips as refs under `refs/recovery/`, which cost almost nothing. A squash that failed halfway through resolving conflicts is committed, markers and all, and kept as a ref too, so resetting the worktree loses nothing. The agent never copies `node_modules` or build folders, because an install or a build recreates them.

**Example: something Git can't hold.** A bug only shows up with the test database on the phone, and the next step resets that database. The agent doesn't copy it on its own. It asks, "Should I export the test database before resetting it? It's about 40 MB," and waits for an answer.

**Example: when it can go.** The storage fix's content is in `initial`, the backend tests passed there, and its worktrees are removed. The agent deletes the fix's recovery refs and notes that in its history line.
