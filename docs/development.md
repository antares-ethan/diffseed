# Development and verification

From a clean checkout use Python 3.11 or 3.12, Node 24 and Chrome. The browser tooling is separate from the installed skill. Use a new output directory when repeating any demo or packaging command.

```sh
python -m unittest discover -s tests -v
python tools/package.py
npm ci --prefix tools --ignore-scripts --no-fund --no-audit
python skills/diffseed/scripts/diffseed.py demo --out artifacts/en
python skills/diffseed/scripts/diffseed.py demo --lang zh --out artifacts/zh
node tools/browser.mjs artifacts/en
node tools/browser.mjs artifacts/zh
```

The package script reads the version from the CLI and includes only an explicit list of runtime files and the license. It extracts the ZIP into a temporary folder, runs both demos from the extracted copy, then writes standalone reports and SHA-256 checksums to `dist/`. The installer tests exercise both host layouts and verify that an existing installation survives a repeat request.

The browser checks run offline with the system Chrome channel. They cover the width controls, both sides of the breakpoint, the original and reduced inputs, the copy fallback and five viewport widths. Run `node tools/record.mjs` to refresh both README GIFs from **only the built-in demos**. The recording uses a compact view of the actual report. It condenses the JSON whitespace so that the entire input fits in the frame.

## Reproduction fixtures

The [gallery example](../skills/diffseed/assets/old.mjs) exercises an inclusive integer breakpoint. The [pagination example](../examples/previous.py) checks full pages with a variety of page sizes. All inputs are synthetic. Keep the two sides of a comparison free from I/O and shared state. The generated regression test is expected to fail against the changed implementation. The test suite checks the observed output and reruns it against the baseline.

For a contribution, include a small, reviewed fixture that illustrates the behavior. Avoid uploading reports containing source data or code you cannot share.

## Release check

The manually triggered [release workflow](../.github/workflows/checks.yml) runs tests and packages on Linux, macOS and Windows. Linux also exercises the reports in a browser and checks the archive digests.

## GitHub Pages demo

The [Pages workflow](../.github/workflows/pages.yml) runs `python3 tools/build_pages.py --out artifacts/site` to build the bilingual live demo (`index.html`, `zh/index.html` and `.nojekyll`) directly from the DiffSeed CLI with no external dependencies, then deploys the generated directory through GitHub Pages.
