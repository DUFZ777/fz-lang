# Help build FZ

Thank you for trying FZ. We welcome developers who want to use the language in a small real program, challenge a rewrite, or contribute a library. A reproducible negative result is especially useful.

## Pick a first task

- **Write an example.** Adapt [receipts.fz](receipts.fz) to count duplicate sensor reports. Include input that begins with zero and an exact output transcript.
- **Test a different machine.** Run the suite on ARM64 or another compiler. Include versions, flags, the operating system, raw results and any failure. Keep credentials, hostnames and private traces out of reports.
- **Improve a diagnostic.** Make strict-mode messages include the user's binding name and source span. Supply both a rejected program and an accepted near miss.
- **Extend a module.** Add a small, total u64 operation to [fz_std.h](fz_std.h). Follow the FZ_API declaration format. Include boundary tests and update [STDLIB.md](STDLIB.md). Keep side effects out of expressions.
- **Test an optimization.** Include a proof of preconditions, a case where the optimization must stay off and a differential test against the literal loop. Try inputs for which it loses.

## Before opening a pull request

Fork the project, create a topic branch and run these commands from its root on Linux with Python 3.10+ and GCC.

```bash
python3 -m unittest -v
python3 fzc.py --list
python3 fzc.py --strict --check orbit.fz
```

The benchmarks additionally need G++. Full comparisons also require rustc and Zig. Follow [the measurement protocol](BENCHMARKS.md). Keep updated timings separate from the published baseline. Describe what changed and which tests you ran in your pull request. Please use synthetic inputs in public reports. Do not send access tokens or environment dumps.

Open a [GitHub issue](https://github.com/DUFZ777/fz-lang/issues) with the smallest program that shows the behavior, compiler command, input, expected result and actual result. English and Russian are both welcome.

The original concept and project are credited to DU. Preserve applicable attribution and license notices, and mark modified files when redistributing. Contributions are accepted under [Apache-2.0](LICENSE) in accordance with section 5.

## Для разработчиков

Попробуйте FZ на своей задаче и покажите результат. Особенно полезны короткие примеры, в которых ускоренный режим расходится с пошаговым или проигрывает ему. Для первой доработки подойдут подсчёт повторных событий, улучшение сообщений об ошибках и проверка на другой архитектуре. Пишите по-русски или по-английски.
