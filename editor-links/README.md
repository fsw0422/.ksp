# Editor links

Opens a file at a line in VS Code or IntelliJ IDEA from a link in a Claude desktop app reply.

The desktop app makes only `http` links clickable, and drops `vscode://` and `idea://` links. So a reply links to this small server on the Mac, and the server runs the editor's own launcher: VS Code's `code` command, and for IDEA, macOS's `open` with IDEA's own link, which works however IDEA was installed, with or without Toolbox's shell scripts:

| Link | Runs |
| --- | --- |
| `http://127.0.0.1:8770/vscode/Users/kev/projects/app/src/a.ts:12` | `code -r -g /Users/kev/projects/app/src/a.ts:12` |
| `http://127.0.0.1:8770/idea/Users/kev/projects/app/src/a.ts:12` | `open 'idea://open?file=/Users/kev/projects/app/src/a.ts&line=12'` |
| `http://127.0.0.1:8770/vscode/Users/kev/projects/app/src/a.ts:12?at=0899852d9046` | `code -r -g ~/Library/Caches/editor-links/app@0899852d9046/src/a.ts:12` |

With `?at=<commit>`, it opens the file as that commit of its checkout has it: a read-only copy, which Git writes from the commit into `~/Library/Caches/editor-links/<checkout>@<commit>/`. So a flow map's link shows the code that its run used, even after the checkout moved on, or the file was moved or deleted. A copy is made once and used again, since a commit never changes. When the checkout doesn't have the commit, the page says so and names the `git fetch` to run.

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
