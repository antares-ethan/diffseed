# Running DiffSeed

Use Python 3.9+ and resolve `S` to the installed folder containing SKILL.md. No pip packages are needed. For JavaScript use Node 20+ and for native erasable TypeScript use Node 22.18+ or 24+. The host interpreter must resolve the module's own dependencies.

```sh
python3 "$S/scripts/diffseed.py" demo --lang zh --out demo-cases
python3 "$S/scripts/diffseed.py" compare old.mjs new.mjs --fn columns --cases inputs.json --sweep width=760:776 --lang zh --out proof
python3 "$S/scripts/diffseed.py" compare before.py after.py --fn normalize --new-fn clean --cases cases.json --out proof-py
```

Only use paths to trusted, reviewed modules. The script uses the native runtime, with the module's directory as its working directory, normal local permissions and a per-batch timeout. It does not sandbox imported code. Both scripts next to the CLI are required.

## Contract

Each entry of the JSON array supplies **one** JSON argument. Each function returns a JSON value, optionally through a Promise or coroutine. Wrap multiple arguments in a function taking an object. Use plain finite JSON values, unique object keys and safe integers. Direct JS exports, CommonJS properties, erasable TypeScript files and top-level Python functions work. Import style must match the project. Bundler-only aliases, TSX and framework environments need a project adapter.

```json
[{"width":760,"mode":"gallery"},{"width":1200},{"width":768,"mode":"list"}]
```

- `--sweep width=760:776` updates a top-level key on the first example through an inclusive integer range. `--sweep '$=0:15'` uses scalars. `--neighbors` adds ±1 for integer arguments and top-level integer fields. The helper deduplicates identical cases, with at most 256 distinct inputs.
- `--keep name` protects a top-level key from deletion. Repeat as needed. It can still shrink the field's value. Use `--budget 0` to disable shrinking, or choose 1–256 reduction attempts, default 96. Use `--timeout 5` for a 5-second per-batch timeout. New output directories only. Use `--lang zh` or `--lang en`.
- Each batch runs forward and in reverse order in fresh processes. Modules receive JSON inputs with sorted object keys. Values compare by canonical JSON with sorted object keys. Array order matters. An exception in the baseline, a non-JSON return or a large output is unscored. A thrown candidate exception against a valid baseline counts as a change. Exception messages are not retained. Order-sensitive results are unstable. Repetition cannot prove determinism.
- A bounded search tries removing fields, string chunks or array items and reducing numbers. A candidate must preserve **both** outputs (exception names for throws). A fresh single-case run checks the final witness. This local search can miss a smaller input.

## Recheck the generated test

With a witness the output includes `witness.json` (a one-input array) and a test targeting the candidate. You can run these commands from the output folder.

```sh
node --test regression.test.mjs
DIFFSEED_MODULE=/absolute/path/to/old.mjs node --test regression.test.mjs
python3 -B test_regression.py
DIFFSEED_MODULE=/absolute/path/to/old.py python3 -B test_regression.py
```

Use the pair for the candidate's language. The override requires a compatible runtime and the same function name as the candidate. If the baseline has another name or language, replay the witness through the original comparison. The generated test uses a path relative to the output directory where possible. Across Windows drives or shares it records the absolute local module path instead. Review the path before sharing, update it if moved or set `DIFFSEED_MODULE`. `report.json` and `index.html` hold all observations, including the original inputs and outputs. Avoid placing private fixtures in a public repository.
