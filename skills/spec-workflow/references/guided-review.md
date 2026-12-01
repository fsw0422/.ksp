# Guided review

Spec Workflow runs the [guided-review](../../guided-review/SKILL.md) skill before every merge, as [Review and merge](../SKILL.md#review-and-merge) describes. Load that skill and follow it. This page says how Spec Workflow fills the skill's brief, and which rules it adds. Stories get no guided review before they're accepted: the user reads them on the [flow map](frontend.md#show-the-map), and decides there.

**Why a separate skill:** walking someone through a change works the same in any workflow, so it lives in one place. Spec Workflow only says what goes into the review, and what an approval does.

## Fill the brief

| Field | Spec Workflow fills it with |
| --- | --- |
| Comparison | For each repository, the base and head commits from the work record, verified in Git, and the change's worktree folder and branch. The scope: one repository, a coordinated merge, or the final release |
| Why | The commit where the stories, the contract, or the decision record were accepted, and the spec IDs the chunks implement, each with its description, such as `REC-012`. A code-only change needs no invented story: its why is the goal in the work record |
| Starting plan | The [chunk map planned before building](../SKILL.md#plan-the-chunks), from the work record |
| Checks | The [cleanup pass](code-cleanup.md), the [bug review](bug-review.md), the [test merges](git-operations.md#test-merge-with-open-branches), the tests, and the checks in [Before merging](writing-specs.md#before-merging), each with the heads it covered. That includes a recorded "no code cleanup" result, or a skip reason, where one applies |
| Extra rules | The stories, the domain mapping, the story guardrail, the squash message, and the change's mode, as described below |
| Edits | Allowed, in the change's worktree, once all of a chunk's suggestions are decided. Check them together as [Limit the reruns](bug-review.md#limit-the-reruns) describes: their tests, the cleanup check, and one re-review of the files they changed |
| Decision | "Approve for `<destination>`". The decision is one of: changes requested, paused, rejected, deferred, walkthrough complete, or merge approved for an exact destination, plus any explicit waiver |
| Record | The change's entry in the work record, as [The review record](#the-review-record) describes |

The cleanup pass, the bug review, and the test merges are Spec Workflow's own steps, run before the review starts. The review checks that they cover the current heads, and says so before the first chunk when one is missing or stale. It doesn't run them itself. Each bug review finding appears in its chunk: a confirmed bug in the explanation, with the commit that fixed it, and a plausible issue as a suggestion of its own.

## Spec Workflow's own rules

**Stories.** For a chunk that a user can see, start from its steps: their spec IDs and descriptions, and the flow sheet of the path that shows them. Then show the code on both sides of the contract: the screen and its client, and the route and its service.

**Domain mapping.** For a domain-related chunk, check the [domain mapping](../SKILL.md#map-domain-language-into-code). Show how the domain term maps to the real model, storage, and contract names, and how its relationships and rules are represented. Flag unexplained synonyms or missing links. Use a small table or model diagram when it helps.

**Story guardrail.** New behavior or shared terms that no story has follow [Where a change starts](../SKILL.md#where-a-change-starts): keep the existing code, pause dependent merges, and decide it first, where that section says: on the mock, in the contract, or with the user. Don't rewrite a story to justify the code.

**A repair.** For a change that repairs a [difference between the code and the stories](../SKILL.md#when-the-code-and-the-stories-disagree), include the difference, the accepted decision, and the change's [mode](../SKILL.md#choose-the-compatibility-mode). Explain the affected APIs, consumers, and data, and why old contracts or migrations are kept or removed. `--breaking` allows replacements within the accepted scope; unrelated feature decisions and merge approval still need their usual review.

**The squash message.** As the last part of the final review, show each repository's drafted [squash message](writing-specs.md#fold-the-messages-at-each-squash) as it will be committed, with its decision records, as Markdown with its diagrams drawn. The user approves it with the merge, because it's the only place where the reasons are kept. If the code changes after that, check that the message still says what the change does.

**Squashes.** The new commit IDs a squash creates don't count as a change when the content is verified unchanged, as [Merge across repositories](git-operations.md#merge-across-repositories) describes.

**The final commit's checks.** Before the final review, rerun what an edit during the review made stale: the tests, the cleanup check, and the [test merges](git-operations.md#test-merge-with-open-branches), on the final heads. The final review names each with its heads.

**The closing recap comes after the merge.** The final review belongs to the guided review, and it ends with the user's decision. What happened afterwards, such as the squashes and the rebases, is [Spec Workflow's closing recap](../SKILL.md#close-with-a-recap). Don't repeat the one in the other.

**One approval covers one thing.** Approving one repository doesn't approve the others, the parent branches, or the final release.

**After the decision,** continue with [Review and merge](../SKILL.md#review-and-merge), which checks merge readiness and does only the authorized action.

## The review record

Keep the skill's review record in the change's entry in the work record, with these additions:

| Record | Spec Workflow adds |
| --- | --- |
| Identity and scope | The mode, live or `--breaking`, and for a repair, the difference and the accepted decision |
| Commits | The commit where the stories, the contract, or the decision record were accepted, the cleanup, bug review, and test merge results, and where each drafted squash message is kept |
| Decision | The decision, as listed in [Fill the brief](#fill-the-brief), with its destination and the heads it covers |
