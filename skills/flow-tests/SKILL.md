---
name: flow-tests
description: "Shared know-how and scripts for flow tests on any platform: writing a flow test that walks one path of a user story on the app's mock, where each step that shows a rule names its spec ID and says that rule as a description, the pictures a test run leaves (numbered step pictures, flow.json, and a recording of frames and inputs), the rules for recording beside the test, and the scripts that draw each step's clip, the still and moving flow sheets, and one flow map that joins all flows and shows each screen with its spec ID and description, a step with no screen as a box of text, a tab for each page of the map folder, such as the architecture, and each rule's sequence page, which opens from its spec ID, and a copy of a map pinned at the commits an environment runs, such as in an incident. Use together with a platform skill, such as android-device-tests or web-browser-tests, when flow tests are set up, written or run, or when clips, sheets, or the flow map are drawn, or the map, which the user may call the screenflow, is opened, after a run, and after the skills change, such as after a pull, to tell which maps only need drawing again and which flows need walking again. Not for unit tests."
---

# Flow Tests

A flow test walks one flow the way a user does, such as signing up, and leaves a picture of each step. It walks the app's **mock**: the app running on made-up data, with a fake where its backend will be, as Spec Workflow's [Frontend](../spec-workflow/references/frontend.md) page describes. A flow is one path of a user story, and the flow tests are how the story is written down: each step that shows a rule names its spec ID, and says that rule as a description. This skill holds what every platform shares. A platform skill says how to drive the app, and where its frames and inputs come from:

| Platform | Skill | What drives it | Where the frames come from |
| --- | --- | --- | --- |
| Android | [android-device-tests](../android-device-tests/SKILL.md) | an emulator, through adb | the emulator's gRPC screen stream |
| Web | [web-browser-tests](../web-browser-tests/SKILL.md) | a test browser, through Playwright | Chromium's screencast |

