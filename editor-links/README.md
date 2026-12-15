# Editor links

Opens a file at a line in VS Code or IntelliJ IDEA from a link in a Claude desktop app reply.

The desktop app makes only `http` links clickable, and drops `vscode://` and `idea://` links. So a reply links to this small server on the Mac, and the server runs the editor's own launcher: VS Code's `code` command, and for IDEA, macOS's `open` with IDEA's own link, which works however IDEA was installed, with or without Toolbox's shell scripts:

| Link | Runs |
| --- | --- |
| `http://127.0.0.1:8770/vscode/Users/kev/projects/app/src/a.ts:12` | `code -r -g /Users/kev/projects/app/src/a.ts:12` |
| `http://127.0.0.1:8770/idea/Users/kev/projects/app/src/a.ts:12` | `open 'idea://open?file=/Users/kev/projects/app/src/a.ts&line=12'` |
| `http://127.0.0.1:8770/vscode/Users/kev/projects/app/src/a.ts:12?at=0899852d9046` | `code -r -g /Users/kev/projects/app-at-0899852d9046/src/a.ts:12` |
| `http://127.0.0.1:8770/idea/Users/kev/projects/app/src/a.ts:12?at=0899852d9046` | `open 'idea://open?file=/Users/kev/projects/app-at-0899852d9046/src/a.ts&line=12'` |

With `?at=<commit>`, it opens the file in a checkout of that commit: `<main checkout>-at-<commit>`, such as `app-at-0899852d9046`, a worktree with no branch beside the repository's main checkout. The file opens in a window that the editor has open, as for any link: no new window opens by itself. So a flow map's link shows the code that its run used, even after the checkout moved on, or the file was moved or deleted.

- **The first click on a commit makes its checkout,** with the git-worktrees skill's `worktree.py add <repo> --at <commit>`, which can take a minute for a big repository. A macOS notification says so, and the editor opens when it's ready. Later clicks use the checkout again.
- **The checkout is listed in the workspaces,** as any worktree that the git-worktrees skill makes: the `.code-workspace` file and IntelliJ's multi-project workspace beside the main checkout, such as `~/projects/projects.code-workspace`. A VS Code window with that workspace open indexes it at once, so Go to Definition and Find Usages stay at the commit. IntelliJ loads it at its next start, or right away with **Load Project** on it in its Project view, and then imports its build, such as Gradle's, once. A JavaScript project needs its packages installed in it before imports from them resolve.
- **The flow-tests skill removes a checkout** once no flow map or snapshot names its commit any more, such as after the snapshot that named it goes past the newest 5. One that no map names, such as one made with `worktree.py add <repo> --at <commit>` to read an incident's code, goes once it's a week old, at flow-tests' next `stale_maps.py --draw`. Remove one by hand with `worktree.py remove <folder>`, such as `worktree.py remove ~/projects/app-at-0899852d9046`.
- **When the checkout doesn't have the commit,** the page says so and names the `git fetch` to run.

After opening the file, it sends the tab on to a page at `/opened?…` that only says what it opened, so reloading the tab, or the app restoring it later, doesn't open the file again. A click on a link in a page that this Mac serves, such as a flow map at `http://localhost:8765/…`, gets "204 No Content" instead, so that page stays where it is.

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
