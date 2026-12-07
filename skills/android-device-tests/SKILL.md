---
name: android-device-tests
description: "Set up, run and fix flow tests that drive an Android app on an emulator through adb: the one-time emulator setup (Google account, screen lock PIN), starting the emulator safely, reading and driving the screen with the app's animations on, recording step pictures, frames, taps and the app's requests to the backend for flow-tests to draw, and the known traps, such as PIN lockouts, Play updates after sign-in, and the emulator's silent microphone. Use together with flow-tests, which covers writing a flow test, drawing the clips, sheets and flow map, and opening the map, when an Android app's flow tests are set up or extended, when they run, or when a run fails because of the device rather than the app. Not for unit tests, never for a person's own phone, and not for trying the real product by hand, which Spec Workflow's e2e repository starts on a real device."
---

# Android Device Tests

Run an Android app's flow tests on an emulator: the app's own screens, driven through adb the way a user would. In a project built with Spec Workflow, the app runs as its mock, on made-up data, and the tests live in the frontend repository. Where a `--from-code` run walks the real product, they live in the e2e repository. This skill is general know-how. A project's own facts, such as which AVD and which ports, live in the repository that holds the tests: in the runner's settings and `.env.example`, with its secrets, such as the PIN, in its untracked `.env`. Read those first, and the README of a repository that Spec Workflow didn't create, which may hold such facts. A new project has none of them yet: [Set up the tests](#set-up-the-tests) says what to settle.

What every platform shares is in [flow-tests](../flow-tests/SKILL.md): how to write a flow test, the pictures a run leaves, and the scripts that draw the clips, the sheets and the flow map. This skill adds what is Android's own.

```mermaid
flowchart TD
    Run[A flow test run] --> Up{Is the test emulator running?}
    Up -->|No| Start[Start it hidden, with -grpc and a token, and wait for boot]
    Up -->|Yes| Locked{Is it locked?}
    Start --> Locked
    Locked -->|Yes| PIN[Type the PIN from .env, once]
    PIN --> Wrong{Wrong PIN?}
    Wrong -->|Yes| Stop[Stop the run, and say which setting is wrong]
    Wrong -->|No| Tests[Run the tests]
    Locked -->|No| Tests
```

## Emulator only

The flow tests run on an emulator, never on a person's phone. Their runner enforces it: it accepts only serials that start with `emulator-`, and stops with a message when `ANDROID_SERIAL` names a phone.

**Why:** a phone holds a real account and real data, it's often locked, and its owner may be using it. Each wrong PIN locks it for longer. An emulator can be started, reset and driven by the run alone.

> Example: a phone is connected over Wi-Fi beside the emulator. The run picks the emulator by its serial, such as `emulator-5554`, and leaves the phone alone.

Trying the real product by hand is something else. Spec Workflow's [e2e repository](../spec-workflow/references/project-setup.md#the-e2e-repository) puts the real app on the user's own device, and the user's own hands walk it. No test and no agent drives that device.

## Set up the tests

