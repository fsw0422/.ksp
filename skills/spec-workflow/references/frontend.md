# Frontend

When a person uses the product through a web or mobile app, every change that they can see starts here, in the frontend repository: sketch it as a mock, walk every path of it, and show the user the flow map. The backend is built only once the user has accepted what they saw.

```mermaid
flowchart TD
    Ask[A change that a user can see] --> New{Does the frontend exist yet?}
    New -->|No| Boot[Agree on web or mobile, then on the technology, and set the project up]
    New -->|Yes| Sketch[Sketch the story as plain screens on made-up data]
    Boot --> Sketch
    Sketch --> Walk[Write a flow test for each path, and run them on the mock]
    Walk --> Map[Draw the flow map, and open it for the user]
    Map --> OK{Does the user accept the stories?}
    OK -->|Changes asked| Sketch
    OK -->|Yes| Needs[List what each screen needs, and write it into the contract]
    Needs --> Real[Call the backend where the fake stood]
```

[Writing specs](writing-specs.md) has the words used here, and the rules for a story's paths, spec IDs, and descriptions. This page says how to get there.

**Why the frontend first:** a journey is judged by walking it. A mock can be walked on the first day, and changing it costs minutes. A backend built before anyone has walked the journey is built for a guess.

## Start a new frontend

Do this once, when the product has no frontend yet.

1. **Ask what it runs on first:** a web app, a mobile app, or both. The technology, and what drives the flow tests, both follow from that answer.
2. **Then agree on the technology.** Offer two or three options that fit this product. For each, say what it's good at, what it costs, and what it makes harder. Say which one you'd pick, and why. The user picks. Look up each option's current state before you offer it, such as its newest version and whether it's still looked after.
3. **Say what will drive the flow tests,** because the platform decides it:

   | Platform | What drives the mock | Its skill |
   | --- | --- | --- |
   | Web | A test browser | [web-browser-tests](../../web-browser-tests/SKILL.md) |
   | Android | An emulator | [android-device-tests](../../android-device-tests/SKILL.md) |
   | Another, such as iOS | Research first what can drive the app and take a picture of each step, and propose it | None yet |

