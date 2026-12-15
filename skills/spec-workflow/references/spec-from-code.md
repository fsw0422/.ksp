# Spec from code

Use this page when the user asks to understand existing code, with `--from-code` and a named scope. It's for code that nobody here has seen before, or that has no stories. A run rebuilds what this workflow would have left behind, had it built that code from the start, and it draws the architecture from the code. For that scope, the usual direction turns around: the product as it runs at one commit is the source, and the run writes down what it does today. Once the user accepts that, the usual direction applies again. Without a scope, map the whole product first, as step 2 describes, and let the user pick where to look first.

```text
$spec-workflow --from-code the Review feature           in Codex
/spec-workflow --from-code the Class screens            in Claude Code
/spec-workflow --from-code                              maps the whole product first
/spec-workflow --from-code this change                  in a change's worktrees: what the change does
/spec-workflow --from-code PR 63255                     someone's pull request, as if it were my change
/spec-workflow --from-code catch up                     the default branches again, after a pull
/spec-workflow --from-code the Class screens, 6 months ago against now
```

Every walk of the real product goes through this gate, whether the code is new to the user, in progress, or someone else's: [One gate, four kinds of run](#one-gate-four-kinds-of-run) says how each differs.

| What this workflow leaves behind | How a run rebuilds it |
| --- | --- |
| The stories: flow tests whose steps have spec IDs and descriptions, on the flow map | By walking the real product, one story at a time, with flow tests that the run writes from scratch in the e2e repository, in the best environment it can safely be walked in |
| An API's specs: steps of text, with spec IDs and descriptions | By calling its routes on the real product, one path at a time |
| The contract | Not in a run. The walks run the real frontend against the real backend. A story's part is written when the story gets a mock |
| The reasons, in commit messages | It can't. It reads what the history says, and says where the history is silent |
| The mock | Not in a run. A story gets its fake only when the user asks for one, as [The e2e repository](project-setup.md#the-e2e-repository) says |
| No page about how the code is built | It draws the architecture from the code, in a tab of the map, and a sequence page for the rules of each path, which opens from their spec IDs |

Each thing the product does takes one of these paths:

```mermaid
flowchart TD
    Found[Something the product does] --> Seen{Can a user or another system see it?}
    Seen -->|No| Skip[No rule: an internal detail]
    Seen -->|Yes| Clear{Is it clear what it does?}
    Clear -->|No| Ask[A question for the user]
    Clear -->|Yes| Odd{Does it look unintended?}
    Odd -->|Yes| Finding[A finding: keep it as built, or fix it later]
    Odd -->|No| Rule[A rule with an ID, a description, and its evidence]
```

**Why a switch:** a normal change is decided on a mock before any code exists. Here the code came first, and nobody here chose what it does. So the user asks for the opposite on purpose, for one scope, and decides everything that looks wrong before accepting the result.

## One gate, four kinds of run

A run always does the same thing: it reads the code at some commits, walks the product that runs those commits, and writes what it sees as flow tests in the e2e repository. What differs is which commits are under test. That decides where the walk can run, and what happens to the run's work afterwards.

| Kind of run | The commits under test | The e2e repository's worktree | Afterwards |
| --- | --- | --- | --- |
| **The default branches:** the first run of a scope, and each catch-up after it | The ones that the environment already runs | Named after the run, from the default branch | Lands once the user accepts it. The map keeps its newest 5 runs |
| **A change:** the user's own work in progress | The change's worktrees, and the default branch of every repository that it doesn't touch | The change's name, as [Name the branch and folder](../SKILL.md#name-the-branch-and-folder) says | Lands once it was walked: with the change, or after its merge where the test environment had to run the merge first. Then the worktrees and the change's map are removed, as for any change |
| **A pull request:** someone else's work, to see its flow on the screens | The pull request's branch, checked out here as a worktree, as if it were the user's change | The pull request's branch name | Lands if the pull request is merged. Otherwise everything is removed when the review is done |
| **Two points in time:** how a scope changed, such as between 6 months ago and now | Each repository's commit at each point | One for each point, named after it, such as `main-2026-06` | Never lands. Each point's map stays until the user asks to remove it |

```mermaid
flowchart TD
    Run[A run] --> Deployed{Does an environment already run the commits under test?}
    Deployed -->|Yes: the default branches| Order[Production's sandbox, then a test environment, then this machine]
    Deployed -->|No: a change, a pull request, a point in time| Composable{Is there a test environment that runs the branch of every service that the commits touch, beside the others?}
    Composable -->|Yes| Deploy[Deploy the services there, and walk at its address]
    Composable -->|No| Kind{Is it the user's own change, in a product with a test environment?}
    Kind -->|Yes| After[Merge, then walk in the test environment once it runs the merge]
    Kind -->|No| Local[This machine, best effort]
```

- **The default branches walk where [Choose where to walk](#choose-where-to-walk) says:** production's sandbox, then a test environment, then this machine.
- **A catch-up runs only when the user asks for one.** No pull, commit, or landing starts one. An active repository gets many commits a day, and a walk of each tells the user little: the user picks the moment.
- **A change, a pull request, and a point in time walk where their commits run,** as [Walk a change where its commits run](project-setup.md#walk-a-change-where-its-commits-run) says. First in a test environment that can run the branch of every service that the commits touch beside the others, and route a walk to them, before any merge. Without one, the user's own change is merged and then walked in the test environment, once that runs the merge. With no test environment, and for a pull request or a point in time, it's this machine, best effort. Never in production, which runs a change only once it's released.
- **Each run says where it walked.** The flow map tags its row with the environment, such as "staging", so a walk before a merge and a catch-up after it can be told apart.
- **Each of them rebuilds only what its commits changed,** as [Rebuild only what changed](#rebuild-only-what-changed) says: the flows that the changed files serve, and a new flow for new code that a user can reach.
- **A pull request is a change that someone else wrote.** Make a worktree of its branch in each repository that it touches, and of the e2e repository under the same name, with the [git-worktrees](../../git-worktrees/SKILL.md) skill. Then run as for a change, and show the map compared with the default branch's. The run changes nothing in the pull request, and posts nothing there without the user's OK.
- **Two points in time are two runs, compared.**
  1. Find each repository's commit at each point: the newest commit of its default branch before that date, or the release that ran then, where the product tags its releases. List the commits between the two points that touch the scope's files, across the repositories: they explain what the comparison shows.
  2. For each point, make a worktree of each repository at its commit, and of the e2e repository, all under the point's name. Start the point's map from the default branch's map, with `--parent`.
  3. Correct the flow tests in that worktree to what the product did then, from the code at those commits and the walk: a flow whose screens didn't exist yet is removed there, and a step that showed something else is rewritten. Walk every flow with `--all`.
  4. Show the comparison between the two points' maps, or between a point and the default branch's map for "now", with the commits from step 1 beside what changed.

  A point's map is a map of its own, so it doesn't count toward the 5 runs that the default branch's map keeps. An old commit often can't be brought up any more: say so, read that point from the code, and say which side of the comparison was walked and which was read.

- **An incident is one point in time: now, in one environment.** The user wants the map of the code that runs where it happened, such as production's.
  1. Ask which environment, if the user didn't say. Read its commits with the e2e repository's `./run.sh commits <environment>`, as [Set it up for every environment](project-setup.md#set-it-up-for-every-environment) says, or ask the user for each commit, such as a release tag or a build's commit. Never read one from production's systems: a deploy record in a Git repository and a public version file are fine.
  2. Check out each repository that the incident touches at its commit, with the git-worktrees skill's [`add <repo> --at <commit or tag>`](../../git-worktrees/SKILL.md#check-out-a-commit), also one that the map's pages read no code of. Read and link the code there. A release tag works as it is, and a commit that the checkout lacks is fetched first.
  3. Pin the default branch's map at them with flow-tests' [`pin_map.py`](../../flow-tests/SKILL.md#a-map-pinned-at-commits), with the arguments that the command's last line gives. That walks nothing. The copy's code links open the code that runs there, and its report says what the default branch has that doesn't run there yet, such as a fix that's merged but not deployed.
  4. Read each place that the report lists again, with the [architecture-map](../../architecture-map/SKILL.md) skill, then draw the copy.
  5. Walk only where the screens may differ, and where those commits run: a test environment that runs them, or production once its sandbox is accepted, as [Choose where to walk](#choose-where-to-walk) says.

  The pinned map never lands. Remove it with `pin_map.py --remove` once the user asks. The checkouts that no map names go by themselves once they're a week old, at the next `stale_maps.py --draw`.

> Example: "an incident in production-eu01: walk me through what runs there". `./run.sh commits production-eu01` says server `41593b6d445c` and client `f55ac736a244`. The `main` map pinned at them says `origin/master has 12 commits that it lacks` for `server`, and moves 25 of its 1004 places to their lines there.

> Example: `--from-code the idle session timeout, 6 months ago against now`. The run finds `client` at `3f2a9c1` and `server` at `77be012` for 2026-06-10, makes `client-main-2026-06`, `server-main-2026-06` and `authn-e2e-main-2026-06`, and walks them on this machine. The comparison shows 9 flows added since, and the warning's words edited, beside the 4 commits that did it.

**Why one gate:** a walk of the real product needs the same care whoever wrote the code: the commits it walked are named, what looks unintended is a finding, and what can't be walked is read and said so. One way in keeps that, and the kind of run only picks the commits.

## Words used here

| Word | Meaning | Example |
| --- | --- | --- |
| As built | What the product does today, whether or not anyone meant it | A Class can be paused 5 times |
| Walk | A flow test's run through the running product, with a picture of each step | Sign up, then verify the email |
| Environment | Where a walk runs: production inside a sandbox, a long-running test environment, or this machine | The shop's staging |
| Sandbox | The accounts and the data in production that a walk may touch, set up so that no real customer and no real data is reached | A test account with a dummy card |
| Side effect | What a step does beyond the test account's own data | A charge, an email, a lower stock count |
| Product's own test | A test that the product's repositories already hold. A run reads it last, and never changes it | `pause.spec.ts`, in the web app's `e2e-tests/` |
| Evidence | Where a rule was seen: the flow and its step, with the environment that walked it, or the file and the symbol, and the product's own test that checks it, if one does | "Pause a Class", step 3, in staging, and `canPause()` in `PauseLimit.ts` |
| Proven | A rule that a flow test of the run shows | A flow test's step shows "3 pauses left" |
| Read | A rule seen in the code that no flow test of the run shows | The limit is in the code, but no flow test reaches it |
| Finding | Something the product does that looks unintended, code that nothing calls, or one of the product's own tests that is out of date | A credit is charged twice when a resume fails |
| Question | Something the code doesn't make clear | Two code paths that set different Pause limits |
| Part | One named piece of code, or something outside the code | `AudioService.load`, or the audio store |

[Writing specs](writing-specs.md) has the words for stories, paths, steps, spec IDs, and descriptions.

## What a run may change

- **Flow tests, in the [e2e repository](project-setup.md#the-e2e-repository),** for the named scope.
- **Each environment's file in the e2e repository,** with production's sandbox, and the names of its keys in `.env.example`. Its README stays a few lines.
- **The branch's map folder, outside every repository:** its flow map, the architecture page, and the sequence pages. A change's map is [its own](../../flow-tests/SKILL.md#a-changes-map), so its flows never reach another branch's map before it lands.
- **Nothing in the product's own repositories.** Its tests stay as they are: no spec ID in a title, no new step, and no recorder. Its code gets no test ID, and its backend gets no contract.
- **No page in a repository** about a decision, or about how the code is built.
- **No behavior.** What the product does stays as it is, including what looks like a bug.
- **Nothing outside the scope.** A second scope needs its own request.

A story that the user accepted before stays as it is. Where the product differs from it, that's a finding. Don't overwrite it.

**Why no fixes:** a run that reads and fixes at once leaves nobody able to say what the product did before. Writing down the product as built comes first. A fix is then a normal change against it.

## The product plays the mock

A product that was built another way has no mock: nothing stands where its backend is. So the run's flow tests walk the product itself, as it runs today, with its real backend behind it.

- **The flow tests live in the [e2e repository](project-setup.md#the-e2e-repository),** always, set up with the user's OK. That holds for a product that has a test suite of its own too. Without that OK, the run writes no flow test anywhere, and only reads the code. A run writes nothing into a repository that it only came to read.
- **Write them from scratch, and trust nothing that the product's own tests say.** Read the code, walk the product, and write what the walk shows. A flow test that is written beside an existing test, in its style, tends to agree with it.
- **Use the product's own tools to walk, where they work from the e2e repository:** its test framework, its ways to make test data and to sign in, and its helpers that find or drive a screen. A tool only gets the walk to a screen: what the product does there shows in the walk's pictures, whatever the tool. A helper that checks something is a test: write that check yourself, from what the walk shows. A helper that passes several screens of the scope in one call hides the screens between: drive those step by step, so each one gets its picture. Outside the scope, such as the sign-in on the way, a helper may pass as many screens as it likes.
- **Learn a tool from its own documents and code.** Where that needs an example, read a test of another feature, never one of this scope.
- **Where a tool runs only inside the product's repository, do without it.** Run the flow tests with the platform's own runner, take from the product only what makes the test data, such as a call to its API, and say which tools the run couldn't use. **Pin each tool that you take,** to the commit that the environment runs, or to an exact version, and write it down in the environment's file.
- **Read the product's own tests of the scope last,** as [Compare with the product's own tests](#compare-with-the-products-own-tests) describes. They then show what the run missed, and the run shows where they are out of date.
- **The e2e repository also starts the services,** when a walk runs on this machine and the product has no start script of its own.
- **A web app is walked in a test browser, and a mobile app on an emulator,** as [Frontend](frontend.md#walk-every-path) describes.
- **Find a view by what a user sees, or by a test ID that it already has.** Where it has neither, find it by its place on the screen, and name it to the user: a new test ID is a change to the product, for its owners to make.
- **Load the platform's skill before you write or run a flow test that walks a screen:** [web-browser-tests](../../web-browser-tests/SKILL.md) for a web app, or [android-device-tests](../../android-device-tests/SKILL.md) for an Android app, each with [flow-tests](../../flow-tests/SKILL.md). It holds what this page doesn't repeat: keep the app's animations on, take each step's picture once the screen stands still, and record beside the test, so the map shows a clip of each step where something happens. This holds when the flow tests run on the product's own framework too: take the runner and the test data from the framework, and take the pictures and record the way the skill says. For a platform with no skill of its own, load flow-tests alone.
- **Never write a fake backend to find out what the product does.** A fake answers only what its author knew, so a walk on it shows only the scenarios that the code's reader already found. The real backend also shows the ones nobody expected.
- **When the product can't be walked anywhere safely, only read it.** Say so. Its rules are then read, not proven, and the run has no map.

A story that a run rebuilt stays in the e2e repository, also when it changes: a change to it goes through a run of its own, in the change's worktrees, as [One gate, four kinds of run](#one-gate-four-kinds-of-run) says. A story gets its fake only when the user asks: one story at a time. Its flow tests then move from the e2e repository to the frontend, with their spec IDs and descriptions, and walk the mock from then on. That change also writes the story's part of the contract, in the backend repository.

> Example: a web app had a suite of browser tests in `e2e-tests/`, with one test of the feature already. The run wrote its 12 flow tests in the e2e repository, from the code and the walks, and used the suite's framework only to make a test account. Then it read that one test for the first time: a flow already showed what it checks, and the other 11 showed things that the suite doesn't check.

> Example: a run wrote its own picture helper for a product's browser tests, and turned the animations off to get steady pictures. Every test passed, but the map showed only stills. With web-browser-tests loaded, the same tests keep the animations on: its recorder takes each picture once the screen stands still, and the map shows a clip of each step where something happens.

> Example: reading the code, Home lets a verified learner start a Class. A fake written from that reading would hand the learner a credit. The real backend gives a new learner none, so the start stays disabled, and only the walk on the real product shows that screen.

## Choose where to walk

This order is for a run on the default branches, whose commits the environments already run. A change, a pull request, and a point in time walk where their own commits run, as [One gate, four kinds of run](#one-gate-four-kinds-of-run) says.

The truest picture of a product is the one its users have: production. A walk there must never reach a real customer or real data, so it stays inside a sandbox that is designed first. Where that can't be done, fall back: to a long-running test environment, and from there to this machine.

```mermaid
flowchart TD
    Start[A scope to walk] --> Prod{Is there a production yet?}
    Prod -->|No| Test{Is there a long-running test environment?}
    Prod -->|Yes| Design[Design the sandbox: each side effect, its risk, and its fix]
    Design --> Box{Can production be sandboxed?}
    Box -->|Yes, all of it| WalkProd[Walk in production, inside the sandbox]
    Box -->|Only in part| Mark[Walk the safe part in production, mark the rest, and ask the user]
    Box -->|No| Test
    Mark -->|The user sends the rest on| Test
    Mark -->|The user leaves it| Read[Read it from the code, and say so]
    Test -->|Yes| WalkTest[Walk there, and make test data on the way]
    Test -->|No| Local{Does the product start on this machine?}
    Local -->|Yes| WalkLocal[Walk here, and make test data on the way]
    Local -->|No| Read
```

| Environment | Walk there when | Test data |
| --- | --- | --- |
| Production, inside a sandbox | There is a production, and the user accepted its sandbox | Only what the sandbox holds |
| A long-running test environment, such as staging or QA | There's no production yet, production can't be sandboxed, or the user sends a marked part here | Made on the way: it's a sandbox by nature |
| This machine | There's no test environment, or it can't bring a branch up | Made on the way |

- **It's best effort.** Give each step the truest picture it can safely have. What no environment can bring up is read from the code, with the reason.
- **The user names each environment, and gives the way in:** its address, and its test accounts. Never guess an address, and never use a real person's account.
- **In production, the user signs the test account in,** by hand, in the test browser or on the emulator. The flow tests keep that session, and never sign in or out by themselves. Its password goes nowhere: not in `.env`, and not in a test. A path through the sign-in itself is walked with a pause, where the user types the password, or in a test environment.
- **Write each environment down before its first walk,** in a file of its own in the e2e repository, such as `environments/staging.yaml`, which [the walk's command reads](project-setup.md#set-it-up-for-every-environment), with its secrets in its untracked `.env`. Write down:
  - its address, and how to read the commit of each service that runs there, such as a version route
  - its test accounts, by name
  - how to steer its stand-ins: a scenario, a magic value such as a card number that is always declined, or a flag
  - its controls for time and limits, such as a clock that can be set
  - what a walk must not do there
- **Read the code at the commits that the environment runs.** A screen and the code beside it then belong together. Where two environments run different commits, say so.
- **On this machine, the e2e repository starts the real backend,** with its local infrastructure. A stub may stand in for one call to a third party, to bring up a branch that is already on the list, such as a provider that times out. Say which third parties have no stand-in.
- **A stand-in forces a branch that the code already showed. It never finds one.**

> Example: a shop's checkout. The cart, the address form, and the Pay screen are walked in production, with the sandbox's test account. Paying can't be sandboxed there, so the run marks it and asks. The user sends it to staging, where the payment stand-in declines the card `4000 0000 0000 0002`. "The payment provider timed out" has no switch in staging, so it's walked on this machine, with a stub. "A refund after 30 days" can't be brought up anywhere, so it's read from the code.

**Why production first:** it's the product that users have. A test environment can be ahead of it or behind it, with other flags and other data, and a walk there shows that environment.

### Design the production sandbox first

Before the first walk in production, find out what a walk could touch there, and fence it off:

1. **List every part with a side effect,** from the code: everything a step in the scope can do beyond the test account's own data. That's money that moves, a message that reaches a person, data that others share, such as a stock count or a ranking, a call to another system, such as a fraud check or the analytics, and anything that can't be undone.
   - **Follow each call out of the scope as far as the code goes:** an event on a queue, a webhook, a job that a step schedules, or a call to another service. Ask the user for the code of a service that isn't in the workspace.
   - **A call that leads where nobody read is a side effect,** with the risk "unknown". It's marked, like a part that no fix covers, until the user says what happens there.
2. **Write each part's risk and its fix,** in one table, and show it to the user.
3. **Ask the user for what only they can set up,** such as a dummy card at the bank, a test tenant, or an inbox of their own. Never make an account, a card, or data in production on your own.
4. **When the user already has a sandbox, take it,** and check it against the list: each part is either covered, or marked.
5. **Mark each part that no fix covers.** No walk touches it in production. Ask the user whether to walk it in a test environment instead, and from there on this machine. A part that the user leaves is read from the code.
6. **Wait until the user accepts the sandbox,** and write it down in production's file, beside its other facts: what it holds, and what is marked.

The table might look like this (made up):

| Part with a side effect | Risk in production | Fix |
| --- | --- | --- |
| Card payment | Real money moves | The user gets a dummy card from the bank, for the test account only |
| Order emails | A real customer gets mail | The test account's address is an inbox that the user owns |
| Stock count | A real product sells out | A test product that only the test account can see |
| Fraud check | The test account is blocked, and support is alerted | None: marked. The user sends the declined-card paths to staging |
| The `OrderPlaced` event | Unknown: no code in the workspace consumes it | None until the user says who does. Marked |

- **Stay inside the sandbox.** When a step would leave it, the walk stops there. Don't work around it.
- **Leave production as you found it.** Remove what a walk made, where the sandbox allows it, and say what stays.

**Why before any walk:** a walk taps real buttons. In production, one tap can charge a card or write to a customer, and that can't be taken back. A list made from the code finds those taps before a test does.

### Walk it

- **Walk a story's path where nothing fails first,** in the best environment it can have. Then walk each other path in the best environment that can bring it up.
- **Record where each step was walked:** its environment, and the commits that ran there, in the evidence file.
- **When two environments show the same step differently,** such as a flag that is on in staging and off in production, don't pick one. That's a question for the user, with both pictures.
- **Look at the commits again before you finish.** A long-running environment is deployed to while a run goes on. Walk a step again when its service moved.
- **Account for every screen and every branch on the list:** each one ends as walked, with where, or as read, with why. One that is neither is a gap, and the run names it.

## Write what the product does

- **Describe, don't improve.** Write what the product does today, not what it should do.
- **Write only what can be seen from outside:** on a screen, in a message, in a contract, or in saved data that something else reads. A helper, a cache, or a retry that nobody can notice gets no rule.
- **Take every number and every text from the product,** such as a limit, a timeout, or a message: from the picture where it shows, and from the code where it doesn't.
- **Keep the evidence beside the work record,** in `.spec-from-code/<change>/evidence.md`, with one row for each rule, and where its step was walked. Start each file's path with its repository's short name, such as `frontend/` or `backend/`, and never with a worktree's folder: a file then has the same path in every worktree, so a changed file can be looked up. A file path in a test's description is out of date after the next refactoring. The table of findings reads it, and it goes to the Trash after the merge.
- **Say whether each rule is proven or read.** A rule that no flow test shows is still a rule, but the table names it as read. The product's own tests never make a rule proven: the evidence only names them.
- **Use the code's own names, and ask.** The names of stories and domain terms are decisions. Propose the names the code uses, and flag two names for one thing, as [Map domain language into code](../SKILL.md#map-domain-language-into-code) describes.
- **Never turn a finding or a question into a rule.** A step that shows one gets its picture and a plain name, and no spec ID, no description, and no check, until the user decides.
- **Don't read a target from the code.** How fast an operation was meant to be isn't in the code. Leave that to the user.
- **Read the reasons from the history, and make none up.** `git log` on a file lists the commits that shaped it, as [Read the decisions](writing-specs.md#read-the-decisions) shows, and their messages may say why. Quote what they say, with the commit. Where they say nothing, the reason is unknown, and the run says so.

> Example: the product lets a Class pause 5 times, and a walk shows it. That's a rule, and it's proven. It also charges a credit twice when a resume fails. That looks unintended, so it's a finding. The user decides: keep it as built, or fix it later.

## The run

1. **Fix the scope and the commits.** Name the scope in the user's words, each repository it covers, and the commit of each one that is read. In production or a test environment, that's the commit that runs there. Record them in the work record. Then make the run's worktrees under one change name, such as `idle-timeout-read`, as [Name the branch and folder](../SKILL.md#name-the-branch-and-folder) says: one of each repository that it reads, at the commit that it reads, and one of the e2e repository, from its default branch. The flow tests are written, walked and committed in the e2e repository's worktree, and the map's `--tests` names that worktree, never the main checkout. Its branch lands like any change's, by a squash, once the user accepts the run.
2. **Map it from the outside in,** from the code. List what can be reached from outside: screens, routes, jobs, messages, saved data, and switches in the configuration. Count the product's own tests beside them, by file, without reading what they check. Group the list into stories, and show it to the user, who confirms the names and the order. Every screen and every branch on this list is later accounted for: walked, or read.
3. **Choose where to walk,** as [Choose where to walk](#choose-where-to-walk) describes, and say what that needs, such as a test account. Design production's sandbox before any walk there, and write each environment down.
4. **Walk each story's path where nothing fails,** as a flow test in the e2e repository, written from scratch, whose steps have plain names and no spec IDs yet. Load the platform's skill first, as [The product plays the mock](#the-product-plays-the-mock) describes. Draw the flow map, and open it. This is the user's first look at the whole scope.
5. **Take one story at a time,** in the order the user confirmed. Walk its other [paths](writing-specs.md#paths-and-edge-cases): one for each branch that an environment can bring up. A branch that none can, such as a link that expires after 15 minutes, is read from the code, with the reason why no flow test walks it.
6. **Write its rules.** Give each step its spec ID and its [description](writing-specs.md#write-the-description-for-the-user): from the picture for what the screen shows, and from the code for what stands behind it. A rule that no screen shows gets a step of text, where a call from outside can show it, such as a call to the product's API. Otherwise list it as read.
7. **Read the code once more, from the rules' side.** Check each description against the code that its evidence names, and correct a description that says more than the product does.
8. **Draw the story's sequences,** as [Draw the sequences](#draw-the-sequences) describes: one page for the rules of each path, with the calls that cross the network. The map opens each from its rule's spec ID.
9. **Compare with the product's own tests,** as [Compare with the product's own tests](#compare-with-the-products-own-tests) describes. Each thing that they check in this story ends as covered by a step, or as a row of the table.
10. **Draw the architecture,** after the first story and after the last, as [Draw the architecture](#draw-the-architecture) describes. The stories between skip this step.
11. **Show what you found, and let the user decide,** as [Decide each finding](#decide-each-finding) describes.
12. **Finish and ask.** Apply the decisions, run the flow tests again, [draw their clips](../../flow-tests/SKILL.md#draw-the-clips-and-sheets), and draw the map again. Show the table once more with its decisions, quote each description that changed, and ask the user to accept the story at that commit.
13. **Record what's left** for this story, as [Keep what is left](#keep-what-is-left) describes. Then take the next story.

A map of the scope might look like this (made up):

| Story | Reached through | The product's own tests |
| --- | --- | --- |
| Pausing a Class | The Pause button, `POST /classes/{id}/pause` | 14, in `pause*.test.ts` |
| Class history | The History screen, `GET /classes` | None |

**Why walk before you write:** a description written from the code alone says what the code seems to do. A walk shows what the product does, and catches what the code and its unit tests can hide.

> Example: reading the code, Home lets a learner start a Class once their email is verified. A unit test showed that, with a made-up learner who has credits. On the walk, a new learner has no credit, so the start stayed disabled. The description says what the walk showed. Home's message also promises a start that isn't possible, and that became a finding.

**Why one story at a time:** nobody can take in a whole product in one sitting. One story is small enough to check against its code, and its names settle before the next story uses them.

### When a walk fails

Find out who is wrong before you change anything:

| Who is wrong | What to do |
| --- | --- |
| The run: the emulator, the browser, the product's setup, or the environment | Fix the run, as the platform's skill says, and walk again |
| The test | Fix it |
| Your reading of the code | Correct the description, and the test with it |
| The product: it does something that looks unintended | A finding. Don't fix it, and write no check for it |

Never change a check just to make a walk pass.

## Compare with the product's own tests

The run's flow tests are the base: they come from the code and the walks, and lean on nothing that the product's own tests say. Read those tests only now, once the story's flow tests pass and its rules are written. Then check that the run shows at least everything that they check.

```mermaid
flowchart TD
    Check[One thing that one of the product's own tests checks] --> Shown{Does a step of the run show it?}
    Shown -->|Yes| Covered[Covered: note the flow and the step]
    Shown -->|No| Does{Does the product do it today?}
    Does -->|Yes| Missed[The run missed it: walk it, or read it with the reason]
    Does -->|No| Stale[The test is out of date: a finding]
    Does -->|The code doesn't say| Ask[A question for the user]
```

1. **List the product's own end-to-end tests of the story:** each test that drives the product from outside, through its screens or its API, the way the run's flow tests do. Find them by the screens and the routes that they touch, since a file's name can hide one.
2. **List what each one checks,** one row for each check: what the test does, and what it expects to see. Take both from the test's code, since a title can say more than the test checks, or less.
3. **Match each row with a step of the run.** A row is covered when a step shows the same thing: the same action, and the same result.
4. **Find out who is right, for each row that no step covers.** Read the code again, at the run's commits:
   - **The product does it:** the run missed it. Walk it as a new path or a new step, and give it its rule, like any other. What no environment can bring up is read, with the reason.
   - **The product doesn't do it:** the test is out of date, such as one that is skipped, or one that checks what a later change removed. That's a finding, and the user decides whether the product or the test is right.
   - **The code doesn't say:** a question.
5. **Say what the run adds:** the rules that a flow test shows, and that none of the product's own tests checks.
6. **Keep the comparison in the evidence file,** one row for each check: the test, what it checks, and where it ended.

A comparison might look like this (made up):

| The product's own test | What it checks | Where it ended |
| --- | --- | --- |
| `pause.spec.ts`, "pauses a Class" | After a tap on Pause, the Player says "Paused" | Covered: "Pause a Class", step 3 |
| `pause.spec.ts`, "stays paused after a restart" | A paused Class is still paused when the app starts again | The run missed it: now walked, as "Pause a Class: the app restarts" |
| `pause.spec.ts`, "refuses a fourth Pause", skipped | A fourth Pause is refused | Out of date: the product allows 5. Finding 1 |

- **Only the checks inside the scope count.** A test that signs in on its way to the Pause button checks the sign-in too. Name what you left out. A check that belongs to another story of the scope waits for that story, and is compared there.
- **Never copy what one of them expects.** A row that sends you back means a walk: write what the walk shows.
- **Change none of them.** A test that is out of date stays as it is, and its finding says so.
- **When the product has no test of the story, say so.** There's nothing to compare.
- **Read its other tests, such as unit tests, only when the user asks.** They check one piece of code on made-up data, so no step can match them, and the code that they check is read anyway.

> Example: a suite's test said "the fourth Pause is refused", and had been skipped for a year. A run that began from that test would have written 3 as the limit. This run walked first, saw 5 pauses, and then found the test: one row, out of date, beside the finding that the message still says 3.

**Why last:** whoever starts from the tests that exist walks what they walk, and expects what they expect. Those tests then only confirm themselves, and what they never covered stays unseen. Read last, they are a second list, made by other people, to check the run against.

**Why compare at all:** the people who wrote those tests knew the product. Something that they checked and the run doesn't show is most likely a gap in the run.

## Decide each finding

List every finding and every question of the story in one table, before you explain any of them:

| # | What the run found | Kind | Evidence |
| --- | --- | --- | --- |
| 1 | A new Class says "3 pauses left", but a fourth and a fifth Pause work | Finding | "Pause a Class five times", step 6, and `canPause()` in `PauseLimit.ts` |
| 2 | A paused Class ends after 24 hours in the app, and after 48 in the nightly job | Question | `PauseScreen.tsx`, and `expirePausedClasses()` |
| 3 | The Player's failed state says "Try again", but shows no button | Finding | "Reopen a Class: the audio fails to load", step 2 |

> Proven: `PAUSE-001` and `-002`. Read: `PAUSE-004` and `-006`. Not read: the recording module's native code.

Then go through the rows one at a time, in the style of a [guided review](../../guided-review/SKILL.md): explain one row in detail, then stop and wait. Start each with a heading that has its number and its title, such as `## Finding 3 of 3: Failed says "Try again", but shows no button`. Then say:

- **What it does:** the flow and the step whose picture shows it, and the code itself: the file, the commit, and a line number in front of each line.
- **Why:** what the history shows about how it came about, such as the commit that added it, and what its message says. Separate evidence from guesses.
- **How it's used:** who calls it, what data it touches, and who would notice a change, read from the code.
- **Before you decide:** each option below, with what it would change. Then your recommendation, and the reason for it.

| Decision | What it does |
| --- | --- |
| Keep it as built | The step gets its spec ID and a description of what the product does, and its flow test checks it |
| Fix it later | The step stays without an ID. A change follows after the story is accepted, and it starts by changing the story |
| Defer | Nothing. The row stays open in the work record |

Don't decide for the user, and change nothing during the walk through the rows. Write each decision next to its row in the work record as soon as it's made, so a walk that stops loses nothing. An answer to a question is a rule that the user chose. Where the product differs from it, that's fixed later.

When the last row is decided, group the "fix it later" rows that have one cause into one change, show the changes with a suggested order, and add them to the work record's priorities. Start one when the user says so.

**Why one at a time:** keeping or fixing what the product does is a product decision. The user can only make it with the picture, the code, its history, and the cost of each option in front of them.

**Why not right after each decision:** rows often belong together, and a later row can change what an earlier answer means.

## A scope with no screens

A scope that only other systems call, such as a public API or a nightly job, has no screens and no pictures. Its walk is a call: a flow test in the e2e repository calls the real product from outside, in the environment that [Choose where to walk](#choose-where-to-walk) gives. Rebuild its specs, which [Backend](backend.md#an-api-that-other-systems-call) describes:

1. **Write each path of a call as a flow test in the e2e repository,** from scratch, whose steps are text: what the caller sends, and what comes back. It calls the running product the way a caller would, and never a route's code alone.
2. **Give each step its spec ID and its description,** once it's clear what the step does, and it doesn't look unintended.
3. **Compare with the product's own tests** of those routes, as [Compare with the product's own tests](#compare-with-the-products-own-tests) describes.
4. **Draw the map.** It shows each step as a box of text.

A rule that no answer shows is read. So is what no call from outside can bring up, such as a nightly job that no environment lets a test start. The findings and the questions go into the same table.

## Draw the architecture

A run also shows how the product is built. The [architecture-map](../../architecture-map/SKILL.md) skill reads it from the code, at the commits that the run walked, and writes one page into the map folder: Architecture, with the system context, the containers, and each container's components. The map shows it in a tab beside the flows.

1. **Draw it once the first story's rules are written,** and again at the end of the run, on its last commits.
2. **Follow that skill:** every box and arrow names the line of code it was read from, and its script checks each one.
3. **Tell the user what the code didn't show,** and where the page differs from an older page about the structure. Each difference is a [finding](#decide-each-finding).

- **The page is drawn, and never committed.** The map folder holds it, outside every repository, and a later run reads the code again.
- **Say where the code differs from [the structure](backend.md#the-structure)** that a new backend gets, in the chat, with the lines that show it: a route that reads a table directly, or a rule that lives in an adapter. Change none of it. Moving code into that structure is a [technical change](technical-changes.md) of its own, and the walks from this run are what show that it kept the product's behavior.
- **A rule goes on the page only with the test that proves it.** A rule that no test proves is listed for the user, who decides where it lives.

> Example: the run on the Class screens draws the Containers diagram with an arrow from the app straight to the audio bucket. Its row names the line that signs the upload link. An older page of the product showed every upload going through the API, so that's a finding.

**Why from the code, when asked:** a page that someone wrote about how the code is built is out of date after the next change, and nothing fails when it is. A page that is read from the code at one commit is right for that commit, and a later run reads it again.

On a product that this workflow built, the stories, the specs, and the contract are there already. A run then only draws the architecture and the sequences.

## Draw the sequences

Each story also shows what its rules send across the network. For the rules of each path, the [architecture-map](../../architecture-map/SKILL.md#sequence-pages) skill writes a sequence page into the map folder: the browser or the app, each service and each store, with the calls between them and the data on each arrow. On the map, a click on a rule's spec ID opens its page.

1. **Draw them once the story's rules are written,** right after the code was read from the rules' side: that reading has just followed each rule to the calls that serve it.
2. **Follow that skill:** rules on the same path share a page, a rule that never leaves its screen gets none, each message names the line that sends it, and its script checks each one.
3. **Write a real value only where a walk showed it,** such as the answer in a step of text. The code gives the shape of everything else.
4. **Tell the user each hop that the code didn't show,** such as a call into a service outside the scope. Its row says `Not in the code:`, and it's a [finding](#decide-each-finding) when a rule depends on it.

- **A sequence page is drawn, and never committed,** like the architecture page.
- **It shows the product as it is.** A call that looks unintended, such as the same request sent twice, is a finding, and stays on the page until the user decides.

> Example: `AUDIO-001` and `AUDIO-002` are the Player while it loads, and once the audio is there. One page serves both: the app asks the API for the Class, the API reads it from the table and answers with a link, and the app gets the audio from the store. A click on either ID opens it.

**Why per rule, and not per flow:** a flow walks many rules, and many flows walk the same rule. One rule has one path, so its page stays small, and stays right until that path changes.

## Rebuild only what changed

The first run of a scope walks all of it. A later run walks only what changed since. In a change's worktree, that's what the change itself did, whether it's committed yet or not.

A **catch-up** is a later run on the default branches: pull each repository to its newest commit, then walk on an environment that runs those commits. It runs only when the user asks for one, never by itself after a pull, a commit, or a landing. Each catch-up draws into the default branch's map, which keeps its newest 5 runs to compare. After a change lands, its worktrees are gone, so a catch-up is also how its flows are walked where users have them, such as in production's sandbox once the release is out.

```mermaid
flowchart TD
    Later[A later run] --> Where{Where does it run?}
    Where -->|In a change's worktree| Parent[List what differs from the parent branch, committed or not]
    Where -->|On a branch with no parent, such as main| Since[List what changed since the commits of the last run]
    Parent --> Flows[Read outward from each changed file, to the flows that it serves]
    Since --> Flows
    Flows --> Off{Does a changed file serve no flow?}
    Off -->|Yes| Read[Read it: new code may need a new flow]
    Off -->|No| Walk[Walk only those flows again]
    Read --> Walk
```

1. **List the changed files** of each repository, each path with its repository's short name in front. In the backend's worktree of a change:

   ```sh
   { git diff --name-only --no-renames "$(git merge-base <parent> HEAD)"; git ls-files --others --exclude-standard; } | sed 's|^|backend/|' >> <changed.txt>
   ```

   The first command lists what differs from the parent, committed or not. With `--no-renames`, a file that was renamed or moved is listed under its old path too, which is the path that the evidence file and the pages still name. The second adds new files that Git doesn't track yet. On a branch with no parent, compare with the commit that the last run recorded instead.
2. **Find the flows that they serve.** Look in the sequence pages first: `grep -lFf <changed.txt> <map folder>/pages/*.md` lists each page that names a changed file, and a sequence page's first line names the rules on that path. Each flow that walks one of those rules is found. Then read the code outward from each changed file that no page names: what calls it, and what calls that, up to a screen, a route, or a job. While the run still has its evidence file, look there too, with `grep -nFf <changed.txt> <the evidence file>`: each row it finds names a rule, and the flow that shows it. Don't guess a flow: where the code doesn't show who calls a file, say so, and walk the flows of its story.
3. **Check production's sandbox against the changed files,** before any of those flows walks there. List the side effects that the changed code adds, as [Design the production sandbox first](#design-the-production-sandbox-first) describes. A new one stops those flows in production until the user has a fix for it, or marks it, and accepts the sandbox again. The other environments go on.
4. **Walk only those flows again,** and draw the map. It replaces what was walked again, and keeps every other flow as it was.
5. **Read each changed file that serves no flow.** New code that a user or a caller can reach needs a new flow. Code that nothing reaches yet needs none.
6. **Check the architecture page and the sequence pages,** each of which names in its first table the commit of each repository that it was read from. Run [their check](../../architecture-map/SKILL.md#draw-the-page) on the checkouts as they are now. For each page that was read at another commit, it names the page's files that changed since:
   - **`Of the files it names, 2 changed since …`:** read those files again, and correct the page. For a sequence page, the line names the rules on that path, which step 4 has walked again: correct its messages from the code, and its values from the new walk.
   - **`None of the files it names changed since …`:** keep the page, at the new commits. Write each checkout's commit into its first table. Each line that it names is in a file that didn't change, so it still says the same.
   - **Draw the architecture page again when an added file is a new part,** such as a service, an adapter, or a store. New code inside a part that it already draws isn't a new part.
   - **Write a sequence page for each new path,** once step 5 gave it a flow and its rules.

   Then run the check again, and draw the pages.
7. **Say what the run left alone:** how many flows stayed as they were, and that none of them passes through a changed file.

- **A file that every flow passes through touches every flow,** such as the app's start, or the sign-in. Say so, and ask before walking them all.
- **A changed flow test counts as its flow.** Walk it again.
- **Compare each of the product's own tests that changed,** new ones included, as [Compare with the product's own tests](#compare-with-the-products-own-tests) describes, once the flows are walked again.
- **When in doubt, walk the flow.** A walk that wasn't needed costs a minute. A flow that changed unnoticed leaves a wrong map.

> Example: `001-initial-call-feature` changes `AudioService.ts`, and adds `CallService.ts`. Only the Player's route calls `AudioService.ts`, and two of the map's 14 flows open the Player, so the run walks those two again. `CallService.ts` serves no flow yet: it's new, and the call feature's own flows are written for it. Twelve flows stay as they were. `CallService.ts` is also a new service, so the page is drawn again, with it as a component.

**Why:** walking a whole product takes long, and most of it didn't change. Reading outward from a changed file says which flows it serves, so a run can tell what a change can have touched.

## Keep what is left

Keep three lists in the work record, for each story: findings, questions, and parts that nobody read. The table shows the first two as rows, and names the third under it. Keep each row's decision beside it. Also keep the rules that no flow test proves, and the branches that no flow test walks, each with its reason.

- **A finding** becomes a normal change when the user decides to fix it.
- **A question** stays out of the story until the user answers it.
- **A part nobody read** is named, so the story doesn't claim more than was checked.

Finish only when the scope is walked, written down, and accepted, or say clearly what remains open. The run's changes then merge like any other, as [Review and merge](../SKILL.md#review-and-merge) describes. That review is short: the user has seen each story on the map, and has decided each finding.

## Check before you finish

- **The scope and the commits** are recorded, and nothing outside the scope changed.
- **Each rule** can be seen from outside, and has its evidence on file, as proven or as read.
- **Each description** says what the product does today, in plain words, and none describes something that looks unintended, unless the user decided to keep it as built.
- **Each row of the table** is decided or deferred, and the user accepted the story at the commit that holds those decisions.
- **The architecture page** names the run's last commits, its check passes, and each part that the code didn't show is named to the user. No page about how the code is built was written into a repository.
- **Each sequence page** names the run's last commits, and opens from its rules' spec IDs on the map. Each rule that the map's report lists without one has its reason, such as that it never leaves its screen.
- **The names** of stories and domain terms are confirmed by the user.
- **Each flow test** passes and checks only what its rules say. The flow map holds it, and each branch that no flow test walks has its reason.
- **Each flow test lives in the e2e repository,** and was written from the code and the walks. None of the product's own tests changed, and none has a spec ID.
- **Each thing that the product's own end-to-end tests check** in the scope is covered by a step, or a row of the table. The evidence file holds the comparison.
- **Each flow test that walks a screen** follows the platform's skill: the app's animations are on, and the map shows a clip of each step where something happens.
- **A later run** walked only the flows that pass through changed files, compared each of the product's own tests that changed, and said what it left alone.
- **Each reason** is quoted from the history with its commit, or named as unknown.
- **Each environment** was named by the user, and written down before its first walk. The run's notes name the commits that ran there.
- **No walk in production** left the sandbox that the user accepted. Each part that it doesn't cover is marked, with the user's answer.
- **No walk** used a real person's account.
- **Each screen and each branch** on the list was walked, with where, or read, with why.
- **No behavior changed.**
- **Findings, questions, and parts nobody read** are listed.
