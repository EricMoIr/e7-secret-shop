# CLAUDE.md

Epic Seven Secret Shop helper: a Windows app (PySide6 GUI) that reads the game with OCR and clicks through the shop. Development happens in WSL; the app only runs on Windows. [README.md](README.md) covers usage and [PLAN.md](PLAN.md) the design.

## Testing the app

Test the app only with a Windows build, running in Windows:

1. Build the exe from WSL:

   ```bash
   scripts/build-from-wsl.sh
   ```

   It copies the working tree to `%USERPROFILE%\e7shop-build`, builds there with `scripts/build.ps1`, and fails the build if the bundle's `--self-test` fails. Add `--release` for a release build.
2. Run `%USERPROFILE%\e7shop-build\dist\E7SecretShop.exe` in Windows. It asks for administrator rights (UAC) every time it starts, so the user has to approve it.

Don't test the app with the Python command line, in Windows or in WSL: no `python -m e7shop`, `run`, `inspect` or the GUI started from source. A change is only tested once it has worked in the built exe.

## Branches and pull requests

- Never commit to `main` directly. Do each change on a feature branch off `main`, named `feature/<feature>` for new behaviour or `bugfix/<feature>` for fixes, in kebab case (for example `feature/background-mode`).
- Push the branch and open a pull request into `main`.
