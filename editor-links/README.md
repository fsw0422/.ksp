# Editor links

Opens a file at a line, in its project, in VS Code or IntelliJ IDEA, from a link in a Claude reply.

An editor's own link, `vscode://` or `idea://`, can name only a file. When no window has the file's project open, the file opens alone, and the editor indexes nothing around it. The Claude desktop app also drops such links, and makes only `http` links clickable. So a reply links to this small server on the Mac, and the server runs the editor's own launcher with the project and the file: VS Code's `code` command, and for IDEA, macOS's `open`, which works however IDEA was installed, with or without Toolbox's shell scripts:

| Link | Runs |
| --- | --- |
| `http://127.0.0.1:8770/vscode/Users/kev/projects/app/src/a.ts:12` | `code /Users/kev/projects/app -g /Users/kev/projects/app/src/a.ts:12` |
| `http://127.0.0.1:8770/idea/Users/kev/projects/app/src/a.ts:12` | `open -nb com.jetbrains.intellij --args /Users/kev/projects/app --line 12 /Users/kev/projects/app/src/a.ts` |
| `http://127.0.0.1:8770/vscode/Users/kev/projects/app/src/a.ts:12?at=0899852d9046` | `code /Users/kev/projects/app-at-0899852d9046 -g /Users/kev/projects/app-at-0899852d9046/src/a.ts:12` |
| `http://127.0.0.1:8770/idea/Users/kev/projects/app/src/a.ts:12?at=0899852d9046` | `open -nb com.jetbrains.intellij --args /Users/kev/projects/app-at-0899852d9046 --line 12 /Users/kev/projects/app-at-0899852d9046/src/a.ts` |

The project is the Git checkout that holds the file, such as `~/projects/app` or its worktree `~/projects/app-feature`. It gets a window of its own at its first click, and later clicks use that window again. A file in no checkout, such as `~/projects/notes.md`, opens alone, in the window last used.

- **When IDEA runs already, the server takes two steps.** By its path alone, IDEA shows a file in the first window whose folder holds it, so with `~/projects` open, the file would land there and not in the repository's window. So the server opens the repository, waits until it's open, and then names it in IDEA's own link: `jetbrains://idea/navigate/reference?project=app&path=/Users/kev/projects/app/src/a.ts:11`. That link counts lines from 0, so 11 is line 12.
- **IntelliJ asks once whether to trust a new repository,** unless you trust it already, and opens it only after you answer.
- **The editor indexes a new repository once,** and IDEA imports its build, such as Gradle's. A JavaScript project needs its packages installed in it before imports from them resolve.

With `?at=<commit>`, it opens the file in a checkout of that commit: `<main checkout>-at-<commit>`, such as `app-at-0899852d9046`, a worktree with no branch beside the repository's main checkout. The editor opens that checkout as the project. So a flow map's link shows the code that its run used, even after the checkout moved on, or the file was moved or deleted.

- **The first click on a commit makes its checkout,** with the git-worktrees skill's `worktree.py add <repo> --at <commit>`, which can take a minute for a big repository. A macOS notification says so, and the editor opens when it's ready. Later clicks use the checkout again.
- **The checkout is listed in the workspaces too,** as any worktree that the git-worktrees skill makes: the `.code-workspace` file and IntelliJ's multi-project workspace beside the main checkout, such as `~/projects/projects.code-workspace`.
- **The flow-tests skill removes a checkout** once no flow map or snapshot names its commit any more, such as after the snapshot that named it goes past the newest 5. One that no map names, such as one made with `worktree.py add <repo> --at <commit>` to read an incident's code, goes once it's a week old, at flow-tests' next `stale_maps.py --draw`. Remove one by hand with `worktree.py remove <folder>`, such as `worktree.py remove ~/projects/app-at-0899852d9046`.
- **When the checkout doesn't have the commit,** the page says so and names the `git fetch` to run.

With `&from=<commit>` too, the line is one that was read at that other commit, and the server moves it to where it is at the commit that it opens. It reads `git diff` between the two, so lines added or removed above move the line. A flow map uses it for a page that one run borrows from another: the page was read at one commit, and the run that shows it names another.

| Link | Opens |
| --- | --- |
| `http://127.0.0.1:8770/idea/Users/kev/projects/app/src/a.ts:12?at=4c1d2e96a7b3&from=0899852d9046` | `/Users/kev/projects/app-at-4c1d2e96a7b3/src/a.ts` at line 9, when `4c1d2e96a7b3` has 3 lines fewer above it than `0899852d9046` |

- **When the line itself changed** between the two commits, it opens the nearest line, and a macOS notification says so.
- **When the commit to open lacks the file,** or the checkout lacks that commit, the file opens as the `from` commit has it, at its own line, and a notification says so.
- **When the checkout lacks the `from` commit,** the file opens at the line as given, and a notification says that it may have moved.

After opening the file, it sends the tab on to a page at `/opened?…` that only says what it opened, so reloading the tab, or the app restoring it later, doesn't open the file again. That page closes its own tab where the browser lets it, such as the Chrome tab that a click in a terminal opened. A click on a link in a page that this Mac serves, such as a flow map at `http://localhost:8765/…`, gets "204 No Content" instead, so that page stays where it is.

It opens only files under `~/projects`, `~/.ksp`, and the `~/.ksp-<branch>` worktrees. It refuses a request that a web page sends by itself, such as through a hidden image, and a click on a link in a website. It lets through only a person's click on a page of this Mac: the browser marks that request with `Sec-Fetch-User: ?1` and names the page, on `127.0.0.1` or `localhost`, in `Referer`. It listens only on this Mac.

## Install

```bash
~/.ksp/editor-links/install.sh
```

It starts the server now and at every login, and restarts it if it stops. After these files change, such as after a pull, run it again, so the server runs the new code. Its errors go to `~/Library/Logs/com.ksp.editor-links.log`. To stop it for good:

```bash
launchctl bootout "gui/$(id -u)/com.ksp.editor-links" && trash ~/Library/LaunchAgents/com.ksp.editor-links.plist
```

## Tests

```bash
python3 -I -m unittest discover -s ~/.ksp/editor-links -p 'test_*.py'
```
