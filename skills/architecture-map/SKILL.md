---
name: architecture-map
description: "Draw how a product is built, from its code: an Architecture page with C4 diagrams (system context, containers, and the components of each container) and its contract boundaries, and a sequence page for the rules of each path: the calls that cross the network, with the data on each arrow. Every box, arrow and message names the line of code it was read from, and a script checks each one against the checkouts. The pages go into the branch's flow map folder, where flow-tests draws the Architecture page as a tab beside the flows and opens a sequence page from its rule's spec ID, and they are never committed. Use when Spec Workflow's --from-code draws the architecture or a story's sequences, when the user asks how a product is built or structured, or what one rule or spec ID sends between the services, or for an architecture, C4, container, component or sequence diagram of existing code, and after a change that moved a boundary. Not for a design that isn't built yet, which is a decision record."
---

# Architecture Map

Draw how a product is built, from its code. A run writes one page, **Architecture**, into the branch's flow map folder. The [flow-tests](../flow-tests/SKILL.md#the-pages-of-a-map) skill draws it as a tab beside the flows, so the stories and the structure are in one place.

A run can also write [sequence pages](#sequence-pages): one for the rules of each path, with the calls that cross the network for them. The map opens each from its rule's spec ID.

Each page is read from the code at one commit, and it's never committed. A later run reads the code again.

**Why from the code:** a page that someone wrote about the structure is out of date after the next change, and nothing fails when it is. A page that names a line of code for each box can be checked, and drawn again.

```mermaid
flowchart TD
    Start[Pick the commits, and read the code] --> Write[Write the page, with a place in the code for each part]
    Write --> Check{Does the check pass?}
    Check -->|No| Fix[Correct the row, or take the part out]
    Fix --> Check
    Check -->|Yes| Draw[Draw the page into the map, and open it]
    Draw --> Old{Does the product have older pages about its structure?}
    Old -->|Yes| Compare[Tell the user each difference as a finding]
    Old -->|No| Tell[Tell the user what the code didn't show]
    Compare --> Tell
```

## When to use it

- **In a `--from-code` run of Spec Workflow,** after its first story and after its last, as its [Spec from code](../spec-workflow/references/spec-from-code.md#draw-the-architecture) page says. Each story also gets its [sequence pages](#sequence-pages).
- **When the user asks how a product is built,** such as "draw the architecture of this repository" or "what talks to the audio store?".
- **When the user asks what one rule sends between the services,** such as "what happens behind `AUDIO-002`?". Write that rule's sequence page.
- **After a change that moved a boundary,** such as a new container, a new third party, or a new store. Draw the page again in that change's map.

It isn't for a design that isn't built yet. That's a decision record, as Spec Workflow's [Technical changes](../spec-workflow/references/technical-changes.md) says.

## Draw the page

1. **Pick the commits.** In a `--from-code` run, they're the commits that the run walked. Otherwise, `git fetch`, and read the head of each repository's default branch, or the change's branch. Read every repository at one commit, from a checkout that holds exactly that commit.
2. **Read the code,** as [What to read](#what-to-read) lists.
3. **Write `pages/architecture.md`** in the map folder, such as `<workspace>/flow-map/001-initial/android/pages/architecture.md`. Start from this skill's [`assets/architecture.md`](assets/architecture.md): it shows every section, filled in for a made-up product. Keep its headings, and replace everything else.
4. **Check it** against the checkouts:

   ```sh
   python3 -I <this skill's folder>/scripts/check_pages.py <map folder> --code backend=<checkout> --code frontend=<checkout>...
   ```

   Give one `--code` for each repository that a place starts with, named as the paths name it, such as `backend=../shop-backend-001-initial`. The check takes the Architecture page and every sequence page of the map folder.

5. **Draw it, and the map,** with flow-tests' script, then [open the map](../flow-tests/SKILL.md#open-the-map-for-the-user):

   ```sh
   uv run --no-project --with markdown-it-py python -I <the flow-tests skill's folder>/scripts/map_pages.py <map folder> --code backend=<checkout> --code frontend=<checkout>...
   ```

   Give the same `--code` values as to the check, so each place opens in VS Code and IDEA, as flow-tests' [A place in the code opens in the editor](../flow-tests/SKILL.md#a-place-in-the-code-opens-in-the-editor) describes.

6. **Tell the user** what the page shows in a few lines, each part that the code didn't show, and each [difference from older pages](#when-the-product-has-older-pages).

A workspace with a map for each platform, such as `android/` and `web/`, gets the same page in each.

## What to read

| For | Read | It tells |
| --- | --- | --- |
| System context | The clients of third parties, and the settings' key names | Which outside systems the product needs |
| Containers | Each repository's manifest, entry point, and infrastructure code | What runs: an app, an API, a worker, a store |
| Component views | The folders of each container, and what imports what | The parts inside a container, and which may use which. In a hexagonal backend: the core's services, its ports, and each adapter |
| Contract boundaries | The contract, the routes, the message shapes, and each adapter's interface | Where two parts meet, and which code says what they send |

- **Name a setting by its key, never by its value.** A page gets drawn and may be published, so it holds no secret, no token, and no address of a private system.
- **Read what would run, even when it never ran.** Infrastructure code that was never applied still says which stores the product is meant to have. Say so in the section's first line.

## Write each part with its place in the code

- **Every diagram is followed by a table** with the columns `Part` and `Read from`. Which rows it needs depends on the diagram's type:

  | Type | Needs a row for |
  | --- | --- |
  | Flowchart, and the C4 types, such as `C4Context` | Each box, named by the first line of its label, and each arrow, named `From → To`, and nothing else. An arrow with two heads takes one row, in either direction |
  | Sequence diagram, on the Architecture page | Each participant. Add a row for a message only where it says which line decides it, such as "The 404", because a sequence repeats the same call many times |
  | Sequence diagram, on a [sequence page](#sequence-pages) | Each participant, and each message, named by the number that the picture shows on it, and nothing else |
  | Chart, such as `pie` or `xychart-beta`, and any other type | At least one row: where its data was read from |
- **A place is a file and a line,** such as `` `backend/src/Main.ts:41` ``: the line that makes the part what the diagram says. For a box, that's where it's declared or started. For an arrow, it's the line that makes the call, or the rule that allows it.
- **Start each path with its repository's short name,** such as `frontend/` or `backend/`, and never with a worktree's folder. A file then has the same path in every worktree.
- **What the code can't show is left out.** The one exception is a part that a diagram needs to make sense and that lives outside the code, such as the person who uses the app. Its row says `Not in the code:` and why. The check lists these, and you name them to the user.
- **A table that isn't under a diagram names its places too,** in a `Read from` column, such as the rows of Contract boundaries.
- **A place in a line outside a table is opened too,** such as in a note under a diagram. So write a place there the same way, and only for a line that the file has.
- **Name the commits at the top,** in a table with `Repository` and `Commit`: one row for each repository that a place starts with, such as `backend` for `backend/src/Main.ts`.

> Example: the Containers diagram has the arrow "Mobile app → Class audio", for a direct upload. Its row names `backend/src/adapters/secondary/files/FileAudioStore.ts:19`, the line that signs the upload link. Without such a line, the arrow isn't drawn.

**Why a place for each part:** a diagram is easy to draw from what a product probably does. A row that must name a real line can't be made up, and the check opens each one.

## Draw the diagrams as C4 levels

The Architecture page follows the [C4 model](https://c4model.com)'s first three levels. Each is a Mermaid diagram, which the [mermaid-image](../mermaid-image/SKILL.md) skill draws:

| Section | C4 level | Shows |
| --- | --- | --- |
| System context | 1 | The product as one box, its users, and the outside systems it needs |
| Containers | 2 | What runs and what stores: apps, APIs, workers, tables, buckets |
| Component views | 3 | The parts inside one container, one diagram for each container that has its own code |

- **Use Mermaid's C4 types or a flowchart,** whichever reads better once drawn: `C4Context`, `C4Container` and `C4Component` mark people, systems and stores by their shape, and a flowchart lays a larger diagram out more tightly. The example page uses both.
- **Keep a diagram under about 12 boxes,** and draw it top-down, so it reads on a phone. Split a larger one: one component view for each container, or one for each group of services.
- **Level 4, the code itself, isn't drawn.** Each row names the line to start reading from.

One section is optional: "Capability boundaries", for which feature may use which. Leave it out when the code shows nothing for it.

## Sequence pages

The Architecture page shows what is there. A **sequence page** shows what happens for one rule: the calls that cross the network, in order, with the data on each arrow. The map opens it from the rule's spec ID, as flow-tests' [A sequence page opens from its spec ID](../flow-tests/SKILL.md#a-sequence-page-opens-from-its-spec-id) describes.

1. **Group the rules by their path.** Rules that the same calls serve share one page, such as the screen while it loads and the screen once it has loaded. A rule with another call, or an answer of another shape, gets its own page. Another value in the same shape is the same path, such as a list with nothing in it: say what differs in a line under the table. A rule that never leaves its screen, such as a field that takes no letter, gets none.
2. **Write `pages/<name>.md`** in the map folder, from this skill's [`assets/sequence.md`](assets/sequence.md). Its first heading starts with the spec IDs, as a step's name does: `# AUDIO-001, AUDIO-002: Reopening a Class`. That title is what makes it a sequence page.
3. **Check it and draw it,** with the same two commands as the Architecture page, and tell the user each rule that got no page, with its reason and the line of code that shows it.

### What goes on the page

- **A participant is one side of a network hop, or a store:** the browser or the app, each service, a database, a queue, a third party. Name each as the Architecture page's Containers diagram names it. When that diagram lacks one, such as a second table, add it there first. A function, a class, or a layer inside one service is never a participant.
- **A message is one call that crosses the network, or its answer.** Its text says the call and its data in the code's own names, such as `GET /classes/{id}` and `200 {id, title, audioUrl}`. An answer is a message when its caller waits for it or reads it, such as a queue's "received" that the API waits for. A call too long for an arrow gets a short form there, and every field in `Data`.
- **Calls of one kind are one message,** such as the read of each of a member's sessions. `Data` says that it repeats, and for what.
- **What a service does inside itself goes in a `Note`,** and only when the path can't be read without it, such as the check that decides between two answers.
- **Start the diagram with one line `autonumber`.** The picture then shows a number on each message, and the table names each message by that number.
- **Draw the path where nothing fails,** and an `alt` only for an answer that a rule of the page is about. A `loop` or an `opt` is fine where the rule repeats a call, or may skip one. A call behind a switch, a setting or a plan is drawn, and `Data` says when it is sent.
- **Two calls may share a page** when the rule is about both, such as reading a setting and changing it.
- **A path that two pages share is drawn on both.** A reader opens one page, and the check keeps both true.
- **Keep a diagram under about 12 messages.** A longer path gets a second diagram on the same page, cut where the path has a seam, such as where the answer goes out and a task goes on. Each diagram has its own heading that starts with `Sequence`, numbers its messages from 1, and has its own table. A line that means the other diagram's message says so, such as "the save's message 6".
- **Work that goes on after the answer is on the path** when the rule's result needs it, such as a task that then shortens every member's session. Draw it as such a second diagram, and say above it what starts it, with its place in the code.

### What stays off the page

- **What every call does first,** such as finding out who calls, or loading the account. It belongs to no rule.
- **The share of a call that another rule's page draws.** One request can serve several rules, such as a save that also writes to the audit log. Each page draws the hops that its own rules are about, and a line under the table names the rule whose page draws the rest: "Not drawn: what the save writes to the audit log. That's the path of `AUDIO-007`."
- **What a call reaches that the rule isn't about,** such as a row that the same request loads for another part of its answer.
- **A repeat of a call,** such as reading a row back right after saving it.
- **A call that the code can't show to happen,** such as an event whose class is in a library that the checkout doesn't have.
- **A step that only looks at the result,** when its call is another rule's path, such as reading the setting again to show that nothing changed.
- **A failure that no rule of the page is about.**
- **A hop that the code doesn't show.** Between two participants that are on the page, such as who reads a queue, it's a `Note` over both that says so. Name each one to the user.

Say each thing that was left out in a line under the table that starts with "Not drawn:", with its place in the code. The reader then knows that the path goes on there, and where.

### The table under the diagram

- **It has a row for each participant and each message,** and none for anything else.
- **`Data` says what the message carries:** each field by its name in the code, and never a secret's value. A number that the code itself sends, such as a page size of 50, is part of the shape.
- **A value that a person or a test gave comes from a walk.** Such a value, as in `"title": "Morning French"`, goes on the page only where a step of a flow shows it, as a step of text does for an API's call. Say "Walked:" in front of it.
- **`Read from` names the line that sends the message.** For a call into the product's own code, add the line that takes it. When the sender is outside the code, such as a caller of the API, or a service that wasn't read, name the line that takes the call or reads the answer, and say that the sender is outside the code. For a store's answer, name the line that maps it, such as the row's mapper. `Not in the code:` is for a message with neither side in the code.
- **A line under the table may add what the diagram leaves out,** with its place in the code. The check opens those places too.
- **Name each row as the diagram shows it,** a participant as its box's text and a message by its number, and keep the columns `Part`, `Data`, `Read from`, in that order. The map shows no such table: a click on a number or a box opens its row, as flow-tests' [A click on a step shows what it sends](../flow-tests/SKILL.md#a-click-on-a-step-shows-what-it-sends) describes. So the page's text never points the reader at "the table under the diagram".

> Example: `AUDIO-001` is the Player while it loads, and `AUDIO-002` the Player once the audio is there. The same three calls serve both, so they share the page "Reopening a Class". `AUDIO-003`, the Player when the audio can't be loaded, has another answer from the audio store, so it gets a page of its own. Signing the audio's link needs no call, so it's a `Note`, not a message.

**Why only what crosses the network:** inside one service, the code itself is the best picture, and it changes every week. What crosses the network is what two teams must agree on, what a log shows, and what an incident is about. It's also small enough to stay true.

**Why one page for one path, and not one for all flows:** a reader asks how one rule works. One rule has one path, so its diagram fits on a screen. Every flow at once is a picture that nobody reads.

## Rules only with a test

The page may end with "Rules that a test proves": a table with `Rule` and `Proven by`. A rule is a promise, such as "an upload link stops working after 15 minutes". The code's shape can't show a promise, so a rule goes on the page only with the test that proves it: the test's file and line, and its title in quotes. The check opens that line and looks for the title.

A rule that no test proves doesn't go on the page. List each one for the user, with where it came from, such as an older page or a comment. They decide: a new test's title, a comment beside the code that it is about, or nowhere. Never the README of a repository that Spec Workflow created: it says only what the product is.

> Example: an older page says "The app never calls the Speech service itself." No test proves it, so it isn't on the page. The user asks for a test, and once "the app imports no speech client" passes, the rule goes on the page with that test's line.

## When the product has older pages

A product may have hand-written pages about its structure, such as `docs/architecture.md`. Use them to know what to look for, never as the source:

1. Write the new pages from the code alone.
2. Compare. Each difference is a finding for the user: a box that the older page has and the code doesn't, an arrow that the code has and the page doesn't, or a sentence that the code can't show.
3. Change neither the older pages nor the code. Removing an older page is the user's call.

> Example: the older page shows an "Email delivery service". The backend's only mail adapter writes to the log. That's a finding: either the page was a plan, or the adapter was never finished.

## Check before you finish

- **The check passes** with `--code` for every checkout, and its report has no line about a page, and none that says the diagrams weren't read.
- **Each line that a page names says what its row says.** The check proves only that the line is there. Print them with `--lines`, and read each one beside its row.
- **Each sequence page** shows only participants that a network hop or a store separates, and each rule without a page is named to the user, with its reason.
- **Each `Not in the code:` row** is named to the user.
- **No page holds a secret,** and no setting's value.
- **The map is drawn** with its Architecture tab, each sequence page opens from its spec ID, no diagram shows as text, and the map is open for the user.
- **Nothing was committed:** the pages are in the map folder, outside every repository.

## If it fails

| The script says | What to do |
| --- | --- |
| `... has no "## Containers" section.` | Add the section, with the example page's heading. When the code shows nothing for it, say so under the heading |
| `the box "..." has no row.` or `the arrow "..." has no row.` | Find its line in the code and add the row, or take the box or arrow out |
| `"..." is no box and no arrow of the diagram.` | The row's name must be the first line of a box's label, or `From → To` |
| `the participant "..." has no row.` | Add the row, with the line that declares or starts that participant |
| `message 3, "... → ...: ...", has no row.` | Add the row `3`, with the line that sends that message, or take the message out |
| `"7" is no participant and no message number of the diagram.` | Name the row by a participant's label, or by the number that the picture shows on the message |
| `the sequence diagram doesn't number its messages from 1.` | Give the diagram one line `autonumber`, with no number after it |
| `... has no sequence diagram, and its title names ...` | A title that starts with spec IDs makes a sequence page. Add its diagram, or give the page another title |
| `AUDIO-002 has 2 sequence pages: ...` | Keep the rule on one page: the path it shares, or a page of its own |
| `the pie diagram has no row that says where it was read from.` | Add a row that names where the chart's data comes from |
| `Mermaid can't read the diagram: ...` | Fix the Mermaid text, as [mermaid-image](../mermaid-image/SKILL.md#check-the-syntax) describes |
| `Chrome for Testing ... so no diagram's parts were checked` | Set up the browser that mermaid-image uses, and check again |
| `... starts with no repository that the commit table names.` | Add the repository and its commit to the table, or correct the path |
| `... is not in the backend checkout.` or `... has no line 900.` | Open the file, and correct the place. Don't guess a line |
| `... starts with frontend, which no --code names.` | Run the check with `--code frontend=<checkout>` too |
| `doesn't hold the title "..."` | Quote the test's title as its line has it, or take the rule out |
| `names no test title in quotes after its place` | Add the test's title in quotes after its place, or take the rule out |
| `doesn't name ... for backend, the commit that ... is at, or a commit with the same files.` | The checkout moved, or the page was read at another commit. The line goes on with what changed since, as the next two rows say. Without that, Git doesn't have the page's commit: read the code again at the checkout's commit, and name it |
| `Of the files it names, 2 changed since ...: ...` | Read those files again, correct the page's rows, and name the checkout's commit. For a sequence page, the line names the rules on that path: walk them again |
| `None of the files it names changed since ...` | Each line that the page names still says the same. Name the checkout's commit, unless what was added is a new part, or a new call on that path |
| `... architecture.md is missing, and no other page's title starts with a spec ID.` | The folder has no page to check. Give the map folder, such as `flow-map/001-initial/android` |
| map_pages.py: `diagram 2 can't be drawn` | Fix the Mermaid text at the line it names, as [mermaid-image](../mermaid-image/SKILL.md#check-the-syntax) describes |

## How it works

- `scripts/check_pages.py` checks the Architecture page and each sequence page: the Architecture page's sections, each diagram's table, each place, in a table or in the text around it, each quoted test title, and the commits. `scripts/page_check.py` holds the checks of one page, and `scripts/page_parts.py` reads a page's title, headings, diagrams and tables. They change nothing.
- `scripts/mermaid_parts.py` asks Mermaid itself for each diagram's parts, in one run of the [mermaid-image](../mermaid-image/SKILL.md) skill's offline Chrome for Testing for all the diagrams: boxes and arrows, C4 shapes and relations, or a sequence's participants and messages. So any diagram that Mermaid draws is read the same way it's drawn, with its comments, chained arrows and all. Without that Chrome, the check does the rest, and says that it didn't read the diagrams.
- A path's first folder names its repository, and `--code backend=<checkout>` says where that repository is. So `backend/src/Main.ts` is looked up as `src/Main.ts` in the backend's checkout, and in no other. Each page's commit table is held to the same checkout, row by row: each row names the checkout's commit, or one with the same files, such as the change's commit that a squash merged.
- When a checkout is at another commit than a page names, `scripts/code_commits.py` asks Git which files differ from that commit, committed or not, and the check names the ones that the page has a line of.
- A table cell may hold a pipe written as `\|`, as Markdown allows.
- Drawing is flow-tests' part: `map_pages.py` turns each page into a tab, and each diagram into a picture.
- Tests: `python3 -I -m unittest discover -s <this skill's folder>/tests`. They check the two example pages against a made-up checkout. Without mermaid-image's Chrome for Testing, the tests that read diagrams are skipped.
