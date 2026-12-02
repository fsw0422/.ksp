# Sample chunk

One chunk from start to end, as the [guided review](../SKILL.md) shows it: the explanation, then a suggestion in a message of its own, then the final review. All of it is made up.

## The explanation

> ## Chunk 2 of 3: Lock after 5 failures
>
> **Worktree:** auth-service-AUTH-88-login-limit, linked to its folder · **Branch:** AUTH-88-login-limit · head `8d41e07`
>
> **Background**
>
> `auth-service` checks the email and the password when someone signs in to the web shop. Every sign-in, from the website and from the phone app, goes through one function, `login()`. Each user has one **account** record in the database. Chunk 1 gave it a new field, `failures`: how many wrong passwords came in a row.
>
> Two more terms for this chunk:
>
> - **Locked:** the account refuses every password for a while, even the right one.
> - **The limiter:** `auth/limiter.py`, the file that counts failures and locks accounts. It has two functions, and this chunk changes the first:
>   - `record_failure()` runs after a wrong password. At `limiter.py:18`, linked to the file: "def record_failure(account):"
>   - `reset()` runs after a right one. At `limiter.py:30`, linked to the file: "def reset(account):"
>
> **What changed**
>
> Before, the limiter only counted. A script could try passwords forever. Now the fifth wrong password in a row locks the account for 15 minutes.
>
> Ana forgets her password and tries 6 times, at 14:20:
>
> | Try | Before | Now |
> | --- | --- | --- |
> | 1 to 4, wrong | "Wrong password" | "Wrong password" |
> | 5, wrong | "Wrong password" | "Wrong password", and the account locks until 14:35 |
> | 6, right | Signed in | "Try again at 14:35" |
>
> `auth/limiter.py`, lines 18–23, at `8d41e07`:
>
> ```diff
>   18  def record_failure(account):
>   19      account.failures += 1
> + 20      if account.failures >= MAX_FAILURES:
> + 21          account.locked_until = now() + LOCK_TIME
> + 22          account.failures = 0
>   23      save(account)
> ```
>
> - Line 20 compares with `MAX_FAILURES`, which is 5. It's set at the top of the file, at `limiter.py:6`, linked to the file: "MAX_FAILURES = 5"
> - Line 21 writes the end of the lock into the account, so it survives a restart of the service.
> - Line 22 starts the count again. Without it, the first wrong password after the lock would lock the account at once.
>
> `tests/test_limiter.py`, line 31, the test that checks the limit. It fails 5 times and expects a lock, then 4 times and expects none:
>
> ```diff
> + 31      assert locked_after(failures=5) and not locked_after(failures=4)
> ```
>
> Other changed files: `auth/messages.py` has the new text "Try again at 14:35", because the old texts had no place for a time.
>
> **Why**
>
> AUTH-88's second criterion asks for it: "After 5 failed logins in a row, the account is locked for 15 minutes." In October, somebody tried 40,000 passwords on one account in a night, and nothing stopped them. The ticket's discussion rejected a captcha, because the phone app can't show one, and a lock without an end, because it would fill the support queue. Why 15 minutes and not 30, neither the ticket nor the commits say.
>
> **How it's used**
>
> `auth/login.py`, lines 31–36, at `8d41e07`:
>
> ```python
> 31  def login(account, password):
> 32      if account.locked_until and account.locked_until > now():
> 33          return locked_message(account)
> 34      if not check_password(account, password):
> 35          record_failure(account)
> 36          return WRONG_PASSWORD
> ```
>
> - Line 32 checks the lock before the password, so a locked account gets "Try again at 14:35", even with the right password.
> - Line 35 is the only call to `record_failure()`.
> - If saving in line 23 of the limiter fails, `login()` raises, the user sees "Something went wrong", and the count stays as it was.
>
> CI ran on `8d41e07` with 42 passing tests. The bug review ran on it too, and found one plausible issue.
>
> **1 suggestion follows.** Say `next` to go on, `line by line` for the other changed lines, or ask anything.

## A suggestion

> ### Suggestion 1 of 1: two logins at once
>
> **Worktree:** auth-service-AUTH-88-login-limit, linked to its folder · **Branch:** AUTH-88-login-limit · head `8d41e07`
>
> **Background**
>
> After a wrong password, the limiter adds 1 to the account's `failures` and saves the account. At 5, it locks the account. It does that in three steps: it reads the account, adds 1 in memory, and writes the whole account back.
>
> `auth/limiter.py`, lines 18–23, at `8d41e07`, at `limiter.py:19`, linked to the file:
>
> ```python
> 18  def record_failure(account):
> 19      account.failures += 1
> 20      if account.failures >= MAX_FAILURES:
>   …
> 23      save(account)
> ```
>
> **The problem**
>
> A script sends two wrong passwords at the same moment, when the account has 3 failures. Both requests read 3, both add 1, and both write 4. Five wrong passwords came, but the count says 4, so the account doesn't lock. A script that always sends 10 at once gets about 10 times the tries that the ticket allows. I read this, and I didn't run it.
>
> **What I'd change**
>
> ```diff
>   18  def record_failure(account):
> -     account.failures += 1
> +     account.failures = accounts.add_failure(account.id)
>   20      if account.failures >= MAX_FAILURES:
> ```
>
> `add_failure()` is new, in `auth/accounts.py`. It's one database statement, `UPDATE … SET failures = failures + 1 … RETURNING failures`, so the database adds the two requests one after the other. The first gets 4, and the second gets 5 and locks the account. A new test in `tests/test_limiter.py` sends two failures from two threads at 3, and expects 5 and a lock. It fails on today's code.
>
> **Why this way**
>
> It closes the gap completely, and `login()` doesn't change. It costs one more database call for each wrong password. A lock in the service's memory would be simpler, but the shop runs on three machines, and each would have its own.
>
> **My pick:** make the change. A script that guesses passwords can easily send two logins at once, and stopping that script is what the ticket is for.
>
> Make this change? Say `yes` or `no`, or ask anything.

## The final review

After the last chunk of the same review, on a branch that the user owns:

> ## Final review
>
> **What the change does now:** it limits failed logins, as AUTH-88 asks. Chunk 1 counts wrong passwords in a row, chunk 2 locks the account for 15 minutes after the fifth, and chunk 3 tells the user when they can try again.
>
> **Your decisions**
>
> | Chunk | Suggestion | Your answer | Made in |
> | --- | --- | --- | --- |
> | 2 | Two logins at once | Yes | `c02a771` |
> | 3 | Show the time in the user's time zone | No: the phone app does that | – |
>
> **What was really built:** one suggestion, and it differs from the diff you accepted. `add_failure()` also returns `locked_until`, because the test found that the second request could overwrite the lock of the first. Its diff follows, with a note for each line.
>
> **What's left:** one small note came from re-checking your edits:
>
> 1. `limiter.py:29` – the comment above `reset()` still says it runs after every login, not only a right one
>
> Say `1` to turn it into a suggestion, or `next` to skip it. Outside the change: the password reset doesn't clear `locked_until`. Nobody checked the phone app against the new message.
>
> **The checks:** 44 tests pass on `c02a771`. The re-review of the edited files ran on it too. CI ran only on `8d41e07`.

Then comes the question for the decision.
