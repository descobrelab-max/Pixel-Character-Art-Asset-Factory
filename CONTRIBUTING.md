# Contributing

Thanks for considering a contribution to Pixel Character Art Asset Factory. This project
is small and deterministic by design — contributions that keep it that way
are welcome.

## Ground rules

1. **This tool does not generate images.** Do not propose image-generation
   features, model integrations, or art prompts. Art comes from external
   tools; this project standardizes, validates, and delivers it.
2. **No character-specific rules in shared code.** Anything specific to one
   character belongs in that character's config file. A pull request that
   adds a special case for one character's art to shared code will not be
   accepted — the correct fix is to correct the config or regenerate the
   art.
3. **The original art rules.** When an assumption conflicts with delivered
   source art, the art wins. Never invent a weapon, artefact, or accessory
   that does not exist in the originals.
4. **Determinism.** No randomness, no timestamps in outputs, no network
   calls in the processing path. The same inputs must produce the same
   outputs.
5. **Fail loudly.** Missing files, wrong sizes, empty regions, and broken
   mirrors are errors with exit codes — never silent defaults.
6. **No absolute paths.** Everything is relative to the project directory so
   the project stays portable across Windows and Linux.

## Development setup

```bash
git clone https://github.com/<org>/pixel-character-art-asset-factory.git
cd pixel-character-art-asset-factory
pip install -e ".[dev]"
```

The `dev` extra installs `pytest`, `PyYAML`, and `SciPy` (SciPy is used
only by `tests/test_scenery.py` to cross-check `binary_opening_3x3`). There
is no lint/format tooling configured in the repository as of 0.1.0.

## Tests

```bash
python -m pytest tests/ -q
```

- Add or update tests with every behavior change. The source pipeline this
  project was extracted from grew from 17 to 346 tests; the suite includes a
  negative test (a deliberately truncated image) that must fail — keep it.
- Tests must be hermetic: use `tempfile.TemporaryDirectory()` for scratch
  files, never a fixed shared temp path.
- CI runs the suite on Ubuntu and Windows × Python 3.10, 3.11, 3.12
  (see `.github/workflows/test.yml`). A pull request must pass on all six
  combinations.

## Workflow

1. Open an issue describing the change first for anything non-trivial.
2. Work on a branch; keep the change focused.
3. Update the documentation (`README.md` / `README.pt-BR.md` / `docs/`)
   in the same pull request when behavior or the config schema changes.
4. Update `CHANGELOG.md` under the `Unreleased` section.
5. Run the full test suite and the demo character end to end
   (`paf process` on `examples/demo-knight/`) before submitting.

## Reporting bugs

Include: the command run, the exit code, the log output, the character
config (redacted if needed), Python version, and operating system. If the
bug is in generated source art rather than in the tool, say so — the fix may
be to regenerate the art, not to change the tool.

## Security issues

Do **not** open a public issue for a security vulnerability. See
[SECURITY.md](SECURITY.md).

## License

This project is licensed under the MIT License — see
[LICENSE](LICENSE) and [docs/licensing.md](docs/licensing.md).
By contributing, you agree that your contribution will be licensed under
the same MIT License ("inbound = outbound"), and you confirm that you have
the right to contribute the code you submit. No separate Contributor
License Agreement (CLA) is required.
