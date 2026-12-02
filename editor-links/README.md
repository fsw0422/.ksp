# Editor links

Opens a file at a line in VS Code or IntelliJ IDEA from a link in a Claude desktop app reply.

The desktop app makes only `http` links clickable, and drops `vscode://` and `idea://` links. So a reply links to this small server on the Mac, and the server runs the editor's own launcher:

| Link | Runs |
| --- | --- |
| `http://127.0.0.1:8770/vscode/Users/kev/projects/app/src/a.ts:12` | `code -r -g /Users/kev/projects/app/src/a.ts:12` |
| `http://127.0.0.1:8770/idea/Users/kev/projects/app/src/a.ts:12` | `idea --line 12 /Users/kev/projects/app/src/a.ts` |

After opening the file, it sends the tab on to a page at `/opened?…` that only says what it opened, so reloading the tab, or the app restoring it later, doesn't open the file again.

It opens only existing files under `~/projects`, `~/.ksp`, and the `~/.ksp-<branch>` worktrees. It refuses a request that a web page sends, and it listens only on this Mac.

## Install

```bash
~/.ksp/editor-links/install.sh
```

It starts the server now and at every login, and restarts it if it stops. Its errors go to `~/Library/Logs/com.ksp.editor-links.log`. To stop it for good:

```bash
launchctl bootout "gui/$(id -u)/com.ksp.editor-links" && trash ~/Library/LaunchAgents/com.ksp.editor-links.plist
```

## Tests

```bash
python3 -I -m unittest discover -s ~/.ksp/editor-links -p 'test_*.py'
```
