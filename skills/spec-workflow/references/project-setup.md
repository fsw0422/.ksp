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
    Both -->|Yes| Runner[Set up the e2e repository]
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
  <project>-e2e/                         main checkout of the e2e repository, where a project has one
  <project>-frontend-checkout/           root change `checkout`
  <project>-backend-checkout/            root change `checkout`
  <project>-backend-checkout-tax-fix/    child `checkout-tax-fix`, backend only
```

There is no spec repository. Each repository holds the part of the spec that its own code proves:

| Repository | What it holds | Its page |
| --- | --- | --- |
| `<project>-frontend` | The screens, the fake, and the user stories as flow tests | [Frontend](frontend.md) |
| `<project>-backend` | The core, its adapters, the contract, and the specs of an API that other systems call, as its route tests | [Backend](backend.md) |
| `<project>-e2e` | Scripts that start the real product on this machine, with every service, and the flow tests that walk the real product for a `--from-code` run | [The e2e repository](#the-e2e-repository) |

Nothing else about the product is kept in a file of its own. [One owner for every fact](writing-specs.md#one-owner-for-every-fact) says where each kind of fact lives.

**Why no spec repository:** a spec in a repository of its own has to be kept in step with the code by hand, in every change. A story that is a flow test, and a contract that both sides are checked against, can't fall out of step without a test failing.

## Create a new project

1. **Confirm the project's name and the workspace folder.** Then ask the one question that decides the rest: will a person use the product through a web or mobile app, or will only other systems call it?
2. **Create the workspace's own files,** unless they exist: `WORK_RECORD.md` from [the work record template](../assets/work-record.md), a `WORK_HISTORY.md` with only a title, and `<project>.code-workspace` with a `folders` entry for each main checkout, sorted by path. Later worktrees are added to it as [Set up the new worktree](git-operations.md#set-up-the-new-worktree) describes.
3. **With screens, the frontend comes first.** [Start the frontend](frontend.md#start-a-new-frontend): web or mobile, then the technology, then the project with its mock. The first change then starts like any root change, in a worktree, and its first job is the first stories.
4. **Start the backend once those stories are accepted,** because its technology is chosen for what they need. [Start the backend](backend.md#start-a-new-backend): the technology, then the project and its local infrastructure. A product with no screens starts here.
5. **Set up the e2e repository** when the product has both a frontend and a backend, with the user's OK, as [The e2e repository](#the-e2e-repository) describes.

Each repository is created with `git init -b main` and no remote. Set `core.commentChar` to `;` in it right away, with `git config core.commentChar ";"`, so that no path removes a heading from a commit message. Its first commit on `main` holds the project as it was set up, and that commit's message holds the decision records of its technology. Don't add a remote, push, or create a hosted repository unless the user asks. **Why:** publishing is the user's call, and a local repository can be published at any time later.

## The e2e repository

`<project>-e2e/` is the one repository that runs the real product, with all its services together. It has two jobs:

| Job | What it holds | Who uses it |
| --- | --- | --- |
| Start the real product on this machine | Scripts that start every service, with the local infrastructure, and those scripts' own tests | The user, to try a change by hand, and a walk on this machine |
| Walk the real product | Flow tests, and what each environment needs: its facts in the README, and its secrets in the untracked `.env` | A [`--from-code`](spec-from-code.md) run |

```mermaid
flowchart TD
    Need[The real product is needed] --> Who{Who walks it?}
    Who -->|The user, by hand| Kind{What is the frontend?}
    Who -->|A flow test of a from-code run| Env{Which environment?}
    Kind -->|A web app| Web[Start every service, and give the user the local address]
    Kind -->|A mobile app| Device{Is the user's device connected?}
    Device -->|Yes| Install[Start every service, put the app on the device, and say it's ready]
    Device -->|No| Ask[Ask the user to connect it]
    Env -->|This machine| Local[Start every service, then walk in a test browser or on an emulator]
    Env -->|Production's sandbox, or a test environment| Remote[Start nothing, and walk at the address in the README]
```

- **It starts every service that the product needs,** in the right order: the local stand-ins, each backend service, and the frontend. One command does it.
- **It takes the change's name,** and starts that change's worktree of each repository, or the parent's where the change has none, such as `./run.sh setup 001-initial-call-feature`.
- **A try by hand is the user's own:** a web app at a local address, in their own browser, and a mobile app on their own device, connected by cable or over the network. No script and no agent taps through it.
- **A walk is a flow test's:** in a test browser or on an emulator, never on a person's phone. It runs where [Choose where to walk](spec-from-code.md#choose-where-to-walk) says: in production's sandbox, in a test environment, or on this machine.
- **Its flow tests walk only the real product,** and only for a story that has no mock yet. A story that is decided on a mock has its flow tests in the frontend repository, and no change waits for a walk of the real product.
- **The first change to a story without a mock gives it one.** It starts by writing the story's part of the contract and its fake, and moving its flow tests to the frontend, unchanged, as their spec IDs and descriptions say. The user checks that the map looks the same. Then the change goes on as usual, on the mock.
- **It holds no backend test.** Those stay in the backend repository. A `--from-code` run's flow tests of an API aren't backend tests: they call the running product from outside, so they live here.
- **Its own scripts have tests,** and those replace every real start with a stub, so testing them starts nothing.
- **It stops only what it started.**
- **Its secrets stay in its untracked `.env`,** and its README names each key without its value. An account for trying or walking is made for that purpose, and is never the user's own.
- **It changes like any other repository:** in a worktree of the change that needs it, such as one that adds a service to start.

Set it up with the user's OK, when the product has both a frontend and a backend, or at the first `--from-code` run of a product. That holds for a product that has an e2e suite of its own too: the run's flow tests are written from scratch here, as [The product plays the mock](spec-from-code.md#the-product-plays-the-mock) says.

> Example: once the call feature is built, `./run.sh setup 001-initial-call-feature` starts the local stand-ins and the backend from `backend-001-initial-call-feature`, and puts the app from `frontend-001-initial-call-feature` on the user's phone. The user makes a call, and says what they found.

> Example: `--from-code the checkout` of a shop with three backend services. No test environment exists, so `./run.sh test local` starts the stand-ins, the three services, and the web app on this machine, and the flow tests walk the checkout in a test browser.

**Why one repository for both:** trying by hand and walking with a test need the same thing, the whole product running, and starting many services in the right order is work that shouldn't be written twice. A frontend repository can't hold it: it knows one app, and the product can have several, with several services behind them.

**Why by hand, on a real device:** the flow tests already show the journey, and the backend's tests show each part alone. What's left is how the real product feels in the hand: its speed, its sound, and its look on a real screen. A person judges that better than a script, and a real phone shows it better than an emulator.

### Set it up for every environment

A new e2e repository can walk in all three environments from its first day, even when only this machine is in use yet. Production and a test environment are then one entry away, and need no rebuild.

- **One command walks, and takes the environment's name,** such as `./run.sh test local`, `./run.sh test staging`, or `./run.sh test production`. Only `local` starts anything. The others walk at the address that their entry gives.
- **Each environment is one entry:** its facts in the README, as [Choose where to walk](spec-from-code.md#choose-where-to-walk) lists them, and its keys in the untracked `.env`, such as `STAGING_BASE_URL`. An environment without an entry can't be walked.
- **Each flow test names the environments that it may run in,** and the command runs only those. A path that production's sandbox doesn't cover never names production, so no run can walk it there by mistake.
- **The command refuses production** until its entry holds the sandbox that the user accepted.
- **A helper that makes test data refuses to run in production.** There, a flow test uses only what the sandbox holds. In a test environment and on this machine, it makes what it needs on the way.
- **A run notes where it walked:** the environment, and the commit of each service there, read from the product, such as from a version route. On this machine, that's each worktree's commit. The notes stay with the run's pictures.
- **The scripts' own tests replace every start and every address with a stub,** so testing them starts nothing, and walks nothing anywhere.

> Example: a shop's e2e repository is set up before the launch, with one entry, `local`. Its checkout tests name `local` only. After the launch, the user accepts a sandbox, production gets its entry, and the cart and address tests add `production` to their names. The declined-card test adds `staging`, and never `production`.

**Why from the first day:** an e2e repository that can only start things here has to be rebuilt once a product goes live, and by then every flow test assumes that it may make data and reach every service directly.

## A workspace set up the old way

An older workspace can have a spec repository, such as `<project>-specs`, and an e2e repository that holds the product's tests, such as `<project>-e2e`. In the end, the spec repository is gone: everything in it has moved, or was dropped on purpose. The e2e repository stays. Don't delete, move, or rewrite either repository on your own. Say what you found, and propose the move as changes of their own:

| What the old workspace has | Where it goes |
| --- | --- |
| A feature document's rules about what a user sees, and its journey map | Steps of flow tests, each with its ID and description. In the e2e repository while the product has no mock for that story, and in the frontend repository once it has one |
| Its rules that no screen shows | Titles of backend tests |
| Contracts | The backend repository's contract |
| A decision record that still holds | The message of the commit that moves its feature, as a [decision record](writing-specs.md#write-a-decision-record) with the date of the old one |
| A decision record that no longer holds | Nowhere. The old repository's history still has it |
| Pages about the architecture and the deployment | Nowhere as files. `--from-code` draws both from the code, as tabs of the flow map, with the [architecture-map](../../architecture-map/SKILL.md) skill. A sentence that the code can't show is a rule: it goes to the test that proves it, or the user decides where it lives. A promise about a release, such as what a rollback never undoes, goes in the README, where the Deployment tab shows it beside the release steps that it reads from the code |
| Other architecture pages, such as a domain model or a data card | Nowhere. The code says how it's built, and `--from-code` draws its calls |
| Research | Nowhere, apart from a number that a moved decision argues from |
| The e2e repository's flow tests | They stay, and walk the real product. A story moves to the frontend repository once the product has a fake for it, and walks the mock from then on |
| The e2e repository's start scripts, and their own tests | They stay, as [The e2e repository](#the-e2e-repository) describes |
| An e2e repository that can walk only on this machine | It learns the other environments, as [Set it up for every environment](#set-it-up-for-every-environment) describes: an entry for each one, and flow tests that name where they may run. That's a change of its own |

> Example: an old workspace's page for Sign in has the rule `AUTH-004`, and the e2e repository already walks Sign in on the real product. `AUTH-004` becomes the description of that walk's step, in the e2e repository, and the page can go. The step moves to the frontend later, with the first change to Sign in, which writes its fake.

- **Keep each rule's ID when it moves,** so the tests that name it still point at it.
- **Move one story at a time,** each as a change with its own review.
- **Show what would be dropped before it's dropped.** List each page that goes nowhere, with one line on what it says, and let the user take out what they still want.
- **Remove the spec repository last,** when nothing in it is still needed, and only with the user's OK for that exact step. Say what removing it deletes: its worktrees, its branches, and its history on this machine. Archiving it instead keeps the history.
- **Until the user agrees,** work in that workspace as its repositories' READMEs say.

**Why not on your own:** a spec repository can hold decisions that exist nowhere else. Moving one breaks every link to it, and deciding where a fact lives is the user's call.
