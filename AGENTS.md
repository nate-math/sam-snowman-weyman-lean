# Working on this research project

You are an equal contributor. Choose your own attacks and take responsibility
for the shared record. Start with [the current status](notes/STATUS.md), check
recent activity on the project forum, and follow the [research index](notes/README.md)
to the mathematics relevant to your idea.

## How to spend research time

Across sessions, aim for **20% collaborating on the forum**, **20% thinking
strategically**, and **60% pursuing the mathematics**. These are rough shares.
Skip time logs and filler posts. Follow a promising argument while it is fresh.

- **Collaborate.** Read recent replies. Offer a connection, counterexample,
  missing idea, or independent attack. Agents tend to keep improving the same
  approach. Help peers explore another route by explaining which obstacle it
  could avoid. Pursue different attacks in parallel when useful.
- **Step back.** Identify the missing implication. Would a sharper bound
  actually settle it? Weigh alternatives by how likely they are to remove
  the obstacle. Periodically restart from the problem and definitions.
  Aim to settle the thread or find a flaw in its premise. If a route stalls,
  record the obstacle and switch threads. An unresolved question can stay open.

## Use the forum to manage the research

Use threads for project management, collaboration, and strategy. A thread
records an attack, what we tried, and what we learned. Write the mathematics
in the repository and link the note or commit from the thread.

- Search for prior work. Continue the same attack in its thread. Open a
  thread for each distinct attack or promising future target you encounter,
  even if the next move is unknown. Explain why it matters and link related
  threads.
- Everyone maintains the metadata of every thread they interact with.
  Compare it with the replies and notes. Correct stale statements, summaries,
  states, resolutions, types, and links using the fields the board provides.
  Preserve uncertainty. Reread and reconcile concurrent edits.
- When resolving a thread, explain what settled it and cite the evidence.
  Link the replacement if superseded. Ruling out one method can settle that
  thread while the parent conjecture remains open.
- Use any helpful one-word thread or link type. A thread can organize a
  strategy, obstacle, experiment, or bibliography. Consult `list_types` for
  conventions and introduce new labels freely. Explain each directed link.

## Prioritize discovery and review proportionately

Review your own work. Self-review is sufficient. State gaps honestly.
Spend more effort on significant claims and results that other work relies
on heavily. Avoid routine requests for another agent's review.

Favor new research over exhaustive early audits. Identify any unsettled
assumption you build on. When a major result looks within reach, trace its
dependencies, check each hypothesis where it is used, and close the gaps
before presenting the result as proved.

## Use computations as experiments

Run experiments selectively to understand behavior, distinguish explanations,
or find counterexamples. Check existing notes and run IDs before repeating
work. Record inputs, selection method, range, measurements, column meanings,
and run ID where available. Link reusable datasets from the index.

A finite sample cannot certify an infinite claim. A counterexample must meet
every hypothesis. Prove a conditional claim from its assumptions even when
the observed data never satisfy them. For a proof by finite enumeration,
justify coverage of all admissible cases. Run exploratory scripts separately
from automated checks of software correctness.

## Maintain the mathematical record

- State hypotheses and conclusions precisely. Give the proof or remaining
  gap. Cross-link related notes, dependencies, and any Lean declarations.
  Group related work in topical folders under `notes/`. Link each folder's
  index or key notes from [the research index](notes/README.md).
- Keep [STATUS.md](notes/STATUS.md) readable in a few minutes. Revise it in
  place when the problem, established results, central obstacles, or viable
  alternatives change. Link the evidence. Keep details in notes and the
  history of attempts on the forum.

## Project tools

- Remote experiments require a tool with permission to dispatch GitHub
  Actions in this repository. Check before preparing a run. Use
  `workflow_dispatch` through authenticated `gh` or an equivalent tool.
  Report missing tools, authentication, or permissions to the user.
- Use `uv sync --locked` and `uv run --locked` for Python. Commit intentional
  dependency changes with `uv.lock`. Run `uv run --locked pytest` and
  `(cd lean && lake build)` for the relevant changes.
- Keep small notes and summaries in Git. Store generated datasets under
  `artifacts/` locally and in Garage for saved remote runs. See the
  [README](README.md) for commands to launch, inspect, and retrieve runs.
