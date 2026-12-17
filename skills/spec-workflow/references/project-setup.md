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

Nothing else about the product is kept in a file of its own. [One owner for every fact](writing-specs.md#one-owner-for-every-fact) says where each kind of fact lives. The README of each repository that this workflow creates says what the product is, and for whom, in a few lines, and holds nothing else.

**Why no spec repository:** a spec in a repository of its own has to be kept in step with the code by hand, in every change. A story that is a flow test, and a contract that both sides are checked against, can't fall out of step without a test failing.

## Create a new project

1. **Confirm the project's name and the workspace folder.** Then ask the one question that decides the rest: will a person use the product through a web or mobile app, or will only other systems call it?
2. **Create the workspace's own files,** unless they exist: `WORK_RECORD.md` from [the work record template](../assets/work-record.md), a `WORK_HISTORY.md` with only a title, and `<project>.code-workspace` with a `folders` entry for each main checkout, sorted by path. Later worktrees are added to it as [Set up the new worktree](git-operations.md#set-up-the-new-worktree) describes.
3. **With screens, the frontend comes first.** [Start the frontend](frontend.md#start-a-new-frontend): web or mobile, then the technology, then the project with its mock. The first change then starts like any root change, in a worktree, and its first job is the first stories.
4. **Start the backend once those stories are accepted,** because its technology is chosen for what they need. [Start the backend](backend.md#start-a-new-backend): the technology, then the project and its local infrastructure. A product with no screens starts here.
5. **Set up the e2e repository** when the product has both a frontend and a backend, with the user's OK, as [The e2e repository](#the-e2e-repository) describes.

Each repository is created with `git init -b main` and no remote. Set `core.commentChar` to `;` in it right away, with `git config core.commentChar ";"`, so that no path removes a heading from a commit message. Its first commit on `main` holds the project as it was set up, and that commit's message holds the decision records of its technology. Don't add a remote, push, or create a hosted repository unless the user asks. **Why:** publishing is the user's call, and a local repository can be published at any time later.

## The e2e repository

`<project>-e2e/` is the one repository that runs the real product, with all its services together. It is also the product's live document: on its default branch, its flow tests say what the product does as it is merged, story by story, and its flow map shows it. Every walk of the real product goes through [`--from-code`](spec-from-code.md#one-gate-four-kinds-of-run): its first run writes that document, a run in a change's worktrees changes it, and a catch-up, when the user asks for one, keeps it true. It has two jobs:

| Job | What it holds | Who uses it |
| --- | --- | --- |
| Start the real product on this machine | Scripts that start every service, with the local infrastructure, and those scripts' own tests | The user, to try a change by hand, and a walk on this machine |
| Walk the real product | Flow tests, and what each environment needs: its facts in a file of its own, and its secrets in the untracked `.env` | A [`--from-code`](spec-from-code.md) run, a change to a story that has no mock, and a catch-up on the default branch |

```mermaid
flowchart TD
    Need[The real product is needed] --> Who{Who walks it?}
    Who -->|The user, by hand| Kind{What is the frontend?}
    Who -->|A flow test| Env{Which environment?}
    Kind -->|A web app| Web[Start every service, and give the user the local address]
    Kind -->|A mobile app| Device{Is the user's device connected?}
    Device -->|Yes| Install[Start every service, put the app on the device, and say it's ready]
    Device -->|No| Ask[Ask the user to connect it]
    Env -->|This machine| Local[Start every service, then walk in a test browser or on an emulator]
    Env -->|Production's sandbox, or a test environment| Remote[Start nothing, and walk at the address in the environment's file]
```

- **It starts every service that the product needs,** in the right order: the local stand-ins, each backend service, and the frontend. One command does it.
- **It takes the change's name,** and starts that change's worktree of each repository, or the parent's where the change has none, such as `./run.sh setup 001-initial-call-feature`.
- **Run with no argument, or a wrong one, it says how it's used:** what it takes, such as `setup <change>` and `test <environment>`, and each environment that has a file. Its own tests check that text, so it can't fall behind the command.
- **A try by hand is the user's own:** a web app at a local address, in their own browser, and a mobile app on their own device, connected by cable or over the network. No script and no agent taps through it.
- **A walk is a flow test's:** in a test browser or on an emulator, never on a person's phone. It runs where [Choose where to walk](spec-from-code.md#choose-where-to-walk) says: in production's sandbox, in a test environment, or on this machine.
- **Its flow tests walk only the real product,** and only for a story that has no mock yet. A story that is decided on a mock has its flow tests in the frontend repository, and no change waits for a walk of the real product.
- **A change to a story without a mock goes through `--from-code` too:** a run in the change's worktrees, which include a worktree of this repository with the change's name, as [Name the branch and folder](../SKILL.md#name-the-branch-and-folder) says. It rebuilds the flows that the change's code serves, and walks the real product [where the change's commits run](#walk-a-change-where-its-commits-run). Someone else's pull request is walked the same way, as if it were the user's change.
- **Its branch lands once its flows were walked on the change's code:** with the change where the walk came before the merge, and after the merge where a test environment had to run it first. Until then, the default branch keeps saying what the merged product does. After the landing, the change's worktrees and its map are removed, as for any change. A pull request that is closed without a merge leaves nothing here.
- **A story gets a mock only when the user asks for one,** such as to decide new screens before anything is built. That change starts by writing the story's part of the contract and its fake, and moving its flow tests to the frontend, unchanged, as their spec IDs and descriptions say. The user checks that the map looks the same. Then the change goes on as usual, on the mock.
- **A catch-up on the default branches runs only when the user asks.** After pulling the product's repositories to their newest commits, it walks again on an environment that runs them, as [Rebuild only what changed](spec-from-code.md#rebuild-only-what-changed) says, and draws the walk into the default branch's map. The map keeps its newest 5 runs to compare, as flow-tests' [Compare two maps](../../flow-tests/SKILL.md#compare-two-maps) says. A flow that fails after a catch-up is a finding: the product changed, so the story changes with the user's OK, or the product has a bug.
- **It holds no backend test.** Those stay in the backend repository. A `--from-code` run's flow tests of an API aren't backend tests: they call the running product from outside, so they live here.
- **Its own scripts have tests,** and those replace every real start with a stub, so testing them starts nothing.
- **It stops only what it started.**
- **Its secrets stay in its untracked `.env`,** and its `.env.example` names each key without its value. An account for trying or walking is made for that purpose, and is never the user's own.
- **It changes like any other repository:** in a worktree of the change that needs it, such as one that adds a service to start.

Set it up with the user's OK, when the product has both a frontend and a backend, or at the first `--from-code` run of a product. That holds for a product that has an e2e suite of its own too: the run's flow tests are written from scratch here, as [The product plays the mock](spec-from-code.md#the-product-plays-the-mock) says.

> Example: once the call feature is built, `./run.sh setup 001-initial-call-feature` starts the local stand-ins and the backend from `backend-001-initial-call-feature`, and puts the app from `frontend-001-initial-call-feature` on the user's phone. The user makes a call, and says what they found.

> Example: `--from-code the checkout` of a shop with three backend services. No test environment exists, so `./run.sh test local` starts the stand-ins, the three services, and the web app on this machine, and the flow tests walk the checkout in a test browser.

**Why the change stays here:** a product that was built another way has no mock, and writing one for a large product is a project of its own. Its stories were rebuilt from the real product, so a change to them is shown the same way: on the real product, running the change's code. What it gives up is deciding the screens before anything is built, which is why a mock is still one request away.

**Why one repository for both:** trying by hand and walking with a test need the same thing, the whole product running, and starting many services in the right order is work that shouldn't be written twice. A frontend repository can't hold it: it knows one app, and the product can have several, with several services behind them.

**Why by hand, on a real device:** the flow tests already show the journey, and the backend's tests show each part alone. What's left is how the real product feels in the hand: its speed, its sound, and its look on a real screen. A person judges that better than a script, and a real phone shows it better than an emulator.

### Set it up for every environment

A new e2e repository can walk in all three environments from its first day, even when only this machine is in use yet. Production and a test environment are then one entry away, and need no rebuild.

- **One command walks, and takes the environment's name,** such as `./run.sh test local`, `./run.sh test staging`, or `./run.sh test production`. Only `local` starts anything. The others walk at the address that their entry gives. Run it through flow-tests' [`walking.py`](../../flow-tests/SKILL.md#a-walk-that-is-running), such as `walking.py <map folder> --environment staging -- ./run.sh test staging`, so the map shows the walk while it runs.
- **Each environment is one entry: a file of its own,** such as `environments/staging.yaml`, which the command reads. It holds the environment's facts, as [Choose where to walk](spec-from-code.md#choose-where-to-walk) lists them. Its address is one of them, and lives nowhere else: only its secrets stay in the untracked `.env`, such as `STAGING_BUYER_PASSWORD`. An environment without an entry can't be walked. The README names no environment.
- **Each flow test names the environments that it may run in,** and the command runs only those. A path that production's sandbox doesn't cover never names production, so no run can walk it there by mistake.
- **The command refuses production** until its entry holds the sandbox that the user accepted.
- **A helper that makes test data refuses to run in production.** There, a flow test uses only what the sandbox holds. In a test environment and on this machine, it makes what it needs on the way.
- **A run notes where it walked:** the environment, and the commit of each service there, read from the product, such as from a version route. On this machine, that's each worktree's commit. The notes stay with the run's pictures, as `walk.json`, and the flow map tags the run with its `environment`.
- **`./run.sh commits <environment>` says the commit of each service there now, and walks nothing,** read as the notes are. Each product reads them its own way, such as from a version file or a deploy record, so the environment's entry says how. It reads production's entry too, even before a sandbox, since a version file or a deploy record in a Git repository walks nothing. So production can get an entry early that says only how to read its commits. The command's last line holds the `--environment` and `--at` arguments of flow-tests' [`pin_map.py`](../../flow-tests/SKILL.md#a-map-pinned-at-commits), for [an incident](spec-from-code.md#one-gate-four-kinds-of-run).

  > Example: `./run.sh commits production-eu01` says `server: 1.19828501.0, commit 41593b6d445c, deployed 2026-12-11T14:37:06.178Z`, read from the deploy record in `argocd-automation-state`, and the client's version from its public `client-build.json`, which its tag turns into a commit.
- **The scripts' own tests replace every start and every address with a stub,** so testing them starts nothing, and walks nothing anywhere.

> Example: a shop's e2e repository is set up before the launch, with one entry, `local`. Its checkout tests name `local` only. After the launch, the user accepts a sandbox, production gets its entry, and the cart and address tests add `production` to their names. The declined-card test adds `staging`, and never `production`.

### Walk a change where its commits run

A change's flow tests are only true of the change's code. So a walk of a change runs only where the environment runs the change's commits. This is the base order:

```mermaid
flowchart TD
    Walk[A walk of a change] --> Test{Is there a long-running test environment, such as staging?}
    Test -->|Yes| Composable{Can it run the branch of every service that the change touches beside the others?}
    Composable -->|Yes| Before[Deploy the change's services there, walk, then merge]
    Composable -->|No| After[Merge, wait until the environment runs the merge, then walk there]
    Test -->|No, or the project prefers this machine| Local{Does the product start on this machine?}
    Local -->|All of it, or the part that the change touches| Here[Start the change's worktrees here, walk, then merge]
    Local -->|No| Read[Read it from the code, and say so]
```

- **Only the repositories that the change touches have a worktree.** Every other service runs as the environment has it: the version that a test environment runs, or the main checkout on its default branch on this machine. So a change that touches one service runs that service from its worktree, and the rest as they are.
- **A composable test environment comes first:** a long-running one, such as staging, where a branch's version of a service runs beside the others, and a walk is routed to it, such as by a header. Its file in `environments/` says how to deploy a branch's service there, and how to route a walk to it. Walk there before the merge, and merge once the walk looks good.
  - **It's decided for each change, from the services that the change touches.** An environment can run the branch of one service and not of another, so each service's entry in its file says how its branch gets there, if at all: as its own build beside the others, as a build that the walk picks, such as a frontend's version, or from its worktree on this machine, routed in. A change walks there before its merge only when every service that it touches has a way. Otherwise it walks after its merge, as below, and the run says which service kept it from walking earlier.
  - **A deploy runs commits that are pushed and built.** Push the change's branch and deploy it, each with the user's OK, and wait for its build.
  - **A part that can't run there may run from its worktree on this machine,** against that environment, such as a frontend.
  - **Remove what was deployed** once the change has landed, or the walk is given up.
- **Without one, a test environment walks the change after its merge.** It runs one version of each service, so the change is merged first, as any change is, and walked once the environment runs the merge. The e2e repository's worktree and the change's map stay until then. What that walk finds is a finding against merged code, and its fix is a new change.
- **Without a test environment, this machine takes its place,** before the merge. The same holds where the project prefers this machine. Here it's best effort: start what starts, say which service couldn't, and read what depends on it from the code.
- **The walk checks the commits first, of the services that the change touches.** It reads the commit of each from the environment, as a run's notes do. Before the merge, that must be the head of the change's worktree. After the merge, it must hold the merge. Otherwise the walk refuses, and names each service and both commits. Every other service is only noted, since a test environment can run an older version than the default branch.
- **Production is never the place for a change.** It runs the change only once it's released, and its sandbox is for a run on the default branches.
- **After the landing, a catch-up shows the change where users have it.** The change's worktrees are gone by then, so this is a run on the default branches, as [Choose where to walk](spec-from-code.md#choose-where-to-walk) says: in production's sandbox where there is one, and otherwise in the test environment, best effort. It runs only when the user asks. Say after a landing that one is due, and start none.
- **A pull request and a point in time are never merged for a walk.** They walk in a composable test environment, or else on this machine, best effort. Without both, a pull request waits for its merge, and a point in time is read from the code.
- **Each run says where it walked.** The walk's command writes `walk.json` beside the run's pictures, and the flow map tags the run's row with its `environment`, such as "staging", as flow-tests' [table of runs](../../flow-tests/SKILL.md#compare-two-maps) shows.

> Example: a change named `pause-limit` touches the backend only. Staging can run a branch's backend beside the merged one, so the run pushes and deploys `backend-pause-limit` there, and `./run.sh test staging pause-limit` walks the change's flow tests from `shop-e2e-pause-limit`, routed to that backend. Without the deploy, the same command refuses: staging runs the backend at `6ace5c4`, and the change is at `8d41e07`. The walk looks good, so the change merges, and its row on the map is tagged "staging".

> Example: the same change in a product whose staging runs one version of each service. The backend's change is reviewed and merged. Once staging runs the merge, `./run.sh test staging pause-limit` walks from `shop-e2e-pause-limit`, and the e2e repository's branch lands. A week later the release is out, the user asks for a catch-up, and the pause flows walk again in production's sandbox: the newest row is tagged "production, staging".

> Example: the same change in a product with no test environment. `./run.sh test local pause-limit` starts `backend-pause-limit` and the web app from `frontend` on `main`. The payment service doesn't start on this machine, so the run says so, and reads the two flows that pay from the code.

> Example: a second change, `refund-limit`, touches the backend and the payment service. Staging can run a branch's backend beside the merged one, but not the payment service's, so the change merges first, and walks in staging once staging runs both merges. The run says: "Walked after the merge: payment-service can't run a branch in staging."

**Why a base, and not one rule:** every project releases its own way. One can deploy a branch in a minute, another only merged code, a third nothing before a release. So follow this order as far as the project allows. Where the project needs another one, ask the user, and write what differs in the environment's file.
**Why from the first day:** an e2e repository that can only start things here has to be rebuilt once a product goes live, and by then every flow test assumes that it may make data and reach every service directly.
