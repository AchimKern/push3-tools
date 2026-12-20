# push3-tools

Tooling for developing on a Push 3 standalone from a computer. Read `README.md` (what is where) and
`docs/notes.md` (what was found about the Push's web service and live13cli on the Push, with dates).

- Our own tools: Python, standard library only, one job per module in `push3_tools/`, reached through `push3.py`.
  Tests in `tests/` with a fake Push; run them before committing.
- `live13cli/` is the owner's fork of cardamien's live13cli (submodule; `upstream` = cardamien). Only changes that
  would make sense upstream go there, with their own tests.
- No project code here. Never put a key or token into the repo: keys live in the user's settings folder.
- New findings about the Push go into `docs/notes.md` with the Push software version and the date.