A flow with no screen, such as a call to a public API, needs no platform skill. Its steps carry [text in place of a picture](#a-step-with-text-in-place-of-a-picture).

A run with pictures goes like this:

1. **The tests run,** through [`walking.py`](#a-walk-that-is-running), so the map shows the walk while it runs. Each one takes its step pictures and, with clips on, records frames and inputs beside it, in [the format below](#the-pictures-of-a-run).
2. **This skill's script draws them:** [a clip of each step, and the flow sheets](#draw-the-clips-and-sheets).
3. **Its map script joins all flows** on [one page](#one-map-of-all-flows).

The platform only collects. This skill draws. So a web run and an Android run look the same on a sheet and on the map.

**Catch up first.** Before the first walk or draw in a session, draw again each map that older skills drew, with `stale_maps.py --draw` on the workspace's `flow-map` folder, as [After the skills change](#after-the-skills-change) says. It takes seconds and walks nothing. Tell the user what it drew, and name each flow that it says to walk again, but walk it only when the user asks, or when the task walks it anyway.

> Example: on another computer, after a pull of five commits that changed how the map is drawn, the user asks for a walk of Sign in. The check first draws `001-initial/android` and `001-initial-pause-limit/android` again, then the walk goes on.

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
  walk.json                      only from a walk of a running product: where it walked
  sign-up/                       one folder for each flow, named after its test
    flow.json                    written after each step, and once more when the test ends
    01-welcome.png               a picture of each step, numbered in order
    02-the-email-screen.png
    recording/                   only with clips on
      frames.jsonl
      inputs.jsonl
      00001.jpg, 00002.jpg ...   the frames, as PNG or JPEG
```

`walk.json` holds the notes of a walk of a running product, which the walk's command writes, as Spec Workflow's [Set it up for every environment](../spec-workflow/references/project-setup.md#set-it-up-for-every-environment) describes. Its `environment` names where the run walked, such as `{"environment": "staging"}`. The map keeps it with each flow of that run. A run on a mock leaves no `walk.json`.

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
- **A few lines write it,** in the tests' own language: a helper that keeps the steps, and writes the file after each step and when the test ends.
- **Never put a secret into a text,** such as a real key or a token. Write no header, since a header holds cookies and tokens. Where what was sent, or what came back, can hold a secret, the helper masks it before it writes: every value under a name that sounds secret, such as `password`, `token`, `apiKey`, `session` or `cookie`, shows as `****`, at any depth of a JSON body, and so does a token inside a text, such as a JSON web token or `Bearer …`.

> Example: three tests of the route `GET /schools/{id}/classes` each record the call, and then one answer. On the map, the call is one box, and an arrow leaves it for each answer: the school's Classes, an unknown school, and another school's key.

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
python3 -I <this skill's folder>/scripts/flow_map.py <pictures folder> <map folder> [--title "<Project> Flow Map"] [--all] [--code <checkout>]... [--tests <checkout>]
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
- **`--tests` names the checkout that holds the flow tests,** such as the e2e repository's or the frontend's, so the [comparison's table](#compare-two-maps) names the commit of the flow tests that each run walked. The map keeps it, so it's given once, and a change's map takes its own worktree of that repository. Each run then keeps the commit that it walked, and whether the checkout had changes not committed.
- **A run with `--code` prints the line for its commit,** such as `For the commit of this walk: Walked-code: client 922e403, server f44912f`. The commit that holds the walk's tests ends its message with it, as Spec Workflow's [Say what a walk walked](../spec-workflow/references/writing-specs.md#say-what-a-walk-walked) describes.
- **It creates the map, or updates it.** The map folder outlives the runs, so keep it outside the folder that a run cleans, such as `<workspace>/flow-map/<branch>/android/`. Where branches are worked on side by side, give each one its own map, as [A change's map](#a-changes-map) says. It keeps every flow the map has seen, each with a copy of its pictures. A flow that ran again gets its new pictures, and a flow that didn't run stays as it was. `--title` names the page, and the map keeps that name until another `--title` changes it. Name the page after the product, such as "Shop Flow Map", never after one story or feature: the default branch's map grows to hold every story, and a change's map takes its parent's title.
- **With only the map folder, it draws the page again** from the flows it has kept, such as after its parent's map changed: `python3 -I <this skill's folder>/scripts/flow_map.py <map folder>`. It takes in no run, and changes no flow. `--title` still renames the page. `--all` needs a run, so it's refused there.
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
- **A shared screen plays one flow's clip:** the clip of the flow that was walked last. A clip shows what its flow did on the screen, and two flows can do different things there. So once a flow is picked in the list, each of its screens plays that flow's own clip, and on a shared screen, the large view names that flow when it plays that flow's clip. A reload never brings the list back picked. Until a flow is picked, a shared screen plays the clip of the flow walked last: where flows part, it runs on to that flow's next screen.
- **The map stands alone, with no note above it.** What a reader needs to know shows where they use it, such as a button's title.
- **The clips play at half speed,** on the map and in the large view, so the reader can follow what happens. **Clips** in the bar sets the speed: **¼×**, **½×** or **1×**, which is as fast as it happened. The page keeps the pick for the next visit, and a map without a clip shows no Clips list.

  **Why rewrite the GIF:** a browser plays a GIF at the speed it says, and no setting changes that. So the page fetches each clip once its screen comes near the view, makes a copy whose frames each say they last longer, and shows the copy, which the browser plays as a GIF, as it played the clip. A page that can't read its own files, such as one opened from a file, plays its clips as they are.
- **The large view plays a clip with a player,** so the reader can stop on any moment of it. **Pause** holds the frame on show, **◀** and **▶** step a frame back or on, the slider goes to any frame, and **¼×**, **½×** and **1×** set the speed, the same one as **Clips** in the bar. Space plays or pauses, and the arrow keys step. The line beside them says where the clip is, such as `Frame 4 of 5 · 1.1 s of 2.2 s`. A still picture gets no player.

  **Why a player and not the GIF:** a browser can't pause a GIF. The page decodes the clip's frames with the browser's own `ImageDecoder` and draws them on a canvas, so it needs no library. A browser without `ImageDecoder`, or a page that can't read its own files, such as one opened from a file, plays the GIF as it is, without the player. A clip holds fewer frames than it shows: Pillow merges frames that are the same, so a frame can last 300 ms or more.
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
```

Each flow on a change's map shows one walk, and is marked "(may be out of date)" in the page's list when it may be wrong:

```mermaid
flowchart TD
    Flow[A flow on a change's map] --> Own{Did this change walk it, or remove it?}
    Own -->|No| Parent[It shows the parent's walk, as it is]
    Own -->|Yes| Since{Did the parent's map change it since?}
    Since -->|No| Mine[It shows this change's walk]
    Since -->|Yes| Clash[Marked: sync, then walk it again]
```

- **`--code` records which code a walk saw:** for each flow that the run walked, the tree of each checkout's last commit. A walk on changes that aren't committed can't land, and the report says so.
- **`--land` refuses, and lands nothing,** while a flow still shows the parent's walk, a flow was walked on other code than the `--code` checkouts hold, a checkout has changes that aren't committed, or the parent's map changed a flow since this change walked it. It names each one.
- **A map that keeps flows of its own takes no parent,** so an existing map is never emptied by mistake. Start a change's map in a new folder.
- **A map from before branches had maps,** with its `flows.json` right in `<workspace>/flow-map/`, is the map of the branch it was drawn on, usually the main line. Move the whole folder there once, `link.txt` included, such as with `mv flow-map flow-map-old && mkdir -p flow-map/001-initial && mv flow-map-old flow-map/001-initial/android`. Nothing inside it changes. Then point the map's server at `<workspace>/flow-map`. When nobody knows which branch it was drawn on, walk every flow on the branch it moved to, with `--all`.
- **A change's map never names the parent's published page.** `link.txt` stays with the map that was published.
- **A branch of a branch** builds on that branch's map, and lands there. When that branch lands in turn, what its child landed goes along.

**Why every flow before landing:** a map knows only which flows were walked. A change can alter a flow that it never walked, such as through a shared button or a text. A walk of every flow on the final commit is the one way to be sure that the parent's map matches the merged code.

**Why a tree, and not a commit:** a squash merge makes a new commit with the same files, so its tree is the same as the reviewed branch's. The walk of the branch counts for the parent.

### The pages of a map

A map can show more than flows. A **page** is a Markdown file in the map folder, `pages/<name>.md`, and the map shows each one in a tab of its own, beside "Flows". The [architecture-map](../architecture-map/SKILL.md) skill writes one, `architecture.md`, from the code. This skill draws each page.

```sh
uv run --no-project --with markdown-it-py python -I <this skill's folder>/scripts/map_pages.py <map folder> [--code <repository>=<checkout>]...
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
- **It reads the parts of each diagram** into `pages/<name>/parts.json`, with the architecture-map skill's `mermaid_parts.py`: its boxes and arrows, or a sequence diagram's participants and messages. So [a comparison](#compare-two-maps) can list the parts that a change added or removed. When they can't be read, the report says why, and a comparison shows the two pictures only.
- **A change's map shows its parent's pages,** until the change writes a page of its own. A page that the change wrote, or changed, lands in the parent's map with the change. A page that the change removes stays removed, and leaves the parent's map when the change lands. When the parent's page changed after the change wrote or removed its own, such as after a sibling landed, each draw says so, and the landing stops until the change writes the page again on the synced branch.
- **The pages aren't test-run artifacts.** No test run writes or deletes them.

**Why tabs on the map:** the stories and the structure answer one question together: what does this product do, and how. One page keeps them side by side, and one link shares them.

#### A place in the code opens in the editor

A page names places in the code as `<repository>/<path>:<line>`, such as `client/src/settings/SettingsPackage.ts:227`, as the architecture-map skill writes them, with a `| Repository | Commit |` table of the commit each repository was read at. Give `map_pages.py` one `--code` for each repository, the same as for `check_pages.py`, such as `--code client=../client-idle-timeout`. The map then shows each place as its file's name and line, such as `SettingsPackage.ts:227`, with its whole path on hover, and links that open it in VS Code and IDEA. A list of two or more places, joined by commas or "and", shows as a bulleted list, one place to a bullet, in a paragraph, a bullet point, a table cell or a step's `Data`: the words before the list stay before it, and words after its last place, up to the end of their sentence, such as `send it`, stay in that place's bullet. A paragraph that holds such a list is split around it, since a paragraph can't hold a list.

- **The links open the checkout of the map's own branch,** whichever checkout the pages were read from. The branch is the one that the map folder is named after, such as `pause-limit` for `flow-map/pause-limit/web`, and the checkout is that repository's worktree on it, such as `client-pause-limit`. A repository that the branch has no worktree of opens in its parent map's branch's worktree, and so on, and at the top in the checkout of its default branch, such as the main checkout on `master`. So the default branch's map never opens a change's worktree, even when its pages were read in one, and a change's map opens its own. `page-code.json` in the map folder keeps each repository and its main checkout, from `--code`; a change's map without one uses its parent's.

  > Example: `main`'s pages were read in `client-idle-timeout-read` and `server-idle-timeout-read`. The `main` map opens `client` and `server`, on master. The `idle-timeout-read` map opens `client-idle-timeout-read` and `server-idle-timeout-read`.
- **The line is the one in that checkout now.** The map reads `git diff` from the page's commit, so lines added above a place move it. When the line itself changed, or the commit isn't in the checkout, the hover says so. Through the editor-links server, every place opens as the page's commit has it instead, as below.
- **After a squash and merge, the links still open.** The landing gives the parent's map the change's repositories, and once the change's worktree is removed, its places open in the parent branch's checkout. The links are fixed when the map is drawn, so after making or removing a worktree by hand, draw the map again with `flow_map.py <map folder>`.
- **When the editor-links server answers** at `http://127.0.0.1:8770` as the map is drawn, the links go through it, so they open from the Claude desktop app too, which drops `vscode://` and `idea://` links. Otherwise they are `vscode://` and `idea://` links. `~/.ksp/editor-links/install.sh` installs the server. `EDITOR_LINKS` in the environment names another address for it, such as one where nothing listens, for tests.
  - **Through it, every place opens as the page's commit has it:** at the page's own line, in a checkout of that commit beside the repository's main checkout, such as `client-at-0899852d9046`. So it shows the code that the page was read from, even when the checkout changed, moved or deleted the file since. The editor opens that checkout as a project, in its own window, and the file in it, so Go to Definition and Find Usages stay at the commit. A file that hasn't changed opens that way too, so a click always shows the commit, never sometimes the commit and sometimes the checkout. Only a checkout that lacks the commit opens its file as it is now, and the hover says so. The hover also says when the file changed since, and the report counts both and names the commits' checkouts.
  - **The server makes a commit's checkout at its first click,** with the git-worktrees skill's `add <repo> --at <commit>`, which lists it in the workspaces, as any worktree.
  - **A commit's checkout goes once no map or snapshot names its commit,** in any map in the folder of all maps: when the snapshot that named it goes past the newest 5, when the map's pages are drawn again at another commit, or when a [pinned map](#a-map-pinned-at-commits) that named it is removed. The git-worktrees skill's `remove` takes it away, and keeps one with changes, such as an edit made in it, and the report names it with the reason.

  - **A sweep takes the rest.** `stale_maps.py --draw` also removes each commit's checkout, beside the folder of all maps and beside the maps' repositories, that no map or snapshot names and that was made more than 7 days ago: one made to read the code of an incident, one whose map was deleted by hand, or one that was kept the last time. A younger one is left, and the report names it. A sweep removes no map, snapshot or run, and a checkout that a link needs again is made again at its next click.

    > Example: `main`'s pages were read at server commit `f44912f8933d`, and a run kept a snapshot. Its pages are read again at `a1b2c3d4e5f6`, so `server-at-f44912f8933d` stays, since the snapshot still names it. Five runs later that snapshot goes past the newest 5, and the report says `Removed /Users/kev/projects/server-at-f44912f8933d, since no map or snapshot names its commit any more.`

    > Example: the `main` map's pages were read at client commit `0899852d9046`. The link of `IdleTimer.ts:48` is `http://127.0.0.1:8770/vscode/Users/kev/projects/client/src/IdleTimer.ts:48?at=0899852d9046`, which opens `/Users/kev/projects/client-at-0899852d9046/src/IdleTimer.ts` at line 48, in a VS Code window of that checkout.
  - **The map stays on screen after a click:** the server answers a person's click on a page of this machine with "204 No Content". Only a server that opens files at a commit takes the links: it says so with "as of" on its `/opened` page. An older one refuses the map's clicks, so until it's installed again, the links stay `vscode://` and `idea://`.
- **Without `--code`, and without a parent's record,** a place shows only its short text, with no links.

#### A sequence page opens from its spec ID

A page whose first heading starts with spec IDs, as a step's name does, such as `# AUDIO-001, AUDIO-002: Reopening a Class`, is the **sequence page** of those rules. It shows the calls that cross the network for them, as a sequence diagram with the data on each arrow. The [architecture-map](../architecture-map/SKILL.md#sequence-pages) skill writes it from the code, and checks it.

- **It gets no tab.** Each screen that names one of its IDs shows that ID underlined, and a click on the ID opens the page in a dialog as wide as the window. Its text and its lists, such as the "Not drawn:" lines under a diagram, take that whole width, as the diagrams do. An ID without a sequence page stays plain text, and opens nothing.
- **An ID in a page's text opens its page too.** On a sequence page, in the Architecture tab, or in a comparison's page, an ID written in the text, such as "That is the path of IDLESET-014.", is underlined, and a click opens IDLESET-014's sequence page in the same dialog. The page's own IDs, and IDs in code, in a heading or in a link, stay plain text, as does an ID with no sequence page on this map.
- **Its notes put one sentence on each line.** A list item's bold lead, such as **Message 7 is sent only for a company on an Enterprise plan,**, gets a line of its own, with the rest under it. Each sentence then starts a line, after a `.`, `?` or `!` that a word in capitals, a number or a place in the code follows. A quote that a small letter follows, such as `"... on Enterprise Plan." is a fixed text`, ends no sentence. The page's other text, and the Architecture tab, stay as they are.
- **One page is one path, never all flows at once.** Rules on the same path share a page, and its title names each of them. "All flows" has no sequence of its own.
- **Everything else is as for any page:** `map_pages.py` draws it, a change's map shows its parent's, it lands with the change, and a comparison lists it with what changed.
- **The report counts them,** and names each spec ID of the map that has none. A rule that never leaves its screen needs none. It also names an ID that two pages claim, and a page whose IDs no step names:

  ```text
  Sequence pages: 4, for 6 of the map's 7 spec IDs. Without one: AUDIO-003.
  ```

#### A click on a step shows what it sends

Under each sequence diagram, the page has a table of its steps, `| Part | Data | Read from |`, with a row for each participant and each numbered message. The map doesn't show that table. It shows the diagram as the SVG that Mermaid drew, and each row opens from the diagram:

- **A click on a message's number, or on its text,** opens a card beside it with the message, its `Data`, and its `Read from`, one place of the code on each line. Words after a place stay on its line, such as `Api.ts:20 send it`. A JSON object or array in its `Data`, such as a walked answer written as `` `{"enabled":true}` ``, shows as a block of its own, pretty-printed, and the "and" or comma that joined it to the words beside it goes. So does one in a bullet point of any page, such as a note under a diagram. An item of a loose list, with blank lines between its items, keeps it in its line, since its paragraph can't hold a block.
- **A click on a participant's box** opens where it was read from.
- **Another click on it, a click elsewhere, or Esc closes the card.** In the dialog, the next Esc closes the dialog.
- **A row that names nothing the diagram shows,** such as message 7 of a diagram of 6, stays under the diagram as a list, and the report names it:

  ```text
  pages/audio-001-reopening-a-class.md: diagram 1 shows no 7, so that row shows under it. Name each row as a box or a message number of the diagram.
  ```

- **The map's page still loads nothing.** The SVG is part of the page, with IDs of its own, so two diagrams never share an arrowhead.
- **A comparison of two maps keeps each sequence's SVG,** before and after side by side, so a click on a number or a box opens its card there too: the old diagram opens the old step, and the new one the new step. The old SVG's IDs get an end of their own, so the two still share no arrowhead. The steps don't show under them, as on the map, since each one opens from its number or box, and a changed step's card marks its changed words line by line. On a page that changed, each number or box whose step was added, changed or removed is ringed in green, amber or red, so the reader sees which to open. A page that was added or removed rings none, since all of its steps were. A row that names nothing the diagram shows still shows under it, as on the map.
- **A diagram without its SVG,** such as one drawn before, is drawn again. If it still has none, it shows as its picture, with its steps listed under it.

Any other table, such as the commits at the top, or one under a flowchart, shows as a table.

**Why a click and not a table:** the table repeats every number of the diagram, far below it, so the reader looks back and forth. A card beside the number shows the message's data and code where the reader already looks.

**Why from the spec ID:** a reader asks how one rule works, on the screen that shows it. One rule has one path through the network, so its diagram stays small enough to read. A diagram of every flow at once doesn't.

### Compare two maps

A map of a family, such as a parent's map and its changes' maps, has a **Compare** bar: "from" → "to". It shows what changed between two maps, such as between the parent's map and a change's map, or between the parent's map now and as it was before a change landed. The bar shows only where there is another map to compare with.

```text
Compare  [001-initial 2026-12-08 16:57 → 001-initial-verify-reminder 2026-12-09 10:12 ▾]  [ ] Only what changed  [Branches]
```

- **Its button opens a table of runs.** A run is a map as one run left it: a branch's map now, marked "head", or one of its [snapshots](#compare-two-maps). The newest run is on top. Each row says when the run walked and how its flows ended, such as "27 passed, 1 failed". A branch's map now is tagged "head" beside its time. Where the family has more than one branch, each run is tagged with its branch too, such as "main head" or "pause-limit".
- **A light on the left of each row says whether its walk is over:** a fixed green for a run that finished, and a glowing orange for a walk that is running now, as [A walk that is running](#a-walk-that-is-running) says.
- **A second tag names where the run's flows were walked,** as each run's `walk.json` said, such as "staging". A map whose flows were walked in several environments names each, the newest walk's first: "production, staging" after a catch-up in production's sandbox that walked some of the flows. A run on a mock has no such tag.

  A run taken in before its walk wrote `walk.json` has no tag either. Where it's known where those runs walked, such as when the e2e repository had only one environment then, say so once, and the map notes it on each flow that names none, in the map and in its snapshots:

  ```bash
  python3 -I <this skill's folder>/scripts/flow_map.py <map folder> --walked-in staging-eu02
  ```

  Note a parent's map before its change's maps, since a change's map takes its parent's flows. A flow that names its environment keeps it, and a new run's `walk.json` always says where it walked, so `--walked-in` takes no pictures folder.
- **Each row names every repository that was involved, with its commit,** one column for each repository, with the commit's subject beside it:
  - **The flow tests' repository,** from `--tests`: the commit that the run walked. A run on changes that weren't committed says so.
  - **The code that the run walked,** from `--code`.
  - **The code that the map's pages were read from,** marked "pages", as each page's `| Repository | Commit |` table names it. A run on a deployed product, such as staging, walked whatever was deployed there, so its row can name only this commit for the code.

  ```text
  Note                 Walked                                        Flows       shop-e2e (flow tests)              shop-frontend             shop-backend
                       2026-12-09 10:12  pause-limit head  local     12 passed   4c1d2e9 Limit the pause to an hour 8d41e07 Limit the pause   6ace5c4 Limit the pause
  after pause landed   2026-12-08 16:57  main head         staging   12 passed   122a64e Pause a lesson             922e403 pages             f44912f pages
  before pause landed  2026-12-08 14:40  main              staging   11 passed   2cb957d Walk the player            922e403 pages             f44912f pages
  ```

- **A run is named by the date and time that it walked,** such as `2026-12-08 13:04 → 2026-12-08 16:57`, or else by the commit of the flow tests that it walked. The bar, the list beside the screens, a step's card, and a page's "Compared with" and "From" lines all name it so. The table says the rest: its commits, "head" for a branch's map now, where it walked, and, in the "Note" column, the name that a snapshot was kept under. Its branch comes first only where the family has more than one, such as `001-initial 2026-12-08 16:57 → 001-initial-verify-reminder 2026-12-09 10:12`. The name that a snapshot was kept under, such as "before pause landed", shows only in that column, since it says why the run was kept, and not when. A snapshot of the same run that its branch's map shows now has no row of its own: that row carries its name too, such as "after pause landed" on the row of "main head".
- **After an amend that only adds a walk's lines to the message,** the run is on the new commit: the newest commit of the repository's branches with the same tree.
- **The bar names what the page shows,** such as `2026-12-08 13:04` for one run alone, or `2026-12-08 13:04 → 2026-12-09 10:12` for a comparison, and opens the table of runs. Where the two runs walked in different environments, each name has its environment beside it, such as `2026-12-08 13:04 staging-eu02 → 2026-12-09 10:12 dev01-eu01`, since a difference between them may come from the environment and not the code. Two runs in the same place, or one that doesn't say, show none. Above the table, "From → To" says what a comparison would compare:

  ```text
  Open a run, or compare two
  [From  nothing]  →  [To  2026-12-09 10:12]  [Compare]
  ```

- **A click on a run opens it alone,** with nothing compared: its own page, such as a snapshot's `…/landed/2026-12-08-200909-before-remove-call-graph-landed/`.
- **To compare, click "From" or "To", then a run for it,** and then Compare. "From" starts empty, or as the run compared now, and "To" as the run that the page shows. While a side waits for its run, the run on the other side can't be clicked, so the two are never the same run. "×" empties "from".
- **The table marks "from" in amber and "to" in blue,** and shows in bold each commit that differs from the "from" run's.
- **A page that holds its parent's map, such as a published one, keeps itself as "to",** since it holds no other run's page: its "To" can't be clicked, and a click on a run compares it with the page's map.
- **The page is always "to".** Picking another "to" opens that map's page, with the "from" picked. The address keeps the choice, such as `…/001-initial-verify-reminder/android/?from=/001-initial/android/`, so a link shares it. `&only=1` keeps "Only what changed" ticked.
- **A list beside the screens sorts each flow:** added, edited, removed, walked again, and the same. A button opens its steps, "before" beside "after", with the words that changed marked. A removed flow shows in the list only, with its old steps one click away. A step without a screen shows its whole text, wrapped, "before" beside "after".
- **A spec ID opens its sequence page there too,** in a step's card and in Branches, as on the map: this map's page, or, when only the other map has one, such as a page that the change removed, that map's page, with a line that names its map. An ID without a page stays plain text.
- **On the screens, an ID that this map has no sequence page for opens another map's,** the "from" map's, or else the family's first map that has one, with the line that names its map. For example, a snapshot kept before its map had sequence pages shows its IDs underlined too, and IDLESET-016 opens the page that the branch's map has now. That page keeps its links to the code, and its spec IDs open their pages too. In a comparison, it shows what changed, as a page under its tab does, such as "Compared with 2026-12-08 16:57: this page was removed."
  - **Its places open in this map's own run's code,** through the editor-links server, so a run picked in the bar opens its own code everywhere, also on a page that another run lends it. Where this map's run names another commit of a repository than the page was read at, each link names the run's commit as `?at=`, and the page's as `&from=`, and the server moves the line from the page's commit to the run's. The line that names the page's map says so, such as "Its places open in this run's code: client 4c1d2e9.", and so does each place's hover. A place whose line itself changed between the two commits opens at the nearest line, and a file that the run's commit lacks opens as the page's commit has it. Both times, a macOS notification says so. The page's own "Repository | Commit" table still names the commit that it was read at.

    > Example: a snapshot's run names client commit `4c1d2e96a7b3`, and it borrows IDLESET-016's page, which was read at `0899852d9046`. The link of `IdleTimer.ts:48` becomes `http://127.0.0.1:8770/vscode/Users/kev/projects/client/src/IdleTimer.ts:48?at=4c1d2e96a7b3&from=0899852d9046`. The older commit has 3 lines fewer above that line, so it opens `/Users/kev/projects/client-at-4c1d2e96a7b3/src/IdleTimer.ts` at line 45.
- **The screens show it too:** a flow that the change added or edited is marked on the map, and "Only what changed" fades the rest.
- **A tab of a page that changed** gets a count, and the list names each page added, changed or removed. The page shows the words that changed, and each changed diagram as two pictures, "before" beside "after", with the boxes and arrows added or removed, or a sequence's participants and messages. A sequence page has no tab, so it opens from the list.
- **Branches** opens a table of which branch walked which flow, and wrote which page. A flow that two branches walked is on top: the second to land walks it again on the first one's code. The bar shows it only for a family of several branches' maps: a family of one branch, such as a map whose changes have all landed, has nothing to tell apart, and a page that holds its parent's map can't read the others.
- **The page finds the family by itself,** through the maps' own files on the same server: each map's `flows.json` names its parent, and the parent's names its `children`. So serve the folder of all maps, as [Open the map for the user](#open-the-map-for-the-user) says.

What makes a flow edited, and not only walked again:

```mermaid
flowchart TD
    Flow[A flow on both maps] --> Words{Did its title, steps, descriptions, texts or outcome change?}
    Words -->|Yes| Edited[Edited]
    Words -->|No| Pictures{Did its pictures change?}
    Pictures -->|Yes| Again[Walked again: shows how much a picture differs at most, in a dashed box]
    Pictures -->|No| Same[The same]
```

**Why the pictures alone don't make a flow edited:** two walks of a screen that didn't change can differ by more than 10% of their pixels, such as through a clock, a cursor, or an animation caught at another moment. The words say what the flow does, and the pictures show it.

What keeps a comparison true:

- **Each `--land` keeps the parent's map as a snapshot,** in `landed/<time>-after-<change>-landed/`, named by the commits of its `--code` checkouts. The first landing also keeps the map from before it, as `…-before-<change>-landed`. The "after" snapshot's run is on the flow tests' commit that the change landed as, and the "before" one's on the commit that the map was walked on before. The newest 5 stay, enough to compare the last few runs, such as catch-ups on the default branch. When one goes past them, so does the checkout of each commit that only it named, as [A place in the code opens in the editor](#a-place-in-the-code-opens-in-the-editor) says. A snapshot shares its pictures with the map as hard links, so it takes little room.
- **A run on a commit of the flow tests keeps a snapshot too,** as `landed/<time>-walked-at-<commit>`, when the checkout has no changes that aren't committed. So the table can compare every walked commit later, after the map has moved on. A run that left the map the same as its newest snapshot, on the same commit, keeps none.
- **A snapshot from before maps kept their commit** gets one when the map is drawn with `--tests`: the commit that it names in that repository, or, for the map from before a landing, the first parent of the landing's commit. A map whose walks are those of its newest snapshot is on that snapshot's commit.
- **A snapshot can be drawn again with the current skill,** so its page looks like the map's after the skill changed: `map_pages.py <map folder>/landed/<snapshot>`. That writes only its `index.html` and its pages' `page.html` and `page.json`, which are its own copies. Its flows, digests and pictures stay as they were, and so do the map's, which shares those pictures. Its places in the code open in the checkouts of the map that it was kept from.
- **After a landing, every other change's map on that parent is drawn again,** and its own children too, so each takes in what the parent got. Until a change's map is drawn again, the page still compares it with its parent's map as it is now, and says that the map was drawn before its parent last changed. A map that can't be drawn again doesn't stop the others: the report says why, with its command, such as `Couldn't draw it again (FileNotFoundError: …). Draw it by hand: flow_map.py <map folder>`. Tell the user, and run the command once the cause is fixed, unless that map's folder was on its way to the Trash.
- **A flow that the parent changed after this change walked it** is marked in the list: walk it again here. It's the same flow that `--land` refuses, as [A change's map](#a-changes-map) says.
- **`digests.json`** in each map holds a fingerprint of each picture, flow and drawn page, so the page compares two maps without loading every picture.
- **A published change's map** holds its parent's flows and pages, without the parent's pictures. Served alone, it still compares itself with its parent: it marks what changed and the words, and shows only its own pictures.

### A walk that is running

Run every walk's command through this skill's script, so the map shows the walk while it runs:

```sh
python3 -I <this skill's folder>/scripts/walking.py <map folder> [--environment <name>] [--tests <checkout>] -- <the walk's command>
```

For example, a walk of two flows in staging, for the `001-initial` map (made up):

```sh
python3 -I /Users/kev/.ksp/skills/flow-tests/scripts/walking.py /Users/kev/projects/shop/flow-map/001-initial/web --environment staging -- ./run.sh test staging tests/pause.spec.ts tests/sign-in.spec.ts
```

While it runs, the table of runs has a row on top for it, and the bar's button shows the same light:

```text
Compare  [(orange) 2026-12-09 10:12 ▾]

                   Note                Walked                          Flows        shop-e2e (flow tests)
(orange, glowing)  walking at 8d41e07  2026-12-09 14:03  staging       Walking now  8d41e07 Walk the pause at its limit
(green)            walked at 4c1d2e9   2026-12-09 10:12  head staging  12 passed    4c1d2e9 Limit the pause to an hour
(green)                                2026-12-08 16:57  staging       11 passed    122a64e Pause a lesson
```

- **The map folder is the one that the run will be drawn into,** the same one that `flow_map.py` gets after the run. `--environment` names where the walk walks, as the run's `walk.json` will. Leave it out on a mock.
- **The command is the one that runs the tests,** such as `npx playwright test` or the e2e repository's `./run.sh test staging`, with its own arguments after it. The drawing of the sheets and the map comes after, and not through this script.
- **It only runs the command and lists the walk.** The command's output and exit code pass through, so a failed walk still fails. While the command runs, `walking.json` in the folder of all maps names the map, when the walk started, and where.
- **The page shows the walk within 5 seconds, without a reload.** Its row says when the walk started, its branch where the family has several, and where it walks. A walk has no run to open yet, so its row can't be clicked.
- **Its row names the flow tests' commit that it walks,** in that repository's column, with the commit's subject, and its Note says so too, such as `walking at 8d41e07`, as a run that finished says `walked at 4c1d2e9`. The script reads the commit when the walk starts, from the checkout that the map keeps from a draw with `--tests`. A checkout with changes not committed says so beside the commit. For a map that keeps no such checkout yet, such as before its first draw, give `--tests <checkout>`, as to `flow_map.py`.
- **The other repositories' cells stay empty until the run is drawn.** Which code a run walked comes from the draw's `--code`, or from the map's pages, and a walk in a deployed environment walks whatever runs there. The light in the bar's button shows it with the table closed, and its title says the same as the row.
- **Each run that finished has a fixed green light,** on the left of its row. A map that was never walked, such as a change's map on its first day, has none.
- **Several walks at once each get a row,** such as two sessions that walk two branches' maps. A walk of a map that isn't in the page's family doesn't show on that page.
- **A map alone, which has no bar, gets one while it is walked,** and keeps it until the page is reloaded. A family with no Note column gets one while a walk with a note runs.
- **The light goes out when the command ends,** also when it fails or is stopped. The new run shows once the map is drawn and the page is reloaded.
- **A walk that was killed stops showing by itself,** within 20 seconds. The script says every 5 seconds that the walk is alive, and the page counts a walk that didn't say so for 20 seconds as stopped.
- **Each draw gives the folder of all maps its `walking.json`,** with no walk in it, so a page that asks for it gets an answer. A published page, which can read no other file, shows no walk.

> Example: one session walked the `main` map in staging for 8 minutes. The user had the map open in another tab and couldn't tell whether the walk was still going, or which of the rows was the new one. With the script, the table's top row glows orange with "Walking now" until the walk ends.

**Why a file, and not the server:** the map's server only hands out files, so every session, and a walk started from a terminal, can say that it walks by writing one. **Why a sign of life:** a walk that is killed can't take its line out, and a light that glows for a walk that died would be worse than none.

### A map pinned at commits

In an incident, the map should show the code that runs where it happened, not the code that its pages were read at. `pin_map.py` copies a map, and pins the copy's pages at commits that you pick:

```bash
python3 -I <this skill's folder>/scripts/pin_map.py <map folder> --at <repository>=<commit or tag>... [--environment <name>] [--name <point>]
```

- **The commits come from the user, or from the environment.** Which commit runs where differs from product to product, so the e2e repository says it, not this skill: its `./run.sh commits <environment>` ends with the `--environment` and `--at` arguments, as Spec Workflow's [project setup](../spec-workflow/references/project-setup.md#set-it-up-for-every-environment) says. Without that command, ask the user for each commit, such as a release tag or a build's commit. A tag works as it is, such as `--at backend=v1.4.0`, and a commit or tag that the checkout lacks is fetched first. Never read it from production's systems.
- **The copy goes beside the branches' maps,** as `<folder of all maps>/<point>/<platform>`, such as `flow-map/production-eu01-2026-12-12-0211/web`. Its title says what it's pinned at, and the map server shows it at its own address, such as `http://localhost:8765/production-eu01-2026-12-12-0211/web/`.
- **Each page names the new commits,** and each place in the code moves to its line there, as `git diff` between the two commits says. So its links open the code that runs at those commits, each in that commit's checkout, as [A place in the code opens in the editor](#a-place-in-the-code-opens-in-the-editor) says.
- **A place whose own lines changed, or whose file is gone,** is listed in the report, and in `flows.json` as `snapshot.pinned.changed`. What its page says was read at the old commit, so read it again with the [architecture-map](../architecture-map/SKILL.md) skill, then draw the copy with `map_pages.py`.
- **Its screens are the map's,** from its last walk. To see the screens as they run, walk where those commits run.
- **The report says how far each commit is** from the one that the pages were read at, and what the default branch has that it doesn't, such as a fix that's merged but doesn't run there yet. A repository that the pages read no code of, such as `session-service` for a map of `client` and `server`, is left out, and named.
- **It never lands, and stays until the user asks to remove it,** with `pin_map.py --remove <pinned map>`. That also removes the checkout of each commit that only it named.

> Example: the `main` map's pages were read at server `f44912f8933d`. `./run.sh commits production-eu01` says that production runs server `41593b6d445c`, and its last line goes to `pin_map.py flow-map/main/web`. The report says `server: 41593b6d445c; the pages were read at f44912f8933d, 73 commits before it; origin/master has 12 commits that it lacks, so a fix merged there may not run here yet.` Of 1004 places, 25 moved to another line, such as `UserAdminApi.java:517`, which is line 516 there, and none changed.

### After the skills change

After the skills change, such as after a pull of commits made on another computer, ask which maps they would draw differently, before walking anything again. [Catch up first](#flow-tests) runs this at the start of each session's first walk or draw:

```sh
python3 -I <this skill's folder>/scripts/stale_maps.py <workspace>/flow-map [--draw]
```

For example (made up):

```text
Skills at e5098af, in /Users/kev/.ksp/skills

Draw again: 1 map, from the flows they keep. No walk needed for this.
  001-initial/android: its map and pages
    uv run --no-project --with markdown-it-py python -I /Users/kev/.ksp/skills/flow-tests/scripts/map_pages.py /Users/kev/projects/shop/flow-map/001-initial/android
  The changes:
    e5098af flow-tests: a list of places in the code shows as bullets
    ec6a84a flow-tests: a JSON value in a step's data shows pretty-printed

Walk again: 1 flow, walked before a change to what a run records
  001-initial-pause-limit/android: Pause
  The changes:
    6c671b9 flow-tests: a step's clip shows the finger as it lifts

Drawn with the skills as they are: 001-initial-pause-limit/android

To draw them all again: python3 -I /Users/kev/.ksp/skills/flow-tests/scripts/stale_maps.py /Users/kev/projects/shop/flow-map --draw
```

```mermaid
flowchart TD
    Map[Each map in the folder] --> Drawn{Did the files that draw its page or its pages change since it was drawn?}
    Drawn -->|Yes| Redraw[Draw it again, from the flows it keeps]
    Drawn -->|No| Fine[Nothing to draw]
    Map --> Flows[Each flow that this map walked]
    Flows --> Known{Does the map know which skills walked it?}
    Known -->|No| Unknown[Can't tell: its next walk records it]
    Known -->|Yes| Walked{Did the files that make its clips, or the web recorder, change since?}
    Walked -->|Yes| Walk[Walk it again]
    Walked -->|No| Kept[Its walk still holds]
```

- **Each draw stamps the map,** in `drawn-with.json` in its folder: the skills' commit, and a fingerprint of the files that drew its page. `map_pages.py` stamps the pages the same way. A run also stamps each flow that it walked, with the files that made its clips. A landing carries the change's stamps into its parent's map. The stamps are no part of the map's digests, so they never make two maps differ.
- **The fingerprint is of the files, not of the commit.** So a commit that changed only a `SKILL.md`, or another skill, needs nothing, and a change not committed yet counts too. The files are the script that draws the part and every module beside it that it imports, so a new module counts once a script imports it:

  | Part | Drawn by | Takes |
  | --- | --- | --- |
  | The map's page | `flow_map.py`, with the page's `assets/` | `flow_map.py <map folder>` |
  | Its pages | `map_pages.py` | `map_pages.py <map folder>`, which draws the map too |
  | A flow's walk | `flow_sheets.py`, with web-browser-tests' recorder in its `assets/` | a walk of that flow. A changed recorder is copied into the tests' repository first |
- **`--draw` draws each map that needs it again,** parents before their children. It changes no flow and walks nothing. A map that can't be drawn doesn't stop the others: it prints the map's command, to run by hand.
- **`--draw` also sweeps the commits' checkouts,** as [A place in the code opens in the editor](#a-place-in-the-code-opens-in-the-editor) says, and lists each one that it removed, kept, or left for now under "Commits' checkouts:".
- **It lists the commits** since the oldest stamp, that touched those files. A stamp from a commit that this checkout doesn't have, such as one not pushed from the other computer, can't be listed, and the report says so.
- **A map from before the stamps** is drawn again, and its flows are "can't tell". A flow that a change of how a test is written needs walked again shows nowhere here, since that change is in the tests' repository: read the change's commit to tell.
- **A snapshot in `landed/`** stays as it was kept. Draw one again by hand, as [Compare two maps](#compare-two-maps) says.

**Why ask before walking:** most changes to this skill change how the map is drawn, which a draw from the flows the map keeps takes in within seconds. A walk takes minutes for each flow, and needs the emulator or the test browser.

### Open the map for the user

The user may call the map the screenflow, such as "open the screenflow". Once the map is drawn, open it for the user in the browser that the `browser-pilot` skill picks, never in their own Chrome. A path in the chat opens nothing. The page scrolls and zooms, its list picks one flow and fades the others, and a click shows a picture larger, with a player that pauses its clip. On a map with pages, each page has its tab beside "Flows", and an underlined spec ID opens its sequence page.

```mermaid
flowchart TD
    Drawn[The map is drawn] --> Serve[Start the map's server with map_server.py]
    Serve --> Which{Which browser does browser-pilot pick?}
    Which -->|The Claude desktop app's browser| Pane[Attach the pane to the server, with the flow-map entry]
    Which -->|Another, such as Playwright in a CLI| Other[Open the map's address in a new tab]
    Which -->|None| Tell[Tell the user the map's address]
```

- **Serve the folder of all maps, because a `file://` page won't open.** Neither the Claude desktop app's browser pane nor the `playwright-chromium-browser` server opens one. Start the server with this skill's script, on the folder that holds every map, such as `<workspace>/flow-map/`:

  ```sh
  python3 -I <this skill's folder>/scripts/map_server.py <workspace>/flow-map [--port 8765]
  ```

  ```text
  Serving /Users/kev/projects/shop/flow-map at http://127.0.0.1:8765/, as process 21619.
  It keeps running after this session ends, until the machine restarts. To stop it: kill 21619
    http://127.0.0.1:8765/001-initial/android/
    http://127.0.0.1:8765/001-initial-pause-limit/android/
  ```

  One server shows every branch's map, each at its own address, which the script lists. It is the script itself, with Python's `http.server`, on `127.0.0.1` only.
- **The server outlives the session that started it.** The script starts it as a process of its own, in its own session, with no terminal and no pipe of the session's. So the end of the session, of its shell, or of its background tasks doesn't stop it. Only a restart of the machine does, or a kill of its process.
- **The server tells the browser to ask again before it shows a copy that it saved,** with `Cache-Control: no-cache`. So the map's address always opens the map as it is now, also right after a draw. For a file that is the same, such as a picture, the browser gets "not modified" and keeps its copy.
- **Never start the server another way,** such as `python3 -m http.server` as a background task of the session, or with `nohup` or `&` in the session's shell. Such a server ends with the session, and the user's open map stops answering. It also sends no cache rule, so a browser shows its saved copy of a page for hours without asking.
- **A server that was started another way is reused, and the script says so:** `Already serving …, by a server that this script didn't start`, with the command that finds it. Tell the user, and stop it only if you started it, or the user asks. Then run the script again.
- **Never stop the server,** not at the end of a run and not to "clean up": the user keeps the map open across sessions. Stop it only when the user asks, with the `kill` that the script printed.
- **A later run reuses the server.** Run the script again each time: while the server still runs, it says `Already serving …` and starts nothing, and a reload shows the new map. After a restart of the machine, it starts the server again.
- **When the port is taken by something else,** the script says so and starts nothing. Give another port with `--port`, such as `--port 8766`, and use that address.
- **In the Claude desktop app, attach the browser pane to that server,** with an entry that has a `url` and no command. The app then starts no server of its own, which would end with the session. Add the entry once, under `configurations` in the session folder's `.claude/launch.json`:

  ```json
  {"name": "flow-map", "url": "http://127.0.0.1:8765", "port": 8765}
  ```

  Start the server with the script first. Then open the pane with `preview_start`, by the entry's name, `flow-map`, and go to the map's address. The `url` is the server's address alone: the app refuses one with a path. Replace an older `flow-map` entry that has a `runtimeExecutable`, since it starts a server that ends with the session, and can't have the port while the script's server runs.
- **With another browser,** such as the `playwright-chromium-browser` server in a CLI, open the map's address in a new tab.
- **With no browser tool at all, tell the user the map's address.** Don't run `open` on it: that opens the user's own browser.

> Example: a run drew the map and only named `flow-map/index.html`, so the user had to ask where the page that joins all the screens was. Open the map at its own address at the end of each run, such as `http://127.0.0.1:8765/001-initial/android/`.

> Example: a session started the server as one of its background tasks. The Mac restarted, the session ended, and the user's open map answered nothing, with no walk running. A server that the script started would have kept running until the restart, and the next run's script would have started it again.

> Example: a map was drawn again with lights for its runs, and the tab that opened its address still showed the map without them, twice. A plain `http.server` names no cache rule, so Chrome kept its copy from an hour before, of a page last changed two days earlier, and didn't ask. Only a reload brought the new page.

**Why `127.0.0.1` only:** a server that listens on every network interface lets other devices on the network open the map. Its pictures show whatever the screens showed, such as the test account's address.

## Check before you finish

- **Each step's name** says what its picture shows, starts with the rule's spec ID where it shows one, and holds no secret.
- **Each step that names a spec ID** has its description, in plain words, and no ID has two.
- **Each step with no screen** has its text, taken from what really happened, with no secret in it.
- **Each page** of the map folder is drawn, and the map's report has no line about it.
- **No frame and no picture** shows a secret, and the recording has a `pause` line where one was typed.
- **Each walk ran through `walking.py`,** so the map showed it while it ran.
- **The sheets are drawn,** then the map, and the map is [open for the user](#open-the-map-for-the-user), on the server that `map_server.py` started, which is left running.
- **A branch's run went into its own map,** [with `--code`](#a-changes-map), and each flow that the report says to walk again was walked, or named to the user.
- **Nothing was installed** on the machine, and each missing tool was named.
