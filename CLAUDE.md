# CLAUDE.md

Epic Seven Secret Shop helper: a Windows app (PySide6 GUI) that reads the game with OCR and clicks through the shop. Development happens in WSL; the app only runs on Windows. [README.md](README.md) covers usage and [PLAN.md](PLAN.md) the design.

## Testing the app

Test the app only with a Windows build, running in Windows:

1. Build the exe from WSL:

   ```bash
   scripts/build-from-wsl.sh
   ```

   It copies the working tree to `%USERPROFILE%\e7shop-build`, builds there with `scripts/build.ps1`, and fails the build if the bundle's `--self-test` fails. Add `--release` for a release build.

   If the app is open from `dist`, the build doesn't fail: at the end it prints `WAITING` and waits up to 30 minutes for the app to close, then puts the new exe in place. Tell the user to close the app when you see `WAITING`, and don't start another build. Never close the app yourself: a run may be in progress.
2. Run `%USERPROFILE%\e7shop-build\dist\E7SecretShop.exe` in Windows. It asks for administrator rights (UAC) every time it starts, so the user has to approve it.

Don't test the app with the Python command line, in Windows or in WSL: no `python -m e7shop`, `run`, `inspect` or the GUI started from source. A change is only tested once it has worked in the built exe.

## Branches and pull requests

- Never commit to `main` directly. Do each change on a feature branch off `main`, named `feature/<feature>` for new behaviour or `bugfix/<feature>` for fixes, in kebab case (for example `feature/background-mode`).
- Push the branch and open a pull request into `main`.

## Releasing

Releases are GitHub releases tagged `vX.Y.Z`, with the release build of the exe and its checksum attached. Bump the minor version for new features and the patch version for bug fixes.

1. On a feature branch, set the new version in `pyproject.toml` and `src/e7shop/__init__.py`. Open a PR into `main` and merge it.
2. Switch to `main`, pull, and check that the working tree is clean: the build copies the working tree, untracked files included.
3. Make a release build. It must pass its self-test:

   ```bash
   scripts/build-from-wsl.sh --release
   ```

4. Next to the exe, write the checksum file. It holds `<sha256>  E7SecretShop.exe`, the format `sha256sum` writes:

   ```bash
   cd "$(wslpath "$(cmd.exe /c 'echo %USERPROFILE%' 2>/dev/null | tr -d '\r')")/e7shop-build/dist" && sha256sum E7SecretShop.exe > E7SecretShop.exe.sha256
   ```

5. Publish the release on `main`, with both files attached:

   ```bash
   gh release create vX.Y.Z --target main --title vX.Y.Z --notes-file notes.md E7SecretShop.exe E7SecretShop.exe.sha256
   ```

The release notes follow the earlier releases:
- what changed since the last release;
- **Running it**: how to start the exe, and what's new to try;
- **Notes**: it's a release build, so it writes no `debug` folder unless `save_debug` is `true`, plus any known limitations;
- **Checksum**: the exe's SHA-256, also in `E7SecretShop.exe.sha256`;
- the Tesseract line: "Bundles Tesseract OCR 5.4.0 (UB Mannheim build, Apache-2.0); some of its DLLs have their own licences, including LGPL (libiconv) and GPL (libjbig)."
