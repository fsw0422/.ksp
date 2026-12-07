---
name: architecture-map
description: "Draw how a product is built, from its code: an Architecture page with C4 diagrams (system context, containers, and the components of each container) and its contract boundaries. Every box and arrow names the line of code it was read from, and a script checks each one against the checkouts. The page goes into the branch's flow map folder, where flow-tests draws it as a tab beside the flows, and it is never committed. Use when Spec Workflow's --from-code draws the architecture, when the user asks how a product is built or structured, or for an architecture, C4, container or component diagram of existing code, and after a change that moved a boundary. Not for a design that isn't built yet, which is a decision record, and not for one flow's path through the code, which are its calls on the flow map."
---

# Architecture Map

Draw how a product is built, from its code. A run writes one page, **Architecture**, into the branch's flow map folder. The [flow-tests](../flow-tests/SKILL.md#the-pages-of-a-map) skill draws it as a tab beside the flows, so the stories, the calls behind them, and the structure are in one place.

The page is read from the code at one commit, and it's never committed. A later run reads the code again.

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

- **In a `--from-code` run of Spec Workflow,** after the calls are written, as its [Spec from code](../spec-workflow/references/spec-from-code.md#draw-the-architecture) page says.
- **When the user asks how a product is built,** such as "draw the architecture of this repository" or "what talks to the audio store?".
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

   Give one `--code` for each repository that a place starts with, named as the paths name it, such as `backend=../shop-backend-001-initial`.

5. **Draw it, and the map,** with flow-tests' script, then [open the map](../flow-tests/SKILL.md#open-the-map-for-the-user):

   ```sh
   uv run --no-project --with markdown-it-py python -I <the flow-tests skill's folder>/scripts/map_pages.py <map folder>
   ```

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
  | Sequence diagram | Each participant. Add a row for a message only where it says which line decides it, such as "The 404", because a sequence repeats the same call many times |
  | Chart, such as `pie` or `xychart-beta`, and any other type | At least one row: where its data was read from |
- **A place is a file and a line,** such as `` `backend/src/Main.ts:41` ``: the line that makes the part what the diagram says. For a box, that's where it's declared or started. For an arrow, it's the line that makes the call, or the rule that allows it.
- **Start each path with its repository's short name,** such as `frontend/` or `backend/`, and never with a worktree's folder, as the [calls files](../flow-tests/SKILL.md#the-calls-of-a-flow) do.
- **What the code can't show is left out.** The one exception is a part that a diagram needs to make sense and that lives outside the code, such as the person who uses the app. Its row says `Not in the code:` and why. The check lists these, and you name them to the user.
- **A table that isn't under a diagram names its places too,** in a `Read from` column, such as the rows of Contract boundaries.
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
- **Level 4, the code itself, isn't drawn.** A flow's [calls](../flow-tests/SKILL.md#the-calls-of-a-flow) show it, for the flows that pass through.

One section is optional: "Capability boundaries", for which feature may use which. Leave it out when the code shows nothing for it.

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

- **The check passes** with `--code` for every checkout, and its report has no line about the page, and none that says the diagrams weren't read.
- **Each `Not in the code:` row** is named to the user.
- **The page holds no secret,** and no setting's value.
- **The map is drawn** with its Architecture tab, no diagram shows as text, and the map is open for the user.
- **Nothing was committed:** the page is in the map folder, outside every repository.

## If it fails

| The script says | What to do |
| --- | --- |
| `... has no "## Containers" section.` | Add the section, with the example page's heading. When the code shows nothing for it, say so under the heading |
| `the box "..." has no row.` or `the arrow "..." has no row.` | Find its line in the code and add the row, or take the box or arrow out |
| `"..." is no box and no arrow of the diagram.` | The row's name must be the first line of a box's label, or `From → To` |
| `the participant "..." has no row.` | Add the row, with the line that declares or starts that participant |
| `the pie diagram has no row that says where it was read from.` | Add a row that names where the chart's data comes from |
| `Mermaid can't read the diagram: ...` | Fix the Mermaid text, as [mermaid-image](../mermaid-image/SKILL.md#check-the-syntax) describes |
| `Chrome for Testing ... so no diagram's parts were checked` | Set up the browser that mermaid-image uses, and check again |
| `... starts with no repository that the commit table names.` | Add the repository and its commit to the table, or correct the path |
| `... is not in the backend checkout.` or `... has no line 900.` | Open the file, and correct the place. Don't guess a line |
| `... starts with frontend, which no --code names.` | Run the check with `--code frontend=<checkout>` too |
| `doesn't hold the title "..."` | Quote the test's title as its line has it, or take the rule out |
| `names no test title in quotes after its place` | Add the test's title in quotes after its place, or take the rule out |
| `doesn't name ... for backend, the commit that ... is at, or a commit with the same files.` | The checkout moved, or the page was read at another commit. Read the code again at the checkout's commit, and name it |
| map_pages.py: `diagram 2 can't be drawn` | Fix the Mermaid text at the line it names, as [mermaid-image](../mermaid-image/SKILL.md#check-the-syntax) describes |

## How it works

- `scripts/check_pages.py` checks the page: its sections, each diagram's table, each place, each quoted test title, and the commits. `scripts/page_parts.py` reads a page's headings, diagrams and tables. They change nothing.
- `scripts/mermaid_parts.py` asks Mermaid itself for each diagram's parts, in one run of the [mermaid-image](../mermaid-image/SKILL.md) skill's offline Chrome for Testing for all the diagrams: boxes and arrows, C4 shapes and relations, or participants. So any diagram that Mermaid draws is read the same way it's drawn, with its comments, chained arrows and all. Without that Chrome, the check does the rest, and says that it didn't read the diagrams.
- A path's first folder names its repository, and `--code backend=<checkout>` says where that repository is. So `backend/src/Main.ts` is looked up as `src/Main.ts` in the backend's checkout, and in no other. The page's commit table is held to the same checkout, row by row: each row names the checkout's commit, or one with the same files, such as the change's commit that a squash merged.
- A table cell may hold a pipe written as `\|`, as Markdown allows.
- Drawing is flow-tests' part: `map_pages.py` turns each page into a tab, and each diagram into a picture.
- Tests: `python3 -I -m unittest discover -s <this skill's folder>/tests`. They check the example page against a made-up checkout. Without mermaid-image's Chrome for Testing, the tests that read diagrams are skipped.
