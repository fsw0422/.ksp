---
name: guided-review
description: "Walk the user through a code or spec change one chunk at a time: first a detailed explanation with the changed code as diffs, then each suggestion alone, and at the end a final review of every decision. Works on its own, for a local branch, a colleague's pull request, or a Jira ticket's change, and as the review step of a workflow such as Spec Workflow, which hands it a brief. Use when the user wants to go through a change with you: a guided review, 'walk me through' a branch, PR, diff, or commit, or reviewing a PR or a ticket's change together. Not for a one-shot bug hunt, which a code review command does alone. Reviewing approves nothing by itself: edits, posts, and merges each need their own OK."
---

# Guided Review

Walk the user through a change, one chunk at a time, so they can question it and decide. Stay in the current conversation.

A workflow can hand the review a **brief**: what to compare, why the change exists, a starting plan, the checks already run, extra rules, whether edits are allowed, what the decision means, and where to keep the record. Every field has a default, so the review also runs with no workflow at all, such as for a colleague's pull request. [The brief](references/brief.md) lists the fields, their defaults, how to find the comparison, and sample briefs.

```mermaid
sequenceDiagram
    participant W as Workflow, or none
    participant R as Guided review
    participant U as User
    W->>R: A brief, or nothing
    R->>U: The "Starting Guided Review" banner
    R->>R: Fill gaps with defaults, read the whole change, and bug-review its code if none did
    R->>U: Inputs and their sources, then an overview of the whole change
    U->>R: Questions, then "next"
    R->>U: Chunk 1's explanation
    U->>R: Questions, then "next"
    R->>U: Chunk 1's suggestions, one at a time
    U->>R: Yes or no to each
    R->>U: The next chunk, until the last
    R->>U: The final review
    U->>R: The decision
    R->>W: Review record and decision
    W->>W: Does only what the decision allows
```

## Show the banner first

Before anything else, send this banner as a top-level heading:

```markdown
# Starting Guided Review
```

Send it once for each review, before you read the change or run a check. A review that continues after a pause, or in a new session, gets no second banner: its next chunk starts with its own heading, as usual.

> Example: Spec Workflow finishes its bug review and its test merges, then starts the review. The next thing the user sees is the banner. The inputs and the overview follow it.

**Why:** a workflow reports on a lot of work before the review, such as a cleanup pass and a bug review. The banner shows the moment the review starts, and the user finds it again when they scroll back.

## Establish the comparison

