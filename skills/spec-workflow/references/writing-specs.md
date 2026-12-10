# Writing specs

A product's spec is its **user stories**: what a user comes to do, and every screen they see on the way, errors included. A story isn't a document. It's written as flow tests that walk a mock, in the frontend repository, as [Frontend](frontend.md) describes, and the user reads it on the flow map. Use these rules whenever you write or revise a story, in any project.

An API that other systems call has no screens. Its spec lives in the backend repository, as text: the contract, and a spec ID with a description for each thing a caller can meet, as [Backend](backend.md#an-api-that-other-systems-call) describes.

**Why no spec documents:** a document about what the user sees is a second copy of the screens, and two copies drift apart. A story that is walked on the mock can't say something that the screens don't do.

## Words used here

| Word | Meaning | Example |
| --- | --- | --- |
| User story | One thing a user comes to do, with every screen they see on the way | Reopening a Class |
| Path | One way through a story, from its start to an end | The audio fails to load, then loads |
| Step | One screen, or one state of it, that the user sees on a path | Player: loading |
| Spec ID | The ID of one rule | `AUDIO-001` |
| Description | That rule in plain words, beside its ID | "When a learner reopens a Class, the Player says "Loading your Class"." |
| Mock | The app running on made-up data, with a fake where the backend will be | The Player, with a made-up Class |
| Scenario | A named set of made-up answers that brings up one path | "the audio fails once" |
| Flow test | A test that walks one path on the mock and takes a picture of each step, as the [flow-tests](../../flow-tests/SKILL.md) skill describes | "Reopen a Class: the audio loads" |
| Flow | One path, as one flow test walks it | "Reopen a Class: the audio fails to load, then loads" |
| Flow map | One page with the pictures of every path, where each step shows its spec ID and description | Loading once, with an arrow to Ready and one to Failed |

## A story is its flow tests

Each path of a story is one flow test. Each step that shows a rule names its spec ID, and says that rule in plain words. For example, in a web app (the helper that starts the mock is made up):

```ts
test('AUDIO-003: Reopen a Class, the audio fails to load, then loads', async ({ page, flow }) => {
  await openClass(page, { scenario: 'the audio fails once' });
  await flow.snap('AUDIO-001: Player, loading', {
    description: 'When a learner reopens a Class, the Player says "Loading your Class".',
  });

  await expect(page.getByText("We couldn't load your Class.")).toBeVisible();
  await flow.snap('AUDIO-003: Player, failed', {
    description: 'When the audio can\'t be loaded, the Player says "We couldn\'t load your Class." and offers Try again.',
  });

  await page.getByRole('button', { name: 'Try again' }).click();
  await expect(page.getByRole('button', { name: 'Play' })).toBeVisible();
  await flow.snap('AUDIO-002: Player, ready to play', {
    description: 'When the audio has loaded, the Player offers Play.',
  });
});
```

With the test of the path where nothing fails, the flow map shows this, with a picture of each screen:

```mermaid
flowchart LR
    Loading["AUDIO-001 · Player, loading"] --> Ready["AUDIO-002 · Player, ready to play"]
    Loading --> Failed["AUDIO-003 · Player, failed"]
    Failed --> Again["AUDIO-002 · Player, ready to play"]
```

Both paths start on the loading screen, so the map shows it once, and an arrow leaves it for each path. The user reads the story there: every screen, its ID, and its description. That map is what they accept.

## Write the description for the user

A description is the rule itself. Write it so that the person who will use the product could read it and say "yes, that's what I want".

- **Say when the user sees the step, and what it shows.** "When the audio can't be loaded, the Player says "We couldn't load your Class." and offers Try again."
- **Use the words on the screen.** Quote each text the user reads, and name each button by its label. Those words are part of the rule.
- **Use easy, everyday words,** and the product's own domain terms, such as Class and Pause.
- **Use no technical term.** No API, request, token, cache, database, status code, retry or timeout. Say what the user notices instead.
- **Use no design term.** No colour, font, animation, spacing, toast, modal or spinner. Say what the screen says and offers, not how it looks.
- **Give the numbers the user can notice,** such as "after 15 minutes" or "three Pauses".
- **One rule for one ID.** If a description joins separate behaviors with "and", split the step in two.
- **Keep it to a sentence or two.** The map shows it under the step's name, in up to 6 lines above a phone's picture, which is about 150 characters. The large view shows the rest.

| Don't write | Write |
| --- | --- |
| "On a 401, the client redirects to the login route." | "A learner who has been away for 30 days is asked to sign in again." |
| "A red toast fades in with the error." | "When the email has no account, the screen says "We couldn't find that email."" |
| "The audio is fetched with three retries." | Nothing. The learner sees only "Loading your Class", which `AUDIO-001` already says. |
| "Pauses are limited per Class." | "A Class allows three Pauses. After the third, the Pause button can't be tapped." |

**Why:** the user decides what the product does by reading these lines beside the pictures. A technical word hides the decision from them, and a design word asks them to decide something the mock doesn't show.

## Spec IDs

- **Each story has its own prefix,** such as `AUDIO`, and numbers its rules: `AUDIO-001`, `AUDIO-002`. A story's flow tests live in one file, or one folder, named after it.
- **Put the ID where the rule is shown:** at the start of the step's name, such as `AUDIO-003: Player, failed`.
- **A test's title says which path it walks,** and starts with the ID of the rule that the path is there to show, such as `AUDIO-003: Reopen a Class, the audio fails to load, then loads`. Where a test's name can't hold it, such as a Python function's, the first line of its docstring does.
- **One ID has one description.** When two paths walk the same step, both give it the same name and the same description. The flow map script reports an ID that has two.
- **A step that only moves the user on needs no ID,** such as the start of a path, or "Tap Try again". Give it a name, and no description.
- **Keep an ID when you only clarify its wording.** Retire an ID rather than reusing it for a different rule.
- **To find a rule, search for its ID.** Its description is in a flow test's step, or in a route test's step for an API, and both repositories have the tests that prove it.

**Why:** one rule for each ID lets one step show it and one test prove it. A stable ID lets the stories, the code, and the tests point at the same rule for years.

## Paths and edge cases

A **path** is one way through a story, from its start to an end, and it takes a loop once. A story's paths are the one where nothing fails, then one more for each branch, until every arrow is on a path.

> Example: reopening a Class has two paths. In the first, the audio loads: loading, then ready. In the second, loading fails: loading, failed, Try again, then ready.

Errors that don't depend on each other get a path each, and no path for both. If playing could fail too, reopening a Class would have three paths, not four: a fourth would walk no new arrow.

**Look for every edge case.** For each step, ask what else the user could meet there, and give each answer that the user would see a path of its own:

| Ask | Example |
| --- | --- |
| What if there's nothing to show yet? | A learner with no Classes opens History |
| What does the user see while they wait? | "Loading your Class" |
| What if they enter something wrong? | An email with no account |
| What if they aren't allowed? | A learner with no credit taps Start |
| What if a limit is reached? | The fourth Pause |
| What if they come too late? | A sign-in link that is 15 minutes old |
| What if there's no connection, or the other side fails? | The audio can't be loaded |
| What if they back out? | They cancel the passkey question |
| What if they leave and come back? | They close the app in the middle of a Class |

- **An edge case gets a path only when the user sees it.** What happens out of sight stays out of the story, such as a retry in the background, or a status check every 10 seconds.
- **Every path needs a scenario.** On a mock, any case can be brought up at once, also one that a real product could never show on demand, such as a link that has expired.

> Example: the app tries three times to load the audio before it gives up. During those tries the learner sees only "Loading your Class", so the story has one loading step and no retries. When the third try fails, the learner sees Try again, so that failure is a path.

**Why every path is walked:** a rule states one fact, and a list of rules doesn't show that a branch is missing. On the map, a failure with no way on and a screen with no way out both show at a glance.

## Rules that no screen shows

Some rules have nothing a user could see, such as how long a deleted account's recordings are kept. Such a rule lives where it's proven: in the title of a backend test, with an ID from its story's prefix.

```ts
it('ACCOUNT-009: a deleted account\'s recordings are removed within 30 days', () => {
  // ...
})
```

- **Agree on it with the user first.** Propose the ID and the rule in plain words, as you would a description, and write the test once they agree.
- **A rule with something to see isn't one of these.** "This link has expired" is a step with a description. The backend test that proves the 15 minutes names the same ID.

## Tests cite spec IDs

A test that proves a rule names the rule's ID:

- **A flow test** in the name of the step that shows it.
- **A backend test** in its title, such as a service test with a made-up clock that proves `VERIFY-004`'s 15 minutes.

A spec ID that no test names isn't proven yet. To find a rule's tests, search the repositories for its ID.

## One owner for every fact

Every fact has one owner. Everything else links to the owner, or names its ID, instead of saying it again, even in different words.

| Kind of fact | Its owner |
| --- | --- |
| What a user sees and does on a screen | One step of a flow test: its ID and its description. In the frontend repository, or in the e2e repository while the product has no mock for that story |
| What a caller of an API can meet | One step of a route's test, in the backend repository: its ID and its description |
| A rule that no screen and no caller shows | The title of the backend test that proves it |
| What the frontend and the backend send each other, and what other systems send | The contract, in the backend repository |
| How fast and how reliably an operation must answer | The same contract, as a target |
| The reason for a choice, such as the technology | The message of the commit that made it |
| A domain term | Its name in the code, such as the entity `Class` in the backend's core |
| How the code is put together | The code itself. `--from-code` draws its architecture, and what a rule sends between the services, when someone asks |
| What the product is, and for whom | Each repository's README, in a few lines. It holds nothing else |
| A setting's name | `.env.example`, with a safe value or none, and never a secret |
| How a part starts, such as the mock or the backend | The command that starts it, under a usual name, such as `./run.sh` or the manifest's `start` script, and the runner's config |
| An environment that a walk may use: its address, its test accounts by name, and the rest that [Choose where to walk](spec-from-code.md#choose-where-to-walk) lists | Its own file in the e2e repository, which the walk's command reads |
| A rule about the work in a repository, such as a build check after a dependency change | A check that fails: a test, a script, or a step of the build |

No repository keeps pages about decisions, about how the code is built, or about research. A number from the world outside the app, such as a provider's price, goes into the decision record that argues from it, with its date and its source.

**A README that this workflow writes stays a few lines:** what the product is, and for whom. It names no command, no setting, no environment, and no rule. A repository that this workflow didn't create keeps its README as it is.

**Why:** two copies of one rule drift apart, and then every reader has to guess which one is current. A page about how the code is built is a second copy of the code. A README is the first page that a person opens, so a fact in it gets trusted, and it goes stale without anything failing. A fact in a file that the code reads fails when it's wrong.

> Example: the Player's Try again is `AUDIO-003`, in a flow test's step. The backend test that proves a failed load can be tried again is titled `AUDIO-003: …`. Neither repository has a page that says it a third time.

## Domain terms

A domain term is a word that the user and the code share, such as Class or Pause. It has no page of its own: it lives in the descriptions, and in the names of the code. Use the same word in every description, and agree on a new term, or a new name for an old one, with the user before the code changes. [Map domain language into code](../SKILL.md#map-domain-language-into-code) covers how the names carry into code.

## Decisions

The reason for a choice lives in the message of the commit that makes it.

```mermaid
flowchart TD
    Reason[A reason for a choice] --> Big{Crosses features or hard to reverse?}
    Big -->|Yes| Record[A decision record in the squash commit message]
    Big -->|No| Sentence[A sentence or two in the squash commit message]
```

### Write a decision record

Write a record only for a choice that crosses features or is hard to reverse, such as each repository's technology. It's a part of the squash commit's message, in Markdown, after the lines that say what changed in that repository:

```text
001-initial-retained-audio: Keep recorded Class audio for replay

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
- Keep only the transcript: learners asked for the sound.
```

- **One `## Decision:` heading for each choice,** with the choice itself as its title. A squash that made two choices has two.
- **Say why, what it costs, and what was rejected.** Give a number with its date and its source, such as "on 2026-11-18, the dashboard showed 900 ms at P95".
- **Write for a reader who has only this message:** no chat, no work record, and no review.
- **Use easy words.** Spec IDs, operation names, and file names are fine here, because this reader builds the product.
- **Wrap lines at about 72 characters,** as in any commit message. A Markdown viewer joins them again.
- **Draw a diagram as Mermaid,** in a `mermaid` block, and check it with the [mermaid-image](../../mermaid-image/SKILL.md) script, like any diagram in a file. A chat, an editor's preview, and a pull request draw it, and a terminal shows its text. Give it no title block: a line of only `---` ends the message in a patch that is sent by mail.

````text
```mermaid
flowchart TD
    Open[Reopen a Class] --> Loads{Saved audio loads?}
    Loads -->|Yes| Play[The Player offers Play]
    Loads -->|No| Again[The Player offers Try again]
```
````

A choice that changes both repositories has its record in both squashes, with the same title and the same reasons. Above it, each message says what changed in its own repository. The two commits are easy to pair: both records have the same title, and below `main`, both subjects start with the change's name.

> Example: both squashes of `initial-retained-audio` carry "## Decision: keep a Class's audio until the learner deletes the Class". The backend's message says that the audio is no longer deleted when a Class ends. The frontend's says that the Player now offers a replay.

**Why Markdown:** Git keeps the text as it is, and whatever shows it draws it: a chat, an editor's preview, or a pull request. The same text still reads well as plain text in a terminal.

### Write it so that Git keeps it

Git changes a message on some paths. These rules keep a record whole:

- **Write the message in a file, and commit with `git commit -F <file>`.** Never type a record into Git's editor. On that path, Git removes every line that starts with `#`, and a heading is such a line.
- **Keep that file outside the repository,** beside the work record, such as `.squash-messages/<change>/backend.md`, so it's never committed itself. Delete it after the squash.
- **Set `core.commentChar` to `;` in each repository, once,** with `git config core.commentChar ";"`. Then no path removes a `#` line, including a later amend in the editor.
- **Put one blank line between parts, and never end a line with spaces.** Git removes a second blank line and the spaces at a line's end, on the commit and again on every amend.

A rebase keeps every message byte for byte, so rebasing the children is safe.

> Example: in a test, a message was amended in Git's editor. Its `## Decision` heading was gone afterwards, and so was a line inside a code block that started with `#`. With `core.commentChar` set to `;`, both stayed.

### Fold the messages at each squash

On a change branch, a commit's message may hold a record, or a draft of one. When the branch is squashed into its parent, its commits become one commit, so their messages become one message:

1. **Read every message of the branch,** oldest first, with `git log --reverse --format=%B <parent>..<branch>`.
2. **Write only what holds at the end.** Each choice that still holds gets one record, in its latest state. However often a decision changed on the branch, the message doesn't say so: it has no draft that a later commit replaced, no list of what changed when, and nothing about how the branch got there.
3. **Show the folded message to the user with the merge review.** They approve it with the merge, because it becomes the record.
4. **Fold again at the next level.** When that parent is squashed into its own parent, its messages are folded the same way: the children's records in their latest state, and never a log of the children's changes. The squash into `main` then carries every decision of the family that still holds, in one message. For a first release, that's meant: many features reach `main` at once.

Git doesn't fold: `git merge --squash` only lists the branch's messages one after another.

**Rejected isn't a changelog.** It names the options that lost against the final choice. It never says which of them the branch tried first.

> Example: `initial-retained-audio` has three commits. The first decides "keep the audio for 30 days". The second changes that to "keep it until the learner deletes the Class", because a learner can't tell which Classes they'll want later. The third fixes a test. The squash's message has one record: keep it until the learner deletes the Class. Nothing in it says that the decision was ever another one.

### Say what a walk walked

A commit of flow tests that were walked ends its message with what the walk ran, in fixed lines before its `Co-Authored-By` line. So a reader of the Git log sees what each walk ran. The flow map's [table of runs](../../flow-tests/SKILL.md#compare-two-maps) names the same commits on each run's row:

```text
Walked-on: staging-eu02
Walked-code: client 922e403, server f44912f
Walked-flows: 28 passed
```

- **`Walked-on`:** the environment, such as `staging-eu02`, or `this machine`.
- **`Walked-code`:** the commits of the product that ran, as the map's run prints them: `For the commit of this walk: Walked-code: …`. Leave it out when they aren't known, such as for an environment that doesn't say which version it runs.
- **`Walked-flows`:** how many flows passed, and how many failed, such as `27 passed, 1 failed`.
- **They go in the repository that holds the flow tests:** the e2e repository for a `--from-code` run, or the frontend for a story on a mock. Its checkout is the one that the map's run takes as `--tests`.
- **Commit the tests, walk them, then add the lines** with `git commit --amend -F <file>`, before the commit is pushed. The amend changes only the message, so the commit keeps the tree that was walked, and the map's run moves to the new commit by that tree. A walk of changes that aren't committed sits on no commit.
- **A squash keeps them,** as the newest walk of the branch, since that's what the squashed tree was walked as. Fold them like the rest of the message.

> Example: a change adds two flows to the e2e repository. Its commit is made, the run walks all 30 flows on `staging-eu02`, and the commit is amended to end with `Walked-on: staging-eu02` and `Walked-flows: 30 passed`. The map's table of runs names that commit on the run's row, tagged "staging-eu02".

### A message on main never changes

- **Once a squash is on `main`, its message is the record.** Never amend it, and never rewrite `main`.
- **A later change that replaces a decision says so in its own record,** and names what it replaces, such as `Replaces "keep a Class's audio until the learner deletes the Class" (a1b2c3d).` Name the commit only once it's on `main`. A commit on an integration branch gets a new ID with every rebase, so name that one by its title alone.
- **The mode decides what else the change owes,** as [Choose the compatibility mode](../SKILL.md#choose-the-compatibility-mode) describes. In live mode, old clients keep working through the change. Under `--breaking`, the old decision is simply replaced.

### Read the decisions

```sh
git log --grep='^## Decision' --format='%h %ad %s' --date=short    # every commit that decided something
git log -1 --format=%B <commit>                                    # one message, as its Markdown
git log -i --grep='audio' --format='%h %ad %s' --date=short        # by a word
git log --format='%h %ad %s' --date=short -- <file>                # the commits that shaped one file
```

- **Read a message with `--format=%B`.** Plain `git log` puts four spaces in front of each line, and a Markdown viewer shows such lines as code.
- **In a chat, show a record as Markdown,** so its headings and lists are drawn, and draw its diagrams as images. The user can ask for one by its commit, such as "show the record of `a1b2c3d`".
- **A pull request's description can show it drawn too.** Where a change has a pull request, use the folded message as its description.

## Keep it current

Stories and contracts describe the current product. Don't keep a flow test, a step, or an operation for something the product no longer does. Git keeps the history and the reasons, and active work is tracked in the workspace work record.

## Before the user accepts a story

Check that:

- every path is walked by a flow test that passes on the mock, and the flow map shows it
- each step that shows a rule has a spec ID and a description, and no ID has two descriptions
- each description uses plain words, with no technical and no design term, and quotes the words on the screen
- each edge case that the user would see has its path, and nothing out of sight has one
- the screens are plain, as [Frontend](frontend.md#keep-the-screens-plain) describes
- what you chose without being asked is listed for the user

## Before merging

Check that:

- each spec ID that the change adds or alters is named by a test that passes: a flow test's step for what the user sees, and a backend test for what proves it behind the screen
- each [path](#paths-and-edge-cases) that the change adds or alters has a flow test that walks it on the mock, and the flow map is drawn from that run
- each path of an API's call that the change adds or alters has a route test whose steps carry its spec ID and its description, as text
- a path that the change removes took its flow test with it, because a test left behind walks a journey that the product no longer has
- the fake answers only what the contract allows, and each route answers in the contract's shape, as [Backend](backend.md#the-contract) describes
- spec IDs are unique, and a replaced rule's ID is retired, not reused
- each choice that crosses features or is hard to reverse has its [decision record](#write-a-decision-record) in the squash message that the user approves
- a README that this workflow wrote still says only what the product is, and for whom: what the change adds about a command, a setting, an environment, or a rule went to its [owner](#one-owner-for-every-fact)
- relative links resolve, and no absolute paths to someone's computer were added
- Mermaid blocks render, which the [mermaid-image](../../mermaid-image/SKILL.md) script checks, and contracts parse
- each repository's own checks pass, such as its CI jobs