Settle the facts that [flow-tests](../flow-tests/SKILL.md#set-up-the-flow-tests) lists with the user, and these Android ones:

| Fact | Who decides | Where it goes |
| --- | --- | --- |
| The AVD | The user, or they OK a new one with a Google Play image, such as a Pixel 8 with Android 16 | The runner's settings, in the tests' code |
| The ports | The defaults, console `5554` and gRPC `8554`, unless they're taken | The runner's settings, in the tests' code |
| The test Google account, only when the flows use Google's apps | The user names one, or makes one. Never their own | Untracked `.env` |
| The screen lock PIN, only when the flows need a screen lock, such as for a passkey | The user, or they OK one you pick | Untracked `.env` |

The account's password stays with the user, who types it in the emulator's window. The machine needs the Android SDK's emulator and adb: when either is missing, stop and name it. The flow tests' runner has tests of its own. They replace its emulator start with a stub, so they never boot a real emulator.

## Set up the emulator once

Do this with the user, once for each AVD, when the flows use Google's apps, such as a Google account or a passkey. A mock that fakes its sign-in needs none of it.

1. **Use an AVD with a Google Play system image,** such as a Pixel 8 with Android 16. Google accounts, passkeys and Google sign-in need Google's apps, which a plain image lacks. These steps were tested on a Google Play image.
2. **Let the user sign in to the test Google account,** in the emulator's window. Open the screen for them with `adb shell am start -a android.settings.ADD_ACCOUNT_SETTINGS --esa account_types com.google`. Never type the password yourself, and use the account that the tests' `.env` names, never the user's own.
3. **Set the screen lock, on an AVD that has none yet,** with `adb shell locksettings set-pin <PIN>`, using the PIN in the tests' untracked `.env`. Passkeys need a screen lock.
4. **Wait out Google Play after the first sign-in.** It updates its apps for a few minutes, and an update of Android System WebView stops every app that uses it. Android may also restart once to finish system updates. Play is done when `adb logcat -d` shows no new `installPackageLI` line for 2 to 3 minutes.

> Example: right after the sign-in, Play updated its apps for a few minutes, and the app under test died mid-start ("Killing … due to installPackageLI"). A minute after the next boot, Android restarted itself, and `getprop sys.boot.reason` said `reboot`.

## Start it for a run

```sh
emulator -avd <AVD> -port 5554 -qt-hide-window -no-boot-anim -no-snapshot-save -grpc 8554 -grpc-use-token
```

- **`-port 5554`** fixes the console port, so the emulator's serial is `emulator-5554`.
- **`-qt-hide-window`, not `-no-window`.** `-no-window` runs a separate headless binary without working audio.
- **`-grpc <port> -grpc-use-token`, never `-grpc` alone.** Alone, the control port listens on every network interface with no login. With the token, it listens on `127.0.0.1` only. On macOS, the port and token are in the emulator's discovery file, `~/Library/Caches/TemporaryItems/avd/running/pid_<pid>.ini`, as `grpc.port` and `grpc.token`. An emulator that crashes can leave its file behind, and its process ID can later belong to another program, so read the file of the `qemu-system` process that holds the console port. An emulator started without the control port still runs the tests, but its pictures stay still.
- **`-no-snapshot-save`** leaves the saved state as it was. The account and the PIN stay on the AVD's disk anyway.
- **Wait for boot:** `adb shell getprop sys.boot_completed` prints `1`. After a first sign-in, also check `sys.boot.reason`, since an early restart can lock the device again.

### Stop only the emulator you started

The serial can't tell you which emulator is yours: any emulator on console port 5554 answers to `emulator-5554`, including one that another session started. The program that holds the port can, and `lsof +c 0 -nP -iTCP:5554 -sTCP:LISTEN` names it.

```mermaid
flowchart TD
    Run[A flow test run] --> Who{What listens on console port 5554?}
    Who -->|An emulator, qemu-system| Use[Use it, and never stop it]
    Who -->|Another program| Taken[Stop the run: the port is taken]
    Who -->|Nothing| Launch[Start the AVD with -port 5554, and keep its process ID]
    Launch --> Boot{Booted, while that process holds the port?}
    Boot -->|Yes| Tests[Run the tests, then stop it with emu kill]
    Boot -->|It quit| Log[Stop waiting, and show its log]
    Boot -->|Not in time| Leave[Stop waiting, and stop nothing]
```

- **Look at the port before you start one,** not only at `adb devices`. A booting emulator already holds its port while `adb devices` still lists it as `offline`. A stale `offline` line left by a crash holds no port.
- **The emulator you start keeps its process ID,** because the `emulator` program turns itself into `qemu-system-…`. `lsof -nP -a -p <pid> -iTCP:5554 -sTCP:LISTEN` shows whether it holds the port.
- **Count its boot, and stop it, only while it holds the port.** Stop it with `adb -s emulator-5554 emu kill` at the end of the run, also when the run fails, such as from an exit trap. When it doesn't hold the port, stop nothing, and say why.
- **If it quits while you wait,** stop waiting and show its log, which says why, such as a taken port.

> Example: another session's emulator is still booting on port 5554, so `adb devices` lists it as `offline`. A run that looks only at `adb devices` starts its own emulator on the same port, which fails to start, because the port is taken. Then the other emulator finishes booting and looks like the run's own, and stopping it by serial would kill the other session's emulator.

## The screen lock PIN

- **Type it once,** key by key with `adb shell input keyevent`. After a few wrong PINs, Android locks the device, for longer each time, such as 5 minutes, then 15, then 30, and the wait starts again at every boot.
- **On "Wrong PIN", stop the whole run,** not just the test, with a message that names the `.env` setting: in pytest, with `pytest.exit`. After `pytest.fail` in a step that every test runs, such as making a passkey, the next test types the PIN again. Never type it again, and never try PINs with `adb shell locksettings verify`, because each try counts.
- **Stop the same way when you can't tell,** such as when the PIN screen still shows, or can't be read, a few seconds after the PIN.
- **The PIN screen is secure,** so a screenshot of it comes out black. Read it with a UI dump instead.

> Example: the `.env` held the phone's PIN, not the emulator's. After five tries, the emulator was locked for 30 minutes, again at every boot.

> Example: an older helper typed the PIN with `input text`, and when the PIN screen stayed, typed it again key by key: two tries for each unlock.

## Read and drive the screen

- **Run the app with its animations on,** the way people use it.
- **Read the screen with `uiautomator2`** (Python, `dump_hierarchy()`). It returns the same XML as `uiautomator dump`, in about 0.05 seconds, without waiting for a still screen. `uiautomator dump` waits up to 10 seconds for a still screen, and gives up while anything moves. The two can't run together: `uiautomator2`'s on-device server holds the screen reader.
- **A dialog hides the screen beneath it** in a dump. Find a dialog's buttons by their text too: on Google Play images, the permission dialog comes from `com.google.android.permissioncontroller`, not `com.android.permissioncontroller`.
- **`pm clear` also resets runtime permissions,** so a run that starts clean meets the first-run questions, such as the microphone question.
- **Tap through `adb shell input`,** such as `input swipe x y x y 1800` for a long press.

> Example: with the app's animations on, `uiautomator dump` never read the Welcome screen, while `uiautomator2` read it at once, and all four sign-up and email tests passed.

## Record the pictures

Record each run in the [flow-tests format](../flow-tests/SKILL.md#the-pictures-of-a-run), and follow its [rules for a recorder](../flow-tests/SKILL.md#record-beside-the-test). After the run, draw the clips, the sheets and the map with its scripts. On Android:

- **A step's picture:** `adb exec-out screencap -p` returns the screen as a PNG.
- **`screen` in `flow.json`** is the device's own size, such as 1080 × 2400 from `adb shell wm size`, because adb taps use those pixels.
- **The frames:** the emulator's gRPC `streamScreenshot` sends each frame as it's drawn, about 60 a second, and none while the screen stands still. Read it in a background thread, keep the newest frame of each tenth of a second, and save it as a PNG. A frame 360 pixels wide is 864 KB as it comes, and about 30 KB packed with zlib, the packing a PNG uses.
- **Set both `width` and `height`** in the `ImageFormat` you send. The frame keeps the device's shape and fits inside both, so a tall box such as 360 × 1440 gives frames 360 wide. With either at 0, frames come at full size: 7.8 MB at 1080×2400, above gRPC's 4 MB default, so also raise the client's `grpc.max_receive_message_length`.
- **The gRPC protocol ships with the SDK,** in `$ANDROID_HOME/emulator/lib/emulator_controller.proto`. Compile it with `grpcio-tools` when the tests start, instead of copying generated code.
- **The first frame** comes within 0.15 seconds on an emulator, and a display that's off never sends one.
- **Note the inputs in the one helper that runs `adb shell input`:** the command, and when it returned. On an emulator, the stream's frames show an adb touch about 0.05 seconds after the command returns. Measure it, and don't guess: with Android's pointer location overlay on, the first frame that changes after a tap shows the touch.
- **Read a tap or a swipe the way Android does.** A place may be a decimal or negative, and a swipe's length is whole milliseconds, 300 without one. A reader with rules of its own puts a dot in the wrong place, or leaves a real touch out.
- **Note no touch that may not have happened on the recorded screen:** a command that failed, such as one Android refuses with exit code 255, or one that names a display with `-d`.
- **The screen lock PIN is a secret.** The stream shows the secure screens that a screenshot shows as black, such as the PIN prompt, and a PIN field can show each digit for a moment. Pause the recording from before the first key until the PIN screen is gone, and for half a second more.

## Record the requests

Each step can also keep the requests that the app sent to the product, in the step's `flow.json`, as flow-tests' [The requests of a step](../flow-tests/SKILL.md#the-requests-of-a-step) describes. The calls under the map then show what really went through them. An app has no browser to read them from, so a recording proxy stands between the app and the backend.

This skill's `assets/` holds the proxy. Copy the three files into one package of the tests, and add `mitmproxy` to the tests' packages, with its version pinned. Version 12.3.1 was tested.

- **`request_proxy.py`:** `recording_proxy(adb, backend_port, folder)` starts the proxy for the whole run, and yields its log. `reverse_port(api_base_url)` gives the backend's port, or `None` when the app doesn't reach the backend through `adb reverse`.
- **`flow_requests.py`:** the log, `RequestLog`. The tests' pictures call `skip()` when a test starts, and `take(until=<the picture's time>)` at each step, then write what it returns as the step's `requests`. The helper that types the PIN does it inside `with log.secret():`.
- **`request_proxy_addon.py`:** the addon that mitmproxy loads. It needs nothing else.

- **Put the proxy on the app's own forward.** When the app reaches the backend through `adb reverse`, such as on `tcp:3000`, point that forward at the proxy, with `adb reverse tcp:3000 tcp:<proxy port>`, and let the proxy pass each request on to the backend. The app and its settings stay as they are, and the dev server needs no restart. At the end of the run, also when it fails, point the forward at the backend again, and stop the proxy.
- **Use mitmproxy in reverse mode,** such as `mitmdump --mode reverse:http://127.0.0.1:3000 --listen-port <port> -s <addon>`. It passes WebSockets through too. Give it `--set confdir=<a temporary folder>`, so it writes nothing into the home folder.
- **Write each request from the addon's `response` and `error` hooks,** on a line of a file, with when it started and when it ended. mitmproxy calls `response` before it passes the answer on, so the line is written before the app shows the answer.
- **Mask it before it's written,** by flow-tests' rules, the way the web recorder's `flow-requests.ts` does: no header, no query, a secret value as `****`, and only text bodies up to 1 MB.
- **A request goes to the first step whose picture is taken after it ended,** in the order the app sent them. When a test starts, skip the requests of the one before.
- **A request that starts while a secret is typed keeps no body,** for the same time that the recording pauses for the PIN. After an error there, no request keeps a body for the rest of the test.
- **Only the app's traffic goes through the proxy.** A test's own calls, such as one that sets an account up, go straight to the backend, and no step keeps them.
- **When the app reaches the backend by another address,** such as the Mac's Tailscale address, the proxy can't stand between them, and the steps keep no requests.
- **A setting turns it off,** such as `E2E_FLOW_REQUESTS=false`. The steps then keep no requests.
- **A reset of adb, such as `adb reconnect`, takes every forward away.** A helper that resets it, such as one that cuts the network, puts back the forwards that it listed before, so the app's forward points at the proxy again.

> Example: in a sign-in flow, the step "Home, signed in" keeps `POST /api/v1/auth/passkeys/authenticate`, its status, 200, the email that the app sent, and the answer with its `sessionToken` as `****`. The test's own call that set the account up beforehand is in no step.

## Write a flow test

Write it as [flow-tests](../flow-tests/SKILL.md#write-a-flow-test) describes. On Android, find things by their text, or by their spoken label, which a UI dump calls `content-desc`. When a test fails, first look at [When a run fails in the device](#when-a-run-fails-in-the-device).

## Sound

- **The emulator's microphone gives the app silence,** unless the emulator starts with `-allow-host-audio`, which also opens the Mac's microphone. Ask the user before you use it.
- **Don't build a test on `injectAudio`.** It crashed emulator 36.6 every time no app was recording. Even with `-allow-host-audio`, while an app recorded, the sound reached it once in three tries.
- **So an emulator test can't have a speaking user.** On a mock, let the scenario stand in for the speech: the fake answers as if the learner had spoken. A test that walks a running product can't do that. An app that waits for speech, such as a voice lesson that asks "Still there?" when the learner stays silent, can't be driven past that unattended, so disable such a test with its reason, instead of letting it fail.

## Reach the Mac from the emulator

- `10.0.2.2` is the Mac's own `localhost`.
- `adb reverse tcp:3000 tcp:3000` maps a port on the emulator's `localhost` to the same port on the Mac.
- The Mac's network address, such as its Tailscale address, works too.

## Apps with a dev server, such as Expo

- **The app loads its code and settings from the dev server** (Metro), once, when it starts. A setting from its config, such as an animation switch, can't change while it runs.
- **A test run can use its own dev server** on another port, with its settings in the shell: a shell value wins over the project's `.env`. A person's own dev server then keeps running. The setting that makes the app its mock is given the same way.
- **Right after `pm clear`, the dev client can fail with "Unable to load script",** because it looked for the dev server before it knew where it was. Starting the app again works.
- **The dev client can cover the app with its developer menu,** such as its first-run intro, "This is the developer menu…", right after `pm clear`. Close it before reading the app's screen: tap its Continue or Close button, or press Back with `adb shell input keyevent 4`.

## When a run fails in the device

| What you see | Likely cause | What to do |
| --- | --- | --- |
| A UI dump keeps failing while the app animates | `uiautomator dump` waits for a still screen | Read with `uiautomator2` |
| The app vanishes soon after the first sign-in | Play is updating WebView | Wait until Play is quiet, then run again |
| In the middle of a test, the app restarts or is back at its first screen | Another run is using the same emulator. Its install and `pm clear` reset the app | Wait until the other run ends, then run again |
| The device is still locked right after boot | Android restarted itself, or is still booting | Check `sys.boot.reason` and the uptime, then run again |
| "Wrong PIN" | The `.env` PIN isn't this emulator's | Stop, and ask the user for the emulator's PIN |
| The emulator quits, and gRPC says "Connection reset by peer" | `injectAudio` while no app records | Don't inject sound |
| gRPC says "Received message larger than max" | A frame asked for without both width and height | Set both |

To dig further, read `adb logcat -d` for the app and `ActivityManager`, `adb logcat -b crash` for crashes on the device, and `~/Library/Logs/DiagnosticReports/` for crashes of the emulator itself.

## Check before you run

- **The device** is an emulator, picked by its serial.
- **Its control port** has `-grpc-use-token`, never `-grpc` alone.
- **The PIN** comes from `.env`, and is typed at most once.
- **The app** runs with its animations on, and the tests read the screen with `uiautomator2`.
- **The pictures** follow the flow-tests format, with a `pause` in the recording for the PIN.
- **The requests** go through the recording proxy, masked, and the app's forward points at the backend again when the run ends.
- **Nothing you started** is left running, except the server that shows the flow map, and nothing you didn't start is stopped.
