---
name: flow-tests
description: "Shared know-how and scripts for flow tests on any platform: writing a flow test that walks one path of a user story on the app's mock, where each step that shows a rule names its spec ID and says that rule as a description, the pictures a test run leaves (numbered step pictures, flow.json, and a recording of frames and inputs), the rules for recording beside the test, and the scripts that draw each step's clip, the still and moving flow sheets, and one flow map that joins all flows and shows each screen with its spec ID and description, a step with no screen as a box of text, the calls behind each flow, lit up for the flow or the screen that is picked, with what each call carried as the run saw it or its shape from the code, and a tab for each page of the map folder, such as the architecture. Use together with a platform skill, such as android-device-tests or web-browser-tests, when flow tests are set up, written or run, or when clips, sheets, or the flow map are drawn, or the map is opened, after a run. Not for unit tests."
---

# Flow Tests

A flow test walks one flow the way a user does, such as signing up, and leaves a picture of each step. It walks the app's **mock**: the app running on made-up data, with a fake where its backend will be, as Spec Workflow's [Frontend](../spec-workflow/references/frontend.md) page describes. A flow is one path of a user story, and the flow tests are how the story is written down: each step that shows a rule names its spec ID, and says that rule as a description. This skill holds what every platform shares. A platform skill says how to drive the app, and where its frames and inputs come from:

| Platform | Skill | What drives it | Where the frames come from |
| --- | --- | --- | --- |
| Android | [android-device-tests](../android-device-tests/SKILL.md) | an emulator, through adb | the emulator's gRPC screen stream |
| Web | [web-browser-tests](../web-browser-tests/SKILL.md) | a test browser, through Playwright | Chromium's screencast |

