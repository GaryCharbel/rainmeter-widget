# Contributing

Pull requests are welcome. `main` is protected: nobody pushes to it directly, and every change lands through a pull request approved by the maintainer.

1. Fork the repo and create a branch (`feat/...`, `fix/...`).
2. Make the change and test it in Rainmeter (screenshot in the PR, please).
3. `Visualizer.ini`, `NowPlaying.ini` and `Settings.ini` are generated: edit `tools/gen_*.py`, then regenerate
   (e.g. `python tools/gen_visualizer.py Skins/MascotClock/Visualizer/Visualizer.ini`). CI fails if they drift apart.
4. Use [Conventional Commits](https://www.conventionalcommits.org/) (`feat(clock): ...`, `fix(now-playing): ...`).
   They matter: release-please reads them to pick the next version (`fix` → patch, `feat` → minor, `feat!` → major)
   and to write the changelog, so write them for users.
5. Open the pull request against `main`. The `check` workflow must pass. It runs the tests, regenerates the skins,
   and builds and checks all three packages.

Releases are cut by merging the release-please pull request; see "Build & release" in the README.
