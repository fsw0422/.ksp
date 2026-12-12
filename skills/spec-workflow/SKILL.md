---
name: spec-workflow
description: "Decide what a user sees on a mock before anything is built, then build it across repositories under one change name. Sketch plain screens on made-up data, and write the user stories as flow tests, whose flow map shows every screen with its spec ID and description, edge cases included. Then build a hexagonal backend, with local infrastructure first, test each service and adapter alone, and write an API's specs as text. Guide each change through worktrees, guided reviews, squash merges, and recursive rebases, and record each decision in its commit's message. Set up a new project's repositories and its e2e repository. Treat work as live by default; --breaking allows direct replacement of superseded stories, contracts, and code for features that aren't released yet. Understand existing code with --from-code, which rebuilds its stories by walking the real product, and draws its architecture and each rule's sequence from the code: the default branches, a change in progress, someone's pull request, or two points in time. Track priorities and prepare the next worktree. Questions and plans stay read-only."
---

# Spec Workflow

Decide what the product does before it's built, and keep that decision and the code in agreement across repositories. What a user sees is decided on a mock: plain screens on made-up data, walked by flow tests, and read on one flow map. Every change is then built in a worktree of each repository it touches, the frontend first, cleaned up, reviewed with the user, and squash-merged into its parent, with the reasons for its choices in that commit's message. Interrupted work is saved, and the next task is ready when the user returns.

```mermaid
flowchart TD
    Ask[User asks for a change] --> Seen{Can a user see it?}
    Seen -->|Yes| Mock[Sketch it as a mock, and walk every path]
    Mock --> Map{Does the user accept the flow map?}
    Map -->|Changes asked| Mock
    Map -->|Yes| Plan[Sketch the chunk map]
    Seen -->|No| Needs{Is it an API, a rule that no screen shows, or a big technical change?}
    Needs -->|Yes| Agree[Agree on the contract, the rule, or the decision record first]
    Agree --> Plan
    Needs -->|No| Plan
    Plan --> Build[Build it in the change's worktree of each repository]
    Build --> Clean[Cleanup pass, bug review, and checks]
    Clean --> Review[Guided review with the user]
    Review --> OK{Approved?}
    OK -->|Changes requested| Build
    OK -->|Yes| Merge[Squash each repository into its parent, push it, and remove the worktree]
    Merge --> Rebase[Rebase the remaining siblings]
    Rebase --> Next[Prepare the next task]
```

**Why this order:** a journey that the user has walked on a mock is a decision they made. Code written first tends to become the decision without anyone choosing it. Reviewing the finished change means the user approves exactly what lands.

Details live in reference files: [Frontend](references/frontend.md) and [Backend](references/backend.md) for the work in each repository, [Writing specs](references/writing-specs.md) for stories, spec IDs, and descriptions, [Project setup](references/project-setup.md), which also covers the e2e repository, [Git operations](references/git-operations.md) for commands and checks, [Code cleanup](references/code-cleanup.md), [Bug review](references/bug-review.md), [Guided review](references/guided-review.md), which fills the brief for the [guided-review](../guided-review/SKILL.md) skill, [Spec from code](references/spec-from-code.md), and [Technical changes](references/technical-changes.md). [Worked examples](references/worked-examples.md) explains every rule in more detail, with several examples each.

## Words used here

