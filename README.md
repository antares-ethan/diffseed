# DiffSeed

[**Live interactive demo**](https://antares-ethan.github.io/diffseed/) · [简体中文](README.zh-CN.md) · [Offline HTML](https://github.com/antares-ethan/diffseed/releases/download/v0.1.0/diffseed-demo-en.html) · [Skill ZIP](https://github.com/antares-ethan/diffseed/releases/download/v0.1.0/diffseed-0.1.0.zip)

**Which input breaks the refactor?** Compare two local functions, shrink a reproducible difference and export a regression test.

The gallery still looks right at 767 px and 769 px. At **768 px** a two-column layout becomes a single column. DiffSeed narrows seven fields down to `{"width":768}` and gives you a test that passes on the baseline and fails on the rewrite.

[![The gallery breakpoint demo compares 767, 768 and 769 pixels and reduces the input to its width](docs/demo-en.gif)](https://antares-ethan.github.io/diffseed/)

[**Try the live interactive demo**](https://antares-ethan.github.io/diffseed/) in your browser (or [download the standalone HTML](https://github.com/antares-ethan/diffseed/releases/download/v0.1.0/diffseed-demo-en.html)). Click a neighboring width, drag the reduction slider to restore the original input, or copy the generated regression test. This example covers 19 inputs with one observed change.

## Use with an assistant

Your existing assistant reads the code, chooses realistic inputs and checks that a smaller counterexample still makes sense. The local runner collects the evidence. No extra inference key is required.

```sh
npx skills add antares-ethan/diffseed --skill diffseed
```

Choose Codex or Claude Code. Use Python 3.9+ for the runner. The built-in demo also uses Node.js. Node 24 is recommended for JavaScript and erasable TypeScript. The runner uses only the standard libraries in these runtimes. Your own functions must be able to resolve their dependencies.

Start a new session. For Claude Code, use `/diffseed`.

```text
$diffseed Run the built-in demo. Verify the generated test against both versions.

$diffseed Compare page_count in before.py and after.py. Try empty pages,
full pages and their neighbors. Keep both arguments valid. Leave the source alone.
```

**Run only trusted, side-effect-free code.** Importing a module executes top-level code and its dependencies with your local permissions. The child processes provide no sandbox. Use synthetic or sanitized examples. Reports, witnesses and tests can contain your inputs and outputs. Generated tests use an absolute module path when the output and code are on different Windows drives. Your assistant's usual data policies still apply.

## Run the CLI

```sh
git clone --depth 1 --branch v0.1.0 https://github.com/antares-ethan/diffseed.git
cd diffseed
python3 skills/diffseed/scripts/diffseed.py demo --out artifacts/first
```

Open `artifacts/first/index.html`. Verify the saved test from the repository root. The first command passes. The second intentionally fails with an observed value of 1 and an expected value of 2.

```sh
DIFFSEED_MODULE="$PWD/skills/diffseed/assets/old.mjs" node --test artifacts/first/regression.test.mjs
node --test artifacts/first/regression.test.mjs
```

### Try a Python function

```sh
python3 skills/diffseed/scripts/diffseed.py compare examples/previous.py examples/refactor.py \
  --fn page_count --cases examples/cases.json --sweep item_count=0:31 \
  --keep item_count --keep page_size --out artifacts/pages
```

This example covers 42 inputs. The candidate adds an extra page on seven of them. With one item and a page size of one, the baseline returns `{"pages":1}` and the candidate returns `{"pages":2}`. The first difference is at `$["pages"]`.

For your own code, provide an array of inputs in a JSON file. Each entry is **one argument** to a named function. Wrap multiple arguments in a plain object. Returns can be JSON values, promises or Python coroutines. Specify `--new-fn` if the name changed. Choose a new output directory for each run. [Full CLI reference](skills/diffseed/references/commands.md)

| Output | What to check |
| --- | --- |
| `index.html` and `report.json` | All observations, including unstable and unscored cases. |
| `witness.json` | A one-input JSON array that reproduces the first confirmed change, when found. |
| `regression.test.mjs` or `test_regression.py` | The small counterexample and baseline expectation, targeting the candidate. |

## What the result means

DiffSeed runs the same inputs in forward and reverse order in fresh processes. It compares canonical JSON and flags order-sensitive results. Baseline exceptions and unsupported returns are unscored. If the baseline returns a value and the candidate throws, that is an observed change.

The reducer tries field deletion, smaller collections, shorter strings and simpler numbers. It keeps both observed outputs stable and reruns the result in fresh processes. A smaller input can violate a business rule. Check it against the contract. `--keep` guards a field from deletion. `--budget 0` preserves the original input. A passing comparison covers only the inputs you tried. Confirm the intended behavior before adopting any generated expectation.

## Other ways to install

Extract the [versioned ZIP](https://github.com/antares-ethan/diffseed/releases/download/v0.1.0/diffseed-0.1.0.zip) into `~/.agents/skills/` or `~/.claude/skills/`. From a checkout run `python3 install.py codex`, `python3 install.py claude` or `python3 install.py both`. Add `--project` for the current project. The installer preserves existing copies. On Windows use `py` for Python and set `$env:DIFFSEED_MODULE` in PowerShell for the baseline check. Clear it before running the candidate.

[SHA-256 checksums](https://github.com/antares-ethan/diffseed/releases/download/v0.1.0/SHA256SUMS) · [Development and verification](docs/development.md) · [MIT license](LICENSE)
