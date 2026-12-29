# Contributing

Read the [community guidelines](CODE_OF_CONDUCT.md). For help, see
[Support](SUPPORT.md). Please [report security issues privately](SECURITY.md).
For new artwork and recordings, see [asset credits](assets/README.md).

Start in the source folder containing `pyproject.toml`. Use Python 3.12+
and check the [system dependencies](docs/dependencies.md) for fonts and
rendering libraries. Installing the development dependencies may need a
network connection. The checks below work without a running player or API key.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
python main.py --languages-demo --check
python -m pytest
ruff check .
python -m mypy .
python benchmark.py --frames 200
```

## Cross-distribution checks

Run `python -m pytest tests/test_setup.py tests/test_install.py tests/test_desktop.py`
for installer changes. Tests use temporary layouts and mocked desktop commands.
The Linux installation workflow runs the system Python on Arch, Fedora and Ubuntu
containers. It checks a standalone installation, font coverage, both snippet formats
and removal. Keep the package lists in the workflow, the installer and
`docs/dependencies.md` in sync. A headless container cannot validate a live Wayland
session. Use a disposable desktop profile for compositor checks. Record the dots
revision, compositor version, layout, install flags and rollback result.

## Your first change

Start with a focused test. For example, run `python -m pytest tests/test_lrc.py`
when changing the timestamp parser in `lyrics/lrc.py`. Add a regression test
that demonstrates the bug, fix it and run the full checks above. Add new
public files, including tests, to `release-files.txt`.

Use synthetic provider payloads and mock playerctl for repeatable tests.
Run `python -m pytest tests/test_privacy.py` when changing a provider, cover
fetch, cache path or menu setting. Exercise automatic and manual lookups,
cancellation, offline mode and config reloads. Keep cleanup tests inside
a temporary home and use fake cache entries.
Try `isai --widget --tamil-demo` in Kitty for a silent preview.
Keep personal logs, cached media, keys and song excerpts out of commits.
When reporting a bug, include the command, expected result, actual result
and a minimal synthetic example. Review [what the app stores](docs/guide.md#privacy-and-storage)
before attaching diagnostics.

## Display changes

For display changes, test a narrow and a wide window, pause, seek, skip a
track, cycle themes, and quit. Confirm that the shell cursor and input return
to normal. Include terminal and Python versions in bug reports.

For isolated visual tests, activate the project environment and install
Kitty, Xvfb, xauth, xdotool and maim. Run the following with a new output
directory. The script launches silent demos inside a virtual X display and
stores the screenshots outside the source tree.

```sh
bash tests/preview-headless.sh "$(mktemp -d)/captures"
```

Review the samples for clipped vowel signs, missing glyphs, word colors,
narrow-window wrapping and menu alignment. Use `isai --check`
to diagnose missing fonts. The demo uses synthetic greetings.

## Gallery and backdrop changes

Run `python -m pytest tests/test_gallery.py` for keyboard and mouse navigation,
favorites, multiple shaped captions on a row, and the background clock.
Check the narrow and wide previews with

```sh
PREVIEW_GALLERY_ONLY=1 bash tests/preview-headless.sh "$(mktemp -d)/gallery"
```

Confirm the preview colors and wrapping in each column. Check motion with
the silent demo, then pause and compare the backgrounds. Keep generated
images independent of album downloads.

## Palette changes

Run `python -m pytest tests/test_palette.py`. Check that a draft can be
canceled, imported names cannot replace existing themes, and exported
colors, timings and bar styles survive a round trip. To capture just the
Tamil editor, hex entry, narrow window and saved result, run

```sh
PREVIEW_PALETTE_ONLY=1 bash tests/preview-headless.sh "$(mktemp -d)/palette"
```

Use [Lagoon](examples/lagoon.yaml) as a starting point for a shared palette.
Keep personal paths, lyrics, album covers and player metadata out of themes.

## Translating the interface

Use `config/tamil_ui.py` as a catalog example. Register each language code,
native name and catalog in `config/interface.py`. Keep the English keys,
keyboard shortcuts and named format fields intact. Missing messages fall
back to English. Translate static interface strings before formatting them.
Leave user text, song metadata, lyric content and theme names untouched.
Use `Frame.put_ui` for controls so their shaping stays independent of lyric
direction and font choices.

Run `python -m pytest tests/test_interface.py`. To inspect setup, the picker,
narrow settings, playback, shortcuts, palette, gallery and matches in an
isolated Xvfb session, choose a new output directory and run

```sh
PREVIEW_UI_ONLY=1 bash tests/preview-headless.sh build/interface-preview
```

## Adding a language preset

First try a UTF-8 sample with `isai --demo --lrc sample.lrc`
in Kitty. Pango can shape a script without a preset. For a named setting,
add the display name, language tag, font hint, greeting and script pattern
in `config/languages.py`. Reuse shared script patterns when appropriate.
Add a matching timed greeting in `services/languages.lrc` in registry order,
before the two mixed examples. Update both YAML examples, README and the
CI font packages if needed. Keep automatic script guesses conservative.

Run `python -m pytest tests/test_multilingual.py`. Check the preview with
a native reader when possible. Glyph coverage alone cannot verify spelling,
natural word breaks or culturally appropriate typefaces.

## Build a release locally

After the tests pass, review `release-files.txt`. It lists every public
input, including this guide and the build script. Add new public files by
relative path. Leave out private notes, real lyrics, logs, credentials,
generated desktop files, caches and development environments.

```sh
python release.py
(cd dist && sha256sum -c SHA256SUMS)
```

The script stages the listed files in a clean directory, builds a wheel
with uv or pip, checks the CLI version and dependency declarations, and
writes the wheel, `isai-source.zip` and `SHA256SUMS` to `dist/`.
It replaces matching outputs and keeps older wheels. It never publishes.
Distribute only the two listed artifacts and the checksums. The rest of
`dist/` may contain local files.

Extract the ZIP in a new directory and rerun tests from that tree. Check
a clean install and removal with a temporary `--prefix`. For the optional
desktop path use disposable configurations, a private home and no live
session. Verify failure rollback, symlink targets and preservation of
manual edits. Keep prior releases available for rollback.

Review the bundled assets before publication. The wheel includes the
AI-generated cover (`services/after-hours.png`) and synthetic timed examples
(`services/*.lrc`). The source ZIP also includes the demo screenshots in
`docs/screenshots/` and mock provider responses in `tests/fixtures/`.
Record the origin and redistribution permissions for additions. Check the
images for personal information and review asset licenses, provider terms, privacy and
accessibility. Test on a second Linux desktop. The included installation
tests use mock desktop tools and cannot certify a particular compositor.