| Word | Meaning | Example |
| --- | --- | --- |
| Spec | What the product does: its user stories, an API's specs as text, and its contract. It lives in the code repositories, and has no repository of its own | The steps of the flow tests for "Reopen a Class" |
| User story | One thing a user comes to do, with every screen they see on the way, errors included | Reopening a Class |
| Mock | The app running on made-up data, with a fake where the backend will be | The Player, with a made-up Class |
| Spec ID | The ID of one rule, with its description in plain words | `AUDIO-003`: "When the audio can't be loaded, the Player says "We couldn't load your Class." and offers Try again." |
| Flow map | One page with the pictures of every path through the stories, where each step shows its spec ID and description | see [Writing specs](references/writing-specs.md#a-story-is-its-flow-tests) |
| Contract | What the frontend and the backend send each other, and what other systems send. The backend repository owns it | `contracts/openapi.yaml` |
| Decision record | The reason for a choice that crosses features or is hard to reverse, written in the message of the commit that makes it | see [Writing specs](references/writing-specs.md#decisions) |
| E2E repository | The one repository that runs the real product: scripts that start every service on this machine, so the user can try them by hand, and the flow tests that walk the real product. It is the product's live document: a `--from-code` run writes it, a change to a story without a mock changes it, and a catch-up keeps it true | `./run.sh setup 001-initial-call-feature` |
| Change | One piece of work with one name, across every repository it touches | `retained-audio` |
| Change family | That change's branches, one per repository, all with the same full name | `initial-retained-audio` in the frontend and the backend |
| Parent, child, sibling | A child branches from its parent and merges back into it. Siblings share a parent | `initial-retained-audio` is a child of `initial` |
| Integration branch | A branch that collects reviewed changes, such as `main` or a release branch. Nobody edits it directly; changes arrive as reviewed squashes | `main`, `001-initial` |
| Checkpoint | A commit that saves unfinished work so another branch can build on it | `initial-retained-audio: Save draft before codec fix` |
| Base | The parent commit where a branch's own work begins. Rebases use it to replay only that branch's commits | the parent's head when the branch was created, which the git-worktrees script records and moves after each sync |
| Chunk | One behavior or decision, built and reviewed as a unit | "Restore saved audio on reopen" |
| Work record | `WORK_RECORD.md` at the workspace root: the current state of all work | see [Keep one work record](#keep-one-work-record) |
| Cleanup pass | A tidy-up of the change before review that keeps its behavior | removing a helper the change made unused |
| Bug review | A fresh read of the change's code that looks only for bugs, run once before the guided review | `/code-review high` on the backend change |
| Guided review | A walk through the change with the user, one chunk at a time, before they decide | the review before `initial-retained-audio` merges |
| Test merge | A trial merge of two branches that changes no branch or file. It shows a conflict before the real merge | this change against a paused sibling |

**Why:** one name for each thing keeps a rule from being read two ways.

## Before working in a repository

Read the repository's README before working there, and again when you switch worktrees. In a repository that this workflow created, the README is a few lines, so also read where its facts live: `.env.example` for its settings, and the manifest's scripts or `run.sh` for the commands that start it and check it. Follow any agent instruction file the repository already has, such as `AGENTS.md` or `CLAUDE.md`, but don't add one.

**Why:** a repository that this workflow didn't create keeps its own rules in its normal documents, where people find them too. For example, a product's README may require a production-only build check after any dependency change. A repository that this workflow creates has a README of a few lines, and keeps each rule as a check that fails, as [One owner for every fact](references/writing-specs.md#one-owner-for-every-fact) says. Rules for every project already live in the user's global instructions and in this skill, so a guide file in each repository would only repeat them, and then drift from them.

Starting a new project, or working in a workspace that doesn't have the layout yet? Read [Project setup](references/project-setup.md) first. It sets up the repositories, and the workspace files this workflow uses.

## Options on the request

Two options change how a request is handled. Each answers its own question, so they combine freely:

| Option | Its question | Without it |
| --- | --- | --- |
| `--breaking` | May this change break old clients and old saved data? | No. The work is live, and old behavior keeps working |
| `--from-code` | Should the stories be read from the product as it runs today, for a named scope? | The stories are decided on a mock, and the code follows them |

```text
$spec-workflow --breaking <change>              in Codex
/spec-workflow --from-code the screens          in Claude Code
```

These are options in the prompt, not shell commands. [Choose the compatibility mode](#choose-the-compatibility-mode) describes `--breaking`, and [Understand existing code when asked](#understand-existing-code-when-asked) describes `--from-code`.

> Example: `--from-code the Settings screens` finds an export that nobody knew about, and the user decides to remove it. `--breaking` then says how: without it, old app versions that call the export keep working until it's retired. With it, the export is deleted in one change.

## Where a change starts

Decide where the change starts before any code.

| Change | Where it starts | Why |
| --- | --- | --- |
| Something a user sees or does: a new screen, a new step, or a new message | On the mock. Sketch it and walk every path, and let the user accept the flow map before anything else is built | A journey is decided by walking it, while changing it is still cheap |
| Something another system calls, such as an operation of a public API or of a service | In the contract. Draft it, and write each thing a caller can meet as text: a step with a spec ID and a description. The user accepts that | The callers see only the contract |
| A rule that no screen shows, such as how long recordings are kept | With the user, in plain words. Then it's the title of a backend test, with a spec ID | Otherwise the code becomes the decision without anyone choosing it |
| A technical change that no user can see, but that crosses features or is hard to reverse, such as a new module structure, a storage change, or a data migration | In a decision record. The agent drafts the record that the change's commit will carry, with the contracts it changes, as [Technical changes](references/technical-changes.md) describes. The user accepts that before the code | The target is then agreed before files move, not found in the merge review |
| Build or fix behavior that the stories already define | In the code. Nothing needs deciding | The decision already exists |
| Local rename, proven dead code, small internal restructuring, or a clear internal bug | In the code, if it needs no new product, contract, or domain decision | Nothing a user or another system sees changes |

> Example: renaming a local variable `tmp` to `audioChunk` is code-only. Renaming the domain term Class to Lesson is decided first, because every screen, API, and table uses that word. Aligning code with a term the stories already use needs no new decision.

Before calling code dead, check supported callers, configuration, contracts, and unfinished work.

**If a story is missing or unclear,** show the relevant code, name the step or the operation that should define it, and propose a small change to the story or clear options. Pause code that depends on the decision, including in other branches. Independent, authorized work can continue unless the user paused everything.

**Don't change a story just to justify existing code.** The one exception is a scope the user names with `--from-code`, as [Understand existing code when asked](#understand-existing-code-when-asked) describes. Keep a spec ID when only its wording changes. Record deferred work in the work record, and only when the user agreed to defer it.

**Why:** the story is the decision. If code can rewrite it, nobody decided anything.

**Record why in the commit message.** Every reason goes into the message of the change's squash commit. A choice that crosses features or is hard to reverse gets a decision record there, in the form [Writing specs](references/writing-specs.md#decisions) describes. A smaller reason gets a sentence or two. No repository keeps decision documents. To find a decision later, [read the history](references/writing-specs.md#read-the-decisions).

> Example: "keep recorded Class audio for replay" affects recording, recovery, history, and storage, so its squash message carries a decision record. "Clear the request timer when headers arrive" is local, so a sentence in its message is enough.

**Why:** a decision document can be edited long after the decision, so nobody can tell what was decided, and when. A commit message isn't changed once it's on `main`, and it stays with the code that the decision made.

More examples: [Deciding where a change starts](references/worked-examples.md#deciding-where-a-change-starts).

### When the code and the stories disagree

A difference can turn up during any change. Handle one at a time, and reuse decisions already made.

| What turns up | What to do |
| --- | --- |
| A screen, a step, or a route that no story and no contract describes | Show what it does, where it's used, and what removing it would touch. Ask whether to keep it and write it down, remove it, or defer it |
| The code does a story wrongly, or only in part | Repair it within the accepted story and the task's mode |
| The fake and a route answer differently | The contract decides. Fix the side that left it, and add the check that would have caught it |
| A story can be read two ways, or two stories contradict each other | Ask which behavior is meant, before changing code that depends on it |
| A story that the task doesn't cover is accepted on the mock, but has nothing built behind it yet | Ask whether to include it. An accepted story isn't automatically new work |
| An internal helper, or proven dead code | It needs no story. Clean it up only within the authorized scope |

**Why ask:** keeping or removing a feature is a product decision. Missing stories don't make code dead, and existing code doesn't make a feature wanted.

## One change, every repository

One agent builds a change, in every repository that it touches. It works in the frontend first, and in the backend once the user has accepted what they saw.

| | In the frontend | In the backend |
| --- | --- | --- |
| Decided with the user | The frontend's technology, and what the user sees: the stories | The backend's technology, and the specs of an API that other systems call |
| Starts with | The mock, its flow tests, and the flow map | The project, and its local infrastructure |
| Tests | Each path on the mock: in a test browser, or on an emulator | Each service alone, and each adapter alone |
| Its page | [Frontend](references/frontend.md) | [Backend](references/backend.md) |

```mermaid
sequenceDiagram
    participant U as User
    participant A as Agent
    participant F as Frontend
    participant B as Backend
    U->>A: Ask for something a user can see
    A->>F: Plain screens on made-up data, and a flow test for each path
    A-->>U: The flow map: every screen, with its spec ID and description
    U->>A: Accept the stories
    A->>B: Write what each screen needs into the contract
    A->>B: Build the services and adapters, each with its tests
    A->>F: Call the backend where the fake stood
    A-->>U: Guided review of both repositories
    U->>A: Approve the merge
    A->>B: One squash, under the change's name
    A->>F: One squash, under the same name
```

- **One change, one name, every repository.** The change has a worktree of the same change family in each repository it touches, such as `001-initial-call-feature` in the frontend and in the backend. It has landed only when each repository has its squash under that name.
- **The frontend comes first.** Nothing is built in the backend before the user has accepted the stories, so what the backend needs can't bend the journey.
- **The two sides meet at the contract.** List what each screen needs, write it into the contract, and check each side against it: the fake in the frontend, and each route in the backend. Never change a shape on one side only.
- **One repository is enough** for a change that touches only one, and for a product with no screens, which has only a backend. Record why the other repository is unaffected.

**Why one agent:** it sees both sides of the contract at once. The order keeps the journey safe: it's settled on the mock before anything is built behind it.

More examples: [The two sides and the contract](references/worked-examples.md#the-two-sides-and-the-contract).

## Decide what the user sees on a mock

Before sketching or revising a story, read [Frontend](references/frontend.md) and [Writing specs](references/writing-specs.md). In short:

1. **Sketch plain screens on made-up data.** Text, buttons, and fields, with the real words, and no colours, fonts, or animation. A fake stands where the backend will be.
2. **Walk every path with a flow test,** edge cases included: in a test browser for a web app, and on an emulator for a mobile app.
3. **Give each step its spec ID and its description,** in plain words, with no technical and no design term.
4. **Show the flow map.** The user reads every screen there, with its ID and description, and accepts the stories or asks for changes.

> Example: for "reopen a Class", the map shows the Player loading, with one arrow to "ready to play", `AUDIO-002`, and one to "failed, with Try again", `AUDIO-003`. The user asks for a different message on the failed screen, and accepts the next map.

**Why:** the user decides the journey by looking at it, and a mock is the cheapest thing that can be looked at. The same flow tests then keep the journey from changing unnoticed.

More examples: [Sketching on a mock](references/worked-examples.md#sketching-on-a-mock).

## Build the backend behind ports

Before building in the backend, read [Backend](references/backend.md). In short:

1. **Agree on the technology first,** for a new backend: options with their trade-offs, for what the accepted stories need. Record the choice in the message of the commit that sets the project up.
2. **Use the hexagonal structure:** the product's rules in a core, and an adapter for each thing outside it.
3. **Set up the project and its local infrastructure before the first feature,** so the backend starts on this machine with one command.
4. **Write what the screens need into the contract,** before the code. For an API that other systems call, also write each thing a caller can meet as text: a step with a spec ID and a description.
5. **Test each service alone, and each adapter alone.** Never test the whole backend with all its adapters, and don't test a third party's adapter.
6. **Write no test for speed or load.** The product's own measurements show those, while a release goes out step by step.

> Example: pausing a Class is a service behind a port. One test proves "the fourth Pause is refused", with an in-memory store. Another proves that the database adapter reads back what it saved, against the local stand-in. No test starts both together.

**Why:** rules that sit in a core can be tested in milliseconds, and a store or a provider can be swapped by changing one adapter.

More examples: [Testing the backend](references/worked-examples.md#testing-the-backend) and [An API's spec, as text](references/worked-examples.md#an-apis-spec-as-text).

## Try the real product by hand

For a story on a mock, no test of a change runs the real frontend against the real backend. The [e2e repository](references/project-setup.md#the-e2e-repository) starts both on this machine, with every service, from the change's worktrees, so the user can try them together: a web app at a local address, and a mobile app on the user's own device, never on an emulator. Offer a run before the merge review of a change that a user can see. It's the user's choice, and what they find goes back into the change.

**Why:** the flow tests show the journey on a mock, and the backend's tests show each part alone. A person with the real product in their hand sees what's left: how it feels.

More examples: [The e2e repository](references/worked-examples.md#the-e2e-repository).

## Choose the compatibility mode

The mode decides how a change replaces old behavior.

| Mode | What it does | Why |
| --- | --- | --- |
| Live, the default | Keep supported API and event formats, client behavior, and saved data working. Use transitions, deprecations, and upgrade migrations where needed. Keep in the contract what supported versions need. | Released clients and real users depend on the old behavior. |
| `--breaking` | Break freely, in one change, with no thought for backward or forward compatibility. Directly replace the stories, contracts, and code that the accepted change clearly supersedes. Retire replaced spec IDs, and remove the flow tests of paths that are gone. Carry the change into models, APIs, storage, callers, and tests. Skip old-client paths and upgrade migrations unless the user asks for them. Keep fresh setup and schema creation reproducible. | It's only for features that aren't released yet. Nothing released depends on the old behavior, so compatibility code would only add weight. |

```mermaid
flowchart TD
    Mode{--breaking from the request or a project default?} -->|No| Live[Keep old clients and saved data working]
    Mode -->|Yes| Replace[Replace old stories, contracts, and code directly]
    Live --> Spec[Agree on the changed stories or contract]
    Replace --> Spec
    Spec --> Code[Make the affected code match]
```

**Where the mode comes from.** The user chooses it: with the flag on the request, or with a standing user or project instruction that sets a default, such as a line in the user's global instructions or in the workspace `AGENTS.md`. Without either, the task is live, even if nothing has been released. Don't guess the mode from hints such as a branch name.

```text
$spec-workflow --breaking <change>     in Codex
/spec-workflow --breaking <change>     in Claude Code
```

**Keep it for the whole family.** Record the mode and where it came from in the work record, and keep it when resuming. A child or prerequisite keeps its family's mode. A new, unrelated task starts from the default again.

> Example: a storage fix needed by a `--breaking` feature stays `--breaking`. It shouldn't start adding migrations just because it got its own branch.

**Scope.** Both modes bring the accepted stories and the affected code into agreement, within the accepted task. Neither widens the task, and neither turns the direction around: `--from-code` is a separate option. Honor a narrower request, such as a plan or docs-only work.

**What `--breaking` doesn't allow.** It's permission to replace what the accepted change clearly supersedes, nothing more. It doesn't decide unrelated feature removals or settle unclear rules. It doesn't allow merging without review and approval. Deleting saved data, resetting a database, or removing deployed resources each needs explicit permission for that specific target. Current rules such as retry safety and data retention still apply. If a supported deployed client would break, pause that part and ask.

**Why:** "breaking" means old clients and old saved data may stop working, because none of them are released. It doesn't mean the current rules stop mattering.

**One rule, one definition.** Under `--breaking`, a replaced rule's spec ID is retired, and never given to a different rule. Git keeps the old text, so don't keep a second active definition, or an old flow test, just to explain history.

> Example: under `--breaking`, a new rule replaces `PAUSE-003`. The old ID disappears and is never reused. The new rule gets a new ID, the step and the tests that named `PAUSE-003` now name it, and the code path that served only the old rule is deleted.

**Old test data.** A direct replacement can leave records in old shapes in test environments, such as a test phone or a local database. Each change says what happens to them: either the new code skips or clearly rejects old shapes, or the agent proposes resetting a named test environment and waits for the user's OK.

> Example: saved Pause data changes shape, so old Classes on the test phone can't resume. The change either shows those Classes as ended, or proposes "reset the local test database" and waits for a yes.

**Going live.** At the first release, tag each repository, for example `release-1`, and change the project default to live. From then on, live mode keeps what that tag defines working.

**Why:** live mode needs to know which formats shipped. Without a tag, "supported versions" has no fixed meaning.

More examples: [Choosing the mode](references/worked-examples.md#choosing-the-mode).

## Decide a technical change before building it

A change that no user can see has no story to check against. When it crosses features or is hard to reverse, read [Technical changes](references/technical-changes.md). In short:

1. Draft the decision record that the change's commit will carry, and update the contracts it changes. The user accepts that first.
2. Argue from numbers: each operation's target in its contract, and the product's own measurements.
3. Cut the work into steps that each keep behavior and merge alone.
4. Run nothing on real data without the user's OK.

> Example: the product's own measurements show that the History list answers slower than its contract's target. The store's port lists this read, and the table's definition under `infra/` has no index for it. The record chooses a new index over a second table, and the user accepts it. The code follows, and the same measurements show the result once it's released.

**Why:** a feature's target is its story. Without an accepted record, a technical change's target is whatever the code ends up as.

## Map domain language into code

Use the names agreed in the stories throughout models, IDs, services, APIs, database mappings, storage, UI models, and tests. Keep each concept's meaning, relationships, and rules as well as its name.

Choose familiar, concrete words for new concepts. If two names are equally accurate, use the easier one. Explain a necessary specialist term where the code defines it, in a comment on its entity. Keep different concepts distinct. Agree on any change to an existing term with the user before renaming it in code.

For example, a concept named **Class** could map to:

| Domain term | Code and APIs | Storage |
| --- | --- | --- |
| Class | `Class`, `ClassId`, `ClassRepository`, `ClassDto`, `classId` | ORM entity `Class`, table or collection `classes` |

Casing, plural forms, namespaces, and suffixes can follow project conventions. Don't introduce `Course` or `Session` as unexplained names for the same Class. Keep those names when the stories use them for different concepts.

**Why:** when the screen says Class and the code says Course, every reader has to translate, and over time the two words drift into two meanings.

No page lists the terms. The stories' descriptions and the code's own names are the list, so a second one could only drift from them. Where a name in the code has to differ, because of a language, a framework, a third party, or an older supported version, say why in a comment at that place.

A noun doesn't always need its own entity or table. Avoid broad schema renames just to make spelling uniform. Scope any needed compatibility or migration work explicitly.

## Where should a worktree go?

### Choose the parent

Choose the parent from what the new work depends on and where its result should land. The worktree used last is a candidate, not the default: recent use, shared files, or a similar topic alone don't make a branch the right parent. Before choosing a branch with unfinished work as the parent, check what that work is, so the child doesn't inherit unrelated changes. A sibling usually starts from an integration branch such as `001-initial`, and a new root change starts from `main`. Explain the choice before creating anything, and record it in the work record. If the task and parent are already clear and authorized, no extra approval is needed.

```mermaid
flowchart TD
    New[New piece of work] --> Same{Same change, or a small revision?}
    Same -->|Yes| Reuse[Reuse its existing worktree]
    Same -->|No| Needs{Does it need unfinished work from another branch?}
    Needs -->|Yes| Child[Child of that branch, based on a checkpoint]
    Needs -->|No| Sibling[Sibling from the branch where its result belongs]
```

**Why:** a child inherits all of its parent's unfinished work and can't reach the integration branch before its parent does. Putting unrelated work under a busy branch ties their timelines together.

> Example: `initial-retained-audio` is active.
>
> 1. A codec fix that changes the new audio code becomes a child, `initial-retained-audio-codec-fix`.
> 2. A storage fix the audio work needs, but that doesn't touch the audio code, becomes a sibling, `initial-storage-fix`. The audio work waits, then rebases onto `initial` after the fix merges.
> 3. Unrelated profile settings become another sibling, `initial-profile-settings`. Work for a different release starts from that release's integration branch.

**Re-check before review.** Before the cleanup pass, ask again: does the change still need its parent's unfinished work, and does its result still belong there? If not, move it to the right parent first, as described in [If the actual parent changes](references/git-operations.md#if-the-actual-parent-changes).

> Example: `initial-retained-audio-codec-fix` ended up only changing a shared helper. It moves to `initial-codec-fix` under `initial`, so it can merge without waiting for the audio work.

**Why:** work drifts while it's built. Checking once more before review is cheaper than untangling it after the merge.

More examples: [Choosing a parent](references/worked-examples.md#choosing-a-parent).

### Name the branch and folder

The root branch uses `<change>`. Each child adds `-<change>` to its parent's full name. Every repository in the family uses the same full name. The [git-worktrees](../git-worktrees/SKILL.md) skill puts each worktree folder beside the main checkout as `<repo>-<branch>`, so all of a family's folders end in its full name:

```mermaid
flowchart LR
    Root[initial] --> Child[initial-retained-audio]
    Root --> Sibling[initial-profile-settings]
    Child --> Grandchild[initial-retained-audio-codec-fix]
```

```text
workspace/
  frontend-initial/
  backend-initial/
  frontend-initial-retained-audio/
  backend-initial-retained-audio/
```

**Why:** the name shows the lineage at a glance, and the same name in every repository shows which worktrees belong together.

Existing prefixes such as `001-initial` stay in the name. New roots need no number or category. A change in one repository needs no empty branch in the others; record why they're unaffected.

The e2e repository is a repository of the family whenever the change writes or walks flow tests in it, as every `--from-code` run does, so it gets a worktree with the same name. Each repository's root is its own default branch, `main` or `master`, and the family's name stays the same in both, as git-worktrees' [One piece of work across repositories](../git-worktrees/SKILL.md#one-piece-of-work-across-repositories) says. For example, a `--from-code` run named `idle-timeout-read` works in `client-idle-timeout-read`, `server-idle-timeout-read` and `authn-e2e-idle-timeout-read`, never in `authn-e2e` on `main`.

Names help you find things, but they never decide merge or rebase targets. Record exact repository paths, branches, parents, and parent SHAs in the work record. Priority changes and new parent commits don't change names. If the actual parent changes, rename the family across its repositories before more review or merge.

### Write commit subjects

On change branches, a commit subject starts with the full change branch name.

| Commit | Subject |
| --- | --- |
| Work or checkpoint on a change branch | `001-initial-class-recovery: Save recovery draft` |
| Squash of a child into its parent change branch | The child's name, even though it lands on the parent: `001-initial-class-recovery: Add recovery rules` on `001-initial` |
| Commit made directly on a parent change branch, such as a checkpoint | The parent's own name: `001-initial-class-recovery: Save draft before codec fix` |
| Squash into `main` | A plain subject with no prefix |

Don't use the repository or folder name as the prefix. The squash commit's body says what changed in its repository and why, in a few lines, and carries a [decision record](references/writing-specs.md#decisions) for each big choice. It's the only place where a reason is kept, so the user approves it with the merge.

**Why:** after squashing, the prefix is what tells you which change a commit came from.

### Set up and keep branches clean

Create and remove worktrees with the [git-worktrees](../git-worktrees/SKILL.md) skill. It copies the parent's `.env`, keeps the `.code-workspace` file in step, and records the parent, so its `sync` command keeps the branch on the parent's head, as [Set up the new worktree](references/git-operations.md#set-up-the-new-worktree) describes.

Keep integration branches, including `main`, clean outside merges. Make every edit in a short-lived child worktree.

**Why:** then every commit on an integration branch is a reviewed squash, and a bad change can be reverted in one step.

## Plan the chunks

Before building, sketch a **chunk map**: the pieces of behavior the change adds, in the order you'll build them. For each chunk, name its behavior, its spec IDs when it has them, and the repositories it touches. Mark the riskiest chunk, and build it as early as its dependencies allow. Keep the map in the work record, and share it when building starts. The user can reorder or split it; wait for their OK only if they asked to approve plans first. While building, keep the map current with the same marks the [guided review](../guided-review/SKILL.md#show-where-the-review-stands) uses: ✓ built, ▶ being built, ○ planned.

**Why:**

- Building in a planned order gives the user a path they can follow, instead of a finished change they see all at once.
- The review later starts from a map the user has already seen, so its chunks make sense.
- Building the riskiest chunk first shows a wrong direction early, before the rest is built on top of it.

```mermaid
flowchart TD
    Accepted[Stories accepted] --> Map[Sketch the chunk map in build order]
    Map --> Big{Is a chunk big, risky, or able to merge on its own?}
    Big -->|Yes| Own[Give it its own branch, using the parent rule]
    Big -->|No| Build[Build the chunks in order]
    Own --> Build
    Build --> Wrong{Does building show the plan was wrong?}
    Wrong -->|Yes| Adjust[Update the map]
    Adjust --> Build
    Wrong -->|No| Rest[Clean up, then review from the final map]
```

For example, the chunk map for `initial-class-recovery`:

```text
○ Save audio during a Class          REC-010, REC-011   backend             riskiest: saved format
○ Restore saved audio on reopen      REC-012            backend, frontend
○ Offer a retry when loading fails   REC-013            frontend
```

- **Split what doesn't fit.** A chunk that is big, risky, or useful on its own becomes its own branch, placed by the [parent rule](#choose-the-parent), with its own review and squash. For example, if the saved audio format is still uncertain, chunk 1 becomes a child branch, so restore and retry build on a settled format.
- **A look approves nothing.** If the user asks to see a built chunk before the review, show it. The merge review still covers the whole change.
- **Keep the map current.** When building shows the plan was wrong, because a chunk merges into another, splits, or a new one appears, update the map in the work record. The review starts from the final map and says how it differs from the plan, and why.
- **A chunk that changes what the user sees goes back to the mock.** When building shows that a story can't stay as accepted, change the mock and its flow tests first, and let the user accept the new map.

More examples: [Planning chunks](references/worked-examples.md#planning-chunks).

## What if work is interrupted?

```mermaid
flowchart TD
    Event{What changed?} -->|Question| Answer[Answer and keep the current work]
    Event -->|Small revision| Current[Use the current child worktree]
    Event -->|An unrelated change is asked for| Separate[Branch a new family from accepted parent commits]
    Event -->|Prerequisite discovered| Needs{Does it need the current unfinished work?}
    Needs -->|Yes| Child[Save a checkpoint, branch a child, pause the parent]
    Needs -->|No| Sibling[Branch from where its result belongs, pause the current work]
    Child --> Resolve[Resolve the deepest prerequisite first]
    Sibling --> Resolve
    Resolve --> Return[Review and squash each branch into its own parent]
    Return --> Rebase[Rebase paused work onto any updated parent]
```

A checkpoint saves unfinished work so a prerequisite can build on it. **Why:** uncommitted files don't appear in a new worktree, and a commit keeps them safe. Reviewing the child approves only what it changes relative to that checkpoint, not the unfinished work it inherited.

If several branches share a prerequisite, or depend on each other in a cycle, settle where the work belongs before continuing. Don't merge across siblings or skip parents to get around that decision.

More examples: [Handling interruptions](references/worked-examples.md#handling-interruptions).

## Clean up code before merging

Run the [cleanup pass](references/code-cleanup.md) before every merge in this workflow: child into parent, code-only changes, and the final merge into `main` or another release destination. Run it before the guided review starts.

**Why:** cleanup after approval would change what the user approved. Running it first means the review sees the final code.

Scope the pass to the change's diff against its immediate parent, plus affected callers and tests. For a final release, use the whole diff against the destination. Keep the accepted behavior and domain terms, and leave unrelated code and inherited unfinished work alone.

A pass may make no edits. For a docs-only change, such as a README edit, or a verified unaffected repository, assess the scope and record that no code cleanup applies. Don't invent edits or empty commits.

> Example: the change made a helper `saveTmp` unused. The pass removes it and reruns the tests. The removal then appears in the review, inside the chunk that stopped using the helper.

Cleanup edits go in the worktree that owns the change. [Code cleanup](references/code-cleanup.md) covers cleanup on an integration branch, what to record, and when a pass must run again. More examples: [The cleanup pass](references/worked-examples.md#the-cleanup-pass).

## Find bugs before review

After the cleanup pass, ask the user which level to run it at (`high` by default), then run one [bug review](references/bug-review.md) of each repository's code change at that level, such as `/code-review high` in Claude Code. Fix confirmed bugs with a test before the review starts, then re-review only the fixed files, once. If the same code breaks again, stop and ask the user instead of patching it again. Attach each plausible issue to the chunk it belongs to, with a suggested change, for the user to decide. Skip a repository whose change is docs only, and record why.

**Why:** the agent that built the change also explains it, so it tends to defend its own choices. A bug review reads the code fresh, and nothing else here hunts for bugs: the cleanup pass may not change behavior, and tests only catch what they test. One run on the whole change, before the review, also catches bugs that cross chunks, and the code doesn't change while the user reviews it. The limit on reruns stops fixing and reviewing from looping: when the same code keeps breaking, its design needs another look, not another patch.

More examples: [Bug review](references/worked-examples.md#bug-review).

## Review and merge

```mermaid
sequenceDiagram
    participant W as Spec Workflow
    participant R as Guided review
    participant U as User
    participant G as Git
    W->>W: Re-check the parent, run the cleanup pass, bug review, checks, and test merges
    W->>R: The brief: exact commits, checks, chunk map, squash messages, destination
    R->>U: One chunk at a time
    U->>R: Approve for the destination
    R->>W: Review record with the decision
    W->>G: Squash each repository into its parent and push it, one at a time
    W->>W: Land the change's flow map in its parent's map
    W->>G: Remove the child worktree and branch
    W->>G: Rebase the remaining siblings
```

1. **Stories first.** For a change that a user can see, the user accepts the stories on the flow map first. For an API, they accept the contract and its specs, and for a technical change, its decision record. Record that commit in the work record. Accepting them allows building; it doesn't approve the code or the merge. **Why:** the code review then checks code against a fixed version of the stories.
2. **Every repository is ready.** Each required repository is current, tested, and approved, or has evidence that it's unaffected. Before the review, run the checks in [Before merging](references/writing-specs.md#before-merging).
3. **Re-check the parent and run the cleanup pass** for the proposed scope, before the guided review.
4. **Run the bug review,** as described in [Find bugs before review](#find-bugs-before-review).
5. **Test-merge with the other open branches,** as described in [Check for conflicts before review](#check-for-conflicts-before-review).
6. **Draft the squash message** for each repository. Fold the branch's messages into one, with a decision record for each big choice that still holds, as [Fold the messages at each squash](references/writing-specs.md#fold-the-messages-at-each-squash) describes. It says what holds now, and never how the decisions changed on the way. **Why:** the message is the only place where the reasons are kept, so it's reviewed like the code.
7. **Review.** Run the [guided-review](../guided-review/SKILL.md) skill in this conversation, with the brief that [Guided review](references/guided-review.md) describes: the repositories, the exact parent and head commits, the commit where the stories were accepted, the cleanup, bug review, and test merge results, the chunk map, the drafted squash messages, and the destination. Reuse a review only while its approval still matches those inputs. **Why:** approval covers exact commits. If they change, nobody approved the new ones.
8. **Squash** each child into its immediate parent as one commit with the approved message, including the final release merge, following [Git operations](references/git-operations.md): the backend first, then the frontend. Then push the parent right away if it has a copy on the remote, as a plain push. The merge approval covers that push. **Why:** the parent's history then shows one reviewed commit per change. Pushing at once keeps the remote in step: the child's copy can then be deleted, and the other children's pull requests show only their own work.
9. **Land the flow map.** Put the change's map into its parent's map, as [Land the flow map](references/git-operations.md#land-the-flow-map) says. It lands only a walk of every flow on the merged code. **Why:** each branch draws into its own map, so the parent's map gets the change only here, and never something that wasn't merged.
10. **Children first.** A parent can merge into its own parent, or be removed, only after all its children are resolved and removed, at every depth.
11. **Sync the survivors,** as described in [Keep children on their parent's head](#keep-children-on-their-parents-head).

### Check for conflicts before review

Before the review, test-merge the change with every open branch that will be rebased after it merges: its siblings and their children, in each repository the change touches. Include paused branches and branches in review. Take the list from the work record and Git, not from branch names alone. A test merge changes no branch, index, or working tree; [Git operations](references/git-operations.md#test-merge-with-open-branches) has the command.

```mermaid
flowchart TD
    Ready[Change ready for review] --> Test[Test-merge with each open branch]
    Test --> Clean{Any conflict?}
    Clean -->|No| Report[Report the result in the review]
    Clean -->|Yes| Avoid{Can this change avoid it without getting worse?}
    Avoid -->|Yes| Adjust[Move or reword this change so it no longer touches the same lines]
    Adjust --> Test
    Avoid -->|No| Same{Do both branches decide the same thing differently?}
    Same -->|Yes| Ask[Ask the user which one wins, before either merges]
    Same -->|No| Record[Record which branch will need a manual rebase, and where]
    Record --> Report
```

**Why:** a conflict found now costs a small edit while this change is still open. Found later, it lands on whoever rebases the other branch, often a paused branch whose context is gone.

Adjust only when the result reads and works as well as before, such as a new setting in `.env.example`, or a list entry, that can sit elsewhere. Don't make this change worse to spare another branch. Conflicts that a branch also has with the parent alone aren't caused by this change: record them for that branch's rebase, and leave this change as it is.

> Example: this change adds the setting `AUDIO_BUCKET` to the backend's `.env.example`, right before `DATABASE_URL`. The paused `initial-production-config` adds `RELEASE_CHANNEL` in the same spot, so the test merge reports a conflict in `.env.example`. Moving the new setting to the end of the file keeps it as easy to find, and the next test merge is clean.

More examples: [Test merges before review](references/worked-examples.md#test-merges-before-review).

### Keep children on their parent's head

When a parent gets new commits, every child follows: it's rebased onto the parent's new head, parents first, at every depth. Any new commit counts: a squash merge, a fix the user commits and pushes directly, a pull of someone else's work, a checkpoint, or a rebase of the parent itself. The [git-worktrees](../git-worktrees/SKILL.md#keep-children-on-their-parents-head) `sync` command does the rebasing. Run it in every repository where a parent moved:

1. After each squash merge, once the merged child is removed.
2. After any other commit or pull on a branch that has children.
3. When starting or resuming work in a repository, because the user may have committed or pulled since.
4. Before a review or a merge.
5. During a review, between chunks, never in the middle of one.

For example, after `initial-storage-fix` is squash-merged into `initial`:

```text
initial                                   ← the squash lands here
├── initial-storage-fix                   merged, then removed
├── initial-retained-audio                rebased
│   └── initial-retained-audio-codec-fix  rebased right after its parent
└── initial-profile-settings              paused by the user: rebased too
```

Sync leaves a child as it was when it has uncommitted files, when its copy on the remote has someone else's commits, or when its rebase conflicts. Record each such child in the work record as needing a rebase, with the reason. If the uncommitted files are this workflow's own unfinished work, commit them as a checkpoint and sync again; never commit someone else's edits. Resolve a conflict with the command sync prints. If it needs a new decision, leave that branch blocked and explain the decision needed.

**Why:**

- Children should build on what's really in the parent now, whatever brought it there, and rebasing soon surfaces conflicts while the context is fresh.
- A paused or in-review branch follows too: a clean rebase changes only what its work sits on, not the work itself, and a conflict leaves it exactly as it was.
- A checkpoint counts like any other commit: a child lands on top of it anyway when it merges into that parent.

A clean rebase doesn't prove the code still matches the accepted stories and contract. Before more work, a review, or a merge on a rebased branch, check changed stories, contracts, and callers, adapt code within accepted decisions, and run its checks. During a review, reopen only the chunks whose lines changed, which `range-diff` shows. New commits also make an earlier merge approval stale, as step 7 of [Review and merge](#review-and-merge) says.

### Close with a recap

Once the family is complete, tell the user what happened after their approval. The guided review's [final review](../guided-review/SKILL.md#finish-with-the-final-review) already showed what they decided and what was built, so don't repeat that. Say:

- **What landed:** each repository's squash, with its commit and its destination, and what was pushed.
- **What moved:** the removed worktrees and branches, with where their tips are saved, and each rebased branch. Name each one that wasn't rebased, and why.
- **What changed since the approval,** such as a test that ran again, or a conflict. "Nothing" is worth saying.
- **What's still open:** findings outside the change, deferred decisions, and anything that waits for the user.
- **What comes next,** as [Which task comes next?](#which-task-comes-next) describes.

> Example: `initial-retained-audio` is approved and merged. The recap says that the backend's squash is `4be91c0` and the frontend's is `9b3e1d4`, both pushed to `initial`; that two worktrees are gone, and `initial-profile-settings` was rebased, but `initial-short-classes` wasn't, because it has uncommitted files; and that the next task is the codec fix.

**Why:** the approval is the user's last look before the merge. The recap is the first after it, and it's the only place that says whether everything landed as approved.

### Finish the family and the release

Repositories merge one at a time. Record each success so a retry skips it. The family is complete only when every required merge or no-change check, worktree removal, and sibling rebase is done.

Keep an integration branch until its planned changes are done or the user changes the scope. The final release needs its own approval and verified results on every required destination branch. Record each change's name and result SHAs in the work history. Deployment and publication are separate actions.

More examples: [Review and merge](references/worked-examples.md#review-and-merge) and [Keeping children on their parent's head](references/worked-examples.md#keeping-children-on-their-parents-head).

## Which task comes next?

After an interruption, review decision, merge, cleanup, rebase, failure, or resumed session, sync the repositories involved, as [Keep children on their parent's head](#keep-children-on-their-parents-head) says, then compare the work record with Git.

A question doesn't count. Answer it from the work record and Git, keep the current work and review position, and change nothing. For a status question, say where things stand, for example "review paused at chunk 2 of 5 in `backend-initial-retained-audio`".

```mermaid
flowchart TD
    Start[Compare the work record with Git] --> Waiting{Paused by the user, or a review waiting for the user?}
    Waiting -->|Yes| Hold[Keep the pause and the review position]
    Waiting -->|No| Partial{A partial merge or rebase?}
    Partial -->|Yes| Repair[Finish it before more dependent work]
    Partial -->|No| Priority[Take the highest user priority]
    Priority --> Prereq{Does it need another change first?}
    Prereq -->|Yes| Deepest[Work on its deepest ready prerequisite]
    Prereq -->|No| Ready[Resume it, or pick another ready task]
```

1. Honor an explicit pause or a review waiting for the user. Save the review position if it's interrupted or its inputs change.
2. Finish any repairable partial merge or rebase before more dependent work, such as a change that has its squash in the backend but not yet in the frontend. If it's blocked, consider only unaffected, authorized tasks. **Why:** a half-finished merge or rebase blocks everything that depends on it.
3. Follow the user's highest priority, and work on its deepest ready prerequisite first. **Why:** that unblocks the priority soonest.
4. Resume interrupted work when it's ready; otherwise choose another ready task. Break ties by what unblocks the release, then by context already loaded, then by a stable order. Branch names and discovery dates alone don't set priority.

Prepare that worktree. **Every next-task summary MUST include:**

- **What:** the specific change or problem and the result we want. A branch name or task label alone is not enough.
- **Why next:** the priority, prerequisite, or unfinished operation that makes this the next action, and what it unblocks.
- **Example:** at least one concrete scenario showing the current and intended behavior. For review or Git tasks, show what the action means for the affected changes. Ground examples in the checked stories and code; clearly label hypothetical examples and unknown behavior.
- **Next action:** the immediate step and how we will know it is done. State any decision needed from the user.

Put the **change name, worktree folder name, repository, branch, and absolute worktree path** after that explanation. Open the relevant file or diff when possible.

A made-up next-task summary:

> **What:** Make reopening a Class restore its saved audio.
>
> **Why next:** Class recovery is your highest priority, and its storage fix has merged. We can now finish recovery.
>
> **Example:** Record a minute, close the app, then reopen the Class. Today the recording is missing; the accepted story says that saved minute should be available.
>
> **Next action:** Check where reopening loses the saved recording, fix that step, and run a test that closes and reopens the Class.

Use the actual task's facts in the summary. Give as many examples as it takes to make the task clear, and never omit them. Continue coding only within the user's authorization; otherwise leave the worktree ready. Don't ask what comes next when recorded priorities already answer it.

Independent work can use many worktrees. Coordinate who writes to each one, and keep one review conversation active with the user.

More examples: [Picking the next task](references/worked-examples.md#picking-the-next-task).

## Keep one work record

Keep the current state of all work in `WORK_RECORD.md` at the workspace root, outside every repository. Start it from [the work record template](assets/work-record.md). Each entry holds the change's names and paths; its parent and why; what it depends on; its mode; what the user has authorized; the commit where its stories, its contract, or its decision record were accepted; per-repository commits, including checkpoints and merge progress; the chunk map; cleanup and review state; recovery refs; blockers; and the next action.

**Why:** the next-task choice starts by reading this file, so it must stay short and current. A long log makes the agent guess which entry is current.

```mermaid
flowchart LR
    Active[Active change] -->|One entry, rewritten in place| Record[WORK_RECORD.md]
    Record -->|Change finished| History[Summary in WORK_HISTORY.md]
    Active -->|Recovery points| Refs[Git refs and checkpoint commits]
    Refs -->|Change safely merged| Deleted[Deleted]
```

- Give each active change one entry. When its state changes, rewrite the entry instead of adding a new one.
- When a change is finished, move a short summary to `WORK_HISTORY.md` and delete its entry: its name, destination, each repository's squash SHA, the date, and when its recovery refs were deleted. Read the history only when you need an old detail.
- Keep recovery points in Git, as refs under `refs/recovery/` and checkpoint commits, and list them in the entry. Don't copy files into a separate folder. [Keep recovery data in Git](references/git-operations.md#keep-recovery-data-in-git) says what to save and when it can go.

More examples: [The work record](references/worked-examples.md#the-work-record).

## Where to look when you need to understand

Nothing about the product is kept on a page of its own. Each question has one place:

| Question | Where the answer is |
| --- | --- |
| What does the user see, and when? | The flow map: every screen, with its spec ID and its description. The flow tests in the frontend repository hold the same words |
| What can a caller of an API meet? | The API's flow map, as boxes of text, and its route tests in the backend repository |
| What do the two sides send each other? | The contract, in the backend repository |
| Why was it built this way? | The commit messages, such as with `git log --grep='^## Decision'`, as [Read the decisions](references/writing-specs.md#read-the-decisions) shows |
| How is the code put together? | `--from-code` draws the architecture from the code, in a tab of the map |
| What does a rule send between the services? | `--from-code` draws its sequence page from the code, which the map opens from the rule's spec ID |
| What did we learn about the world outside, such as about competitors? | It isn't kept. A number that a decision argues from is in that decision's record |

**Why:** each answer is checked by a test, frozen in a commit, or read from the code when asked. None of them can go out of date unnoticed, which a page can.

## Understand existing code when asked

For code that nobody here has seen before, or that has no stories, the user can turn the direction around for a named scope, with `--from-code`. Read [Spec from code](references/spec-from-code.md). In short:

1. A run rebuilds what this workflow would have left behind, had it built that code: the stories as flow tests on the flow map, and an API's specs as text. The product as it runs at one commit is the source, and a run changes no behavior.
2. It maps the scope from the outside in, then walks each story on the real product, with flow tests that it writes from scratch in the e2e repository, and shows the flow map. That's the user's first look at the whole scope.
3. It walks in the best environment that is safe: production, inside a sandbox that is designed with the user first, then a long-running test environment, then this machine. What none can bring up is read from the code.
4. One story at a time, each step gets its spec ID and its description. The run reads the product's own end-to-end tests last, to check that its flow tests show at least what those check, and it changes none of them.
5. It draws the architecture from the code, in a tab of the map, and a sequence page for the rules of each path, which opens from their spec IDs, with the [architecture-map](../architecture-map/SKILL.md) skill. No page about how the code is built is kept in a repository.
6. The reasons come from the commit history. Where the history gives none, the run says so, and makes none up.
7. Something that looks unintended becomes a finding, not a rule and not a fix. The user decides each finding, one at a time, and then accepts the story.
8. A later run rebuilds only what changed: in a change's worktree, only the flows that the changed files serve, found through the sequence pages that name those files, and by reading the code outward from them.
9. From then on, the story is the source again, and the e2e repository is the product's live document. A story gets a mock only when the user asks, as [The e2e repository](references/project-setup.md#the-e2e-repository) says.
10. Every later walk of the real product goes through the same gate, as [one of four kinds of run](references/spec-from-code.md#one-gate-four-kinds-of-run): the default branches again, only when the user asks for a catch-up, a change in its worktrees, someone's pull request as if it were the user's change, or two points in time, compared. An incident is one point, now, in one environment: its map is the default branch's, pinned at the commits that run there, with no walk unless the screens may differ. A change, a pull request, and a point in time walk where their commits run, as [Walk a change where its commits run](references/project-setup.md#walk-a-change-where-its-commits-run) says: before the merge in a test environment that can run a branch's services beside the others, or else, for the user's own change, after the merge in a test environment that runs one version of each, or else on this machine, best effort. After a landing, a catch-up walks it where users have it, when the user asks. The flow map tags each run with the environment that it walked in.

> Example: `--from-code the Class screens` starts a Class on the emulator, step by step, and shows each screen on the map. The Architecture tab shows the app, the API and the audio store, each with the line of code it was read from. A click on `AUDIO-002` shows what the three send each other for that rule. The Player's failed state says "Try again", but shows no button. That's a finding, and the user decides whether it stays.

More examples: [Understanding existing code](references/worked-examples.md#understanding-existing-code).

## Stay within the request

Questions and plans are read-only. Authorized workflow work includes scoped setup, checkpoints, required rebases, code changes within accepted decisions, work record updates, and preparing the next worktree.

Merges, new product decisions, and external actions need their own authorization. Reuse authorization already given for the same action and scope.

**Why:** the user should never find a merge or a decision they didn't make.
