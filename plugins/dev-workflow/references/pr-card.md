# PR Card

The PR card opens the PR body so a maintainer can decide in seconds, on GitHub,
in Linear, or wherever the PR body is read. It is plain markdown that the main
agent writes from the reviewer's rating (the Output section of
`../skills/merge-risk/references/merge-risk-reviewer.md`) plus a few facts it
fills in itself. The PR title is the card's title; do not copy it into the
card.

## Managed Region

The card sits between two markers at the very top of the body:

```markdown
<!-- pr-card:start head=<head SHA> base=<merge-base SHA> target=<base branch> -->
...card, then the Linear block...
<!-- pr-card:end -->
```

`head` and `base` are the full SHAs of the commit the card describes (the
assessed commit, or the commit the `merge-risk` skill's Freshness rule moved it
to) and its merge base; `target` is the PR's base branch. A card is stale when
one of them no longer matches the PR, or when its marker has no SHAs (a card
written before dev-workflow 0.17.0).

Everything after the end marker belongs to the repository's PR template or the
detailed description and is never rewritten by card updates. The region is
agent-managed: rewrite it whole on every update, and put human notes below
it. On a refresh, carry over from the old card the checklist as described in
To lower it, each drift item's Kept because reason while its Planned and
Now are unchanged, the Size table's First review row, and the Linear block's
`agent`; everything else comes from the new rating. When Freshness moves the
card forward without one, keep the rating, recheck Design changes, and recount
Size, Touches, the footer and the Linear `sha` for the new head. A changed file
outside the rating's areas gets its own area without a verdict, shown like a
minor one.
A body with more than one region is
invalid.

When opening a PR, put two `---` lines after the end marker and fold the detailed
description (template sections included) into
`<details><summary><b>Full description</b></summary>` … `</details>`, so the
card is what a reader sees first. Leave sections a bot rewrites between its own
markers, such as CodeRabbit's summary, after the fold.

## Card

The card uses only GitHub-flavoured markdown, a little HTML, and Mermaid, so it
also reads in Linear and in email. It leaves out what GitHub already shows,
such as the PR's total size and file count. Icons: ✅ `ok`, 👀 `watch`, ⚠️
`risk`. Pills are `<kbd>` elements; GitHub's pill style overrides bold around
one, so bold goes inside it. A `---` line, with a blank line before and after
it (without one GitHub turns the paragraph above into a heading), separates
four parts: header and
Why / What / How; visual and evidence; merge risk through the plan line;
Size, Design changes, Touches and footer. An empty part gets no line.

1. **Header**: the level as a four-dot meter in a pill, then the priority in
   a pill when the PR's linked Linear issue has one, named as Linear names it
   (`Urgent`, `High`, `Medium`, `Low`):

   ```markdown
   <kbd>●●○○ Typical risk</kbd> <kbd>High</kbd>
   ```

   Meters: `low` ●○○○ Low risk, `typical` ●●○○ Typical risk, `high` ●●●○
   High risk, `very_high` ●●●● Very high risk. Without a rating
   the first pill reads `Not rated`, Merge risk holds only the line that no
   rating was produced, and parts 6, 7 and 10 to 12 are left out.
2. **Why / What / How**: one paragraph each, led by a pill label and a blank
   line between them. Labels follow the PR's conventional-commit type: `fix` →
   Problem / Fix / How; `feat` → Need / Feature / How; any other type → Why /
   Change / How. The first two are one short sentence each; How may take two
   or three. Write for someone who has not read the code.

   ```markdown
   <kbd>Problem</kbd> &nbsp;Recovery replaced healthy queued work during long ingestions.

   <kbd>Fix</kbd> &nbsp;A request no worker has claimed is replaced only after the queue's timeout.

   <kbd>How</kbd> &nbsp;...
   ```

3. **Visual** (optional, at most two), each under a short `####` heading;
   add one only when it explains the change faster than the sentences.
   - Flow: a Mermaid `flowchart LR` fork of the steps before and after the
     change. The leading steps both paths share are drawn once, plain, with
     the last one as a `{{...}}` decision node; from it, a `before` edge runs
     through the rest of the old path in red and an `after` edge through the
     rest of the new path in green, with the step that is new in bold. The
     shared part stops before the shorter path's last step, so each branch keeps at least one step; paths that do
     not differ get no flow. Both paths hold at least one step: a process
     that is new or removed gets a single `"None"` step on its empty side.
     Without a shared step, draw the two paths as separate rows. Classes: plain `fill:#f6f8fa,stroke:#d1d9e0,color:#1f2328`,
     red `fill:#ffebe9,stroke:#cf222e,color:#82071e`, green
     `fill:#dafbe1,stroke:#1a7f37,color:#116329`. Quote every label.
   - Numbers: a `| | Before | After |` table with each After value bold.
   - Message: a `diff` code block, `- ` before and `+ ` after, under a heading
     that says where the message appears.
