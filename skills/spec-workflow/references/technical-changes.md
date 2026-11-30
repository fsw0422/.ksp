# Technical changes

Use this page for a change that no user can see, but that crosses features or is hard to reverse: a new module structure, a change to how data is stored, a data migration, or a move to other infrastructure. Such a change has no behavior rule to check against, so its target is decided first, in the decision record that its commit will carry, and the code follows that.

```mermaid
flowchart TD
    Ask[A change is asked for] --> Kind{Does anything change that a user can see?}
    Kind -->|Yes| Feature[The mock first: a story with spec IDs]
    Kind -->|No: technical| Big{Does it cross features, or is it hard to reverse?}
    Big -->|Yes| Decision[Decision record first, argued from service levels and measurements]
    Big -->|No| Code[Code-only change]
    Feature --> Build[Build, review, merge]
    Decision --> Build
    Code --> Build
```

A small technical change stays a code-only change, as [Where a change starts](../SKILL.md#where-a-change-starts) describes. A change that also alters what a user sees isn't technical: its story changes on the mock first.

## Words used here

| Word | Meaning | Example |
| --- | --- | --- |
| Technical change | A change to how the product is built or run, with the same behavior | Splitting the Classes table in two |
| Service level | A target for one operation: how fast and how reliably it must answer. It's part of the operation's contract | 300 ms at P95, and 99.5% of calls succeed |
| Access pattern | One way the code reads or writes a store. It's a method of the store's port | "List a learner's Classes, newest first" |
| Step | One part of a technical change that keeps behavior and merges alone | "Add the new table, and write to both" |

## Decide the target first

1. **Draft the decision record,** in the form that [Write a decision record](writing-specs.md#write-a-decision-record) describes: the choice, why, what it costs, and what was rejected. Add one part: how anyone will know that it worked.
2. **Update the contracts it changes** on the same branch. Don't change a story. If one would have to change, the change isn't technical.
3. **Let the user accept it** before code that depends on it: show them the record, and each contract it changes.
4. **Make the accepted record the message of the change's first commit,** with `git commit -F <file>`. That commit holds the changed contracts, or nothing: `--allow-empty` allows a commit with no file. It's the one empty commit this workflow makes, because it carries a message that no other commit could carry yet. Record it in the work record as the commit where the decision was accepted.
5. **Fold it into the squash message** when the change merges, as [Fold the messages at each squash](writing-specs.md#fold-the-messages-at-each-squash) describes. If building changed the decision, the squash says what holds now, and the user approves that.

> Example: "one module for each feature, and no module reads another one's tables" is an accepted record, in the change's first commit, before any file moves.

**Why:** without this step, the new structure first shows up in the merge review, when 200 files have already moved and saying no is expensive.

## Argue from numbers

A decision record for a technical change says what is wrong today and how anyone will know it's fixed. The contract gives it the targets, and the product's own measurements give it today's numbers.

### Service levels live in the contract

Each operation's contract says how fast and how reliably it must answer, beside its shape. In an OpenAPI file, that's an extension field on the operation, with the shared rules once at the top:

```yaml
x-service-levels:
  measured: at the API gateway, over 28 days
  failed-after: 2s        # a slower answer counts as failed
  default:
    latency: { p50: 200ms, p95: 500ms, p99: 2s }
    availability: 99.5%

paths:
  /classes/{id}/pause:
    post:
      operationId: pauseClass
      x-service-level:
        latency: { p50: 100ms, p95: 300ms, p99: 1s }
```

- **The contract owns the numbers.** Nothing else repeats them.
- **`failed-after` makes slow count as down.** An answer that takes longer counts as a failed call, so a server that answers every call in 5 seconds has an availability of 0%.
- **An operation without its own field has the default.**
- **A level is a target, and the product's own measurements prove it,** while a release goes out step by step. Each operation reports its time and its failures under its `operationId`. Write no load test and no speed test for a level, as [Backend](backend.md#how-fast-and-how-reliable) describes. A level that nothing measures isn't proven yet.
- **A contract in another format** carries the same fields in its own way, or in a small file beside it.

**Why in the contract:** a caller depends on an answer's speed as much as on its shape. Both are promises about the same operation, so they have one owner.

### A store's access patterns are its port

A store is designed from its access patterns: each way the code reads or writes it. In the [hexagonal structure](backend.md#the-structure), they are the methods of the store's secondary port, such as `findById` and `listByLearner` on `IClassRepository`. Read them there.

- **A storage change starts from that list.** A pattern that no service calls can go, and a new one is added to the port first.
- **Size, growth, and cost are measurements.** The record quotes the ones it argues from, such as "12 writes for each Class, and about 20 Classes for each learner in a month".
- **The same holds for a part that isn't a store,** such as a queue or a speech service: its port says how it's used.

**Why:** the port is the copy that runs, so it can't be out of date.

### Keep targets and measurements apart

A service level and a budget are decisions, so they're written down: the level in the contract, and the budget in the decision record that set it. A measurement is not: today's P95, last month's bill, and a provider's price list change without anyone deciding anything. Leave them where they're produced, such as the product's dashboard or the provider's console. A decision record quotes the one number it argues from, with its date and its source.

> Example: "On 2026-11-18, the dashboard showed `listClasses` at 900 ms at P95, over the last 28 days. Its contract asks for 300 ms."

## Cut it into steps

Plan a technical change as steps that each keep behavior and merge alone. Give each step its own change, and record what it depends on in the work record. Don't build one long branch.

- **Moving code:** move first, change second. A step that only moves files is quick to review, because nothing in them changed.
- **Changing stored data in a live product:** add the new shape, write to both, copy the old data, switch the readers, stop writing the old shape, then remove it. Some of these steps are a release apart.
- **Under `--breaking`:** replace the shape in one change, as [Choose the compatibility mode](../SKILL.md#choose-the-compatibility-mode) describes. That's only for a feature that isn't released yet.

> Example: splitting the Classes table is four changes: add the new table and write to both, copy the old items, read from the new table, remove the old one. Each one merges and runs before the next starts.

**Why:** a refactor conflicts with every open branch, and a long one conflicts with all of them for a long time. A step that merges within a day or two doesn't.

## Prove that behavior stayed the same

- **Before the first step,** run the tests that cover the affected behavior. Where important behavior isn't covered, add tests that pin down what the code does today, as [Preserve behavior](code-cleanup.md#preserve-behavior) describes.
- **After each step,** run them again. They must pass unchanged. A test that had to change is a sign that behavior changed.
- **Where a service level was the reason,** put its measurement from before the first step in the review. The number after the last step comes from the product's own measurements, once the change is released, so say that the review can't show it yet.

## Never without the user's OK

Merging a step is not running it. Running a migration on real data, deleting saved data, and changing deployed infrastructure each need the user's OK for that exact target, as [Choose the compatibility mode](../SKILL.md#choose-the-compatibility-mode) describes for saved data. Say what the step does, whether it can be undone, and how.

## Check before you merge a step

- **The decision record is accepted,** and the step does what it says.
- **The squash message carries the record,** folded to what holds now.
- **No behavior changed:** the tests from before the first step pass unchanged.
- **The contracts** match the code after this step.
- **Each number in the review** has its date and its source.
- **Nothing ran on real data** without the user's OK.