Take the base and head from the brief, or find them as [Find the comparison](references/brief.md#find-the-comparison) describes, and verify them in Git. Read the whole change before explaining any of it, including callers, contracts, tests, new and deleted files, and file permission changes. Separate inherited parent work, earlier approved changes, and new or changed work.

**Why:** the user should judge only what this change adds, and nothing in the diff should surprise you halfway through.

Name the change, its repositories and where you read each one, and what the decision is for. Reviewing a plan or spec before the code exists doesn't approve the code built from it.

Take every code snippet and line number from the reviewed commits, such as `git diff <base>..<head> -- <file>`, not from the current files. If the checkout has moved on, explain the reviewed commits rather than the current lines. Read a branch that isn't checked out straight from Git, such as with `git show <head>:<file>`, instead of checking it out.

## Check what already ran

Every check in the brief must cover the exact commits under review. If a check is missing or stale, say so before the first chunk. Fixes that earlier checks made are part of the reviewed diff. The review doesn't run a workflow's own checks, such as its cleanup pass or its tests.

**When no bug review covers the comparison and the change has code, run one before the first chunk,** unless the user says not to:

- Use `/code-review` in Claude Code, or the host's own code review command elsewhere, on exactly the comparison under review. Give it the comparison as its target, or name both commits in the request if it can't take one.
- Always pass the level: `medium`, unless the user asks for another one. Without a level, `/code-review` reuses the last level the user typed, which may be `max`.
- Never pass `--fix` or `--comment`. The review edits nothing, and posts nothing.
- Check that each finding falls inside the diff. Fix nothing: each finding becomes a suggestion of its chunk, for the user to decide. Findings outside the change go into the final review.

**Why:** whoever explains a change tends to accept its choices. A bug review reads the code fresh, and in a review without a workflow, it's the only bug hunt the change gets.

## Open the review

Start with the purpose, the comparison, and the checks, then give the [overview](#give-the-overview) in the same message. Say where each input came from, and flag any that came from a default or is missing. For example, for a Jira ticket (made up):

```text
Reviewing   AUTH-88-login-limit against main, from merge base 3f2a9c1 to 8d41e07   (from the ticket)
Why         AUTH-88's 3 acceptance criteria                                         (from the ticket)
Plan        3 chunks, one per criterion                                             (from the ticket)
Checks      CI passed at 8d41e07                                                    (from the PR)
            Bug review: none yet, so running one at medium first                     (default)
Edits       none: it's Priya's branch                                               (default)
Decision    your verdict, posted only if you ask                                    (default)
```

**Why:** when a workflow forgets a field, the user sees it in the first message, instead of getting a quietly weaker review.

If the brief has a starting plan, such as a chunk map planned before building or a ticket's acceptance criteria, start from it, and say where the final chunks differ from it, and why. Without one, cut the chunks from the diff. A chunk is one meaningful decision or behavior. It may connect a spec rule, a contract, a backend caller, a frontend use, and tests. Follow the behavior or data path rather than file order, and cover the complete diff and every repository.

**Why one chunk at a time:** a whole diff at once is too much to question. One chunk lets the user push back before the next one builds on it.

## Give the overview

Before chunk 1, explain the whole change end to end, so each chunk lands in a picture the user already has. Under the heading `## Overview`, answer:

1. **What it does:** the behavior before and after, in words, for whoever uses it.
2. **One real case:** a request or a user action, from start to end, after the change.
3. **The path:** one diagram, made with the [mermaid-image](../mermaid-image/SKILL.md) skill, of the parts the change touches and how data moves between them, such as a sequence diagram from the browser to the database. Skip it when the change touches only one place, and say so.
4. **The chunks:** each with its title and one line on what it covers, in the order they come, and why that order.

Show no code and no suggestions yet. End with "Say `next` to start chunk 1, or ask anything", and wait.

> Example: for AUTH-88, the overview says that today a script can try passwords forever, and after the change the fifth wrong password in a row locks the account for 15 minutes. Its case follows one login from the form to the lock. Its diagram shows the login form, the auth API, the limiter, and the store. Its chunks are "Count failures", "Lock after 5 failures", and "Say when to try again", in the order a login meets them.

**Why:** a chunk explains one decision. Without the whole change in mind, the user can't tell whether that decision fits, or what is missing between the chunks.

## Show where the review stands

**When the tool `mcp__review-band__show` is available, use it to draw the review band.** It comes with this skill in Claude Code, so it's often listed as a deferred tool: load it with ToolSearch first, as `select:mcp__review-band__show`. The band stays above the message box while the user scrolls. Each top row is a chunk, and under the current one are its steps: the explanation, then each suggestion by its number and title. Send the whole state again whenever something changes: a chunk starts, the user says `next`, a suggestion is decided, or the review ends. An ended review clears the band.

- Use these statuses: `done`, `now`, `open`, `skipped`, and `change` for a chunk or a suggestion that needs a change somebody else makes.
- A rejected suggestion is `skipped`, and an accepted one is `done`.
- During the overview, send `stage: overview` with every chunk `open` and no steps. The band draws one `Overview` row above chunk 1.
- During the final review, send `stage: final` with the chunks as they ended, and each small note as a step, such as `Note 1: wrong comment`. The band draws one `Final review` row below the last chunk, with the notes under it. A note the user picks is `now` while it's a suggestion, then `done` or `skipped`, and `next` skips the rest. With no small notes, send no steps.
- Neither row counts as a chunk, so the band's "2 of 3 reviewed" stays about the chunks.

**Why:** each top row is a chunk, so the user sees the size of the change at a glance. The final review's other parts, such as the checks, are short, and rows for them would look like more chunks.

**Without the band, send the progress map** as an image made with the [mermaid-image](../mermaid-image/SKILL.md) skill, at the start of each chunk: left to right for 4 chunks or fewer, top-down for more, with a thicker border on the current chunk. Mark each chunk: ✓ accepted, ▶ now, ○ not yet, ↷ skipped, ✎ needs a change. Where images can't be sent either, use a text map, one chunk per line with its repositories. Never send both the band and the map.

**Why:** the user loses the thread in a long review. The band always shows what's covered, where they are, and what's left, without scrolling back for it.

## Start every message with a heading and a location line

- **The heading** is a second-level heading with the chunk's number and title, such as `## Chunk 2 of 3: Lock after 5 failures`. A suggestion has its own, such as `### Suggestion 1 of 2: two logins at once`. The band doesn't replace the headings: it keeps no history, and the user finds a chunk again by its heading when they scroll back.
- **The location line** names the worktree folder and the branch, with the folder name linked to its absolute path. Repeat it even when unchanged. If a chunk spans repositories, name each worktree and its repository. Take the locations from the brief and Git, not from the chat's working directory.
- For a pull request that isn't checked out, make a review worktree for its branch with the `git-worktrees` skill before the first chunk, so the links open the reviewed code. The location line names that worktree. Making it doesn't count as an edit. If the repository isn't cloned and the user declines a clone, the location line names the repository and the commit, and the links are GitHub permalinks at that commit.
- In line-by-line steps, repeat the location line and name the lines being explained, such as `limiter.py`, lines 18–25.

**Why:** with many worktrees open, the location line means the user never has to guess which copy of the code they're reading.

## Explain the chunk, and wait

**Detail wins over brevity here.** The user judges code they haven't read, so explain a chunk as you would to a colleague who joined today. A rule elsewhere that asks for concise replies doesn't apply to the explanations and suggestions of a review. Easy wording and many concrete examples still do.

Each chunk's explanation has these four parts, in this order, in one message:

| Part | What it must answer |
| --- | --- |
| **Background** | What is this area of the product, who uses it, and how does it work today? Explain each term the chunk uses. List everything you count, such as "these 8 routes", each with what it does, its line's text, and a link |
| **What changed** | Before and after for each behavior, in words. Then one real case from start to end, such as a request and its answer before and after. Then the code, as [Show the code](#show-the-code) describes |
| **Why** | Which problem or requirement led to this, with its exact wording and a link. What goes wrong without the change, as a scenario. Which decision is behind it, and which options were rejected and why. Separate evidence from guesses about past intent |
| **How it's used** | Who calls it, and the code of the call. Which data moves, what else it touches, and what happens when a step fails. Which checks ran for this chunk, and what they found |

Don't leave a part out because it seems obvious. If it truly doesn't apply, say so in its place.

> A weak background: "These are 8 routes: 2 for Review, 5 for the user, and the credit list." It names things the user can't picture. A good one says what a route is in this product, then lists all 8, each with what it does for the user, its address, its line, and a link.

**Then end the message with the number of suggestions, such as "2 suggestions follow", and wait.** Show none of them yet. Close with the choices: "Say `next` to go on, `line by line` for the other changed lines, or ask anything." Stay on the explanation until the user says `next`, or something that means it, such as "looks good". A question isn't that.

**Why:** a decision is only worth something once the user understands what it's about. Mixed into the explanation, suggestions pull the attention away before that.

A full sample of a chunk: [Sample chunk](references/sample-chunk.md).

### Show the code

Under What changed, show the lines that carry the chunk's decision as a `diff` block, plus the test lines that check it. For each block:

- Above it, name the file, its lines, and the commit. Link the file at that line too.
- Number the lines from the reviewed head, not by counting. A hunk header such as `@@ -38,3 +40,3 @@` says the hunk starts at line 40 of the head file, and `git show <head>:<file> | cat -n | sed -n '40,42p'` prints those lines with their numbers, in the diff's order without the removed lines.
- Under it, explain the important lines, each by its number, such as "Line 22 starts the count again": what the line does, and why it's there.
- Cut unrelated lines, and mark the cut with `…`. For an edit repeated in many places, such as a rename, show one example and list the other files.
- List the chunk's other changed files, each with what changed in it and why. Their diffs come in line by line, if the user asks for it.
- For a spec or other prose, quote the new wording, and the old wording when it matters, instead of a diff. Code blocks don't wrap, so a diff of long lines scrolls sideways, worst on a phone.

Show other code the same way, such as a caller under How it's used: a block for its language, numbered from the reviewed head, with the file, its lines, and the commit above it, and notes under it.

**Why:** a link opens the whole file as it is today, not the change, and its line numbers drift after edits and rebases. It often can't open at all: the desktop app opens only files inside the session's folders, and a phone may not open it. The user approves the code, so they need to see the code, not only a description of it.

When the brief names extra rules, such as a domain glossary or team conventions, check each chunk they apply to against them. Show how the chunk meets them, with a small table or diagram when it helps, and turn what breaks them into a suggestion.

Use a small Mermaid diagram when it helps, sent as an image, or as ASCII where images can't be sent: a call hierarchy for usage, a sequence diagram for ordering, a data-flow diagram for transformations, or a state diagram or flowchart for lifecycle choices. Label real calls, payloads, and failure paths, and mark anything unverified. Don't invent a call graph, defend unnecessary complexity, or force a diagram onto a trivial rename. Check diagrams the change adds or edits in files with the mermaid-image script, and don't claim a diagram renders if you haven't checked. Without mermaid-image, say that it wasn't checked.

## Give the suggestions one at a time

A suggestion is anything the user should decide about the chunk: a finding of a check, a simpler alternative, a missing test, an unclear text, or something that the why doesn't cover. A small one is a suggestion too.

**Show one suggestion in a message, and wait for its answer before the next.** Never put two in one message, never group small ones, and never show a suggestion as a table row. Order them by how much they matter, the worst first. Each has these parts:

1. **Background.** What the code at this place does, and for whom, with each term explained and the lines it's about: a numbered snippet with the file, its lines, and the commit, and a link. Assume that the user remembers nothing from the explanation.
2. **The problem.** What goes wrong, as a concrete case from start to end: who does what, what they get, and what they should get. Say whether you ran it or only read it.
3. **What I'd change.** The proposed edit as a numbered `diff`, not as a description of it. Take the numbers of the unchanged lines from the reviewed head, and leave the new lines without one, because they aren't in a commit yet. Then say in words what each part does, and which test proves it.
4. **Why this way.** What it fixes, what it costs or risks, which other code it touches, and which other ways there are, with why they lost.
5. **My pick:** make the change or not, and the reason.

Then one line of choices, such as "Make this change? Say `yes` or `no`, or ask anything."

> Too thin: "**Suggested change:** add a valid one of each, then break one field at a time." The user can't tell what would be added, to which file, or what it proves. [Sample chunk](references/sample-chunk.md#a-suggestion) shows the same kind of suggestion in full.

Record each answer as it's made, and show the next suggestion. Edit nothing until the chunk's last suggestion is decided.

**Why one at a time:** a long list of points makes the user skim, and then approve in bulk what they'd have questioned alone.

### Make the accepted edits together

After the chunk's last suggestion, when the brief allows edits, make all the accepted ones where it says, and check them the way it says. When the checks find no real bug, say only that the edits are made, with the commit, such as "Edits made in `a41c9e2`.", and start the next chunk, or the final review after the last one, in the same message, without waiting. An edit that differs from the diff the user accepted waits for the [final review](#finish-with-the-final-review), which shows it first.

**Why:** the user already decided each edit. A report of what they just accepted only adds a stop before the next chunk.

When the checks of those edits find something new, such as the re-review of the edited files:

- **A real bug** comes back as a suggestion of the same chunk, before the next chunk starts.
- **Anything smaller,** such as a wording or a missing test case, is logged in the record and waits for the [final review](#finish-with-the-final-review).

**Why:** every edit gets checked, and every check finds something. If each small note came back at once, a chunk would never end.

When the brief doesn't allow edits, such as for a colleague's pull request, write each accepted suggestion as a draft review comment with its code, record it, and mark the chunk ✎. Then say "Draft comments saved." and start the next chunk the same way.

## Follow the user

**After each message, end the response and wait.** Close with one line of choices, because the user can't ask for a mode they don't know about. Don't treat silence as agreement. Adapt the detail to the user, and keep your place through their questions.

```mermaid
flowchart TD
    Explain[Explain the chunk: background, what, why, use] --> User{Ready to move on?}
    User -->|A question, or line by line| Explain
    User -->|next| Left{A suggestion left?}
    Left -->|Yes| One[Show that one, and wait]
    One --> Answer[Record yes or no]
    Answer --> Left
    Left -->|No| Edits[Make and check the accepted edits, or write them as draft comments]
    Edits --> Bug{Did the checks find a real bug?}
    Bug -->|Yes| One
    Bug -->|No| More{More chunks?}
    More -->|Yes| Explain
    More -->|No| Final[Final review, then the decision]
```

| What the user says | What happens |
| --- | --- |
| next, at the explanation | Show the first suggestion. With none, go on to the next chunk |
| Yes / no, or another choice, at a suggestion | Record it, and show the next one. `next` alone doesn't decide a suggestion: ask |
| Change it differently | Show the new proposed diff, and wait again |
| Why / show callers / what if it fails | Stay, and explain the requested path |
| Line by line | Go through the chunk's other changed lines in small groups of about 10 lines or one function. Show each group as a diff with notes, and wait between steps |
| Go with your picks | Take your pick for this suggestion only. For all the rest of the chunk, only when they say so |
| Skip / pause | Record the skipped part, or save the position. Neither is approval |
| The final decision, such as "approve" or "approve for `<destination>`" | Give it at the end of the final review. Before that, recognize an explicit waiver if the user deliberately skips the rest |

A question about an alternative isn't an edit request. When the change does something its why doesn't cover, such as new behavior or a new shared term, raise it as a suggestion: the code doesn't become the decision just by being there. Don't silently fix code while explaining it, or rewrite the spec or ticket to justify it.

**Without an edit policy in the brief, the review is read-only:** no edits, commits, branch switches, or pushes, until the user asks for a specific edit on a branch they own.

**Post nothing on your own.** Don't post PR comments, Jira comments, or approvals, or create other external artifacts, just because this looks like a PR review. When the user asks you to post, show the exact text and where it goes, and wait for their OK.

## Finish with the final review

After the last chunk, give the final review. It belongs to this skill, so every review has one: with a workflow, and for a colleague's pull request without one. Start it with the heading `## Final review`, and go through these parts. Each part that waits for the user is a message of its own.

1. **What the change does now:** its purpose, and each chunk in a few sentences, as the code is after the edits.
2. **Your decisions:** every suggestion with its chunk and the user's answer, and the commit that made it, or the draft comment it became.
3. **What was really built:** the diff of each accepted suggestion. If one differs from the diff the user accepted, start with it and say why. A read-only review shows each draft comment word for word instead.
4. **What's left:** the small notes that were logged, as one short list, one line each with its file and line, such as "`limiter.py:31` – the error says 'try later' but not when". End it with "Say a number to turn it into a suggestion, or `next` to skip them all." A note the user picks becomes a full suggestion. An edit made from it is checked like any other, and parts 2, 3 and 5 are shown again for it. Then the open issues, the findings outside the change, and what nobody checked.
5. **The checks,** each with the exact commit it ran on. Name the ones that ran only before the last edit.
6. **What the brief adds,** such as Spec Workflow's squash message.
7. **Review worktrees:** if this review made one, offer to remove it with the `git-worktrees` skill. Keep it if the user wants to try the code first.

Then ask for the decision, in the words the brief defines. **Finishing the walkthrough isn't the decision.** Recognize clear approval of the concrete whole-change proposal without asking twice. Then hand the record and decision back to the workflow that asked for the review, which does only the authorized action. With no workflow, stop there: nothing is posted, merged, or changed unless the user asks. Approving one part, such as one repository or one pull request, doesn't approve the others.

**Why:** the suggestions were decided one by one, and their edits came later. The final review is the one place where the user sees everything they decided, and what came of it, before they approve it.

## Keep the review record

Keep the record where the brief says. Without a brief, keep it in the conversation.

| Record | Content |
| --- | --- |
| Identity and scope | The change's name; its repositories, and evidence for unaffected ones; worktree folders, branches, and paths; purpose; what the decision is for |
| Commits | Per repository: base and head; the version of the why, such as a spec commit or a ticket; each check, and whether it's still current |
| Progress | Stable chunk IDs, paths and hunks, each chunk's status (discussed, accepted, skipped, or needs a change), the current chunk or line, questions, edits and suggestions, and the user's decision on each finding |
| Decision | Approved, changes requested, paused, rejected, or walkthrough complete, plus any explicit waiver. A brief can add its own |

After edits, rebases, new pushes to the branch, or unexpected changes in other repositories or in the spec or ticket, regenerate the affected chunks and mark the earlier decision stale. Keep useful discussion of unchanged code, but get a decision that covers the current commits.

**Why:** an approval belongs to the exact code the user saw.

Keep the user's review position until they move on, for example with "next".

## Check before you send

- **The banner,** "Starting Guided Review", comes before everything else, once for each review.
- **The first reply** names the comparison, from the merge base to a pinned head, and where each input came from. It flags each gap. If the change has code and no bug review covered it, one ran first.
- **The overview** follows the inputs: what the change does, one real case, the diagram of its path, and the chunks in order. It shows no code or suggestions, and waits for "next" before chunk 1.
- **The band** shows the state that this message leaves the review in. Without the band, the chunk starts with the map. Never both.
- **Each explanation** has its heading, its location line, and all four parts: Background, What changed, Why, and How it's used. Everything it counts is listed, every term is explained, and at least one real case goes from start to end. It shows no suggestion, says how many follow, and waits for "next".
- **Each suggestion** is alone in its message, with its background, a concrete problem, the proposed diff, why this way, and your pick. A reader who forgot the explanation can still decide it.
- **Each line of code** has its number from Git, except a removed line and a proposed new one. Each line you point at shows its text and a link.
- **The final review** comes before the decision, in every review.
- **Never** take "next" or a "yes" to a suggestion as approval of the whole change, or show the base branch's newer commits as part of the change. Never edit, switch branches, commit, push, or post unless the brief or the user allows it.

More examples, such as which code goes in the chat: [Examples](references/examples.md).
