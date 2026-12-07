# Spec from code

Use this page when the user asks to understand existing code, with `--from-code` and a named scope. It's for code that nobody here has seen before, or that has no stories. A run rebuilds what this workflow would have left behind, had it built that code from the start, and it draws the calls behind each flow. For that scope, the usual direction turns around: the product as it runs at one commit is the source, and the run writes down what it does today. Once the user accepts that, the usual direction applies again. Without a scope, map the whole product first, as step 2 describes, and let the user pick where to look first.

```text
$spec-workflow --from-code the Review feature           in Codex
/spec-workflow --from-code the Class screens            in Claude Code
/spec-workflow --from-code                              maps the whole product first
```

| What this workflow leaves behind | How a run rebuilds it |
| --- | --- |
| The stories: flow tests whose steps have spec IDs and descriptions, on the flow map | By walking the real product, one story at a time, in the best environment it can safely be walked in |
| An API's specs: steps of text, with spec IDs and descriptions | From its routes and their tests |
| The contract | From the routes and the message shapes |
| The reasons, in commit messages | It can't. It reads what the history says, and says where the history is silent |
| The mock | Not in a run. The first change to a story gives it its fake, as [The e2e repository](project-setup.md#the-e2e-repository) says |
| No page about how the code is built | It draws the calls of each flow, under the map, and the architecture and the deployment, each in a tab of the map, all from the code |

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

## Words used here

| Word | Meaning | Example |
| --- | --- | --- |
| As built | What the product does today, whether or not anyone meant it | A Class can be paused 5 times |
| Walk | A flow test's run through the running product, with a picture of each step | Sign up, then verify the email |
| Environment | Where a walk runs: production inside a sandbox, a long-running test environment, or this machine | The shop's staging |
| Sandbox | The accounts and the data in production that a walk may touch, set up so that no real customer and no real data is reached | A test account with a dummy card |
| Side effect | What a step does beyond the test account's own data | A charge, an email, a lower stock count |
| Evidence | Where a rule was seen: the flow and its step, with the environment that walked it, or the file and the symbol, and the test that shows it, if one does | "Pause a Class", step 3, in staging, and `canPause()` in `PauseLimit.ts` |
| Proven | A rule that a test shows | A flow test's step shows "3 pauses left" |
| Read | A rule seen in the code that no test shows | The limit is in the code, but no test reaches it |
| Finding | Something the product does that looks unintended, or code that nothing calls | A credit is charged twice when a resume fails |
| Question | Something the code doesn't make clear | Two code paths that set different Pause limits |
| Calls | Which parts of the code a step passes through, from its screen to a store or a third party | The Player's loading step, down to the audio store |
| Part | One named piece of code on a step's calls, or something outside the code | `AudioService.load`, or the audio store |

[Writing specs](writing-specs.md) has the words for stories, paths, steps, spec IDs, and descriptions.

## What a run may change

- **Flow tests, in the [e2e repository](project-setup.md#the-e2e-repository),** for the named scope, or beside the tests of a suite that the product already has.
- **The README of the repository that holds the flow tests:** each environment, and production's sandbox.
- **The contract, in the backend repository,** written from the routes and the message shapes. For an API, also the steps of its route tests.
- **Spec IDs in the titles of tests that exist,** and a test ID on a view that a flow test can't find any other way.
- **The branch's map folder, outside every repository:** its flow map, each flow's calls, and the architecture and deployment pages. A change's map is [its own](../../flow-tests/SKILL.md#a-changes-map), so its calls never reach another branch's map before it lands.
- **No page in a repository** about a decision, or about how the code is built.
- **No behavior.** What the product does stays as it is, including what looks like a bug.
- **Nothing outside the scope.** A second scope needs its own request.

A story that the user accepted before stays as it is. Where the product differs from it, that's a finding. Don't overwrite it.

**Why no fixes:** a run that reads and fixes at once leaves nobody able to say what the product did before. Writing down the product as built comes first. A fix is then a normal change against it.

## The product plays the mock

A product that was built another way has no mock: nothing stands where its backend is. So the run's flow tests walk the product itself, as it runs today, with its real backend behind it.

- **Use the suite it already has,** wherever it lives, even inside the frontend repository. Look for a folder such as `e2e/`, or the config of a tool that drives the app. Write the flow tests beside its tests, in its style, and keep each test it already has that proves a rule.
- **Without one, the flow tests live in the [e2e repository](project-setup.md#the-e2e-repository),** set up with the user's OK. A run then writes no new test folder into a repository that it only came to read.
- **The e2e repository starts the services in either case,** when a walk runs on this machine and the product has no start script of its own.
- **A web app is walked in a test browser, and a mobile app on an emulator,** as [Frontend](frontend.md#walk-every-path) describes.
- **Load the platform's skill before you write or run a flow test that walks a screen:** [web-browser-tests](../../web-browser-tests/SKILL.md) for a web app, or [android-device-tests](../../android-device-tests/SKILL.md) for an Android app, each with [flow-tests](../../flow-tests/SKILL.md). It holds what this page doesn't repeat: keep the app's animations on, take each step's picture once the screen stands still, and record beside the test, so the map shows a clip of each step where something happens. This holds for a suite with a framework of its own too: take the runner, the test data and the helpers from the framework, and take the pictures and record the way the skill says. For a platform with no skill of its own, load flow-tests alone.
- **Never write a fake backend to find out what the product does.** A fake answers only what its author knew, so a walk on it shows only the scenarios that the code's reader already found. The real backend also shows the ones nobody expected.
- **When the product can't be walked anywhere safely, only read it.** Say so. Its rules are then read, not proven, and the run has no map.

A story gets its fake with the first change to it, or earlier when the user asks: one story at a time. Its flow tests then move from the e2e repository to the frontend, with their spec IDs and descriptions, and walk the mock from then on.

> Example: a workspace's web app had a suite of browser tests in `e2e-tests/`, with one test of the feature already. The flow tests went beside that test, in its style, and the test stayed as the evidence of the rule it proves.

> Example: a run wrote its own picture helper into a product's browser suite, and turned the animations off to get steady pictures. Every test passed, but the map showed only stills. With web-browser-tests loaded, the same tests keep the animations on: its recorder takes each picture once the screen stands still, and the map shows a clip of each step where something happens.

> Example: reading the code, Home lets a verified learner start a Class. A fake written from that reading would hand the learner a credit. The real backend gives a new learner none, so the start stays disabled, and only the walk on the real product shows that screen.

## Choose where to walk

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
- **Write each environment down before its first walk,** in the README of the repository that holds the flow tests, with its secrets in its untracked `.env`. A suite that already has its own place for environments, such as a Playwright config with a project for each one, uses that place. Write down:
  - its address, and the commit of each service that runs there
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
6. **Wait until the user accepts the sandbox,** and write it down beside the environments: what it holds, and what is marked.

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
- **Keep the evidence beside the work record,** in `.spec-from-code/<change>/evidence.md`, with one row for each rule, and where its step was walked. A file path in a test's description is out of date after the next refactoring. The table of findings reads it, and it goes to the Trash after the merge.
- **Say whether each rule is proven or read.** A rule that no test shows is still a rule, but the table names it as read.
- **Use the code's own names, and ask.** The names of stories and domain terms are decisions. Propose the names the code uses, and flag two names for one thing, as [Map domain language into code](../SKILL.md#map-domain-language-into-code) describes.
- **Never turn a finding or a question into a rule.** A step that shows one gets its picture and a plain name, and no spec ID, no description, and no check, until the user decides.
- **Don't read a target from the code.** How fast an operation was meant to be isn't in the code. Leave that to the user.
- **Read the reasons from the history, and make none up.** `git log` on a file lists the commits that shaped it, as [Read the decisions](writing-specs.md#read-the-decisions) shows, and their messages may say why. Quote what they say, with the commit. Where they say nothing, the reason is unknown, and the run says so.

> Example: the product lets a Class pause 5 times, and a walk shows it. That's a rule, and it's proven. It also charges a credit twice when a resume fails. That looks unintended, so it's a finding. The user decides: keep it as built, or fix it later.

## The run

1. **Fix the scope and the commits.** Name the scope in the user's words, each repository it covers, and the commit of each one that is read. In production or a test environment, that's the commit that runs there. Record them in the work record.
2. **Map it from the outside in,** from the code. List what can be reached from outside: screens, routes, jobs, messages, saved data, and switches in the configuration. List the tests beside them. Group the list into stories, and show it to the user, who confirms the names and the order. Every screen and every branch on this list is later accounted for: walked, or read.
3. **Choose where to walk,** as [Choose where to walk](#choose-where-to-walk) describes, and say what that needs, such as a test account. Design production's sandbox before any walk there, and write each environment down.
4. **Walk each story's path where nothing fails,** as a flow test whose steps have plain names and no spec IDs yet. Load the platform's skill first, as [The product plays the mock](#the-product-plays-the-mock) describes. Draw the flow map, and open it. This is the user's first look at the whole scope.
5. **Take one story at a time,** in the order the user confirmed. Walk its other [paths](writing-specs.md#paths-and-edge-cases): one for each branch that an environment can bring up. A branch that none can, such as a link that expires after 15 minutes, is read from the code, with the reason why no flow test walks it.
6. **Write its rules.** Give each step its spec ID and its [description](writing-specs.md#write-the-description-for-the-user): from the picture for what the screen shows, and from the code for what stands behind it. A rule that no screen shows goes into the title of the test that already proves it. When no test does, list it as read.
7. **Read the code once more, from the rules' side.** Check each description against the code that its evidence names, and correct a description that says more than the product does.
8. **Write the contract** from the story's routes and message shapes, in the backend repository.
9. **Write the calls** of the story's flows, and draw the map again, as [Draw the calls](#draw-the-calls) describes. After the first story, and after the last, also [draw the architecture](#draw-the-architecture).
10. **Show what you found, and let the user decide,** as [Decide each finding](#decide-each-finding) describes.
11. **Finish and ask.** Apply the decisions, run the flow tests again, and draw the map again. Show the table once more with its decisions, quote each description that changed, and ask the user to accept the story at that commit.
12. **Record what's left** for this story, as [Keep what is left](#keep-what-is-left) describes. Then take the next story.

A map of the scope might look like this (made up):

| Story | Reached through | Tests |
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
- **How it's used:** who calls it, what data it touches, and who would notice a change. The step's calls show this.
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

A scope that only other systems call, such as a public API or a nightly job, has no walk and no pictures. Rebuild what [Backend](backend.md#an-api-that-other-systems-call) asks for:

1. **Write its contract** from its routes and message shapes.
2. **Write each path of a call as a test of its route,** whose steps are text: what the caller sends, and what comes back. Put them beside the route's tests that exist, in their style, and keep each test that already proves a rule. Where a route can't be tested alone, run it the way the product's own tests do, on test data.
3. **Give each step its spec ID and its description,** once it's clear what the step does, and it doesn't look unintended.
4. **Draw the map.** It shows each step as a box of text, and the calls under it start at the operation.

A rule that no answer shows goes into the title of the test that proves it. Rules that no test proves are read. The findings and the questions go into the same table.

## Draw the calls

A run also shows how the code serves each flow: its calls.

A step's calls are everything that runs to bring its screen up: from the screen, through the frontend, over the contract, into the backend, and out to a store or a third party. For an API's step, they start at the operation.

1. **Read them from the code,** call by call, at the run's commits. Don't guess one. Where the code doesn't show what is called next, end the chain there, and name it among the parts that nobody read.
2. **Name each part as the code names it:** a screen, a function or a method, an operation of the contract, or a store or a third party outside the code. Give its file.
3. **Leave out the plumbing:** a framework's own layers, getters, and logging. A part belongs on the calls when it does something for this step.
4. **Write one calls file for each flow,** into the map folder, in the format that [flow-tests](../../flow-tests/SKILL.md#the-calls-of-a-flow) gives.
5. **Draw the map again.** Under the screens, it shows every flow's calls as one graph, in lanes: the frontend, the contract, the backend, and what is outside. Picking a flow lights up its part of the graph. So does a click on one screen's name, or on the name of an API's step.
6. **Check one flow against the running product,** where it has tracing, or logs that show a call: the parts that the trace names should be on that flow's calls.

A flow's calls file might look like this (made up):

```json
{
  "parts": {
    "Player screen": {"in": "frontend", "file": "frontend/src/screens/Player.tsx"},
    "loadAudio": {"in": "frontend", "file": "frontend/src/api/classClient.ts"},
    "GET /classes/{id}/audio": {"in": "contract", "file": "backend/contracts/openapi.yaml"},
    "ClassController.audio": {"in": "backend", "file": "backend/src/adapters/primary/rest/ClassController.ts"},
    "AudioService.load": {"in": "backend", "file": "backend/src/core/services/AudioService.ts"},
    "FileAudioStore.read": {"in": "backend", "file": "backend/src/adapters/secondary/files/FileAudioStore.ts"},
    "Audio store": {"in": "outside"}
  },
  "steps": [
    {"step": "AUDIO-001: Player, loading",
     "calls": [["Player screen", "loadAudio", "GET /classes/{id}/audio", "ClassController.audio", "AudioService.load", "FileAudioStore.read", "Audio store"]]}
  ]
}
```

- **Start each file's path with its repository's short name,** such as `frontend/` or `backend/`, and never with a worktree's folder. A file then has the same path in every worktree, so a changed file can be looked up.
- **The calls are drawn, and never committed.** The map folder holds them, outside every repository, and a run reads them from the code again.
- **Say where the code differs from [the structure](backend.md#the-structure)** that a new backend gets, in the chat, with the calls that show it: a route that reads a table directly, or a rule that lives in an adapter. Change none of it. Moving code into that structure is a [technical change](technical-changes.md) of its own, and the walks from this run are what show that it kept the product's behavior.

> Example: the user picks "Reopen a Class: the audio fails to load" on the map. Under it, seven parts light up, from the Player's screen to the audio store, and the rest of the graph fades. They click the name of the failed screen, and only the parts that this one step passes through stay lit.

## Draw the architecture

A run also shows how the product is built, and where it runs. The [architecture-map](../../architecture-map/SKILL.md) skill reads both from the code, at the commits that the run walked, and writes two pages into the map folder: Architecture, with the system context, the containers, and each container's components, and Deployment, with the production topology, where state lives, the trust boundaries, and the environments. The map shows each page in a tab beside the flows.

1. **Draw them once the first story's calls are written,** and again at the end of the run, on its last commits.
2. **Follow that skill:** every box and arrow names the line of code it was read from, and its script checks each one.
3. **Tell the user what the code didn't show,** and where the pages differ from an older page about the structure. Each difference is a [finding](#decide-each-finding).

- **The pages are drawn, and never committed,** as the calls are. A later run reads the code again.
- **A rule goes on a page only with the test that proves it.** A rule that no test proves is listed for the user, who decides where it lives.

> Example: the run on the Class screens draws the Containers diagram with an arrow from the app straight to the audio bucket. Its row names the line that signs the upload link. The older Specs page showed every upload going through the API, so that's a finding.

**Why from the code, when asked:** a page that someone wrote about how the code is built is out of date after the next change, and nothing fails when it is. Calls and pages that are read from the code at one commit are right for that commit, and a later run reads them again.

On a product that this workflow built, the stories, the specs, and the contract are there already. A run then only draws the calls, the architecture, and the deployment.

## Rebuild only what changed

The first run of a scope walks all of it. A later run walks only what changed since. In a change's worktree, that's what the change itself did, whether it's committed yet or not.

```mermaid
flowchart TD
    Later[A later run] --> Where{Where does it run?}
    Where -->|In a change's worktree| Parent[List what differs from the parent branch, committed or not]
    Where -->|On a branch with no parent, such as main| Since[List what changed since the commits of the last run]
    Parent --> Flows[Find the flows whose calls pass through those files]
    Since --> Flows
    Flows --> Off{Is a changed file on no flow's calls?}
    Off -->|Yes| Read[Read it: new code may need a new flow]
    Off -->|No| Walk[Walk only those flows again, and rewrite their calls]
    Read --> Walk
```

1. **List the changed files** of each repository, each path with its repository's short name in front. In the backend's worktree of a change:

   ```sh
   { git diff --name-only --no-renames "$(git merge-base <parent> HEAD)"; git ls-files --others --exclude-standard; } | sed 's|^|backend/|' >> <changed.txt>
   ```

   The first command lists what differs from the parent, committed or not. With `--no-renames`, a file that was renamed or moved is listed under its old path too, which is the path that a flow's calls still name. The second adds new files that Git doesn't track yet. On a branch with no parent, compare with the commit that the last run recorded instead.
2. **Find the flows that pass through them:** `grep -lFf <changed.txt> <map folder>/calls/*.json`, in the branch's own map folder. Each file it names is one flow.
3. **Check production's sandbox against the changed files,** before any of those flows walks there. List the side effects that the changed code adds, as [Design the production sandbox first](#design-the-production-sandbox-first) describes. A new one stops those flows in production until the user has a fix for it, or marks it, and accepts the sandbox again. The other environments go on.
4. **Walk only those flows again,** rewrite their calls, and draw the map with `--changed <changed.txt>`. It replaces what was walked again, and keeps every other flow as it was. In a change's map, it also marks each flow from the parent's map that passes through a changed file and wasn't walked here, as [A change's map](../../flow-tests/SKILL.md#a-changes-map) says, so none is left out by mistake.
5. **Read each changed file that is on no flow's calls.** New code that a user or a caller can reach needs a new flow. Code that nothing reaches yet needs none.
6. **Check the architecture and deployment pages,** whose first table names the commit of each repository that they were read from:
   - **List what changed since those commits,** as step 1 does, but with `git diff --name-only --no-renames <the page's commit>` in place of the merge base.
   - **Draw them again when a changed file is one that they name,** as `grep -Ff <changed since the pages> <map folder>/pages/*.md` finds, **or when an added file is a new part,** such as a service, an adapter, a store, or a deploy file. New code inside a part that they already draw isn't a new part.
   - **Otherwise keep them, at the new commits:** write each checkout's commit into their first table, and run their check. Each line that they name is in a file that didn't change, so it still says the same.
7. **Say what the run left alone:** how many flows stayed as they were, and that none of them passes through a changed file.

- **A file that every flow passes through touches every flow,** such as the app's start, or the sign-in. Say so, and ask before walking them all.
- **A changed flow test counts as its flow.** A test's file is on no calls, so add its flow by hand.
- **Without calls files, there's nothing to look up.** Find the flows by reading the code outward from the changed files, and write the calls on this run.
- **When in doubt, walk the flow.** A walk that wasn't needed costs a minute. A flow that changed unnoticed leaves a wrong map.

> Example: `001-initial-call-feature` changes `AudioService.ts`, and adds `CallService.ts`. Two of the map's 14 flows pass through `AudioService.ts`, so the run walks those two again. `CallService.ts` is on no flow's calls: it's new, and the call feature's own flows are written for it. Twelve flows stay as they were. `CallService.ts` is also a new service, so the pages are drawn again, with it as a component.

**Why:** walking a whole product takes long, and most of it didn't change. The calls say which flows a file serves, so a run can tell what a change can have touched.

## Keep what is left

Keep three lists in the work record, for each story: findings, questions, and parts that nobody read. The table shows the first two as rows, and names the third under it. Keep each row's decision beside it. Also keep the rules that no test proves, and the branches that no flow test walks, each with its reason.

- **A finding** becomes a normal change when the user decides to fix it.
- **A question** stays out of the story until the user answers it.
- **A part nobody read** is named, so the story doesn't claim more than was checked.

Finish only when the scope is walked, written down, and accepted, or say clearly what remains open. The run's changes then merge like any other, as [Review and merge](../SKILL.md#review-and-merge) describes. That review is short: the user has seen each story on the map, and has decided each finding.

## Check before you finish

- **The scope and the commits** are recorded, and nothing outside the scope changed.
- **Each rule** can be seen from outside, and has its evidence on file, as proven or as read.
- **Each description** says what the product does today, in plain words, and none describes something that looks unintended, unless the user decided to keep it as built.
- **Each row of the table** is decided or deferred, and the user accepted the story at the commit that holds those decisions.
- **The architecture and deployment pages** name the run's last commits, their check passes, and each part that the code didn't show is named to the user.
- **The names** of stories and domain terms are confirmed by the user.
- **Each flow test** passes and checks only what its rules say. The flow map holds it, and each branch that no flow test walks has its reason.
- **Each flow test that walks a screen** follows the platform's skill: the app's animations are on, and the map shows a clip of each step where something happens.
- **Each flow's calls** were read from the code, call by call, and the map draws them. No page about how the code is built was written.
- **A later run** walked only the flows that pass through changed files, and said what it left alone.
- **Each reason** is quoted from the history with its commit, or named as unknown.
- **Each environment** was named by the user, and written down before its first walk, with the commits that run there.
- **No walk in production** left the sandbox that the user accepted. Each part that it doesn't cover is marked, with the user's answer.
- **No walk** used a real person's account.
- **Each screen and each branch** on the list was walked, with where, or read, with why.
- **No behavior changed.**
- **Findings, questions, and parts nobody read** are listed.
