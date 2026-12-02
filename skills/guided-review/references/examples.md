# Examples

More examples for the [guided review](../SKILL.md)'s rules. All are made up.

## Which code goes in the chat

The chunk "Lock after 5 failures" changes `limiter.py`, its test, and a logging helper, and renames `attempts` to `failures` in 8 other files. The chat shows the lines in `limiter.py` that count and lock, with a note for each important line, and the test line that checks the limit. It shows the rename once and lists the other 7 files. It says what changed in the logging helper, and why. When the user replies "line by line", the agent shows the helper's lines as a diff with notes, and waits.

## Line numbers in a diff

When the user replies "line by line", the agent shows the logging helper. Its hunk header, `@@ -38,3 +40,3 @@`, says the hunk starts at line 40 of the head file, and `git show 8d41e07:auth/log.py | cat -n | sed -n '40,42p'` prints those lines with their numbers:

```diff
  40  def log_failure(account):
-         logger.info("failed login %s", account.id)
+ 41      logger.info("failed login %s, %d in a row", account.id, account.failures)
  42      metrics.count("login.failure")
```

The removed line has no number, because it isn't in the head file. Line 41 replaced it.

## A prose chunk

A chunk raises the lock time in the spec from 15 to 30 minutes. A diff of the spec's long lines would scroll sideways, so the chat quotes the wording instead: before, "A locked account opens again after 15 minutes"; after, "A locked account opens again after 30 minutes".

## "Looks good" in the middle

At chunk 2's explanation, the user says "looks good". The agent takes that as "next" and shows the chunk's first suggestion. After the last one, it makes the accepted edits and shows chunk 3. That covers chunk 2 only. The whole change needs its own decision at the end of the final review, in the words the brief defines, such as "approve" for a pull request, or "approve for `initial`" in Spec Workflow.

## An approval goes stale

The user accepts chunk 1 of a colleague's pull request. Before chunk 2, the colleague pushes a commit that changes two lines in chunk 1. The agent says so, pins the new head, shows chunk 1's changed lines again, and asks about that part again.

## A change request on someone else's branch

In a review of Priya's branch, the user says "change it to count in the database". Nothing in the brief allows edits, so the agent leaves her branch alone. It writes the change as a draft review comment with the code, records it, marks the chunk ✎, and goes on. The final review shows the comment word for word. It posts the comment only if the user asks, after showing them the text.

## Something the why doesn't cover

AUTH-88's criteria cover the login limit, but the branch also shortens the session timeout from 8 hours to 1. The agent shows that as its own chunk, and its first suggestion says that no criterion covers it, and asks whether it belongs in this ticket. Being in the branch doesn't make it part of the ticket.

## A missing input

A workflow's brief gives the comparison and the plan, but no checks. Before the opening, the agent asks which level to run a bug review at, and the user picks `high`. The opening then says "Checks: none given, so running a bug review at high first" instead of leaving the line out. The user sees the gap before the first chunk. If CI already ran, they can answer "skip" instead of a level.

## "Go with your picks"

A chunk has 4 suggestions. At the first, the user says "go with your picks". The agent records a yes to the first one, and shows the second. It doesn't take the other three, because the user hasn't seen them. If the user says "go with your picks for the rest of this chunk", it takes all of them, and the final review lists each with the diff that was built.

## A small finding after the edits

The user accepts 2 suggestions, and the agent makes both. The re-review of the edited files finds that a comment now names the wrong function, and that an empty list makes the new code fail. The empty list is a real bug, so it comes back as the chunk's next suggestion. The comment is left alone, and the final review doesn't bring it up.
