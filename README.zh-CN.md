# testbite

**测试全绿。可要是代码写错了，它们会红吗？**

testbite 把你刚改过的代码一次改错一小处，再跑一遍测试，然后告诉你哪些错误没有任何测试发现。一条命令，不用配置，支持
Python、JavaScript、TypeScript 和 Go。

[English](README.md)

![三个测试全部通过，行覆盖率和分支覆盖率都是 100%。testbite 指出：就算把每公斤的价格从乘改成除，测试照样通过。](docs/assets/hero.svg)

图里的三个测试是 Claude Haiku 写的，每一行、每个分支都跑到了。但测试里的包裹最多只超重一公斤，所以就算把“乘以超重公斤数”写成“除以”，
也没有测试会失败。文件在 [examples/shipping](examples/shipping)。

## 快速上手

```bash
uvx testbite                    # 你改过的行，提交没提交都算
uvx testbite src/pricing.py     # 单个文件，用整套测试来检验
uvx testbite init --claude      # 让 Claude Code 自己检查自己写的测试
```

testbite 还没有上 PyPI。在那之前，先 `pip install git+https://github.com/HuaFlower2004/testbite`，再去掉命令里的 `uvx`；
或者把 `uvx testbite` 换成 `uvx --from git+https://github.com/HuaFlower2004/testbite testbite`。

运行 testbite 需要 Python 3.10 以上，并且项目现有的测试要能通过。它会自己找到测试框架和虚拟环境，不往项目里装任何东西；
所有改动都发生在临时副本里，你的文件只会被读取。

## 你会得到什么

**没有测试发现的改动。** 最说明问题的排在最前面，每条都附上 diff，以及跑到了这一行却照样通过的测试。

**一次能证明问题的调用**（Python）。testbite 会记录测试是怎么调用某个函数的，再用同样的参数和它们的变体去调用原版和改错的版本。
“shipping(4) 返回 9，改动后返回 6.0”是实际跑出来的结果，照着写成断言就行。这只是普通的搜索，背后没有大模型，也没有任何数据离开你的电脑。

**从来不会失败的测试。** 一个测试所调用的函数不管怎么改错，它都通过，testbite 就会点名；如果它连一句断言都没有，也会直说。

**只提交了测试也能查。** 一次提交如果只加了测试、没动代码，就没有“改过的行”可以改错。这时 testbite 会去改这些新测试调用的函数。

**完全没有测试跑到的代码。** 单独列出，因为这里先缺的是测试，然后才是断言。

| 命令 | 作用 |
| --- | --- |
| `testbite` | 改错与主分支不同的那些行 |
| `testbite src/pricing.py` | 改错一个文件或目录 |
| `testbite tests/test_pricing.py` | 看这些测试对它们调用的代码能发现多少问题 |
| `testbite --all --budget 5m` | 检查整个项目，信息量最大的改动先跑，到时间就停 |
| `testbite --tests` | 让每个测试都面对它跑得到的每处改动，给测试排名 |
| `testbite --agent` | 输出给编程智能体看的精简报告 |
| `testbite --json FILE --markdown FILE` | 写出给程序或 PR 用的结果 |
| `testbite --fail-under 80` | 分数低于这个值时以状态码 1 退出 |
| `testbite --cmd "make test"` | 用任意测试命令，按退出状态判断 |

## 给编程智能体用

`testbite init --claude` 会往项目里加一个 skill，教 Claude Code 怎么处理报告。再加上 `--hook`，每当 Claude 准备收工时，Stop hook
会先检查一遍改过的行。`--agents` 会在 `AGENTS.md` 里加一段说明，Codex、Cursor 等工具会读它。

上面那张图来自一次真实会话，下面是当时 hook 输出的一部分：

```text
S2 pricing.py:11 in shipping: the computed value is not checked [fdcf7a]
- cost += 2 * (int(extra) + (extra % 1 > 0))
+ cost += 2 / (int(extra) + (extra % 1 > 0))
passed anyway: test_pricing.py::test_shipping_base_and_extra_kg, test_pricing.py::test_express_doubles_cost
catch it: shipping(4) returns 9, with the change it returns 6.0.
```