4. **Evidence** (optional): a quote, `> **Evidence** · <one sentence> [<link text> ↗](<url>)`.
   When a short count series (oldest first) shows the problem, add a Mermaid
   `xychart-beta` bar chart below it, titled with what it counts, one x-axis
   label per value, and the y-axis labels and ticks hidden. Quote labels that
   contain spaces.
5. **Merge risk** under `#### Merge risk`: one row per check in the rating's
   order, with its `short`; a row that is not `ok` is bold.

   ```markdown
   | | Check | In short |
   | :---: | :--- | :--- |
   | ✅ | Alignment | Inside the existing Mistral stack |
   | 👀 | **Verification** | **16 pages is a guess, not tried on real files** |
   ```

   Below it, `<details><summary>Full reasons</summary>` holds the same table
   with `| | Check | Why |` and each row's `line`, rows that are not `ok`
   first.
6. **To lower it**: under this bold label, show each `lower` step with its
   timing. Tick completed steps with brief evidence. Leave a step unchecked
   only when blocked and give the reason on the same line.

   ```markdown
   **To lower it**

   - [x] **Before merge:** Run the migration tests. — All 12 passed locally.
   - [ ] **Before merge:** Verify the preview. — Preview credentials unavailable.
   - [ ] **After merge:** Check production logs. — Requires the deployed release.
   ```

   On refresh, match steps by timing and task text, excluding evidence and
   blockers. Keep applicable steps and valid evidence even if a new rating
   drops them. Recheck results invalidated by the diff. Omit the list only
   when no steps remain.
7. **Riskier than planned**: when the rating has drift, a
   `| Riskier than planned | Planned | Now | Kept because |` table whose first
   cell is the item (the check's name, `Overall level`, or the area's name),
   a colon and its `what`, with icons for verdicts, level names for the
   level, `minor` or `–` for an area the baseline listed as minor or did not
   list. The last cell holds the implementer's one-line reason for keeping
   it, `lowered:` and how once that is done, or `open` while the drift is
   neither lowered nor explained. Without drift, one line:
   `<sub>Matches the planned risk profile.</sub>`, or
   `<sub>No plan baseline for this rating.</sub>` when it was rated without
   one.
8. **Size** under `#### Size`: added and removed lines per kind, as the
   `dev-review` skill's Size Ledger counts and assigns them, at this head and
   at the first review, with each kind's growth since then.

   ```markdown
   | | Source | Tests | Docs | Generated |
   | :--- | ---: | ---: | ---: | ---: |
   | Now | `+875 −40` | `+520 −12` | `+30 −5` | `+0 −0` |
   | First review | `+700 −40` | `+400 −12` | `+30 −5` | `+0 −0` |
   | Growth | **+25%** | **+30%** | 0% | – |
   ```

   Growth above about 20% is bold; a kind with no first-review lines shows
   `–`. Without a first-review record, leave out its two rows.
9. **Design changes**: write this section from the PR diff, even without a
   rating. Follow the writing rules below.

   ```markdown
   ## Design changes

   <!-- One line per real design change. If there are none, write: "None. Extends the existing <X> pattern." -->

   - **<type>:** <what changed, in one sentence>. <Why it matters, in one sentence>.
     Where: `path/to/file`
   ```

10. **Touches** under `#### Touches <sub>▰ = 100 lines</sub>`: one fold per
    area, in the reviewer's order.

    ```markdown
    <details><summary><code>▰▰▰▰▱▱▱▱▱▱</code> &nbsp;<kbd><b>apps/processing</b></kbd> &nbsp;👀</summary>

    <sub><code>+289 −65</code> lines in 7 files</sub>

    Recovery now replaces a never-claimed request only after the queue's timeout.

    <sub><code>file_recovery.py</code>, <code>results.py</code> +5 more</sub>

    </details>
    ```

    The writer counts lines with `git diff --numstat -z -M <base> <head>` (a
    renamed file counts under its new path, a binary file as 0 lines) and
    assigns every changed file to exactly one of the reviewer's areas. The bar
    has ten cells, one filled per started 100 added plus deleted lines (at
    least one, at most ten). An area with no changed lines (only binary files,
    pure renames or empty files) has an empty bar, and its fold says
    `<sub>No line changes in N files</sub>` in place of the count. A
    meaningful area's name is bold inside its pill and followed by its icon; a
    minor area has neither. The fold holds the line count, the area's `note`,
    and its file names (the last path segment, in code spans, at most five,
    then `+N more`).
11. **Footer**: `<sub>Overview as of <code>` + the first 7 characters of the
    start marker's `head` + `</code> · updated after every push</sub>`; leave it out
    without a rating.
