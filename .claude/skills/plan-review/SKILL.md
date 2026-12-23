---
name: plan-review
description: Have a written plan reviewed and revised, first by Codex and then by a Claude agent, round after round until each is satisfied and no blocking or major finding is open; when Codex has no usage left, by the agent alone. Use when the owner asks to review a plan or design note, or to run the Codex and Claude review of one. Not for reviewing code changes.
argument-hint: <path to the plan> [codex | agent] [what to look at above all]
---

# Review a plan until its reviewers are satisfied

Two stages, in order: Codex, then a Claude agent. In each, a reviewer reads the plan against the code, you check what it
says and revise the plan, and it reads again. `codex` or `agent` in the arguments runs only that stage.

**When Codex has no usage left, go on without it.** The agent's stage is then the whole review (see *When Codex has no
usage left*).

**There is no limit on rounds.** A stage ends when its reviewer is satisfied and no blocking or major finding is open.
Never stop early, summarize the rest as "good enough" or ask whether to go on because many rounds have passed.
Minor findings don't hold a stage back, but take the good ones.

You write the plan. The reviewers only read. Never have an agent revise it.

## Before the first round

Read the plan, and its `-reviews.md` file if it has one. Look at `git status`: other sessions may have changes in this
checkout, so touch only the plan, its review record and its row in the notes' README. If the plan is being built on a
branch in another worktree, review the copy there.

## Stage 1: Codex

Run in the background, since a round can take many minutes, and wait for the notice that it ended:

```
.venv/dev-clean/Scripts/python.exe .claude/skills/plan-review/codex_review.py <plan>
```

It runs one read-only round and prints the verdict, the open findings and `SETTLED: yes` or `no`. The next call with
the same plan goes on in the same Codex session. `--status` shows where a review stands, for example after the
conversation was compacted. `--focus` passes on what the owner wants looked at. `--fresh` starts over with a new
reviewer; use it when the plan was rewritten or its earlier review is long past.

After each round:

1. **Check every finding in the code yourself** before you act on it. A reviewer can be wrong, and its suggestion can
   be wrong when its finding is right.
2. **Revise the plan** where the finding holds. Fix the rule where it is stated, then search the plan for every other
   place that says the same thing. Raise the draft number in its Status line.
3. **Record the round** in the review record (below).
4. **Write the replies** to a file in the scratchpad: one line for each finding by its id, saying what was changed and
   in which section, or why it was not taken, with the code that shows it. Add what else you changed.
5. Run the next round with `--replies <file>`.

**Look at what it checked.** The round lists the claims it checked in the code, and the cases it walked through the
plan's own rules. A quick "satisfied" that leaves out the rules the plan rests on, or walks only easy cases, is not a
review: run another round whose replies name the parts to trace.

The first round uses `max` effort and the later ones `high`. When a later one ends settled, run one more with
`--effort max` to confirm it, and go on with the loop if that one finds something blocking or major. A round at `max`
that settles the review needs no other to confirm it.

`NO REVIEW` means the round failed and wasn't counted. Read the reason. Run the same command again after a passing
fault. If the reason is that the account's usage limit was reached, go on as below.

### When Codex has no usage left

Skip what is left of the Codex stage, without asking and whenever the limit resets, and start the agent's stage. It
makes no difference whether the limit was reached in the first round or a later one. Say so to the owner in one line,
and go on.

- **What Codex had already found still counts.** Finish the replies and revisions to its last round, and record them. For
  any blocking or major finding it left open, say in the review record what was done about it, and ask the agent in its
  second round whether that settles it.
- **The review is done when the agent is satisfied** and no blocking or major finding is open, from either reviewer.
  There is no last Codex round, and nothing is owed later.
- **Say it was the agent alone,** in the review record, in the plan's Status line and in the report. Never write that
  Codex was satisfied when it wasn't.

If the owner asked for `codex` alone, there is no other stage to go on with: tell them when the limit resets, if the
message says so, and stop.

## Stage 2: a Claude agent

Start one `plan-reviewer` agent. If that type isn't available, use `general-purpose` and tell it to read and follow
`.claude/agents/plan-reviewer.md`. Give it the plan's path, that this is round 1, and the owner's focus if there is one.
Don't tell it what Codex concluded or what you think of the plan: it is there to read it afresh.

Handle its findings by the same steps. For the next round use SendMessage to the same agent, with the replies and the
sections that changed. If it can no longer be reached, start a new one and give it the plan and the review record.

## At the end: both on the same text

If the agent's stage changed a rule in the plan after Codex was satisfied, run one more Codex round with those changes
as its replies. If it finds something blocking or major, fix it, and send that change back to the agent too. You are
done when both are satisfied with the plan as it stands. Changes of wording alone need no further round.

Without Codex, or if its usage runs out here, the agent's verdict on the plan as it stands is enough.

## What goes to the owner

- **A design choice.** What the game or product should do, its scope, or anything an answered question already
  settled is the owner's. Don't choose it because a reviewer advises it. Add it to the plan's questions with your
  recommendation. In the RPG plans they are numbered Q-n: search `docs/rpg` on every branch for the highest number.
- **A finding neither side gives up.** When a reviewer keeps a blocking or major finding open after you have answered
  it twice with evidence, stop arguing. Put both sides to the owner in a few lines. That isn't an end to the review:
  go on with the other findings, and finish the round trip once the owner has decided.

Ask when the review can't go on without the answer. Otherwise gather the questions for the end.

## The review record

`<plan>-reviews.md` beside the plan. If it isn't there, make it and link it from the plan's Status line. Begin it as the
others do, and put the newest round last:

```
# Reviews of <the plan's title>

What each review of [plan](plan.md) found and what was done about it. The plan alone says what is to be built. Section
numbers are the plan's, as the draft that was read had them.

## Third draft, 2026-12-21

**Codex review, round 2 (2026-12-21).** Verdict: not satisfied, for one major point. It read the code and ran nothing.

| Review point | Fourth draft |
|---|---|
| R2-1, major. What it said | Taken: what the plan says now |
| R2-2, minor. What it said | **Not taken.** The reason |

Found while checking, beyond the review:

- What you found yourself.

What it didn't check.
```

A heading names the draft that was read, and the table says what the next one did. Don't rewrite the rounds before.

## The report

Tell the owner, briefly:

- the verdict of each reviewer, with the number of rounds and the final draft's number, and that Codex was skipped if it
  was;
- what changed in the plan that matters;
- the questions they have to decide, each with your recommendation;
- what was not taken, if it was blocking or major, and what no reviewer checked.

Update the plan's Status line and its row in the notes' README. Don't commit unless the owner asked for it.