Haiku 随后补上了 `assert shipping(4) == 9` 和 `assert shipping(5) == 11`。图里另一处没被发现的改动它没有动，并解释了为什么没有测试能抓住它，
这个判断是对的。同一个问题 hook 只提一次，不会把会话卡住。

PR 可以用 GitHub Action，它会维护同一条评论：

```yaml
on: pull_request
permissions:
  contents: read
  pull-requests: write
jobs:
  testbite:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          fetch-depth: 0
      # 在这里安装你的项目和测试依赖
      - uses: HuaFlower2004/testbite@main
        with:
          budget: 5m
```

## 工作原理

1. 从 git 拿到改过的行，把项目复制到临时目录，然后把测试跑两遍，第二遍倒着跑。这样就知道哪个测试跑到了哪一行，也知道这些测试靠不靠得住。
   测试时好时坏，或者本来就通不过，testbite 会拒绝往下走，因为那样得出的结论全是瞎猜。
2. 用 tree-sitter 解析代码，每次只改一小处：某个分支永远不走、`>` 变成 `>=`、少复制一份数据、忽略条件里的一部分。日志、提示文字、
   超时时间之类的地方不碰，这些地方就算测试没发现，也没人会去管。每种改动的例子见 [docs/mutations.md](docs/mutations.md)（英文）。
3. 每处改动只跑会执行到这一行的测试，四个一起跑，有一个失败就停。测试因此崩溃、卡死或者不停地吃内存，都算被发现。
   每次运行都有上限：改过的版本最多能用平时两倍的内存（至少给 2 GB），想自己定就用 `--memory 4G`。
4. Python 里没被发现的改动，会再去搜索一次能区分两个版本的调用。如果改过的条件在好几组输入下结果都不同，函数的返回值却始终一样，
   它会提示这处改动可能是等价的。

咬合分（bite score）就是：所有改动里，至少有一个测试发现了的占多少。

## 支持的语言

