#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
用 Python 驱动红黑树做测试。

测试逻辑全部在 Python 里，C++ 这边只生成一个很小的命令行驱动程序，
由 Python 批量发送 insert / remove / contains / validate 等命令并核对结果。
这样就不用在 C++ 里反复写测试函数。

要求被测项目的 RbTree 提供：
    insert(int), remove(int), contains(int)
    size(), validate()
    copy constructor 和 copy assignment operator

用法（脚本放在项目目录时）：
    py 测试红黑树.py
    python 测试红黑树.py
    python 测试红黑树.py --project D:\better_red_black_tree-master
    python 测试红黑树.py --seed 12345 --keep

Windows 上如果运行 python 没有任何输出，可能是命中了 Windows 应用商店的
python 占位程序，改用 py 或真实的 python.exe 路径即可。
"""

from __future__ import annotations

import argparse
import os
import random
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

DRIVER_SOURCE = r'''
#include "Tree.h"
#include <iostream>
#include <memory>
#include <string>

using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    RbTree tree;
    unique_ptr<RbTree> other;
    string cmd;

    while (cin >> cmd) {
        if (cmd == "insert") {
            int x;
            cin >> x;
            tree.insert(x);
            cout << "OK\n";
        } else if (cmd == "remove") {
            int x;
            cin >> x;
            tree.remove(x);
            cout << "OK\n";
        } else if (cmd == "contains") {
            int x;
            cin >> x;
            cout << (tree.contains(x) ? 1 : 0) << "\n";
        } else if (cmd == "size") {
            cout << tree.size() << "\n";
        } else if (cmd == "validate") {
            cout << (tree.validate() ? 1 : 0) << "\n";
        } else if (cmd == "copy_new") {
            other.reset(new RbTree(tree));
            cout << "OK\n";
        } else if (cmd == "copy_assign") {
            if (!other) other.reset(new RbTree());
            *other = tree;
            cout << "OK\n";
        } else if (cmd == "self_assign") {
            tree = tree;
            cout << "OK\n";
        } else if (cmd == "other_contains") {
            int x;
            cin >> x;
            if (!other) {
                cout << "ERR\n";
            } else {
                cout << (other->contains(x) ? 1 : 0) << "\n";
            }
        } else if (cmd == "other_size") {
            if (!other) cout << "ERR\n";
            else cout << other->size() << "\n";
        } else if (cmd == "other_validate") {
            if (!other) cout << "ERR\n";
            else cout << (other->validate() ? 1 : 0) << "\n";
        } else if (cmd == "other_insert") {
            int x;
            cin >> x;
            if (!other) cout << "ERR\n";
            else {
                other->insert(x);
                cout << "OK\n";
            }
        } else if (cmd == "other_remove") {
            int x;
            cin >> x;
            if (!other) cout << "ERR\n";
            else {
                other->remove(x);
                cout << "OK\n";
            }
        } else if (cmd == "other_self_assign") {
            if (!other) cout << "ERR\n";
            else {
                *other = *other;
                cout << "OK\n";
            }
        } else if (cmd == "quit") {
            cout << "BYE\n";
            break;
        } else {
            cout << "ERR\n";
        }
    }
    return 0;
}
'''


def find_gpp() -> str | None:
    path = shutil.which("g++")
    if path:
        return path
    candidates = [
        r"D:\mingw64\bin\g++.exe",
        r"C:\mingw64\bin\g++.exe",
        r"C:\msys64\mingw64\bin\g++.exe",
    ]
    for candidate in candidates:
        if Path(candidate).is_file():
            return candidate
    return None


def create_temp_dir(project_dir: Path) -> Path:
    name = f".rb_test_{os.getpid()}_{uuid.uuid4().hex[:8]}"
    for parent in (project_dir, Path.cwd(), Path(tempfile.gettempdir())):
        path = parent / name
        try:
            path.mkdir()
            return path
        except OSError:
            continue
    raise OSError("无法创建临时编译目录")


def build_driver(project_dir: Path, temp_dir: Path, gpp: str) -> Path:
    required_sources = ["Tree.h", "Tree.cpp", "TreeNode.cpp"]
    for name in required_sources:
        src = project_dir / name
        if not src.is_file():
            raise RuntimeError(f"缺少源文件: {src}")

    header = (project_dir / "Tree.h").read_text(encoding="utf-8")
    for api in ["validate", "size", "operator="]:
        if api not in header:
            raise RuntimeError(
                f"Tree.h 中找不到 {api!r}。测试需要 size()、validate() 和拷贝赋值；"
                "如果还没有补上，请先补上再跑，否则只能测 contains，发现不了红黑性质问题。"
            )

    for name in required_sources:
        shutil.copy2(project_dir / name, temp_dir / name)

    driver = temp_dir / "driver.cpp"
    driver.write_text(DRIVER_SOURCE, encoding="utf-8")

    exe = temp_dir / ("rb_driver" + (".exe" if os.name == "nt" else ""))
    cmd = [
        gpp, "-std=c++17", "-O2", "-Wall", "-Wextra", "-I.",
        "Tree.cpp", "TreeNode.cpp", "driver.cpp", "-o", exe.name,
    ]
    proc = subprocess.run(
        cmd,
        cwd=str(temp_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
    )
    if proc.returncode != 0 or not exe.is_file():
        raise RuntimeError(
            "编译测试驱动失败：\n"
            + " ".join(cmd)
            + "\n--- stderr ---\n"
            + proc.stderr
            + "\n--- stdout ---\n"
            + proc.stdout
        )
    return exe


class Case:
    """收集一组命令和对应期望输出。"""

    def __init__(self) -> None:
        self.commands: list[str] = []
        self.expected: list[str] = []

    def add(self, command: str, expected: str = "OK") -> None:
        self.commands.append(command)
        self.expected.append(str(expected))

    def insert(self, x: int) -> None:
        self.add(f"insert {x}")

    def remove(self, x: int) -> None:
        self.add(f"remove {x}")

    def contains(self, x: int, expected: bool) -> None:
        self.add(f"contains {x}", "1" if expected else "0")

    def size(self, expected: int) -> None:
        self.add("size", str(expected))

    def validate(self) -> None:
        self.add("validate", "1")

    def copy_new(self) -> None:
        self.add("copy_new")

    def copy_assign(self) -> None:
        self.add("copy_assign")

    def self_assign(self) -> None:
        self.add("self_assign")

    def other_contains(self, x: int, expected: bool) -> None:
        self.add(f"other_contains {x}", "1" if expected else "0")

    def other_size(self, expected: int) -> None:
        self.add("other_size", str(expected))

    def other_validate(self) -> None:
        self.add("other_validate", "1")

    def other_insert(self, x: int) -> None:
        self.add(f"other_insert {x}")

    def other_remove(self, x: int) -> None:
        self.add(f"other_remove {x}")

    def other_self_assign(self) -> None:
        self.add("other_self_assign")


class Runner:
    def __init__(self, exe: Path) -> None:
        self.exe = exe

    def run_case(self, case: Case, label: str) -> None:
        commands = case.commands + ["quit"]
        expected = case.expected + ["BYE"]

        proc = subprocess.run(
            [str(self.exe)],
            input="\n".join(commands) + "\n",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=str(self.exe.parent),
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
        )
        if proc.returncode != 0:
            raise AssertionError(
                f"{label}: 驱动异常退出，returncode={proc.returncode}\n"
                f"stderr:\n{proc.stderr[-2000:]}"
            )

        actual = proc.stdout.splitlines()
        if len(actual) != len(expected):
            raise AssertionError(
                f"{label}: 输出行数不匹配，期望 {len(expected)}，实际 {len(actual)}\n"
                f"最后几条命令: {commands[-10:]}\n"
                f"stderr:\n{proc.stderr[-1000:]}"
            )

        for i, (command, want, got) in enumerate(zip(commands, expected, actual)):
            if want != got:
                start = max(0, i - 5)
                context = "\n".join(
                    f"  [{j}] {commands[j]} -> {actual[j]}"
                    for j in range(start, min(i + 1, len(commands)))
                )
                raise AssertionError(
                    f"{label}: 第 {i} 条命令结果不对\n"
                    f"命令: {command}\n期望: {want}\n实际: {got}\n"
                    f"附近命令:\n{context}\n"
                    f"stderr:\n{proc.stderr[-1000:]}"
                )


def test_empty_single_duplicate(runner: Runner) -> None:
    case = Case()
    case.size(0)
    case.validate()
    case.contains(1, False)
    case.remove(1)
    case.size(0)
    case.validate()

    case.insert(42)
    case.size(1)
    case.validate()
    case.contains(42, True)
    case.size(1)
    case.validate()

    case.insert(42)
    case.size(1)
    case.validate()

    case.remove(42)
    case.size(0)
    case.validate()
    case.contains(42, False)
    case.remove(42)
    case.size(0)
    case.validate()
    runner.run_case(case, "空树、单结点、重复插入")


def test_delete_all_cases(runner: Runner) -> None:
    values = [50, 30, 70, 20, 40, 60, 80, 35, 45, 65]
    case = Case()
    for value in values:
        case.insert(value)
    case.validate()
    case.size(len(values))
    for value in values:
        case.contains(value, True)

    present = set(values)
    removal_order = [20, 30, 50, 999, 35, 40, 45, 60, 65, 70, 80]
    for value in removal_order:
        case.remove(value)
        present.discard(value)
        case.validate()
        case.size(len(present))
        case.contains(value, value in present)

    case.size(0)
    case.validate()
    runner.run_case(case, "删除叶子、单分支、双分支、根和不存在结点")


def test_ordered_patterns(runner: Runner) -> None:
    n = 1500
    ascending = list(range(1, n + 1))
    descending = list(range(n, 0, -1))
    zigzag: list[int] = []
    low, high = 1, n
    while low <= high:
        zigzag.append(low)
        low += 1
        if low <= high:
            zigzag.append(high)
            high -= 1

    for name, pattern in [
        ("递增", ascending),
        ("递减", descending),
        ("交替", zigzag),
    ]:
        case = Case()
        for value in pattern:
            case.insert(value)
        case.validate()
        case.size(n)

        # 删除一半，保留另一半
        for i, value in enumerate(pattern):
            if i % 2 == 0:
                case.remove(value)
        case.validate()
        case.size(n // 2)
        remaining = set(pattern[1::2])
        for value in pattern:
            case.contains(value, value in remaining)

        runner.run_case(case, f"{name}插入及批量删除")


def test_random_small_every_operation(runner: Runner, seed: int) -> None:
    for offset in range(3):
        rng = random.Random(seed + offset)
        case = Case()
        present: set[int] = set()
        for _ in range(800):
            value = rng.randrange(21)
            if rng.random() < 0.55:
                case.insert(value)
                present.add(value)
            else:
                case.remove(value)
                present.discard(value)

            # 小规模下每一步都检查结构和集合，最容易抓到删除修复 bug
            case.validate()
            case.size(len(present))
            case.contains(value, value in present)

        runner.run_case(case, f"小规模交错随机（seed={seed + offset}）")


def test_random_large(runner: Runner, seed: int) -> None:
    rng = random.Random(seed + 100)
    n = 10000
    values = list(range(n))
    rng.shuffle(values)

    case = Case()
    present: set[int] = set()
    for i, value in enumerate(values, 1):
        case.insert(value)
        present.add(value)
        if i % 2000 == 0:
            case.validate()

    case.validate()
    case.size(n)

    removed = rng.sample(list(present), 5000)
    for i, value in enumerate(removed, 1):
        case.remove(value)
        present.discard(value)
        if i % 1000 == 0:
            case.validate()

    case.validate()
    case.size(len(present))
    for value in range(n):
        case.contains(value, value in present)

    runner.run_case(case, "10000 次插入、5000 次删除")


def test_copy_and_assignment(runner: Runner) -> None:
    rng = random.Random(20241022)
    base = list(range(200))
    rng.shuffle(base)

    case = Case()
    for value in base:
        case.insert(value)
    case.validate()
    case.size(200)

    # 赋值给还不存在的另一棵树
    case.copy_assign()
    case.other_validate()
    case.other_size(200)
    for value in (0, 100, 199):
        case.other_contains(value, True)

    # 修改副本，不影响原树
    case.other_insert(999)
    case.other_validate()
    case.other_size(201)
    case.contains(999, False)

    # 修改原树，不影响副本
    case.remove(100)
    case.validate()
    case.size(199)
    case.other_contains(100, True)

    # 拷贝构造函数
    case.copy_new()
    case.other_validate()
    case.other_size(199)
    case.other_contains(100, False)
    case.other_contains(999, False)

    # 两边继续独立修改
    case.other_insert(1000)
    case.other_validate()
    case.other_size(200)
    case.contains(1000, False)

    case.other_remove(1)
    case.other_validate()
    case.other_size(199)
    case.contains(1, True)
    case.other_contains(1, False)

    case.remove(50)
    case.validate()
    case.size(198)
    case.other_contains(50, True)

    # 赋值给一棵已经包含其他数据的树，旧数据应被替换
    case.copy_assign()
    case.other_validate()
    case.other_size(198)
    for value in (50, 100, 1000):
        case.other_contains(value, False)
    case.other_contains(1, True)

    # 自赋值
    case.self_assign()
    case.validate()
    case.size(198)
    case.other_self_assign()
    case.other_validate()
    case.other_size(198)

    runner.run_case(case, "拷贝构造、拷贝赋值、自赋值和独立性")


TESTS = [
    ("空树、单结点、重复插入", test_empty_single_duplicate),
    ("删除所有类型", test_delete_all_cases),
    ("有序与交替插入", test_ordered_patterns),
    ("小规模交错随机（逐步 validate）", test_random_small_every_operation),
    ("大规模随机", test_random_large),
    ("拷贝与赋值", test_copy_and_assignment),
]


def main() -> int:
    parser = argparse.ArgumentParser(description="用 Python 测试 C++ 红黑树")
    parser.add_argument(
        "--project",
        default="",
        help="Tree.h / Tree.cpp / TreeNode.cpp 所在目录，默认脚本所在目录",
    )
    parser.add_argument("--seed", type=int, default=20241022)
    parser.add_argument("--keep", action="store_true", help="保留临时编译目录")
    args = parser.parse_args()

    project_dir = Path(args.project).resolve() if args.project else Path(__file__).resolve().parent
    if not (project_dir / "Tree.h").is_file():
        raise SystemExit(f"找不到 Tree.h: {project_dir}")

    gpp = find_gpp()
    if not gpp:
        raise SystemExit("找不到 g++，请确认 MinGW 已加入 PATH。")

    print(f"项目目录: {project_dir}")
    print(f"编译器: {gpp}")

    temp_dir = create_temp_dir(project_dir)
    try:
        exe = build_driver(project_dir, temp_dir, gpp)
        print(f"驱动编译完成: {exe.name}\n")
        runner = Runner(exe)
        for name, test in TESTS:
            if test is test_random_small_every_operation or test is test_random_large:
                test(runner, args.seed)  # type: ignore[call-arg]
            else:
                test(runner)  # type: ignore[call-arg]
            print(f"[PASS] {name}")
        print("\n全部红黑树测试通过。")
    finally:
        if args.keep:
            print(f"临时目录保留在: {temp_dir}")
        else:
            shutil.rmtree(temp_dir, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
