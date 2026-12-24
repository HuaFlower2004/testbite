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

从源码安装：`pip install git+https://github.com/HuaFlower2004/testbite`。不想安装的话：
`uvx --from git+https://github.com/HuaFlower2004/testbite testbite`。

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
      - uses: actions/checkout@v4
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
   每次运行都有上限：改过的版本最多能用平时三倍的内存（至少给 2 GB），想自己定就用 `--memory 4G`。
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

`--cmd` 对以上语言都能用。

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
  凡是碰文件、进程或网络的函数，testbite 都不会去调用。
- **它的速度取决于你的测试。** 如果改动的代码有几千个测试会跑到，就要花几分钟。`--budget` 可以限定时间，先给出信息量最大的结果。
- **测试共用外部资源时会互相干扰**，比如同一个数据库或固定端口，因为默认有四份副本同时在跑。这时请用 `--workers 1`。
- **只有 Windows 由系统内核来执行内存上限。** 在其他系统上，testbite 每秒统计两次进程占用的内存，超了就停掉，所以涨得特别快的进程可能会短暂超出。
- **崩溃一律算“被发现”，不管原因是什么。** 如果测试进程是被别的程序杀掉的，或者整台机器内存耗尽，testbite 分不清这和“改动让程序崩了”有什么区别。
  JSON 报告里这类改动标着 `"detail": "crash"`。
- **打印和写日志的内容从来不改**，所以对“检查 print 或日志输出”的测试，testbite 给不出结论。
- **不对 TypeScript 做类型检查。** 有些没被发现的改动其实过不了 `tsc`。
- **目前只在 Windows 11 上跑过。** CI 配置里有 Linux 和 macOS，但写这份说明时还没有跑过。
- 现在是 0.1.0 版。碰到浪费你时间的结果，欢迎提 issue。

## 参与贡献

见 [CONTRIBUTING.md](CONTRIBUTING.md)（英文）。最有用的反馈是：一个小项目，加上那条让你觉得烦的结果。

## 许可证

[MIT](LICENSE)。实验用到的模块保留各自的许可证，见 [evidence/modules](evidence/modules)。