| 语言 | 测试框架 | 能判断到单个测试 | 用调用来证明 | 在哪个项目上试过 |
| --- | --- | --- | --- | --- |
| Python | pytest、unittest | 能 | 能 | [click](https://github.com/pallets/click) |
| JavaScript、TypeScript | Vitest、Jest、`node --test` | 能 | 不能 | [ufo](https://github.com/unjs/ufo) |
| Go | `go test` | 能 | 不能 | [cast](https://github.com/spf13/cast) |
| Rust | cargo | 不能 | 不能 | 实验性：改动规则有测试，运行部分没在真实项目上试过 |
| Java | Maven、Gradle | 不能 | 不能 | 实验性：改动规则有测试，运行部分没在真实项目上试过 |

unittest、Jest 和 `node --test` 目前只在 testbite 自带的小型测试项目上跑过。`--cmd` 对表里的语言都能用。

## 实测数据

全部在一台 Windows 11 笔记本上跑出来（16 核，16 GB 内存，当时还在忙别的任务）。脚本、每一条原始结果和需要注意的地方都在
[evidence](evidence)（英文）。

### 模型写的测试

让 Claude Haiku 5.5 和 Claude Sonnet 5.6 给 14 个小模块写测试。这些模块都来自已发布的 Python 包，模型一次写完，不能用任何工具。
下面是 14 个模块的平均值：

<!-- study -->

| 谁写的 | 怎么要求的 | 测试数 | 行覆盖率 | 咬合分 | 发现的改动 |
| --- | --- | --- | --- | --- | --- |
| Haiku | 只说“写一套测试” | 1360 | 99.9% | 91.1% | 819 / 920 |
| Haiku | 还说明“以后有人改出 bug，测试要能失败” | 1829 | 99.8% | 91.5% | 823 / 920 |
| Haiku | 把第一套测试改进一遍，不给报告 | 2405 | 99.9% | 93.5% | 846 / 920 |
| Haiku | 把第一套测试改进一遍，附上 testbite 的报告 | 1473 | 99.9% | 96.2% | 885 / 920 |
| Sonnet | 只说“写一套测试” | 1491 | 99.9% | 92.2% | 838 / 920 |
| Sonnet | 还说明“以后有人改出 bug，测试要能失败” | 2290 | 99.9% | 94.4% | 856 / 920 |
| Sonnet | 把第一套测试改进一遍，不给报告 | 2279 | 99.9% | 95.8% | 868 / 920 |
| Sonnet | 把第一套测试改进一遍，附上 testbite 的报告 | 1553 | 99.9% | 96.3% | 890 / 920 |

<!-- /study -->

- 对这种小而纯的函数，两个模型第一次就能写出不错的测试。最上面那张图不是常态。
- 行覆盖率看不出缺了什么。28 套初版测试里有 24 套每一行都跑到了，它们的咬合分却从 79% 到 100% 不等。
- 只说“再改进一下”而不说缺什么，得到的主要是更多的测试：Haiku 多写了 1045 个，只多发现 27 处改动；Sonnet 多写了 788 个，多发现 30 处。
  附上报告之后，Haiku 只多写 113 个就多发现 66 处，Sonnet 多写 62 个，多发现 52 处。

改进后的测试，用的还是报告里列过的那些改动来测量。所以这只说明模型看得懂报告、能照着改，不能说明更多。测试由 `evidence/study.py` 向模型索取并测量。

### 同一个文件，四个工具

pytimeparse 的 `timeparse.py`，配它作者自己写的测试，最多四个进程（`evidence/compare/compare.py`）：

<!-- comparison -->

| 工具 | 改动数 | 没被发现 | 其中调用者看得出来的 | 用时 |
| --- | --- | --- | --- | --- |
| testbite 0.1.0 | 73 | 16 | 5 | 57 秒 |
| mutmut 3.10.0 | 136 | 20 | 1 | 2 分 57 秒 |
| cosmic-ray 8.9.0 | 285 | 11 | 5 | 8 分 12 秒 |
| fermut 0.10.0 | 345 | 34 | 5 | 1 分 57 秒 |

<!-- /comparison -->

“调用者看得出来”的意思是：在 11,208 次对公开函数的调用里，至少有一次返回的结果和原来不同。这套测试里这样的漏洞一共八处，没有哪个工具找到超过五处。
每一处是什么、testbite 漏了哪些，见 [evidence](evidence/README.md#the-same-file-with-four-tools)（英文）。mutmut 和 fermut 在 Linux、macOS 上会
fork 已经启动好的进程，在那边应该比这里快。

### 真实项目里一个提交要跑多久

对最近三个改了源码、自己的测试也能通过的提交执行 `testbite --base HEAD~1 --workers 3`（`evidence/speed.py`）：

<!-- speed -->

| 项目 | 提交 | 测试数 | 项目自己跑一遍 | 改动数 | 没被发现 | testbite 用时 |
| --- | --- | --- | --- | --- | --- | --- |
| click (Python, pytest) | [7a81527](https://github.com/pallets/click/commit/7a81527) | 2625 | 17.2 秒 | 31 | 4 | 211 秒 |
| click (Python, pytest) | [1ef22c0](https://github.com/pallets/click/commit/1ef22c0) | 2585 | 20.2 秒 | 25 | 5 | 342 秒 |
| click (Python, pytest) | [0ba0f95](https://github.com/pallets/click/commit/0ba0f95) | 2585 | 16.7 秒 | 88 | 4 | 473 秒 |
| ufo (TypeScript, Vitest) | [3c4b43d](https://github.com/unjs/ufo/commit/3c4b43d) | 475 | 32.3 秒 | 5 | 1 | 26 秒 |
| ufo (TypeScript, Vitest) | [7959de5](https://github.com/unjs/ufo/commit/7959de5) | 472 | 6.1 秒 | 3 | 0 | 26 秒 |
| ufo (TypeScript, Vitest) | [4d024df](https://github.com/unjs/ufo/commit/4d024df) | 471 | 6.0 秒 | 2 | 0 | 20 秒 |
| cast (Go) | [6bbc2e0](https://github.com/spf13/cast/commit/6bbc2e0) | 31 | 16.0 秒 | 37 | 1 | 185 秒 |
| cast (Go) | [bced705](https://github.com/spf13/cast/commit/bced705) | 25 | 4.4 秒 | 4 | 0 | 109 秒 |
| cast (Go) | [fa4ea64](https://github.com/spf13/cast/commit/fa4ea64) | 25 | 5.8 秒 | 16 | 2 | 132 秒 |

<!-- /speed -->

## 什么时候该用别的工具

变异测试是个老想法，现成的好工具不少。下面这些情况选它们更合适：

| 工具 | 语言 | 什么时候比 testbite 合适 |
| --- | --- | --- |
| [StrykerJS](https://stryker-mutator.io) | JavaScript、TypeScript | 想要成熟的工具：改动种类更多，会对改动做类型检查，支持增量运行和 HTML 报告 |
| [mutmut](https://github.com/boxed/mutmut) | Python | 想交互式地把整个代码库的改动过一遍 |
| [cosmic-ray](https://github.com/sixty-north/cosmic-ray) | Python | 想要最全的改动种类，或者要把长时间的任务分到多台机器上 |
| [fermut](https://github.com/KovantAI/fermut) | Python | 想要缓存、历史分数和大量选项，或者想在 Linux、macOS 上靠 fork 进程提速 |
| [cargo-mutants](https://mutants.rs) | Rust | 写的是 Rust |
| [PIT](https://pitest.org) | Java | 写的是 Java |

testbite 针对的是“刚改完代码”的那一刻：新写的测试到底有没有用？所以它拿来就能跑，能跨语言，能判断到单个测试；与其生成更多改动，
它把力气花在给少数漏网之鱼找证据上。

## 局限

- **分数不是质量证书。** 它只说明这些小改动里有多少被测试发现了，看不出你漏做了功能，也看不出断言本身要求的就是错的值。不要追求 100%。
- **有些没被发现的改动本来就没有影响。** testbite 会避开它认识的几种情况，搜索给出依据时也会标出来，剩下的要你自己判断。
- **“用调用来证明”只适用于一部分函数**：Python 函数，测试传给它的参数能写成字面量（数字、文本、容器、dataclass、枚举、日期），而且没有副作用。
  凡是碰文件、进程或网络的函数，testbite 都不会去调用。在上面的实测里，181 处没被发现的改动中有 34 处找到了这样的调用。
- **它的速度取决于你的测试。** 如果改动的代码有几千个测试会跑到，就要花几分钟。`--budget` 可以限定时间，先给出信息量最大的结果。
- **测试共用外部资源时会互相干扰**，比如同一个数据库或固定端口，因为默认有四份副本同时在跑。这时请用 `--workers 1`。
- **只有 Windows 由系统内核来执行内存上限。** 在其他系统上，testbite 每秒统计两次进程占用的内存，超了就停掉，所以涨得特别快的进程可能会短暂超出。
- **崩溃一律算“被发现”，不管原因是什么。** 如果测试进程是被别的程序杀掉的，或者整台机器内存耗尽，testbite 分不清这和“改动让程序崩了”有什么区别。
  JSON 报告里这类改动标着 `"detail": "crash"`。
- **打印和写日志的内容从来不改**，所以对“检查 print 或日志输出”的测试，testbite 给不出结论。
- **不对 TypeScript 做类型检查。** 有些没被发现的改动其实过不了 `tsc`。
- **开发和实际使用都在 Windows 11 上。** 在 Linux 上只在虚拟机里（Debian 13）跑过它自己的测试，macOS 上什么都没跑过。CI 配置里三个系统都有，但写这份说明时还没有跑过。
- 现在是 0.1.0 版。碰到浪费你时间的结果，欢迎提 issue。

## 参与贡献

见 [CONTRIBUTING.md](CONTRIBUTING.md)（英文）。最有用的反馈是：一个小项目，加上那条让你觉得烦的结果。

## 许可证

[MIT](LICENSE)。实验用到的模块保留各自的许可证，见 [evidence/modules](evidence/modules)。