A flow with no screen, such as a call to a public API, needs no platform skill. Its steps carry [text in place of a picture](#a-step-with-text-in-place-of-a-picture).

A run with pictures goes like this:

1. **The tests run.** Each one takes its step pictures and, with clips on, records frames and inputs beside it, in [the format below](#the-pictures-of-a-run).
2. **This skill's script draws them:** [a clip of each step, and the flow sheets](#draw-the-clips-and-sheets).
3. **Its map script joins all flows** on [one page](#one-map-of-all-flows).

The platform only collects. This skill draws. So a web run and an Android run look the same on a sheet and on the map.

## Set up the flow tests

Flow tests live in the frontend repository, beside the screens and the fake that they walk. An API's flow tests live in the backend repository, beside its routes. A product that was built another way has no mock yet: a `--from-code` run writes its flow tests into the e2e repository, also when the product has tests of its own, and they walk the real product, as Spec Workflow's [Spec from code](../spec-workflow/references/spec-from-code.md#the-product-plays-the-mock) describes.

Before you set anything up, settle the project's facts with the user, and write each one down. The platform skill lists its own facts, such as the AVD or the viewport. Every platform has these:

| Fact | Who decides | Where it goes |
| --- | --- | --- |
| What drives the app | The platform skill, with the user's OK | The repository's manifest, such as `package.json`, and the runner's config |
| How the mock starts, and how a test picks a scenario | The project | The runner's config, and one helper of the tests |
| A test account, only where the tests walk a running product | The user names one, or how the project makes one, such as through its own API or seed script. Never their own account | The environment's file, by name, with the secrets in the untracked `.env` |
| Each environment, only where the tests walk a running product | The user names it. Production only inside a sandbox that they accepted, as Spec Workflow's [Choose where to walk](../spec-workflow/references/spec-from-code.md#choose-where-to-walk) describes | A file of its own in the e2e repository, which the walk's command reads, as Spec Workflow's [Set it up for every environment](../spec-workflow/references/project-setup.md#set-it-up-for-every-environment) describes, with the secrets in the untracked `.env` |
| The secrets, such as an emulator's PIN | The user | Untracked `.env` |

`.env.example` names each `.env` key without its value, so the next setup knows what to ask for.

In a repository that Spec Workflow creates, none of these facts goes into the README: it says what the product is, and for whom, in a few lines, as [One owner for every fact](../spec-workflow/references/writing-specs.md#one-owner-for-every-fact) says. A repository that it didn't create keeps its README as it is.

**Why:** a fact that the tests read can't go stale without a test failing. A copy of it in the README can.

- **Check the machine's tools, and install none of them.** When a tool is missing, such as Node, uv, or the Android SDK, stop and name it, with the command that would install it. Each person installs those their own way.
- **Install the repository's own packages,** from its lockfile, such as with `npm ci`. That's part of running the project.
- **Before its first flow test, the repository needs a runner and helpers:** what starts the mock, picks a scenario, reads the screen, and takes the pictures. The runner's own tests replace that start with a stub, so testing the runner never starts the real thing.

> Example: a few of an Android runner's own tests called its real start step, and running them booted the Pixel 8 emulator.

## Write a flow test

- **One test for one flow.** A flow test starts the app and drives it step by step, so it's slower than a unit test: on an emulator, a short one takes most of a minute. Let one test prove several rules on its way, instead of writing one test for each rule.
- **Walk one path of a user story,** as Spec Workflow's [Writing specs](../spec-workflow/references/writing-specs.md#paths-and-edge-cases) describes: the path where nothing fails first, then one more for each branch. The test's title says which path it is, such as "AUDIO-003: Reopen a Class, the audio fails to load, then loads".
- **Start the mock in the scenario that the path needs,** such as "the audio fails once", in a fixture, never by hand. A test that walks a running product sets up what it needs the same way, such as a new user or a seeded credit.
- **Name each step:** what the user just did, or what they now see, such as "Tap Verify Email: email sent". The names are the captions of the [pictures](#the-pictures-of-a-run), so a name says only what its picture shows: "Home enables a new Class" is wrong for a learner with no credits, whose Home can't. Where two flows walk the same steps from the same start, give those steps the same names, so the [flow map](#one-map-of-all-flows) shows their screens once.
- **Put a rule's spec ID where it's shown:** at the start of the step's name, such as "VERIFY-001: Home says the email is verified". The test's title starts with the ID of the rule that its path is there to show. Where a test's name can't hold an ID, as in Python, the first line of its docstring does.
- **Give each step that has a spec ID its description:** the rule in plain words, with no technical and no design term, as [Write the description for the user](../spec-workflow/references/writing-specs.md#write-the-description-for-the-user) says. The flow map shows it with the step's name. Where two flows walk the same step, both give it the same description.
- **Find things the way a user does:** by the text on them, or by their spoken label. Use a test ID only for a view that has neither, such as an avatar.
- **Do only what the user would do.** A restart or a refresh by hand hides what the product should do by itself.
- **Wait for what the rule names,** such as a text, within the time the rule gives, with room for a slow machine. Say in a comment where the number comes from. Never sleep for a fixed time instead.
- **Check only what the rule says.** When a check for something no rule says fails, nobody can tell whether the product is wrong.
- **Take the step's picture before its checks,** so a failed check still shows its screen.
- **Never put a secret in a step's name, a description, or a test's title.** They end up in pictures, reports and logs.
- **When it fails, find out who is wrong** before you change anything: the run, the test, the rule, or the app. The platform skill lists the run's traps. Never change a check just to make the test pass.

For example, in Python with pytest (the helper names are made up):

```python
def test_home_notices_a_verified_email_by_itself(mock, flow_pictures):
    """VERIFY-001: after Verify Email, Home says by itself that the email is verified."""
    mock.start(scenario="the email is not verified yet")
    button = find_by_label("Verify Email")
    flow_pictures.snap("Home: email not verified")

    tap(button)
    wait_for_text("Verification email sent.")
    flow_pictures.snap("Tap Verify Email: email sent")

    mock.let_go("the email is verified")
    # The rule gives Home 5 seconds until its next check. 20 leave room for a slow emulator.
    wait_for_text("Email verified. You can start now.", seconds=20)
    flow_pictures.snap(
        "VERIFY-001: Home says the email is verified",
        description='Once the email is verified, Home says "Email verified. You can start now." by itself.',
    )
    assert find_by_label("Verify Email") is None
```

> Example: an older test restarted the app after the email was verified, and then checked Home. It passed, but it never showed that Home notices the verification by itself. The flow test above waits on Home instead, and its third picture shows the result.

## The pictures of a run

In a project built with Spec Workflow, every run of the flow tests takes them, because the flow map is where the user reads the stories. Elsewhere, only when the user or the project wants them. They are test-run artifacts: never committed, and the next run may delete them. Each flow gets one folder in the run's pictures folder:

```text
<pictures folder>/               such as test-results/pictures
  sign-up/                       one folder for each flow, named after its test
    flow.json                    written after each step, and once more when the test ends
    01-welcome.png               a picture of each step, numbered in order
    02-the-email-screen.png
    recording/                   only with clips on
      frames.jsonl
      inputs.jsonl
      00001.jpg, 00002.jpg ...   the frames, as PNG or JPEG
```

`flow.json` names the flow and its steps:

```json
{
  "title": "IDENT-004: Sign in with a passkey",
  "outcome": "passed",
  "screen": [1280, 720],
  "steps": [
    {"name": "Welcome", "picture": "01-welcome.png", "at": 1795658401.12},
    {"name": "IDENT-004: Home, signed in", "description": "After signing in with a passkey, the learner sees Home.", "picture": "02-ident-004-home-signed-in.png", "at": 1795658404.87}
  ]
}
```

- **`outcome`** is `passed` or `failed`, and `null` while the test runs.
- **`description`** is the step's rule in plain words, for a step whose name starts with a spec ID. Any other step leaves it out.
- **`text`** stands in place of `picture`, for a step that has no screen, as [A step with text in place of a picture](#a-step-with-text-in-place-of-a-picture) describes.
- **`requests`** are the requests that the step sent while it ran, each with its answer, as [The requests of a step](#the-requests-of-a-step) describes. A step that sent none leaves it out.
- **`screen`** is the size that the inputs' places are in, such as a browser's viewport in CSS pixels, or a phone's own pixels. Frames may be smaller.
- **`at`** is when the step's picture was taken, in seconds since the epoch. Steps, frames and inputs all use this one clock.

`recording/frames.jsonl` has a line for each frame kept, and a line for each break:

```text
{"at": 1795658401.10, "frame": "00001.jpg"}           a frame, and when the screen drew it
{"at": 1795658403.55, "pause": "a secret was typed"}  frames left out on purpose from here, until the next frame
{"at": 1795658409.00, "lost": "the page crashed"}     the stream broke here: nothing is known after it
{"at": 1795658410.12, "end": true}                    the recording ended with the test
```

`recording/inputs.jsonl` has a line for each input, placed in `screen` units, and timed when the frames show it:

```text
{"at": 1795658402.31, "kind": "tap", "place": [640, 412]}
{"at": 1795658405.02, "kind": "swipe", "place": [640, 600], "to": [640, 200], "ms": 300}
{"at": 1795658406.40, "kind": "key"}
```

A key says only when the test typed, never what.

### Record beside the test

A step's clip runs from its picture to the next step's picture. It shows the step's screen, what the test does on it, and the next screen as it arrives.

> Example: the clip of "The email screen" opens on the empty field. The email goes in, a dot lands on **Continue with Passkey**, the button says "Creating passkey...", and the passkey sheet slides up. The next step's clip opens on that sheet.

```mermaid
sequenceDiagram
    participant Test as Flow test
    participant Recorder
    participant Screen
    Test->>Recorder: Start, before the first step
    Screen-->>Recorder: Each frame, as it's drawn
    Test->>Screen: Take the picture of "The email screen"
    Test->>Screen: Type the email, tap the button
    Recorder-->>Recorder: Note the tap: where, and when the frames show it
    Test->>Screen: Take the picture of "The passkey sheet"
    Test->>Recorder: Stop, when the test ends
    Recorder-->>Test: frames.jsonl and inputs.jsonl, cut into clips after the run
```

These are the rules for a platform's recorder:

- **Read the frames in the background,** from the first step until the test ends. A recording that stops the test after each step ends before the test acts, so it shows only a screen that stands still, and it adds its length to the run.
- **Keep the newest frame of each tenth of a second.** A screen stream sends a frame each time the screen changes, up to 60 a second, and none while it stands still.
- **Note every input where every input passes,** such as the one helper that runs `adb shell input`, or the page's own events. Time it when the frames show it, and measure that, without guessing.
- **Note no input that may not have happened on the recorded screen,** such as a command that failed. A missing dot is seen and fixed. A wrong dot misleads.
- **Never record a secret.** From the first key of a secret until its screen is gone, and for half a second more, while it fades, write no frame to disk, and write a `pause` line instead. When typing the secret fails, stay paused for the rest of the test: its screen may still be up.
- **Take a step's picture once the screen stands still:** when it hasn't moved for 0.3 seconds, or after 2 seconds at most. The recorder knows when the screen last moved, so no step waits a fixed time. Count the test's last input as a move, from when the frames show it: a picture taken right after a tap would otherwise come before the tap shows. Before the stream's first frame, nothing is known about the screen: wait for that frame, but only for the recording's first half second.
- **Never show a frozen frame as a still screen.** When the stream fails, or ends by itself, write a `lost` line. The clips lose everything after it, with a note that names the step and the reason.
- **Stop the recording first when the test ends,** also when the test failed or took no step. Write the `end` line, then the `outcome` in `flow.json`. Write nothing after the `end` line: drop a frame, an input, or a stream error that arrives after it. A `lost` line after `end` would say that the stream broke, when the test had only ended.
- **Give the project a setting that turns clips off.** The step pictures and the still sheet stay.

> Example: the Android Sign up flow has 5 steps. With a 2-second clip after each step, it took 28 seconds from its first picture to its sheet. Recorded beside the test, it takes about 15.

### A step with text in place of a picture

A flow with no screen has nothing to take a picture of, such as a call to a public API. Its steps carry text instead: what the caller sends, and what comes back. Its tests live where the API is, in the backend repository, as Spec Workflow's [Backend](../spec-workflow/references/backend.md#an-api-that-other-systems-call) page describes. A `--from-code` run's tests live in the e2e repository instead, and call the running product from outside, as [A scope with no screens](../spec-workflow/references/spec-from-code.md#a-scope-with-no-screens) describes.

```json
{
  "title": "SCHOOL-002: List a school's Classes, the school doesn't exist",
  "outcome": "passed",
  "steps": [
    {"name": "GET /schools/{id}/classes", "text": "GET /schools/unknown/classes", "at": 1795658401.12},
    {"name": "SCHOOL-002: An unknown school", "description": "A caller that asks for a school that doesn't exist is told that there's no such school.", "text": "404\n{\"error\": \"school_not_found\"}", "at": 1795658401.31}
  ]
}
```

- **A step has a picture or a text.** With a `text` and no `picture`, the [flow map](#one-map-of-all-flows) draws a box with that text, in a fixed-width font. A flow may have steps of both kinds. A step that names a picture stays a picture step, whatever its `text` says, and a step with neither is left out.
- **Take the text from what really happened,** such as the answer that the route gave, never from what the test expects. Write the step before its checks, so a failed check still shows what came back.
- **The flow's folder needs only its `flow.json`.** Name the folder after the test, as with pictures.
- **A text has no clip and isn't on a sheet.** `flow_sheets.py` leaves a text step out, and says so under the flow's line, such as `1 text step left out of the sheet`. A flow with no picture gets no sheet, and one line: `<title>: its steps show text, not pictures, so there is no sheet to draw`.
- **A few lines write it,** in the tests' own language: a helper that keeps the steps, and writes the file after each step and when the test ends. It also keeps each step's [requests](#the-requests-of-a-step): the call it made, and the answer, masked, so the calls show the real data.
- **Never put a secret into a text,** such as a real key or a token.

> Example: three tests of the route `GET /schools/{id}/classes` each record the call, and then one answer. On the map, the call is one box, and an arrow leaves it for each answer: the school's Classes, an unknown school, and another school's key.

### The requests of a step

A step can keep the requests that it sent to the product while it ran, each with what came back. The calls under the map then show them on their arrows, as [What a call carries](#what-a-call-carries) describes.

```json
{"name": "CLASS-004: The new title shows", "picture": "03-class-004-the-new-title-shows.png", "at": 1795658404.87,
 "requests": [{"method": "PUT", "url": "/api/v1/classes/42/title", "status": 200,
               "sent": "{\"title\":\"Morning yoga\"}", "answer": "{\"id\":42,\"title\":\"Morning yoga\"}"}]}
```

- **A step's requests are those that ended after the step before it,** in the order they were sent: what ran to bring its screen up.
- **Each keeps its method, its path, its status, and its bodies as text,** and a request that got no answer keeps why, such as `"failed": "net::ERR_ABORTED"`. No header, no query, and no host: a header holds cookies and tokens, and a query can hold them too.
- **In the path, each piece that may be secret shows as `****`:** a long token, a piece with a digit after a secret name, such as the code in `/password-reset/<code>`, and a path parameter such as `;jsessionid=…`. A short code after a harmless word, such as `/invites/ab12`, can't be told from an ID: run a flow that walks such a link with its platform's setting that turns the requests off.
- **Mask every value under a name that sounds secret,** such as `password`, `token`, `apiKey`, `session` or `cookie`, and a short one such as `pin` or `jwt` where it is a word of its own, as in `userPin`, as `****`: at any depth of a JSON body, and in each field of a form. Inside any text, mask a token, such as a JSON web token or `Bearer …`, and the value after a secret name, such as `password:"…"` in a query. Keep every number as it was sent, such as a 19-digit ID, and cut a body at 1,000 characters.
- **Write no body of a request that started while a secret was typed.** Its method, its path and its status stay.
- **Keep only the requests to the product's own site,** never those to another site, such as an analytics service.
- **The map masks each body again,** keeps only those fields, and leaves out a request whose path doesn't start with `/`. So its own files never hold more of a request than its page shows.
- **Who writes them:** the [web recorder](../web-browser-tests/SKILL.md#record-the-requests), from the browser's own traffic, and on Android, a [recording proxy](../android-device-tests/SKILL.md#record-the-requests) between the app and the backend. A test that calls an API itself writes them for its text steps, in the helper that writes the text: the request it sent, and the answer it got. A TypeScript helper keeps each one with `keptRequest` from the web recorder's `flow-requests.ts`, which masks it the way the recorder does, such as `keptRequest({ method: 'GET', url: response.url(), status: response.status(), answer: await response.text() })`. A helper in another language masks by the rules above, before it writes.

> Example: on a web run, the step "CLASS-004: The new title shows" keeps the `PUT` that saved the title, and leaves out the page's request to an analytics service. The step before it, where a password was typed, keeps `POST /api/v1/sessions` with its status, 201, and without its bodies.

## Draw the clips and sheets

After a run with pictures, draw them with this skill's script, before the map. The map refuses a run whose flows recorded frames but have no sheet yet, with `Not drawn:` and this command, so a map never shows stills where the run recorded what moved:

```sh
uv run --no-project --with pillow python -I <this skill's folder>/scripts/flow_sheets.py <pictures folder>
```

It needs uv. If uv is missing, stop and say so. The script takes a run's pictures folder, or one flow's folder. For example, after a web run of three made-up flows (paths shortened):

```text
SHOP-001: A new shopper signs up, and Home notices the verified email by itself: 6 steps, 5 with a clip. flow.png, flow.gif (104 KB). Clips 1.2-2.7 s
SHOP-002: A shopper signs in with their password: 4 steps, 3 with a clip. flow.png, flow.gif (69 KB). Clips 1.2-2.8 s
SHOP-003: Help names the shop phone number: 3 steps, 1 with a clip. flow.png, flow.gif (35 KB). Clips 1.6-1.6 s
```

Beside each flow's step pictures, it writes:

- **A clip of each step where something happens,** with the step picture's name and `.gif`, such as `02-the-email-screen.gif`. A step has a clip when the test acts in it, when much of its screen moves, or when its screen ends more than 0.5% different from how it began, such as a banner that turns green.
- **The still sheet, `flow.png`:** the steps side by side, each under its number and name. The title says whether the flow passed or failed, and a failed flow's last step has a red frame, so the user sees where it stopped.
- **The moving sheet, `flow.gif`,** when a step has a clip: the still sheet's layout, with the steps playing their clips one after another, from left to right. While a step plays, it has a blue frame, and each other step shows the first frame of its own clip. With every step playing at once, nobody can follow clips that each show what happens.

What a clip shows:

- **One finger, in the step where it lands.** A dot shows from 0.3 seconds before a touch lands until 0.2 seconds after, and moves along a swipe. It has a dark edge and a light halo, so it shows on light and dark screens. The next step's first tap lands right after a step ends, so it shows only in the next step. Of two touches close together, such as a tap and then a swipe, only the nearer one shows.
- **The waits are cut.** The clip keeps the seconds around what happens: the step's own picture, each input, each time much of the screen changes, and the next step's picture. It cuts everything between, such as a wait for the server.
- **A move is told by how much changes, not by whether anything does.** A waiting screen never stands still: a text cursor blinks, and a spinner turns. The script compares small copies of the frames, a tenth as wide, colour by colour, since a banner that turns from orange to green keeps its brightness. A sheet, a keyboard or a new screen changes far more than 8% of such a copy, and a spinner far less.
- **It opens and closes calmly.** It holds its first frame for 0.4 seconds before anything happens, and its last frame for 0.6 seconds before it starts again.
- **It's 6 seconds at most,** by keeping its start and its end.
- **After a `pause`, it goes on with the next frame,** or with the next step's picture, since the script counts each step's picture as a frame at its time. A frame from before a secret says nothing about the screen after it, and a screen that stands still after it sends no new frame.

> Example: the web shop's "The email screen" clip opens on the empty field for 0.4 seconds. A dot lands on **Continue**, the email goes in, and the spinner turns for one second of its 2.5-second wait. The clip then ends on "Choose a password", 2.7 seconds in all, and 32 KB.

**Why one palette for each GIF:** the script gives all frames of a GIF one palette, picked by fast octree, without dithering. Then two frames differ only where the screen changed, and the GIF stores only that part. With a palette for each frame, Pillow stored the whole sheet again for every frame: 9.7 MB for a sheet of 5 steps, where one palette gave 0.8 MB. The palette comes from the sheet together with a small copy of every frame, so a screen that shows only inside a clip keeps its colours. Median cut, Pillow's default, gives most of its 256 colours to the large areas of white and grey, so a small bright area, such as a blue button, turns grey-blue.

**To read a clip back frame by frame,** repeat each frame for as long as it lasts. When Pillow saves a GIF, it merges identical frames in a row into one longer frame: a clip of 10 frames came back as 3, lasting 300, 200 and 500 ms.

The tests run on made-up frames: `uv run --no-project --with pillow python -m unittest discover -s <this skill's folder>/tests`. Without Pillow, the tests of the drawing are skipped, and the rest still run. Without Node, so are the tests of how the page compares two maps, which run its scripts.

## One map of all flows

A sheet shows one flow. The **flow map** shows every flow on one page: flows that start with the same steps share those screens, and an arrow leaves the screen where they part. Above each screen stand its spec ID, its name, and its description, so the map is where the user reads the stories.

> Example: "Sign up" walks Welcome → the email screen → the new passkey sheet. "Sign in" walks Welcome → the email screen → the screen lock. The map shows Welcome and the email screen once, and two arrows leave the email screen.

Draw it as the last step of a run with pictures, after the sheets, with this skill's script, then [open it for the user](#open-the-map-for-the-user). A run that only repeats one test to find a failure needs no map.

```sh
python3 -I <this skill's folder>/scripts/flow_map.py <pictures folder> <map folder> [--title "<Project> Flow Map"] [--all] [--code <checkout>]... [--changed <file>]
```

For example, a run of two flows, into a map that already held a third (made up):

```text
Flow map: 3 flows on 9 screens, in /Users/kev/projects/shop/flow-map/001-initial/android/index.html
New: Sign up
Walked again: Sign in
Kept from earlier runs: 1 flow
The page uses 11 pictures, listed in /Users/kev/projects/shop/flow-map/001-initial/android/pictures.json
```

- **It only draws.** It reads the run's pictures and writes into the map folder. It changes no test, no sheet, and nothing in a repository.
- **It creates the map, or updates it.** The map folder outlives the runs, so keep it outside the folder that a run cleans, such as `<workspace>/flow-map/<branch>/android/`. Where branches are worked on side by side, give each one its own map, as [A change's map](#a-changes-map) says. It keeps every flow the map has seen, each with a copy of its pictures. A flow that ran again gets its new pictures, and a flow that didn't run stays as it was. `--title` names the page, and the map keeps that name until another `--title` changes it.
- **With only the map folder, it draws the page again** from the flows it has kept, such as after a flow's [calls](#the-calls-of-a-flow) changed: `python3 -I <this skill's folder>/scripts/flow_map.py <map folder>`. It takes in no run, and changes no flow. `--title` still renames the page. `--all` needs a run, so it's refused there.
- **Keep one map for each platform,** when the workspace has more than one, such as `<workspace>/flow-map/<branch>/android/` and `<workspace>/flow-map/<branch>/web/`. A map draws every picture in the shape of its first one, and flows share a screen while their step names agree from the start, so an Android "Welcome" and a web "Welcome" would be drawn as one screen.
- **After a run of every flow test, add `--all`.** A flow that the run didn't walk then leaves the map, such as one whose test was renamed or removed. In a change's map, it leaves only that map, until the change lands.
- **It reads one folder for each flow** in the pictures folder: the step pictures, numbered in order, such as `02-the-email-screen.png`, and for a step with a clip, the clip of the same name that ends in `.gif`. Without a `flow.json`, a step is named after its file, so `03-ident-004-home-signed-in.png` becomes "IDENT-004: home signed in". With one, the map takes the exact names, and marks each flow as ✓ or ✗ by its outcome, and the screen where a failed flow stopped.
- **It draws each picture in the shape of the run's pictures:** 170 × 378 for a phone screen, 320 × 180 for a browser window.
- **It draws a step that has a text and no picture as a box of that text,** cut off where it doesn't fit. The large view shows all of it. A map with no picture at all uses the wide shape, 320 × 180. On a screen that flows share, the text comes from the flow that was walked last, as a picture does. Once a flow that walked that step with a picture is picked, its picture takes the text's place.
- **It shows each step's description above its picture,** under the spec ID and the name: up to 6 lines for a phone's pictures, and up to 4 for a browser window's. The large view shows all of it. A screen that flows share shows the description of the flow that was walked last, among those that give one. A map where no step has a description gets no extra room above its pictures.
- **It reports descriptions that need a look,** after its other lines: each spec ID that steps describe in different words, and, once any step has a description, how many steps name a spec ID without one:

  ```text
  Two descriptions for SIGNUP-002: "The app asks for an email." (Sign up) and "After Sign up, the app asks for an email address." (Sign in). Give one ID one description.
  3 steps name a spec ID without a description: IDENT-004, VERIFY-001, VERIFY-002.
  ```
- **Two flows share a screen while their step names agree from the start.** The same name later, on another path, is drawn again.
- **A shared screen plays one flow's clip:** the clip of the flow that was walked last. A clip shows what its flow did on the screen, and two flows can do different things there. So once a flow is picked in the list, each of its screens plays that flow's own clip, and on a shared screen, the large view names that flow when it plays that flow's clip. A reload never brings the list back picked. Until a flow is picked, the page says that a shared screen plays the clip of the flow walked last: where flows part, it runs on to that flow's next screen.
- **Publish it only with the user's OK.** Where you can publish a page for the user, such as an artifact in Claude, ask once, before the first time: the pictures show whatever the screens showed, such as the test account's address. After a yes, publish `index.html` with the pictures that `pictures.json` lists as files beside it, and save the page's link as `link.txt` in the map folder. From then on, the script's report names that page, and each later run updates it without asking again.

**Why by the start, and not by the name alone:** a step's name says what its picture shows, and two screens can share a name. "The same button opens the sheet again" follows both a sign-up and a sign-in, on two different screens. Flows that have walked the same steps from the same start are on the same screen.

The map script needs only Python 3, and its page loads nothing from the network. `--code` also needs Git. Drawing [the pages of a map](#the-pages-of-a-map) needs uv, which brings the Markdown reader.

### A change's map

When branches are worked on side by side, each in its own worktree, one shared map mixes them up. A run on one branch replaces what another branch walked, and its `--all` deletes the other branch's new flows. So give each branch its own map, built on its parent branch's map:

```text
<workspace>/flow-map/
  001-initial/android/                 the parent's map
  001-initial-pause-limit/android/     its own flows, and the parent's walk of every other flow
  001-initial-review-memory/android/   the same, for another change
```

1. **Start it when the branch's worktree is made,** from the parent's map: `flow_map.py <map folder> --parent <the parent's map folder>`. It shows every flow of the parent's map. The map keeps its parent, so `--parent` is given once.
2. **Draw each run into it,** with `--code` for each checkout that the run walked, such as `--code <workspace>/shop-frontend-001-initial-pause-limit`. The flows that the run walked are now the change's own. Every other flow shows the parent's walk, and each draw takes in what the parent's map got since.
3. **Before the review, walk every flow** with `--all` and `--code`, on the commits under review.
4. **After the squash, land it** in the parent's map: `flow_map.py <map folder> --land --code <the parent's checkout>`, once more `--code` for each other checkout. It puts the change's flows into the parent's map, takes out the flows it removed, and draws the parent's page again. It also keeps the parent's map as it was, as [a snapshot](#compare-two-maps), and draws every other change's map on that parent again, so each shows the parent as it is now.
5. **Move the map folder to the Trash when the branch is removed.** A change that's dropped leaves nothing behind in its parent's map.

A change's map ends its report with what it shows of the change, and what to walk again. For example (made up):

```text
This change walked 3 flows and removed 0. From the parent's map, /Users/kev/projects/shop/flow-map/001-initial/android: 23 flows.
Changed on the parent's map since this change walked them: Pause. Sync the branch, then walk them again here.
Shown as the parent walked them, though this change edited files they pass through: Player. Walk them here.
```

Each flow on a change's map shows one walk, and is marked "(may be out of date)" in the page's list when it may be wrong:

```mermaid
flowchart TD
    Flow[A flow on a change's map] --> Own{Did this change walk it, or remove it?}
    Own -->|No| Parent[It shows the parent's walk]
    Parent --> Edited{Do its calls name a file that this change edited?}
    Edited -->|Yes| Stale[Marked: walk it here]
    Edited -->|No| Shown[Shown as it is]
    Own -->|Yes| Since{Did the parent's map change it since?}
    Since -->|No| Mine[It shows this change's walk]
    Since -->|Yes| Clash[Marked: sync, then walk it again]
```

- **`--changed <file>` names the files that the change edited,** one path on a line, such as the list that Spec Workflow's [Rebuild only what changed](../spec-workflow/references/spec-from-code.md#rebuild-only-what-changed) makes. A flow from the parent whose [calls](#the-calls-of-a-flow) name one of them is marked. The map keeps the list until the next `--changed`. A flow without calls can't be checked, and the report says how many there are.
- **`--code` records which code a walk saw:** the tree of each checkout's last commit, and for each flow that the run walked, each checkout's folder and commit, which [a part's box](#the-calls-of-a-flow) links to. A walk on changes that aren't committed can't land, and the report says so.
- **`--land` refuses, and lands nothing,** while a flow still shows the parent's walk, a flow was walked on other code than the `--code` checkouts hold, a checkout has changes that aren't committed, or the parent's map changed a flow since this change walked it. It names each one.
- **A map that keeps flows of its own takes no parent,** so an existing map is never emptied by mistake. Start a change's map in a new folder.
- **A map from before branches had maps,** with its `flows.json` right in `<workspace>/flow-map/`, is the map of the branch it was drawn on, usually the main line. Move the whole folder there once, `link.txt` included, such as with `mv flow-map flow-map-old && mkdir -p flow-map/001-initial && mv flow-map-old flow-map/001-initial/android`. Nothing inside it changes. Then point the map's server at `<workspace>/flow-map`. When nobody knows which branch it was drawn on, walk every flow on the branch it moved to, with `--all`.
- **A change's map never names the parent's published page.** `link.txt` stays with the map that was published.
- **A branch of a branch** builds on that branch's map, and lands there. When that branch lands in turn, what its child landed goes along.

**Why every flow before landing:** a map knows only which flows were walked. A change can alter a flow that it never walked, such as through a shared button or a text, and the calls don't name every file. A walk of every flow on the final commit is the one way to be sure that the parent's map matches the merged code.

**Why a tree, and not a commit:** a squash merge makes a new commit with the same files, so its tree is the same as the reviewed branch's. The walk of the branch counts for the parent.

### The calls of a flow

The map can also show how the code serves each flow: its **calls**. Spec Workflow's [Spec from code](../spec-workflow/references/spec-from-code.md#draw-the-calls) says when they're read from the code, and how. This skill draws them.

For each flow, put one file into the map folder, as `calls/<the flow's folder name>.json`:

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
     "calls": [["Player screen", "loadAudio", "GET /classes/{id}/audio", "ClassController.audio", "AudioService.load", "FileAudioStore.read", "Audio store"]],
     "data": [{"from": "Player screen", "to": "loadAudio", "shape": "the Class's id"},
              {"from": "FileAudioStore.read", "to": "Audio store", "shape": "the file's path, classes/<id>/audio.m4a"}]},
    {"step": "AUDIO-003: Player, failed", "calls": [["Player screen", "loadAudio"]]}
  ]
}
```

- **A part** is one named piece of code, or something outside the code, such as a store. `in` names its lane, in any words, such as `frontend`, `contract`, `backend`, or `outside`. Spell a lane the same way everywhere: `Backend` and `backend` are two lanes. `file` is where the part lives, and a part outside the code has none.
- **A chain** `[A, B, C]` means that A calls B, and B calls C. A step's `calls` are the chains that run to bring its screen up.
- **An entry belongs to the flow's step of the same name.** Where a flow has a name twice, the second entry of that name belongs to the second step.
- **Two parts are one part when their lane and their name agree,** also across flows. So flows that pass through the same code share its box.
- **`data`, where a step has it, says what its calls carry,** each `from` a caller `to` its callee, with either `seen`, a real value that a trace of the call saw, or `shape`, the kind of data, read from the code, such as `{id: number, title: text}`. A `seen` value is masked, as a request's body is.
- **An operation's part is named after its method and its path,** such as `GET /classes/{id}/audio`, so a recorded request can land on the call into it.

What the map does with them:

- **It draws every flow's calls as one graph, under the screens,** in the lower 40% of the page. The lanes run from left to right, in the order they first appear. Inside a lane, a part stands one column to the right of the part that calls it. A part's box shows its name. The pointer resting on it, or a click, opens a box with its file and line, in the checkout that its flow was walked on, with links that open it in VS Code or IntelliJ IDEA, and on GitHub where the checkout's `origin` is there. The line is where the part's name points: a method or a function where it's defined, a route such as `POST /me` at its decorator, and anything else, such as a screen, at its file's `export default`. It's found in the walked commit, so it matches the code that was walked, and the box says when the checkout has moved on since. Where the editor-links server answers on `127.0.0.1:8770` when the map is drawn, the editor links go through it, since the Claude desktop app opens only http links. A flow from the parent's map opens in the parent's checkouts, and `--land` moves the landed flows to the parent's. A part that no walked checkout holds, or a map drawn without `--code`, shows only its file, as its title. The `Calls` button in the bar hides the graph, and shows it again.
- **Picking a flow in the list lights up its part of the graph.** Everything else fades, as on the screens above, and the graph scrolls until the lit parts show.
- **A click on a screen's name chooses that one screen,** and only that step's calls stay lit. A second click lets it go. The keyboard reaches a name too, and Enter or Space chooses it. The picture still opens the large view. Only a screen that has calls can be chosen, and while a flow is picked, only a screen on its path.
- **Each lit call that carries something gets a dot** at the middle of its arrow, once a flow is picked or a screen is chosen. With "All flows" and no chosen screen, no call gets a dot. The pointer resting on the dot, or on the arrow, opens a box beside it: the call, `seen` or `shape, from the code`, and its values. Without a chosen screen, each value names the screens it came from, and a click on a name goes to that screen, as a click on its name on the map does: the map scrolls to it, and it is chosen. A click or a tap on the dot keeps the box open, so its text can be selected, and a click elsewhere, Escape, or a scroll of the graph closes it. The keyboard reaches each dot too. [What a call carries](#what-a-call-carries) says where the values come from.
- **The graph alone shows the calls.** No list repeats them, under the graph or in the large view, which shows the picture, the description, and the flows that walk the screen.
- **A line over the graph says what is lit:** "All flows", a flow's title, or a screen with its flow, such as "AUDIO-001: Player, loading, as Sign up walks it". When what is picked has no calls, it adds "No calls are known for it."
- **The page holds the calls itself.** Publishing it needs no file from `calls/`.
- **A map without calls has no graph,** and no button.

It reports what's wrong with a calls file, after its other lines, and draws the rest:

```text
Calls: 5 of 14 flows have calls, on 42 parts in 4 lanes.
Data: 6 calls show what was seen, and 9 their shape. 7 of the 31 requests that the flows with calls recorded land on a call.
calls/old-name.json names no flow on the map.
calls/help.json can't be read: its part "Help screen" must name its lane, such as {"in": "backend"}.
calls/sign-up.json: "Home, signed in" is no step of Sign up.
calls/sign-up.json: "loadAudio" is called, but isn't among its parts.
calls/sign-up.json: "Home, signed in" says what "loadUser" sends to "GET /me", but none of its chains has that call.
Two files for backend AudioService.load: backend/a.ts (Sign up) and backend/b.ts (Sign in).
```

- **A calls file that names no flow** is left over from a test that was renamed or removed. Rename it, or delete it.
- **A file that can't be read is left out whole,** such as one that isn't JSON, or whose part names no lane. The line says why.
- **A part that is called but not listed** is still drawn, in a lane named `?`.
- **A `data` item that names no call of its step** costs only that item.
- **A step that the flow doesn't walk** costs only that entry. The rest of the file is drawn.
- **The calls aren't test-run artifacts.** No test run writes them, and no test run deletes them: they stay in the map folder until someone reads the code again.

> Example: 14 flows pass through 42 parts. With "Reopen a Class: the audio fails to load" picked, seven parts stay lit, from the Player's screen to the audio store. A click on the name of its failed screen leaves two.

**Why one graph for all flows:** most of the code serves many flows. One graph shows that shared code once, and lighting up one flow shows what is its own.

#### What a call carries

For each step that passes through a call, the call shows one of two things:

- **Seen:** what really went through it. A step's [recorded request](#the-requests-of-a-step) lands on the call into the operation that it matches: the part named after its method and its path, where `{id}` stands for any one piece of the path, and the request's path may start with more, such as `/api/v1`. A slash at the end doesn't count. Where no call of its step goes into that operation, such as for an API's step, whose calls start at the operation, it lands on the call out of it. When it matches more than one operation of its step, it lands only on the one that names the most of its path: `/api/teachers/3/classes/42` lands on `GET /teachers/{id}/classes/{id}`, not on `GET /classes/{id}`, and `/classes/mine` on `GET /classes/mine`, not on `GET /classes/{id}`. A `seen` value in the calls file lands on the call that it names, such as what a trace showed between two backend services.
- **Shape:** what the code says the call carries, from the calls file's `shape`, where nothing was seen.

Where one call has both, what was seen wins, and the shape doesn't show. Each value shows once, and a call shows at most three for one screen, with a count of the rest. With no flow picked, those are every flow's values on the chosen screen, put together, so a value that two flows share counts once. With no screen chosen, the box puts together the values of every lit screen that passes through the call. A request that lands on no call is only counted in the report: to draw it, name its operation as a part, in the step's chain.

> Example: in the flow "Rename a Class", the step "CLASS-004: The new title shows" sent `PUT /api/v1/classes/42/title`, and its calls file has the chain `Title form → saveTitle → PUT /classes/{id}/title → ClassService.rename`. With that screen chosen, the arrow from the form gets a dot, whose box shows its shape, "the new title, a text". The arrow from `saveTitle` gets a dot, whose box shows `PUT /api/v1/classes/42/title {"title":"Morning yoga"} → 200 {"id":42,"title":"Morning yoga"}`. The call into the service has no data, so it gets no dot.

**Why on the calls, and not between the screens:** a screen shows what the user sees. What moves underneath, and where, is the calls' story. Real values where the run saw them, and shapes elsewhere, show both what the code means and what it really did.

### The pages of a map

A map can show more than flows. A **page** is a Markdown file in the map folder, `pages/<name>.md`, and the map shows each one in a tab of its own, beside "Flows". The [architecture-map](../architecture-map/SKILL.md) skill writes one, `architecture.md`, from the code. This skill draws each page.

```sh
uv run --no-project --with markdown-it-py python -I <this skill's folder>/scripts/map_pages.py <map folder>
```

For example (made up):

```text
Drawn: 1 page (Architecture), with 3 diagrams.
Flow map: 3 flows on 9 screens, in /Users/kev/projects/shop/flow-map/001-initial/android/index.html
Kept from earlier runs: 3 flows
The page uses 14 pictures, listed in /Users/kev/projects/shop/flow-map/001-initial/android/pictures.json
Pages: Architecture.
```

- **It draws each page into `pages/<name>/`,** then the map again. A page holds headings, text, lists, tables, and Mermaid diagrams in `mermaid` blocks. HTML inside a page is shown as text, and an image as a link to it, so the page loads nothing.
- **A page's first heading is its tab's title,** and the tabs stand in the order of the files' names. Name a file in small letters, digits and dashes, such as `architecture.md`, and not `flows.md`, which is the map's own tab: the name is the tab's address, so `index.html#architecture` opens the map on that tab.
- **Each diagram becomes a picture,** drawn by the [mermaid-image](../mermaid-image/SKILL.md) skill's script, so the map's page still loads nothing from the network. A diagram that didn't change isn't drawn again. One that can't be drawn shows its text, and the report says why.
- **`flow_map.py` shows what is drawn.** It draws no page itself, so it still needs only Python 3. When a page changed since it was drawn, or isn't drawn yet, its report says so: run `map_pages.py` again.
- **`pictures.json` lists the pages' pictures too,** so a published map has its diagrams.
- **It reads the boxes and arrows of each diagram** into `pages/<name>/parts.json`, with the architecture-map skill's `mermaid_parts.py`, so [a comparison](#compare-two-maps) can list the boxes and arrows that a change added or removed. When they can't be read, the report says why, and a comparison shows the two pictures only.
- **A change's map shows its parent's pages,** until the change writes a page of its own. A page that the change wrote, or changed, lands in the parent's map with the change. A page that the change removes stays removed, and leaves the parent's map when the change lands. When the parent's page changed after the change wrote or removed its own, such as after a sibling landed, each draw says so, and the landing stops until the change writes the page again on the synced branch.
- **The pages aren't test-run artifacts,** as the calls aren't. No test run writes or deletes them.

**Why tabs on the map:** the stories, the calls behind them, and the structure answer one question together: what does this product do, and how. One page keeps them side by side, and one link shares them.

### Compare two maps

A map of a family, such as a parent's map and its changes' maps, has a **Compare** bar: "from" → "to". It shows what changed between two maps, such as between the parent's map and a change's map, or between the parent's map now and as it was before a change landed. The bar shows only where there is another map to compare with.

```text
Compare  [001-initial · head ▾] → [001-initial-verify-reminder · head ▾]  [ ] Only what changed  [Branches]
```

- **The page is always "to".** Picking another "to" opens that map's page, with the same "from". The address keeps the choice, such as `…/001-initial-verify-reminder/android/?from=/001-initial/android/`, so a link shares it. `&only=1` keeps "Only what changed" ticked.
- **A list beside the screens sorts each flow:** added, edited, removed, walked again, and the same. A button opens its steps, "before" beside "after", with the words that changed marked. A removed flow shows in the list only, with its old steps one click away.
- **The screens show it too:** a flow that the change added or edited is marked on the map, and "Only what changed" fades the rest.
- **A tab of a page that changed** gets a count, and the list names each page added, changed or removed. The page shows the words that changed, and each changed diagram as two pictures, "before" beside "after", with the boxes and arrows added or removed.
- **Branches** opens a table of which branch walked which flow, and wrote which page. A flow that two branches walked is on top: the second to land walks it again on the first one's code.
- **The page finds the family by itself,** through the maps' own files on the same server: each map's `flows.json` names its parent, and the parent's names its `children`. So serve the folder of all maps, as [Open the map for the user](#open-the-map-for-the-user) says.

What makes a flow edited, and not only walked again:

```mermaid
flowchart TD
    Flow[A flow on both maps] --> Words{Did its title, steps, descriptions, texts, calls or outcome change?}
    Words -->|Yes| Edited[Edited]
    Words -->|No| Pictures{Did its pictures change?}
    Pictures -->|Yes| Again[Walked again: shows how much a picture differs at most, in a dashed box]
    Pictures -->|No| Same[The same]
```

**Why the pictures alone don't make a flow edited:** two walks of a screen that didn't change can differ by more than 10% of their pixels, such as through a clock, a cursor, or an animation caught at another moment. The words say what the flow does, and the pictures show it.

**What a call carried isn't compared:** neither a step's [requests](#the-requests-of-a-step), which differ from run to run, such as by an ID or a time, nor the `data` of a calls file. A flow where only those changed is the same, or walked again when its pictures changed too. Only a published page, which holds no calls files, can't tell what changed in one, and calls such a flow edited, with "calls" as the reason.

What keeps a comparison true:

- **Each `--land` keeps the parent's map as a snapshot,** in `landed/<time>-after-<change>-landed/`, named by the commits of its `--code` checkouts. The first landing also keeps the map from before it, as `…-before-<change>-landed`. The newest 5 stay. A snapshot shares its pictures with the map as hard links, so it takes little room. The "from" selector lists each snapshot under its map.
- **After a landing, every other change's map on that parent is drawn again,** and its own children too, so each takes in what the parent got. Until a change's map is drawn again, the page still compares it with its parent's map as it is now, and says that the map was drawn before its parent last changed. A map that can't be drawn again doesn't stop the others: the report says why, with its command, such as `Couldn't draw it again (FileNotFoundError: …). Draw it by hand: flow_map.py <map folder>`. Tell the user, and run the command once the cause is fixed, unless that map's folder was on its way to the Trash.
- **A flow that the parent changed after this change walked it** is marked in the list: walk it again here. It's the same flow that `--land` refuses, as [A change's map](#a-changes-map) says.
- **`digests.json`** in each map holds a fingerprint of each picture, calls file, flow and drawn page, so the page compares two maps without loading every picture.
- **A published change's map** holds its parent's flows and pages, without the parent's pictures. Served alone, it still compares itself with its parent: it marks what changed and the words, and shows only its own pictures.

### Open the map for the user

Once the map is drawn, open it for the user in the browser that the `browser-pilot` skill picks, never in their own Chrome. A path in the chat opens nothing. The page scrolls and zooms, its list picks one flow and fades the others, and a click shows a picture larger. On a map with calls, picking a flow, or clicking a screen's name, also lights up its calls under the screens. On a map with pages, each page has its tab beside "Flows".

```mermaid
flowchart TD
    Drawn[The map is drawn] --> Which{Which browser does browser-pilot pick?}
    Which -->|The Claude desktop app's browser| Pane[Start the flow-map server with preview_start]
    Which -->|Another, such as Playwright in a CLI| Other[Run the same server in the background, and open it in a new tab]
    Which -->|None| Tell[Tell the user where index.html is]
```

- **Serve the folder of all maps, because a `file://` page won't open.** Neither the Claude desktop app's browser pane nor the `playwright-chromium-browser` server opens one. Serve the folder that holds every map, such as `<workspace>/flow-map/`, with Python's `http.server`, on `127.0.0.1` only, and on a port that nothing else uses, such as 8765. One server then shows every branch's map, each at its own address, such as `http://localhost:8765/001-initial-pause-limit/android/`.
- **In the Claude desktop app, start it with `preview_start`,** by its name, `flow-map`, then go to the map's address. Add this entry once, under `configurations` in the session folder's `.claude/launch.json`, with that folder's full path:

  ```json
  {"name": "flow-map", "runtimeExecutable": "python3", "runtimeArgs": ["-I", "-m", "http.server", "8765", "--bind", "127.0.0.1", "--directory", "<workspace>/flow-map"], "port": 8765}
  ```

- **With another browser,** such as the `playwright-chromium-browser` server in a CLI, run `python3 -I -m http.server 8765 --bind 127.0.0.1 --directory <workspace>/flow-map` in the background, and open the map's address in a new tab.
- **With no browser tool at all, tell the user where `index.html` is.** Don't run `open` on it: that opens the user's own browser.
- **A later run reuses the server** while it still runs, and a reload shows the new map.

> Example: a run drew the map and only named `flow-map/index.html`, so the user had to ask where the page that joins all the screens was. With the entry above, `preview_start` opened the map at `http://localhost:8765/001-initial/android/`, in the Claude desktop app's browser pane.

**Why `127.0.0.1` only:** `http.server` listens on every network interface unless `--bind` says otherwise, so other devices on the network could open the map. Its pictures show whatever the screens showed, such as the test account's address.

## Check before you finish

- **Each step's name** says what its picture shows, starts with the rule's spec ID where it shows one, and holds no secret.
- **Each step that names a spec ID** has its description, in plain words, and no ID has two.
- **Each step with no screen** has its text, taken from what really happened, with no secret in it.
- **Each step's requests** hold no header and no query, and each secret value in their bodies, and in a `seen` value, shows as `****`.
- **Each calls file** names a flow on the map, and the map's report has no line about it.
- **Each page** of the map folder is drawn, and the map's report has no line about it.
- **No frame and no picture** shows a secret, and the recording has a `pause` line where one was typed.
- **The sheets are drawn,** then the map, and the map is [open for the user](#open-the-map-for-the-user).
- **A branch's run went into its own map,** [with `--code`](#a-changes-map), and each flow that the report says to walk again was walked, or named to the user.
- **Nothing was installed** on the machine, and each missing tool was named.
