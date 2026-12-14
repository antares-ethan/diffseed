# DiffSeed

[**在线交互演示**](https://antares-ethan.github.io/diffseed/zh/) · [English Demo](https://antares-ethan.github.io/diffseed/) · [English](README.md) · [离线 HTML](https://github.com/antares-ethan/diffseed/releases/download/v0.1.0/diffseed-demo-zh.html) · [Skill 安装包](https://github.com/antares-ethan/diffseed/releases/download/v0.1.0/diffseed-0.1.0.zip)

**哪一个输入能让重构前后的代码表现不同？** DiffSeed 用同一批输入跑两个版本，找出可复现的差异，再精简输入，生成回归测试。

画廊宽度为 767 和 769 像素时，两版都正常。恰好在 **768 像素**，原来的两列变成了一列。DiffSeed 从七个字段里保留了 `{"width":768}`，并生成了一个在旧版通过、新版失败的测试。

[![在 767、768、769 三个宽度间切换，回看复现输入从七个字段缩减到一个字段的过程](docs/demo-zh.gif)](https://antares-ethan.github.io/diffseed/zh/)

直接在浏览器打开[**在线交互演示**](https://antares-ethan.github.io/diffseed/zh/)（[English](https://antares-ethan.github.io/diffseed/)，或下载[离线 HTML](https://github.com/antares-ethan/diffseed/releases/download/v0.1.0/diffseed-demo-zh.html)）。点击相邻宽度、把滑块拖回原始输入，或复制生成的回归测试。示例检查了 19 组输入，发现 1 组行为差异。

## 在编程助手里使用

已有的 AI 负责阅读代码、选择合理输入、检查业务条件，本地脚本负责对照和复测。无需额外模型 API。

```sh
npx skills add antares-ethan/diffseed --skill diffseed
```

按提示选择 Codex 或 Claude Code。运行器需要 Python 3.9 及以上版本，内置演示还需 Node.js。对比 JavaScript 和可直接擦除类型标注的 TypeScript 时推荐 Node.js 24。运行器本身只用标准库，业务模块仍需在本机能正常导入。

新开对话试用。Claude Code 中使用 `/diffseed`。

```text
$diffseed 跑内置演示，验证生成的测试在旧版和新版上的结果。

$diffseed 比较 before.py 和 after.py 的 page_count 函数。
覆盖空集合、刚好满页和满页前后的输入，保留必填参数，先不要改源码。
```

**只运行可信、没有外部副作用的本地代码。** 导入模块会执行顶层代码及依赖，子进程拥有普通本机权限。请使用合成或脱敏输入。报告、反例与测试可能含有业务数据，宿主助手也会按自己的策略处理输入。Windows 下若输出目录和源码位于不同盘，生成的测试会记录本机模块的绝对路径，分享前请检查。

## 单独运行

```sh
git clone --depth 1 --branch v0.1.0 https://github.com/antares-ethan/diffseed.git
cd diffseed
python3 skills/diffseed/scripts/diffseed.py demo --lang zh --out artifacts/first
```

打开 `artifacts/first/index.html`。以下两条命令分别验证旧版和新版。第一条应通过，第二条应因实际值 1 与期望值 2 不同而失败。

```sh
DIFFSEED_MODULE="$PWD/skills/diffseed/assets/old.mjs" node --test artifacts/first/regression.test.mjs
node --test artifacts/first/regression.test.mjs
```

### 试试 Python 分页示例

```sh
python3 skills/diffseed/scripts/diffseed.py compare examples/previous.py examples/refactor.py \
  --fn page_count --cases examples/cases.json --sweep item_count=0:31 \
  --keep item_count --keep page_size --lang zh --out artifacts/pages
```

42 组输入中，7 组出现差异。恰好满页时新版多算一页。例如一条数据且每页容量为一时，旧版返回 `{"pages":1}`，新版返回 `{"pages":2}`，第一个差异位于 `$["pages"]`。

换成自己的代码时，准备一个 JSON 数组，每个元素作为**一个参数**传给指定函数。多参数可先包装为一个对象。支持 JSON 返回值、Promise 和 Python 协程。若函数改了名，可用 `--new-fn` 指定新名称。每次运行都选新的输出目录。详见[命令说明](skills/diffseed/references/commands.md)。

| 输出 | 内容 |
| --- | --- |
| `index.html` 和 `report.json` | 全部结果，包括不稳定和未评定的样例 |
| `witness.json` | 找到差异时，保存含一个复现输入的数组 |
| `regression.test.mjs` 或 `test_regression.py` | 对新版运行的回归测试，以旧版结果为期望值 |

## 如何判断结果

脚本用新进程按正序和逆序运行同一批输入。旧版抛错或返回值不符合 JSON 约定时，该例单独列为未评定。旧版正常返回、新版抛错会计入差异。

精简时尝试删除字段、缩短字符串或数组、简化数字，并在新进程中确认两边的结果都能复现。请核对精简后的参数是否仍符合业务条件。用 `--keep` 保护必填字段，或用 `--budget 0` 保留原输入。结果仅覆盖测过的输入。采用回归测试前，先确认需求确实要保留旧行为。

## 其他安装方式

可将 [ZIP](https://github.com/antares-ethan/diffseed/releases/download/v0.1.0/diffseed-0.1.0.zip) 中的 `diffseed` 文件夹放入 `~/.agents/skills/` 或 `~/.claude/skills/`。从仓库运行 `python3 install.py codex` 可安装到用户目录，也可选 `claude` 或 `both`，加 `--project` 安装到当前项目。安装器保留已有副本。在 Windows 上可使用 `py`，在 PowerShell 中用 `$env:DIFFSEED_MODULE` 指向旧版，测试新版前记得清除该变量。

[校验值](https://github.com/antares-ethan/diffseed/releases/download/v0.1.0/SHA256SUMS) · [开发与验证](docs/development.md) · [MIT 许可](LICENSE)
