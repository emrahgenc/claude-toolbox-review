# Working on Toolbox Review

This is a **community plugin**. It has to work the same for anyone who installs it, whatever skills, agents and plugins
they have. That comes before every other consideration here.

- **Nobody's own toolbox in the repository.** No skill, agent or plugin names, transcripts, ledger numbers, company,
  ticket or repository names, or home paths of a contributor: not in code, defaults, tests, docs, examples or commit
  messages. Examples are synthetic (`demo-skill`, `example.com`).
- **Nobody's own toolbox in the design.** The plugin discovers what is installed and the person who installed it
  chooses. No feature, default or pilot is built around particular skills.
- **Try it on your own setup, keep the output out.** Running the scripts on your real `~/.claude` is a good smoke test;
  what they print stays on your machine.
- Repository text is English. Scripts stay Python 3.9 compatible, standard library only, and run with `python3 -I`.

Before a commit: `python3 -m unittest discover -s tests`. `tests/test_community.py` fails when a home path, a private
e-mail address or a distinctive name from your own setup appears in the repository.