4. **Record the choice** as a [decision record](writing-specs.md#write-a-decision-record), with the options that lost and why. It goes into the message of the commit that sets the project up.
5. **Set the project up,** in `<workspace>/<project>-frontend/`, as [Create a new project](project-setup.md#create-a-new-project) describes. Before its first story, it needs:
   - one plain screen that starts
   - the one interface that its screens ask for data, with [the fake](#answer-from-a-fake) behind it
   - the flow tests' runner and helpers, as the platform's skill and [flow-tests](../../flow-tests/SKILL.md#set-up-the-flow-tests) say: what starts the mock, picks a scenario, and takes the step pictures
   - a README of a few lines that says what the product is, and for whom, as [One owner for every fact](writing-specs.md#one-owner-for-every-fact) says, a `.env.example` where the tests need a setting, and a `.gitignore` that covers `.env` and the runs' pictures. The facts that those skills list go into the runner's config and the tests' helper, never into the README
6. **Commit it** on `main` with a plain subject, such as `Set up the frontend`, and the technology's decision record in its message.

> Example: the user wants a language-class app for phones. Ask "Android, iPhone, or both?" first. For both, offer one shared codebase for both phones against two native apps: the first is half the work and waits for some new phone features, the second fits each phone best and is built twice. Say which you'd pick for a first release.

## Sketch the story as a mock

The mock is the app itself, running on made-up data. It shows the journey, and nothing else.

### Keep the screens plain

- **Use the platform's plain parts:** text, buttons, fields, and lists, in the order the user needs them.
- **Add no look:** no colours, fonts, icons, pictures, logo, or animation, and no layout work beyond that order.
- **Write the real words.** Every title, label, and message is the text the user will read. The words are part of the rule, so they're decided now.
- **Make every state reachable,** also the ones that are hard to bring up in a real product, such as a link that has expired.

> Example: the Player's failed state is one line of text, "We couldn't load your Class.", and one button, **Try again**. It has no red, and no icon.

**Why:** the user is deciding the journey. A styled screen draws the eye to its styling, takes longer to build, and is thrown away when the journey changes.

### Answer from a fake

- **Give the screens one interface** for everything the backend will do, such as "load a Class" and "pause it". The fake answers behind it now, and the real client will answer behind it later. No screen knows which one it has.
- **A scenario is a named set of answers** that brings up one path, such as "the audio fails once". A flow test starts the mock in the scenario its path needs. How a scenario is picked is the project's choice: a setting when the app starts, or a start link. One helper of the tests does it, such as `startIn('the audio fails once')`, so the tests show how, and no page has to say it.
- **Keep the fake dumb.** A scenario gives each answer. It doesn't work one out. A fake that counts Pauses is a second backend, and it will disagree with the first.
- **For a step that shows waiting, the fake holds its answer** until the test lets it go. Never use a fixed wait.
- **Make the data up,** and make it look real: a learner called Ada, a Class from last Tuesday. Never copy a real person's data.

**Why one interface:** the journey the user accepted is then the journey the real product has. Only what answers behind the interface changes.

### Suggest, and say what you chose

The mock is your suggestion. Sketch the journey you think is best, with [every edge case](writing-specs.md#paths-and-edge-cases) you can find, and let the user correct it on the map.

- **Ask before you sketch a choice that changes the journey,** such as whether signing up needs a password.
- **Sketch a detail, and list it,** such as the wording of a message, so the user knows where to look.

## Walk every path

Write one [flow test](../../flow-tests/SKILL.md#write-a-flow-test) for each [path](writing-specs.md#paths-and-edge-cases) of the story. Each step that shows a rule names its spec ID, and says that rule as a [description](writing-specs.md#write-the-description-for-the-user).

- **A web app's flow tests run in a test browser,** as [web-browser-tests](../../web-browser-tests/SKILL.md) describes.
- **A mobile app's run on an emulator,** as [android-device-tests](../../android-device-tests/SKILL.md) describes for Android. Never on a person's phone.
- **They walk the mock.** No flow test in this repository starts the backend. A product that `--from-code` reads has no mock yet, so its flow tests walk the real product, from the [e2e repository](project-setup.md#the-e2e-repository), as [The product plays the mock](spec-from-code.md#the-product-plays-the-mock) describes.
- **When one fails, find out who is wrong** before you change anything: the run, the test, or the mock.

> Example: reopening a Class has two paths, so it has two flow tests. "The audio loads" starts the mock as it is. "The audio fails to load, then loads" starts it in the scenario "the audio fails once".

## Show the map

1. **Draw** each flow's clips and sheets, then the flow map, with the [flow-tests](../../flow-tests/SKILL.md#draw-the-clips-and-sheets) scripts.
2. **Show it:** send each new path's flow sheet as an image, and [open the map for the user](../../flow-tests/SKILL.md#open-the-map-for-the-user).
3. **Say what's on it,** in the chat: each path with its steps and its spec IDs, then what you chose without being asked, then what's still open.
4. **Wait.** When the user asks for a change, change the mock and its flow tests, run them, and draw the map again. When they accept, commit, and record that commit in the work record as the one where the stories were accepted.

What you say might look like this (made up):

| Path (one flow test) | Steps | Spec IDs |
| --- | --- | --- |
| Reopen a Class: the audio loads | Loading → Ready | `AUDIO-001`, `AUDIO-002` |
| Reopen a Class: the audio fails to load, then loads | Loading → Failed → Ready | `AUDIO-003` |

> Chosen without being asked: Try again starts the loading from the beginning. Open: what should a second failure show? I've left it out until you say.

Accepting the stories allows building. It doesn't approve the code or the merge.

**Why the map, and not the code:** the map is the whole spec in one look: each screen, its ID, its description, and each branch. The user decides there. The mock's code is reviewed later, with the rest of the change.

## After the stories are accepted

1. **List what each screen needs.** For each thing the screens ask of the interface: what they send, what they get back, and each failure that a path shows. Write that into [the contract](backend.md#the-contract), in the backend repository.
2. **Check the fake against the contract.** The fake answers only what the contract allows. Prove it with something that fails when the two differ, such as types made from the contract, or a test that checks each made-up answer against the contract's shapes.
3. **Call the backend where the fake stood.** Write the real client behind the same interface. A setting picks between the two, and the flow tests always pick the fake.
4. **Run the flow tests again.** They must pass unchanged. Then draw the map again.

```mermaid
sequenceDiagram
    participant Screen
    participant Port as The one interface
    participant Fake
    participant Client as Real client
    participant Back as Backend
    Note over Screen,Fake: In a flow test
    Screen->>Port: Load the Class
    Port->>Fake: Which answer does the scenario give?
    Fake-->>Screen: A made-up Class
    Note over Screen,Back: In the real product
    Screen->>Port: Load the Class
    Port->>Client: The same question
    Client->>Back: A call in the contract's shape
    Back-->>Screen: The learner's Class
```

### The fake stays

Flow tests walk the mock for as long as the product lives. No test of a change runs the real frontend against the real backend. Two things show that they work together:

- **The contract, checked from both sides:** the fake against it here, and each route against it in the backend.
- **The user's own hands,** on a local run from the [e2e repository](project-setup.md#the-e2e-repository), which starts the real frontend and backend on this machine.

**Why:** a test that needs the whole product running is slow and breaks for reasons that have nothing to do with the story. A mock starts in a second, and brings up any edge case on demand. Only a `--from-code` run walks the real product, because a product that nobody here built has no mock to walk.

### The look comes later

Colours, fonts, pictures, and motion come once the stories are accepted, in the same change or a later one, when the user asks for them. A new look changes no step and no description. The flow tests find things by their words, so they pass unchanged, and the map then shows the new look.

## Change a story later

A later change that a user can see starts the same way: change the mock and its flow tests in the change's worktree, draw the map again, and let the user accept it before anything else is built.

- **A new or altered path** gets its flow test, or its changed one.
- **A path that the change removes takes its flow test with it.** A test left behind walks a journey that the product no longer has. Draw the map from a run of every flow test, with `--all`, so the path leaves the map too.
- **A rule that the change replaces** gets a new spec ID, and the old one is retired, as [Spec IDs](writing-specs.md#spec-ids) says.

## Check before you finish

- **The stories** pass the checks in [Before the user accepts a story](writing-specs.md#before-the-user-accepts-a-story), and the user accepted them at a recorded commit.
- **The screens** are plain, unless the user asked for the look.
- **The fake** answers only what the contract allows, and something fails when they differ.
- **The real client** stands behind the same interface, and the flow tests still pick the fake.
- **The flow tests** ran in a test browser or on an emulator, never in a person's own browser or on their phone.
- **The flow map** is drawn from the last run, and is open for the user.
