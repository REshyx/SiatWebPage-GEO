"""Check or update the Python import map without importing application code."""
import argparse
import ast
from collections import Counter
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
OUTPUT = SCRIPTS.parent / 'docs' / '模块依赖.md'


def modules():
    for path in sorted((SCRIPTS / 'geo_core').rglob('*.py')):
        if 'tests' not in path.parts and path.name != '__init__.py':
            yield path
    for name in ('geo-api', 'geo-office', 'sourcetext', 'seed_media'):
        yield SCRIPTS / (name + '.py')


def graph():
    files = {'.'.join(p.relative_to(SCRIPTS).with_suffix('').parts): p for p in modules()}
    edges = {key: set() for key in files}
    top = {key: set() for key in files}
    for key, path in files.items():
        tree = ast.parse(path.read_text('utf8'), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                prefix = key.split('.')[:-node.level] if node.level else []
                if node.module:
                    prefix.extend(node.module.split('.'))
                base = '.'.join(prefix)
                targets = [base] if base in files else [base + '.' + a.name for a in node.names]
            elif isinstance(node, ast.Import):
                targets = [a.name for a in node.names]
            else:
                continue
            for dest in targets:
                if dest not in files:
                    if dest.startswith('geo_core.'):
                        raise ValueError(f'{key}:{node.lineno} cannot resolve {dest}')
                    continue
                edges[key].add(dest)
                if node in tree.body:
                    top[key].add(dest)
    return files, edges, top


def reachable(edges, start):
    found, pending = set(), [start]
    while pending:
        key = pending.pop()
        if key not in found:
            found.add(key)
            pending.extend(edges[key])
    return found


def cycles(edges):
    # Mutually reachable files form one component.
    paths = {key: reachable(edges, key) for key in edges}
    remaining = set(edges)
    while remaining:
        key = min(remaining)
        members = {k for k in paths[key] if key in paths[k]}
        remaining -= members
        if len(members) > 1:
            yield sorted(members)


def group(key):
    parts = key.split('.')
    return '入口' if len(parts) == 1 else '核心' if len(parts) == 2 else parts[1]


def name(key):
    return key.split('.')[-1]


def report():
    files, edges, top = graph()
    groups = sorted(set(map(group, files)))
    counts = Counter((group(a), group(b)) for a in files for b in edges[a])
    degree = Counter(b for a in files for b in edges[a])
    lines = ['# 模块依赖', '', '[返回源码导航](源码导航.md) · 更新命令为 `python3 scripts/source_map.py --write`。', '',
             '## Python 导入关系', '',
             '统计业务模块、服务入口、命令行与解析脚本。排除测试、包声明和本工具。每对文件按方向计一次。'
             '函数内与条件分支中的导入也纳入总数。对象传递、回调、子进程、文件读取和浏览器调用需要结合源码导航判断。', '',
             f'共 {len(files)} 个文件，{sum(map(len, edges.values()))} 条导入关系，其中 {sum(map(len, top.values()))} 条直接写在模块顶层。', '',
             '行依赖列。对角线表示同目录内的依赖，空白表示没有直接导入。核心指直接位于 geo_core 下的模块。', '',
             '| 从 ↓ 到 → | ' + ' | '.join(groups) + ' |', '|---' + '|---:' * len(groups) + '|']
    for a in groups:
        lines.append('| ' + a + ' | ' + ' | '.join(str(counts[a,b] or '') for b in groups) + ' |')
    lines += ['', '## 双向依赖与核查点', '']
    for label, links in [('顶层直接导入', top), ('计入局部导入', edges)]:
        blocks = sorted(cycles(links), key=len, reverse=True)
        lines.append(f'- {label}有 {len(blocks)} 组多文件强连通分量。')
        for block in blocks:
            lines.append(f'  - {len(block)} 个文件相互可达，涉及 ' + '、'.join(sorted(set(map(group,block)))) + '。')
    pairs = [(a,b) for a in files for b in sorted(edges[a]) if a < b and a in edges[b]]
    lines += ['', '直接互相导入的文件对如下。含函数内延迟导入，是否在启动时形成环应对照上面的顶层统计。', '']
    lines += [f'- `{name(a)}` ↔ `{name(b)}`' for a,b in pairs] or ['无。']
    unreachable = set(files) - reachable(edges, 'geo-api') - reachable(edges, 'geo-office')
    lines += ['', '仅按服务与团队命令行的导入关系无法到达的文件有 ' +
              '、'.join(name(k) for k in sorted(unreachable)) + '。子进程和独立工具也会出现在这里，不能据此删除。', '',
              '## 逐文件查询', '',
              '扇入是直接导入该文件的文件数。星号表示仅在非顶层导入。文件名链接指向仓库源码。', '',
              '| 文件 | 扇入 | 直接依赖 |', '|---|---:|---|']
    for k, path in files.items():
        rel = path.relative_to(SCRIPTS).as_posix()
        deps = '、'.join(name(b) + ('＊' if b not in top[k] else '') for b in sorted(edges[k]))
        lines.append(f'| [{rel.removeprefix("geo_core/")}](../scripts/{rel}) | {degree[k]} | {deps or "—"} |')
    return '\n'.join(lines) + '\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='Update the checked-in map')
    args = parser.parse_args()
    text = report()
    if args.write:
        OUTPUT.write_bytes(text.encode('utf8'))
    elif not OUTPUT.is_file() or OUTPUT.read_text('utf8') != text:
        raise SystemExit('依赖清单有变化，请执行 python3 scripts/source_map.py --write 并检查差异')
    print('模块依赖检查通过')