12. The Linear block, only when the reviewer returned a valid rating.

Escape `|` as `\|` inside table cells, and `"` as `#quot;` inside Mermaid
labels. Every `<details>` fold has a blank line after `</summary>` and before
`</details>`, or GitHub shows its markdown as plain text.

## Writing Design Changes

Use only these types:

- new concept or mechanism
- new trust boundary or external input
- new or changed data model
- changed public contract (API, MCP, events)
- new dependency or service
- new background job or cron
- changed default behavior
- removed functionality

1. Read the diff. Ignore renames, moves, formatting, tests and generated files
   such as Drizzle snapshots.
2. Ask “Did I decide something someone else would need to agree with?”
   Only those decisions count.
3. If the PR only follows an existing pattern, write
   `None. Extends the existing <X> pattern.` Name the pattern in place of `<X>`.
4. Use plain English. Give each item one sentence for the change and one for
   why it matters. List at most five items. If there are more, say the PR is
   probably too big and group related decisions without dropping any.
5. Disclose even small changes to defaults or cron schedules.
6. Check the section against the diff. A bot will do the same and escalate
   missing items.

```markdown
## Design changes

- **new background job or cron:** A catch-up audit runs at :15, :30 and :45 every hour. It catches owners missed after pipeline switches at a small cost in DB load.
  Where: `vercel.json`, audit catch-up route
- **changed default behavior:** The health check no longer reports "unknown" while owners are overdue. Operators can now see the overdue status.
  Where: health check route
```

Bounded DB waits and a guard against duplicate cron runs are implementation
details in this example. Leave them out.

## Linear Block

Linear's review view reads a `linear:extension` comment from the PR and shows
the level as its risk badge with the five checks as lines under it, and the
agent as the PR's author on someone's behalf. Write it as one line after the
card:

```markdown
<!-- linear:extension {"version":1,"plugins":[{"plugin":"riskScore","sha":"<head>","level":2,"explanations":["Impact · watch: <short>"]},{"plugin":"onBehalfOf","agent":"claude"}]} -->
```

- `sha`: the start marker's full `head`.
- `level`: `low` 1, `typical` 2, `high` 3, `very_high` 4.
- `explanations`: one per check in the rating's order, as
  `<Check> · <verdict>: <short>` with the check named as in the card's Merge
  risk table, cut at a word to 200 characters. No `areas`: Linear's badge shows the highest area level in
  place of `level`, so per-check levels would contradict the card. Linear
  drops the whole score when the entry carries a field it does not know.
- `onBehalfOf`: only when an agent wrote the change. `agent` is `claude` or
  `codex`, the host that wrote it, which is not always the host refreshing the
  card; leave the plugin out when the author is unknown. Leave out `model`.
- Escape every `>` inside the JSON as `\u003e`, so no string can end the
  comment early. Linear's format:
  <https://linear.app/docs/diffs#risk-score>.

## Chat Card

A compact review card the agent shows in its own chat reply, so the user can
judge a PR without opening it. Show it after opening a PR, after rewriting its
card, and when reporting a PR's state; build it from the PR card and live PR
state.

It is a slimmed PR card in a quote, with no HTML, since chat renderers drop
it. Put `> ` before every line, an empty `>` line between paragraphs, and a
`---` line between the four parts. Leave out a part you do not have.

````markdown
> `●●○○ Typical risk` · `+359 −193` · [GitHub](<PR URL>) · [Linear](<Linear review URL>) · **plugins#44**
>
> ---
>
> `feat(dev-workflow)` **Add chat review cards**
>
> <the card's second sentence>
>
> ---
>
> *Touches* **`references`** **`skills/babysit-pr`** `README`
>
> ---
>
> *Review flow*
>
> ```mermaid
> <the PR card's flow, unchanged>
> ```
````

- Header: the meter and level name (`Not rated` without a rating, and
  `· stale` after it when the PR card is stale), the PR's
  added and deleted lines, the GitHub link, the Linear review link when known,
  the linked issue's key and priority when there is one, and the bold
  `ref`.
- Title: the conventional-commit prefix in a code span, then the rest bold;
  below it, the card's second sentence (Fix, Feature or Change).
- Touches: the card's areas in its order, bold when the PR card shows them
  bold.
- Visuals: each of the card's visuals as the PR card writes it, Mermaid
  included, under its heading in italics; Evidence as one line with its link.
  No checks, To lower it steps, folds or footer.

Several PRs get one table, riskiest first, and no visuals; Risk follows the
header's rule:

```markdown
| PR | Title | Lines | Linear | Risk |
| :--- | :--- | ---: | :--- | :--- |
| [plugins#44](<PR URL>) | `feat(dev-workflow)` Add chat review cards | +359 −193 | [Linear](<Linear review URL>) | `●●○○ Typical` |
```
