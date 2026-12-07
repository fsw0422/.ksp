---
name: web-browser-tests
description: "Set up, write, run and fix flow tests that drive a web app in a test browser with Playwright: the facts to settle when a web app's flow tests are set up, a test browser only (never a person's own browser or profile), starting the app as its mock and picking a scenario, finding things the way a user does, keeping secrets out of step names, pictures, traces and logs, recording each step's frames through Chromium's screencast with the page's own clicks and typing, keeping the requests that each step sends to the product, masked, for the calls on the flow map, and the known traps. Use together with flow-tests, which covers writing a flow test and drawing the clips, sheets and flow map, when a web app's flow tests are set up or extended, when they run, or when a run fails because of the browser rather than the app. Not for unit tests, and not for browsing on the user's behalf, which browser-pilot covers."
---

# Web Browser Tests

Run a web app's flow tests in a test browser: the app's own pages, driven the way a user would, with [Playwright](https://playwright.dev) and its test runner, `@playwright/test`. In a project built with Spec Workflow, the app runs as its mock, on made-up data, and the tests live in the frontend repository. Where a `--from-code` run walks the real product, they live in the e2e repository. This skill is general know-how. A project's own facts, such as how the mock starts, live in the repository that holds the tests: in the runner's config, the tests' helpers, and `.env.example`, with its secrets in its untracked `.env`. Read those first, and the README of a repository that Spec Workflow didn't create, which may hold such facts. A new project has none of them yet: [Set up the tests](#set-up-the-tests) says what to settle.

What every platform shares is in [flow-tests](../flow-tests/SKILL.md): how to write a flow test, the pictures a run leaves, and the scripts that draw the clips, the sheets and the flow map. This skill adds what is the web's own.

**When the project has a framework of its own on top of Playwright,** such as a company's own test framework, follow it for the runner, the test data and the helpers. The method here and in flow-tests still holds, and the recorder in this skill's `assets/` needs only a Playwright `Page`.

```mermaid
flowchart TD
    Run[A web test run] --> Built{Is the Playwright version's browser build installed?}
    Built -->|No| Stop[Stop, and give the user npx playwright install chromium]
    Built -->|Yes| Server{Does the base URL answer?}
    Server -->|Yes| Tests[Run the tests]
    Server -->|No, and the config has a webServer| Start[Playwright starts it, and stops it after the run]
    Server -->|No, and nothing starts it| Ask[Stop, and say which server is down]
    Start --> Tests
    Tests --> Chromium{Chromium, with clips on?}
    Chromium -->|Yes| Frames[Step pictures, with frames and inputs]
    Chromium -->|No| Stills[Step pictures only]
```

## A test browser only

Web tests run in Playwright's own browser builds, Chromium, Firefox or WebKit, with a fresh context for each test, which is Playwright's default. Never use a person's own browser or profile: no `channel: 'chrome'` with their user data folder, and no `launchPersistentContext` on it.

**Why:** a person's browser holds their real sessions, cookies and saved passwords. A test that signs in, or signs out, in it changes their accounts. A fresh context starts with nothing, and ends with nothing left.

> Example: a test that walks a running product needs a signed-in user. It signs the test account in once, in a setup project, and saves that context's `storageState` into a gitignored file. Each test then starts from that file, never from a person's profile.

## Set up the tests

Settle the facts that [flow-tests](../flow-tests/SKILL.md#set-up-the-flow-tests) lists with the user, and these web ones:

| Fact | Who decides | Where it goes |
| --- | --- | --- |
| The address the mock runs at, such as a local dev server | The project | `playwright.config.ts` |
| The base URL of an environment, only where the tests walk a running product | The user. Production only inside a sandbox that they accepted, as Spec Workflow's [Choose where to walk](../spec-workflow/references/spec-from-code.md#choose-where-to-walk) describes | The environment's file in the e2e repository. The walk's command picks the one in use, by the environment's name |
| The browsers | Chromium for the pictures. Firefox or WebKit only when the project needs them | `playwright.config.ts` |
| The viewport | The size most of the product's users have, such as 1280 × 720 | `playwright.config.ts` |
| How a test picks a scenario | The project, such as a start link, or a setting when the app starts | One helper of the tests, such as `startIn('the audio fails once')` |

- **Pin `@playwright/test` to one exact version** in `package.json`. Each version runs its own browser build: 1.64.1 runs Chromium build 1248. A new version needs a new download.
- **Check for the browser build, and install none.** `npx playwright install --dry-run chromium` prints each build's install location. When those folders are missing, or a run says "Executable doesn't exist at …", stop and give the user `npx playwright install chromium`. It downloads the build into a cache that the whole machine shares, `~/Library/Caches/ms-playwright` on a Mac: Chromium and its headless shell take about 570 MB.
- **The machine needs Node.** When it's missing, stop and name it.
- **Install the repository's own packages** from its lockfile, such as with `npm ci`.

## Test data

- **On a mock, the scenario is the test data.** Each test starts the mock in the scenario that its path needs: such as with a start link. Nothing is made through the UI, and nothing is left behind.
- **Where the tests walk a running product, the project decides how test data is made.** Use its own API, seed script or framework, in a fixture. Each test makes its own data, such as a new user with a unique email, so the tests can run in any order, and in parallel. Name what a test makes so it can be found, such as with a `flow-test-` start, and clean up what the project's API lets you.
- **Never on production,** unless the user says so for this run.

## Servers

- **Start the app as its mock.** The `webServer` command sets what picks the fake, such as `APP_BACKEND=fake`, and no flow test starts the backend.
- **Let Playwright start the mock's server,** with `webServer` in `playwright.config.ts`, at an address that only the mock uses, and `reuseExistingServer: !process.env.CI`. On a person's machine, a mock that already answers there is used and left running. A server that Playwright started, it stops after the run.
- **Stop no server the run didn't start.**
- **A run can use its own server** on another port, with its settings in the shell, so a person's own dev server keeps running.

## Find and drive

- **Find things the way a user does:** `getByRole` with the name, `getByLabel`, and `getByText`. Use `getByTestId` only for an element with neither text nor label.
- **Let Playwright wait.** An action waits until its element is visible, steady and enabled, and `expect` checks again until its timeout. Never use `waitForTimeout` in a test.
- **Keep the app's animations on,** the way people use it. Don't set `reducedMotion`, and keep the screenshots' default, `animations: 'allow'`.
- **Narrow a locator that matches two elements,** by its role and name, or within a region such as `page.getByRole('dialog')`. Playwright refuses to act on more than one.
- **One page for each flow.** The recorder follows the page that the test was given. A new tab or a popup gets no frames.

## Secrets

- **A mock needs no real secret.** Its password is made up, and the fake takes it. The rules below are for a test that walks a running product, and for a mock that still asks for something real.
- **Read secrets from the environment,** such as `SHOP_PASSWORD` from the untracked `.env`, and stop when one is missing. Never write one in a test, not even as a fallback, a step name, a title, or a log. When a test fails, Playwright copies its source into the `error-context.md` of its output.
- **Run a flow that types a real secret without the HTML or blob reporter.** Both name each typed value in the step's title, such as `Fill "<the password>"`, and no way of typing avoids it: `fill`, `pressSequentially`, `keyboard.type`, `keyboard.insertText`, and a boxed `test.step` all did, on Playwright 1.64.1. The `list`, `json` and `junit` reporters kept it out. Pass one for such a run, such as `--reporter=list`, since the config that `npm init playwright` writes uses `html`.
- **Turn the trace off in a flow that types a real secret,** with `test.use({ trace: 'off' })`. Playwright's trace keeps the text that `fill` and `type` send, and the HTML report keeps a copy of the trace.
- **Turn the video off where a secret shows in clear,** such as a code in a plain text field. A password field shows only dots.
- **Type a secret inside `flow.secret(field, act)`,** naming the field where it shows. The recorder writes no frame from the first key until that field is hidden, and for half a second more. No step picture can be taken meanwhile.
- **A mask covers a step's picture only,** such as `flow.snap(name, { mask: [field] })`, never the frames. Keep a secret that the frames could show inside `flow.secret`.
- **A saved `storageState` is a secret:** it holds the session's cookies. Keep it in a gitignored folder.

> Example: a made-up password typed with `fill()` showed up 6 times in the run's `trace.zip`, and the HTML report held a copy of it. A fallback password written in the test showed up in a failed test's `error-context.md`, though that test never typed it. With the password in the environment only, the trace off, the `list` reporter, and the password typed inside `flow.secret`, it was in none of the run's files. With the HTML reporter, the report named it in its `Fill` step.

## Record the pictures

This skill's `assets/` holds a recorder that writes the [flow-tests format](../flow-tests/SKILL.md#the-pictures-of-a-run), and follows its [rules for a recorder](../flow-tests/SKILL.md#record-beside-the-test). Copy the three files into the repository that holds the tests, such as into `tests/support/`:

- **`flow-pictures.ts`:** the test fixture `flow`, with `flow.snap(name, { description })` for a step's picture and its rule in plain words, and `flow.secret(field, act)` for a secret. When a test fails, it takes one more picture, "Where it stopped", unless a secret may still show.
- **`flow-recorder.ts`:** the frames and the inputs.
- **`flow-requests.ts`:** the requests that each step sends, as [Record the requests](#record-the-requests) describes.

How it works:

- **The pictures go to `test-results/pictures/<the test's title>-<an ID>/`,** inside Playwright's output folder. The title includes its `describe` blocks, and the ID is the end of Playwright's test ID, which differs for each test and project, and stays the same from run to run. Playwright empties that folder when a run starts, so a run never mixes with an earlier one.
- **The frames come from Chromium's screencast,** through the DevTools protocol (`Page.startScreencast`). It sends a frame each time the page draws, with the time it drew it, and none while the page stands still, like the Android emulator's stream. Firefox and WebKit have no screencast, so their runs get the step pictures and the still sheet only. Take the pictures in one project only, such as `chromium`: each project writes its own folder, so a second one would put each flow on the map twice.
- **The inputs come from the page itself:** its trusted `pointerdown`, `pointerup`, `keydown` and `input` events, in the top frame. Every click and key passes through the page, also those of a framework's helpers. A click inside an iframe gets no dot. `fill()` sends no key events, only an `input` event, which still counts as typing.
- **A frame shows a click about 0.03 seconds after the page's `pointerdown`,** as measured on Chromium build 1248, headless. The recorder adds that to each input's time.
- **The screencast runs beside Playwright's own video,** and goes on across a navigation to another site.
- **The recorder writes nothing after its `end` line.** A frame, an input, or a stream error that arrives later is dropped, so `end` is the last line of `frames.jsonl`.
- **`FLOW_CLIPS=off` turns the recording off.** The step pictures stay.

After the run, draw the clips and sheets, then the map, and [open it for the user](../flow-tests/SKILL.md#open-the-map-for-the-user), as flow-tests says.

For example, a flow that types a real secret, in a made-up shop (the shop and its texts are made up):

```ts
import { expect, test } from './support/flow-pictures';

function fromEnv(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`${name} is not set: add it to the untracked .env`);
  return value;
}

const PASSWORD = fromEnv('SHOP_PASSWORD');

test('SHOP-001: A new shopper signs up, and Home notices the verified email by itself', async ({ page, flow }) => {
  await page.goto('/');
  await flow.snap('Welcome');

  await page.getByRole('button', { name: 'Sign up' }).click();
  await flow.snap('The email screen');

  await page.getByLabel('Email').fill('ada@example.com');
  await page.getByRole('button', { name: 'Continue' }).click();
  await expect(page.getByRole('heading', { name: 'Choose a password' })).toBeVisible();
  await flow.snap('The new password screen');

  await flow.secret(page.getByLabel('Password'), async () => {
    await page.getByLabel('Password').fill(PASSWORD);
    await page.getByRole('button', { name: 'Done' }).click();
  });
  await flow.snap('Home, email not verified');

  // The shop checks the email 3 seconds after sign-up. 10 leave room for a slow machine.
  await expect(page.getByText('Your email is verified.')).toBeVisible({ timeout: 10_000 });
  await flow.snap('SHOP-001: Home says the email is verified', {
    description: 'Once the email is verified, Home says "Your email is verified." by itself.',
  });
});
```

> Example: three flows of the made-up shop ran in 16 seconds. The run left 6, 4 and 3 step pictures, 30 to 37 frames for each passed flow, and no frame while the password was typed. Drawing their clips and sheets took 1 second: the clips are 11 to 36 KB, and the moving sheets 35 to 104 KB.

## Record the requests

The fixture also keeps the requests that each step sends, in the step's `flow.json`, as flow-tests' [The requests of a step](../flow-tests/SKILL.md#the-requests-of-a-step) describes. The calls on the map then show what really went through them. `flow-requests.ts` does it from Playwright's own events, `request`, `requestfinished` and `requestfailed`, so it works in every browser, and with clips off.

- **Only `fetch` and XHR requests to the page's own site:** its host, a host under it, or the host it is under, such as `api.shop.example` for a page on `shop.example`. The page itself, its scripts and pictures, and a request to another site, such as an analytics service, aren't kept.
- **A request goes to the next `flow.snap` after it ended,** in the order the page sent them. One that hasn't ended when the picture is taken, such as a long poll, goes to a later step, or to none.
- **It keeps no header, and only the path of the address.** It keeps a body when its type is JSON, text or a form, masked and cut, as flow-tests says. It reads no other answer, and none larger than 1 MB, so a picture or an audio file costs nothing.
- **A request that got no answer** keeps why, such as `net::ERR_ABORTED`, so its call doesn't look like one that worked.
- **A request that starts inside `flow.secret`** keeps no body, and neither does its answer.
- **`FLOW_REQUESTS=off` turns it off.** The steps then keep no requests.
- **A test that calls the product itself,** such as an API flow's helper for its text steps, keeps each request with `keptRequest({ method, url, status, sent, answer })` from `flow-requests.ts`: the same fields, masked the same way.

> Example: a made-up shop's flow saves a title, then signs in, with the password typed inside `flow.secret`. Its save step keeps `PUT /api/v1/classes/42/title`, its status and both bodies. Its sign-in step keeps `POST /api/v1/sessions` and its status, 201, without a body. The page's request to an analytics site, the header the save sent, and the save's `?draft=1` are in none of the run's files.

## Microphone, camera and permissions

- **Grant a permission in the context,** such as `permissions: ['camera']` in the config, or `context.grantPermissions(['geolocation'])` in a test, so no browser question blocks the flow.
- **Give Chromium a fake camera and microphone** with `launchOptions: { args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'] }`. It shows a test pattern, and plays a beep.
- **Play a sound file as the microphone** with `--use-file-for-fake-audio-capture=<file.wav>`, for a flow that needs a speaking user.

## Environments

The first two hold only where the tests walk a running product. A mock runs on this machine.

- **Take the base URL from the environment's file,** by the name that the walk's command was given, so one test suite runs against a local server or staging.
- **A host that needs a VPN fails without it,** with `net::ERR_NAME_NOT_RESOLVED` or a timeout on the first `goto`. Ask the user to connect, instead of retrying.
- **Block service workers** with `serviceWorkers: 'block'` when the flow doesn't test them. A service worker can serve the app's old files.

## When a run fails in the browser

| What you see | Likely cause | What to do |
| --- | --- | --- |
| "Executable doesn't exist at …" | This Playwright version's browser build isn't installed | Stop, and give the user `npx playwright install chromium` |
| "strict mode violation: … resolved to 2 elements" | The locator matches more than one element | Narrow it by role and name, or within a region |
| "… intercepts pointer events" | A cookie banner, a toast or an overlay covers the element | Close it as a user would, in a fixture |
| A signed-in test lands on the sign-in page | The saved `storageState` has expired | Sign in again in the setup project |
| `net::ERR_CONNECTION_REFUSED` on the first `goto` | The server isn't up | Check `webServer`, or start the dev server |
| The pictures show an old version of the app | A service worker served cached files | Block service workers |
| It passes headed and fails headless | Another viewport, missing fonts, or the app's bot checks | Set the viewport in the config, and compare a run with `--headed` |
| Step pictures, but no clips | Not Chromium, or `FLOW_CLIPS=off` | Run the Chromium project |
| A step keeps none of the requests it sent | They went to another site, they ended after the step's picture, or `FLOW_REQUESTS=off` | Check the request's host, and take the picture once the screen shows the answer |

To dig further, read the `error-context.md` that Playwright writes in the failed test's output folder, open a trace with `npx playwright show-trace` for a flow that types no secret, or step through a test with `--debug`.

## Check before you run

- **The browser** is Playwright's own, with a fresh context, never a person's own.
- **The browser build** is installed, and you installed nothing on the machine.
- **Where the tests walk a running product,** the base URL is production only inside a sandbox that the user accepted.
- **Each secret** comes from the environment, stays out of names, and is typed inside `flow.secret(field, act)`, with the trace off and no HTML or blob report.
- **The pictures** come from one project, such as `chromium`.
- **Nothing you started** is left running, except the server that shows the flow map, and nothing you didn't start is stopped.
