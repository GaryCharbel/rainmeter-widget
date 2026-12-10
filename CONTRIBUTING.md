# Contributing

Pull requests are welcome. `main` is protected: nobody pushes to it directly, and every change lands through a pull request approved by the maintainer.

1. Fork the repo and create a branch (`feat/...`, `fix/...`).
2. Make the change and test it in Rainmeter (screenshot in the PR, please).
3. The visualizer skin is generated: edit `tools/gen_visualizer.py`, then run
   `python tools/gen_visualizer.py Skins/MascotClock/Visualizer/Visualizer.ini`. CI fails if they drift apart.
4. Use [Conventional Commits](https://www.conventionalcommits.org/) (`feat(clock): ...`, `fix(now-playing): ...`).
5. Open the pull request against `main`. The `check` workflow must pass.
