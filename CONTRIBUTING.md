# Contributing

The tables in the README files and `docs/catalog.json` are generated. Please do not edit them by hand.

- **Add a project from GitHub:** one line in `data/projects.txt`. The columns are explained at the top of the file. Old and archived projects are welcome.
- **Write a better description:** add the project to `clients` in `data/curated.json` with a short text in English and Russian. `fn` sets its features by hand, `alert` links to a published security report.
- **Closed-source clients** go to `closed`, **Telegram channels** to `channels` in the same file.
- **Plugins** are read from the public page of [exteraPluginsSup](https://t.me/s/exteraPluginsSup) and from PackIt. Publish your plugin there and it appears here within a day.
- **Automatic discovery:** every day the script looks for new clients on GitHub. It adds a project on its own if it has 20+ stars, is at least 30 days old, is not a GitHub fork, has source code and a licence, and its description says it is a Telegram client. Such entries are marked 🤖 until someone reviews them and adds them to `data/projects.txt`.
- **Report a fake:** add the repository and the reason to `blocked` in `data/curated.json`, or open an issue.

Features such as "ghost mode" are looked up in the project's description and README, so they show what the author says, not what we tested.

To rebuild everything, run `python scripts/build.py` (Python 3.10+, no packages needed) with a GitHub token in `GITHUB_TOKEN`. To run the tests: `python -m unittest discover tests`.

Spam and raid tools, session stealers, account farms and "free Premium" are not accepted.
