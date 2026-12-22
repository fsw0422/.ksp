# Agent skills

Personal agent skills maintained under `skills/` in the `.ksp` dotfiles
repository. Clone `.ksp` to `~/.ksp` and link these folders into Claude Code and
Codex. Both tools read the same files, independent of which tool was installed
first. This directory also owns their shared user-level instructions and the
Playwright Chromium MCP configuration for CLI browsing; setup links or
registers both for each selected tool.

## Install

For a new machine, use [ksp-setup](https://github.com/fsw0422/ksp-setup) and choose
`claude`, `codex`, or `both` when `install.sh` asks which AI tool configs to
install. It clones this repository to `~/.ksp`, links the shared settings, and
creates instruction and skill links for the selected tools:

- Claude Code instructions: `~/.claude/CLAUDE.md` → `~/.ksp/skills/AGENTS.md`
- Codex instructions: `~/.codex/AGENTS.md` → `~/.ksp/skills/AGENTS.md`
- Claude Code: `~/.claude/skills/<name>`
- Codex: `~/.agents/skills/<name>`

To rerun just this setup from your `ksp-setup` checkout:

```sh
bash setup-agent-skills.sh both
```

Setup verifies which AI tools are installed through their CLI or desktop app
before creating links. Use `claude` or `codex` instead of `both` to restrict the
requested targets; unavailable targets are skipped. With no argument, setup
detects every installed platform. `link-only` also detects installed platforms
but does not fetch or change MCP registrations.

The helper links `AGENTS.md`, discovers every top-level `<name>/SKILL.md`,
creates or updates its links, removes stale links that point back into this
checkout, and migrates links made by earlier setups. Unrelated files and links
are preserved. Full setup also needs `jq` and the selected tool's CLI for MCP
registration; desktop-only installs still receive instruction and skill links.
The browser server needs Node.js and `npx`.

The old `skills@fsw0422` and `playwright-chromium-browser@fsw0422` Claude plugins
are disabled to prevent duplicate skills and servers. The shared `.ksp` settings
also keep them disabled and no longer declare the fsw0422 marketplace. If you
installed these plugins in Codex, disable those copies as well. Restart the tools after
changing skill sources. `claude-restore-session` restores Claude Code conversations,
even when invoked from Codex.

### Browsers

browser-pilot governs every browser task, and the global instructions tell both tools to load it before any browser tool. The Claude Code Desktop and Codex apps use only their built-in browser. Sessions without one, such as a CLI, use the directly registered `playwright-chromium-browser` MCP server. Your own Chrome is never used: the Claude Code user settings deny Claude in Chrome (`mcp__claude-in-chrome`), and the Codex config turns off the bundled Chrome plugin with `enabled = false` under `[plugins."chrome@openai-bundled"]`.

Setup reads `playwright-chromium-browser/.mcp.json`, resolves `${HOME}`, and saves
the server through `claude mcp add-json --scope user` and/or `codex mcp add`.
It preserves Playwright's Chromium (Chrome for Testing), isolated from your own
Chrome, with a persistent profile at `~/.playwright-chromium-browser/profile` and
output in `~/.playwright-chromium-browser/output`. Never commit either folder;
they hold login cookies and page contents. No marketplace install is needed.

The server starts through `playwright-chromium-browser/browser.sh serve`, which
attaches Playwright MCP to one shared Chromium on `127.0.0.1:19222` (not 9222,
where your own Chrome may listen) instead of launching a browser per session.
Every session works in the same window, and the browser keeps running after
sessions end until you quit it with Cmd+Q, or with `browser.sh stop` if it
does not respond. Agents never close tabs or the browser on their own: the
Claude Code settings deny `browser_close`, and a `PreToolUse` hook refuses
closing tabs and opens the browser on the first browser action. Other tools
open it with `browser.sh start` when a browser tool cannot connect.

A session disconnects from the browser after 5 minutes without a browser
action, and connects again on its next one. The browser and its tabs stay open.
Without this, one idle session can keep your display on for hours: once a tab has
had a screenshot, Chromium blocks display sleep for as long as a later session
stays connected. `pmset -g assertions` then shows `Google Chrome for Testing`
with `"Capturing"`. A session that connects again can start on another tab, so the
same hook refuses its actions until it has opened or selected a tab.

The browser opens with the windows and tabs it had when it last quit, also
after a crash or a restart of the computer, plus one blank tab that it closes
by itself once another page is open. It does not use `--no-startup-window`: a
Chromium started without a window ignores Cmd+Q and the Dock icon.

Only one copy of the browser stays open. After a restart, macOS may reopen
Chrome for Testing by itself, without the shared profile, so it shows no tabs
and no sign-ins, and a click on its icon does the same while the shared
browser is not running. The next browser action, or `browser.sh start`, quits
such a copy and opens the shared browser with its tabs. Copies that name
their own profile, such as a flow test's or mermaid-image's, are left alone.
A window that was closed before the browser quit comes
back with Cmd+Shift+T, or from History → Recently Closed.

If the browser binary is missing on a new machine, install it once:

```sh
npx -y @playwright/mcp@latest install-browser chrome-for-testing
```

This downloads the browser (about 100 MB); `browser.sh` uses the newest Chrome
for Testing build Playwright has installed. Rerun setup if the repo's MCP
configuration changes, since each tool stores a copy of those options.

### Diagram images

`mermaid-image` turns Mermaid text into PNG images, so diagrams in chat show on
the desktop and the phone. It works offline: it bundles Mermaid 12.2.0 in
`mermaid-image/assets/` and draws in a windowless, throwaway copy of the browser
MCP's Chrome for Testing, which `browser.sh path` finds. It needs no extra
install, and it never touches the shared browser window.

### Flow tests

`flow-tests` holds what flow tests share on every platform: how to write a flow
test that walks one path of a user story on the app's mock, with a spec ID and
a description on each step, the pictures a run leaves, and the scripts that
draw them. `flow_sheets.py` cuts a clip of each step from the recorded frames
and inputs, and draws the still and moving flow sheets. It runs with
`uv run --no-project --with pillow`, so it needs uv and brings its own Pillow.
`flow_map.py` joins all flows on one page, where each screen shows its spec ID
and description, and a step with no screen, such as a call to an API, shows as
a box of text. It needs only Python 3. `map_pages.py` draws each Markdown page
of the map folder into a tab beside the flows, with its Mermaid diagrams as
pictures. A page whose title starts with spec IDs is a sequence page: it gets
no tab, and opens from each screen that names one of its IDs, where a click on
a step's number opens what it sends and where it was read. Each place in
the code that a page names shows as its file's name and line, with links that
open it in VS Code and IDEA. It runs with
`uv run --no-project --with markdown-it-py`. Each branch
has its own map, built on its parent's, and the page compares two maps of a
family, "from" → "to": it lists the flows and pages added, edited or removed,
shows their steps and diagrams before and after, and has a table of which
branch walked which flow.
Each landing keeps the parent's map as a snapshot to compare with, and draws
the other branches' maps again.
`walking.py` runs a walk's command and lists the walk while it runs, so the
table of runs shows it with a light that glows orange, beside a fixed green
light for each run that finished. `map_server.py` serves the folder of all
maps with a server that outlives the session that started it, and that tells
the browser to ask again before it shows a copy of a page that it saved.
After a pull of newer skills, `stale_maps.py` says which maps the skills would
draw differently, which it draws again from what they keep, and which flows
need a walk, because the files that make their clips changed.

### Architecture map

`architecture-map` draws how a product is built, from its code: an Architecture
page with C4 diagrams, where every box and arrow names the line of code it was
read from, and a sequence page for the rules of each path, with the calls that
cross the network and the data on each arrow. `check_pages.py` checks each of
those lines against the checkouts, with Python 3 and Git, and reads each
diagram's parts with the Chrome for Testing that `mermaid-image` uses. Without
that Chrome, it checks the rest, and says so. When a checkout moved on, it
names the files of each page that changed since. The pages go into the flow map
folder, where `flow-tests` draws the Architecture page as a tab and opens a
sequence page from its rule's spec ID, and they are never committed.
Spec Workflow's `--from-code` runs it.

### Android device tests

`android-device-tests` is know-how for flow tests that drive an Android app on
an emulator through adb: the emulator's one-time setup, starting it safely,
reading the screen with the app's animations on, recording the frames and taps
for `flow-tests` to draw, and the traps found so far. It needs the Android
SDK's emulator and adb. The repository that holds the tests brings its own
Python tools, such as `uiautomator2` and `grpcio-tools`.

### Web browser tests

`web-browser-tests` is know-how for flow tests that drive a web app in a
Playwright test browser: starting the app as its mock, finding things the way
a user does, keeping secrets out of pictures and traces, and the traps found
so far. Its `assets/` holds a recorder for `@playwright/test` that reads
Chromium's screencast and the page's own clicks and typing, in the format
`flow-tests` draws. It needs Node. The repository that holds the tests brings
Playwright, and `npx playwright install chromium` downloads its browser, which
the skill leaves to you.

### Git worktrees

`git-worktrees` creates and removes worktrees beside each repository's main
checkout, as `<repo folder>-<branch>`. It copies the `.env` and IntelliJ's
untracked `.idea` files, and keeps a VS Code `.code-workspace` file and an
IntelliJ multi-project workspace in step. The global instructions tell both tools to use
it instead of Claude Code's own worktree features, which put worktrees inside
the repository. It needs only Python 3 and git.

### Guided review's band

`guided-review` carries a small Claude Code plugin, `review-band`, in its
`.claude-plugin/`, `hooks/` and `types/` folders. It gives the model one tool,
which draws a band above the message box with the review's chunks and
suggestions: with moving icons in the desktop app, and as colored text in a
terminal. Claude Code loads it from `~/.claude/skills` by itself, so it needs
no install, and the skill's link is enough. Codex ignores it, and the review
sends its map as an image there. To check and test it after an edit:

```sh
claude plugin validate ~/.ksp/skills/guided-review
claude plugin test ~/.ksp/skills/guided-review
```

The plugin API is early access and can change between Claude Code releases.
When the band stops working, the review still works without it.

### Purging sessions

`purge-all-sessions` deletes AI session data for good, in two ways:

- **Dead sessions:** ask Claude or Codex to purge old sessions. It removes only
  hidden or archived ones on that platform, and keeps every live one.
- **Everything:** `scripts/wipe.py` wipes all Claude Code and Codex session
  data: transcripts, tool outputs, logs, caches, prompt history, and the
  session details kept in `~/.claude.json` and `~/.codex/config.toml`.
  Settings, logins, skills, plugins, and memory stay. Quit both tools first,
  because it refuses to delete while one is running:

  ```sh
  python3 -I ~/.ksp/skills/purge-all-sessions/scripts/wipe.py        # dry run
  python3 -I ~/.ksp/skills/purge-all-sessions/scripts/wipe.py --yes  # delete
  ```

  `--claude-only` and `--codex-only` limit it to one tool. Asking Claude or
  Codex to wipe everything gets you the dry run and this command.

## Global instructions and settings

The shared user-level instructions live here in `AGENTS.md`.
[ksp-setup](https://github.com/fsw0422/ksp-setup) links that file to
`~/.claude/CLAUDE.md` and `~/.codex/AGENTS.md`. Claude Code settings and the
Codex system config live alongside this directory in the
[.ksp](https://github.com/fsw0422/.ksp) dotfiles repo and link to
`~/.claude/settings.json` and
`/etc/codex/config.toml`.

## Update

Update the `.ksp` checkout with:

```sh
git -C ~/.ksp pull --ff-only
```

Rerun the setup helper after adding or removing a skill directory or changing
the browser MCP configuration. Existing instruction and skill file edits are
visible through their links immediately after the pull.

No plugin version bump is needed. The `.ksp` checkout has no automatic update
trigger; opening Claude or Codex does not pull it. Instructions, skills, and
browser configuration come from this checkout rather than marketplace updates.

## Add a skill

Create `<name>/SKILL.md` in this directory. After pulling the change, rerun
`bash setup-agent-skills.sh both` from `ksp-setup` to create the new links, then
restart the tools. Existing skill edits need no new links; rerunning setup
removes links for deleted skills. Optional Codex UI metadata goes in
`<name>/agents/openai.yaml`.
