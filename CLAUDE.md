# SyncBuck-80: working rules for Claude sessions

## Keep token use low

Every tool call re-sends the whole conversation, so cost grows with (number of calls) ×
(context size). Keep both small.

- **One deliverable per session.** When it is done, write a short hand-off note in
  `docs/handoff.md` (what changed, what is next, open questions) and stop. The next
  session starts from that note, not from a long history.
- **Never read large files whole.**
  - `docs/specification.html` is over 50k tokens: use Grep for the section you need, then
    Read with offset/limit.
  - `docs/calculations.html` is generated (~2 MB): never open it; read
    `docs/calculations.md` sections instead.
  - Datasheet PDFs: read only the pages you need (`pages: "5-6"`), or extract text once
    to the scratchpad and grep it. Record the page in `docs/parts-shortlist.md` so it
    is never looked up twice.
- **Don't regenerate outputs in a loop.** Run `build_report.py` / `make_notebook.py`
  once at the end of a task, not after every edit. Run tests with `-q` and show only
  failures.
- **No subagents, no browser screenshots, no web searches** unless the task cannot be
  done without them. Prefer the datasheet pages already cited in the repo.
- **Batch edits.** Make several related edits in one script or one Edit pass rather
  than one tool call each.
- **Don't re-verify what the tests already assert.** `pytest -q` is the check.
- **KiCad:** never read or hand-write `.kicad_sch` / `.kicad_pcb` files; change
  `hardware/kicad/gen/` and regenerate. Use kicad-cli output (ERC count, netlist test),
  not file contents, as the check. Render only the sheet being changed, and stop after
  ~4 sheets: write `docs/handoff.md` and continue in a fresh session.
- **Board questions go through `hardware/kicad/kq.py`**, never raw kicad-cli JSON or ad-hoc
  pcbnew scripts: `kq drc`, `kq erc`, `kq where U2 Q*`, `kq dist Q2:4 U2:LO`, `kq net LO`,
  `kq near X Y R`. Images: `kq render X1 Y1 X2 Y2` (crop of the area changed, ≤ 800 px),
  one per change; never a full-board render except the one at the end of a task. If kq
  can't answer something that comes up twice, add a subcommand instead of a one-off script.
- **Check the session folder.** Work only in this repo; if the session was started in
  another folder, use absolute paths here and touch nothing there.

## Recommend a model for every task

**Builder sessions:** end with what changed, what is open, and any question for me. Do
not write a prompt for the next session or recommend its model; the reviewer session
does that. Open items go in `docs/handoff.md`.

**Reviewer session:** whenever you hand me a prompt or name the next task, put one line
above it: **Model · Effort · Chat: new / continue <which chat>** and a few words of reason.

**Chat choice.** A new chat costs only what it reads, so prompts must make reading
unnecessary:
- *Continue* the same chat when the next task builds directly on the last one, in the
  same track and with the same model, and that chat is still short (under ~20 tool calls).
- *New chat* when switching track, model or topic, or when the old chat is long.

**Prompt format** (aim for ~15 lines; never "read the hand-off and the docs"):
1. **Goal:** one line, with the deliverable.
2. **Facts:** the 3–6 facts the task needs, written into the prompt (values, part
   numbers, file paths, the decision already made), so the session doesn't go looking.
3. **Read only:** at most 3 items, each `file §section` or `file:lines` or `pdf pages`.
   Nothing else unless a step fails.
4. **Do:** numbered steps.
5. **Done when:** the check (test, ERC/DRC count, grep), and the files to update.
6. **Don't:** files and areas out of scope.

**Hand-off files stay short.** `docs/handoff.md` and `firmware/HANDOFF.md` hold only the
latest entry plus a running "Open items" list (≤ ~40 lines). Move the previous entry to
`docs/archive/` (never read by default) when writing a new one.

- **Opus 5.5, high:** design decisions, new circuits, reviews (pcb-design-review gates),
  anything where an error reaches the board.
- **Sonnet 5.5, medium:** carrying out a clear spec: KiCad generator and tidying, doc
  edits, tests, calculations with known formulas, layout setup.
- **Haiku 5.5, low:** mechanical work: commit, cleanup, a lookup, renaming.

Pick the cheapest model that won't need a redo; a redo on a cheap model costs more than
doing it once on a better one.

## Project rules

- Commits: my identity from `git config --global` as author and committer. No Claude
  author, no Co-Authored-By trailer. Local only: no remote, no push.
- Never invent a part number or datasheet value; mark it UNVERIFIED.
- Missing datasheets, reference manuals or tools: get them yourself first (download the
  datasheet into `docs/datasheets/`, install the tool with winget). Ask me only if that
  truly fails (login wall, no public copy), and say exactly what to fetch.
- Every number comes from `calculations/syncbuck` (one `Design` parameter set). Change
  parameters there, not in documents.
- Decisions go in `docs/decisions.md`; spec changes only for verified errors, logged in
  its revision history.
- Clean up `__pycache__`, `.pytest_cache` and scratch files when a task ends; keep `.venv`.

## Commands

```powershell
.venv\Scripts\python -m pytest calculations/tests -q
.venv\Scripts\python calculations/build_report.py
.venv\Scripts\python calculations/make_notebook.py
.venv\Scripts\python hardware/kicad/kq.py --help
```
