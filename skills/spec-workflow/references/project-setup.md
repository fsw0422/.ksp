# Project setup

Use this when the user asks to start a project, or when a workspace doesn't have the layout below yet.

```mermaid
flowchart TD
    Start[Start a project] --> Screens{Will a person use it through a web or mobile app?}
    Screens -->|Yes| Front[Start the frontend, and sketch the first stories]
    Screens -->|No: only other systems call it| Back[Start the backend]
    Front --> Accepted[The user accepts the first stories]
    Accepted --> Back
    Back --> Both{Does it have a frontend and a backend?}
    Both -->|Yes| Runner[Set up the local runner]
    Both -->|No| First[Go on with the first change]
    Runner --> First
```

## Workspace layout

Every repository has one main checkout. Each change adds a worktree beside it for every repository it affects. The folders stay flat; the branch name carries the hierarchy, as described in [Where should a worktree go?](../SKILL.md#where-should-a-worktree-go).

```text
<workspace>/
  <project>.code-workspace
  WORK_RECORD.md                         current work
  WORK_HISTORY.md                        finished changes
  flow-map/                              one map for each branch and platform, such as flow-map/001-initial/android/
  .squash-messages/                      drafted squash messages, each until its squash
  <project>-frontend/                    main checkout of the frontend repository
  <project>-backend/                     main checkout of the backend repository
  <project>-local-runner/                main checkout of the local runner, where a project has one
  <project>-frontend-checkout/           root change `checkout`
  <project>-backend-checkout/            root change `checkout`
  <project>-backend-checkout-tax-fix/    child `checkout-tax-fix`, backend only
```

There is no spec repository. Each repository holds the part of the spec that its own code proves:

| Repository | What it holds | Its page |
| --- | --- | --- |
| `<project>-frontend` | The screens, the fake, and the user stories as flow tests | [Frontend](frontend.md) |
| `<project>-backend` | The core, its adapters, the contract, and the specs of an API that other systems call, as its route tests | [Backend](backend.md) |
| `<project>-local-runner` | Scripts that start the real frontend and backend on this machine, and those scripts' own tests | [The local runner](#the-local-runner) |

Nothing else about the product is kept in a file of its own. [One owner for every fact](writing-specs.md#one-owner-for-every-fact) says where each kind of fact lives.

**Why no spec repository:** a spec in a repository of its own has to be kept in step with the code by hand, in every change. A story that is a flow test, and a contract that both sides are checked against, can't fall out of step without a test failing.

## Create a new project

1. **Confirm the project's name and the workspace folder.** Then ask the one question that decides the rest: will a person use the product through a web or mobile app, or will only other systems call it?
2. **Create the workspace's own files,** unless they exist: `WORK_RECORD.md` from [the work record template](../assets/work-record.md), a `WORK_HISTORY.md` with only a title, and `<project>.code-workspace` with a `folders` entry for each main checkout, sorted by path. Later worktrees are added to it as [Set up the new worktree](git-operations.md#set-up-the-new-worktree) describes.
3. **With screens, the frontend comes first.** [Start the frontend](frontend.md#start-a-new-frontend): web or mobile, then the technology, then the project with its mock. The first change then starts like any root change, in a worktree, and its first job is the first stories.
4. **Start the backend once those stories are accepted,** because its technology is chosen for what they need. [Start the backend](backend.md#start-a-new-backend): the technology, then the project and its local infrastructure. A product with no screens starts here.
5. **Set up the local runner** when the product has both a frontend and a backend, with the user's OK, as [The local runner](#the-local-runner) describes.

Each repository is created with `git init -b main` and no remote. Set `core.commentChar` to `;` in it right away, with `git config core.commentChar ";"`, so that no path removes a heading from a commit message. Its first commit on `main` holds the project as it was set up, and that commit's message holds the decision records of its technology. Don't add a remote, push, or create a hosted repository unless the user asks. **Why:** publishing is the user's call, and a local repository can be published at any time later.

## The local runner

`<project>-local-runner/` is a small repository of scripts that start the real frontend and the real backend on this machine, with the local infrastructure, so the user can try the product by hand. It's the only place where the two run together.

```mermaid
flowchart TD
    Try[The user wants to try a change by hand] --> Kind{What is the frontend?}
    Kind -->|A web app| Web[Start the backend and the web app, and give the user the local address]
    Kind -->|A mobile app| Device{Is the user's device connected?}
    Device -->|Yes| Install[Start the backend, put the app on the device, and say it's ready]
    Device -->|No| Ask[Ask the user to connect it]
```

- **It starts, and the user tries.** The runner builds, installs, and starts. The user's own hands walk the product. No script and no agent taps through it.
- **A mobile app runs on a real device:** the user's own, connected by cable or over the network. The runner has no emulator logic. Emulators belong to the flow tests, in the frontend repository.
- **A web app runs at a local address,** which the user opens in their own browser.
- **It takes the change's name,** and starts that change's worktree of each repository, or the parent's where the change has none, such as `./run.sh setup 001-initial-call-feature`.
- **It holds no test of the product.** The flow tests live in the frontend repository, and the backend's tests in the backend's.
- **Its own scripts have tests,** and those replace every real start with a stub, so testing the runner starts nothing.
- **It stops only what it started.**
- **Its secrets stay in its untracked `.env`,** and its README names each key without its value. An account for trying things out is made for that purpose, and is never the user's own.
- **It changes like any other repository:** in a worktree of the change that needs it, such as one that adds a service to start.

> Example: once the call feature is built, `./run.sh setup 001-initial-call-feature` starts the local stand-ins and the backend from `backend-001-initial-call-feature`, and puts the app from `frontend-001-initial-call-feature` on the user's phone. The user makes a call, and says what they found.

**Why by hand, on a real device:** the flow tests already show the journey, on the mock, and the backend's tests show each part alone. What's left is how the real product feels in the hand: its speed, its sound, and its look on a real screen. A person judges that better than a script, and a real phone shows it better than an emulator.

## A workspace set up the old way

An older workspace can have a spec repository, such as `<project>-specs`, and an e2e repository that holds the product's tests, such as `<project>-e2e`. In the end, the spec repository is gone: everything in it has moved, or was dropped on purpose. Don't delete, move, or rewrite either repository on your own. Say what you found, and propose the move as changes of their own:

| What the old workspace has | Where it goes |
| --- | --- |
| A feature document's rules about what a user sees, and its journey map | Steps of flow tests in the frontend repository, each with its ID and description |
| Its rules that no screen shows | Titles of backend tests |
| Contracts | The backend repository's contract |
| A decision record that still holds | The message of the commit that moves its feature, as a [decision record](writing-specs.md#write-a-decision-record) with the date of the old one |
| A decision record that no longer holds | Nowhere. The old repository's history still has it |
| Architecture pages, such as a domain model or a data card | Nowhere. The code says how it's built, and `--from-code` draws its calls |
| Research | Nowhere, apart from a number that a moved decision argues from |
| The e2e repository's flow tests | The frontend repository. They walk the product until it has a fake, and the mock from then on |
| The e2e repository's start scripts, and their own tests | They stay. That repository becomes the local runner, without its emulator logic, which moves to the frontend with the flow tests |

- **Keep each rule's ID when it moves,** so the tests that name it still point at it.
- **Move one story at a time,** each as a change with its own review.
- **Show what would be dropped before it's dropped.** List each page that goes nowhere, with one line on what it says, and let the user take out what they still want.
- **Remove the spec repository last,** when nothing in it is still needed, and only with the user's OK for that exact step. Say what removing it deletes: its worktrees, its branches, and its history on this machine. Archiving it instead keeps the history.
- **Until the user agrees,** work in that workspace as its repositories' READMEs say.

**Why not on your own:** a spec repository can hold decisions that exist nowhere else. Moving one breaks every link to it, and deciding where a fact lives is the user's call.
