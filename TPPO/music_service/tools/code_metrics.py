"""Статические метрики собственных серверных модулей (AST Python)."""
import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRANCHES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Match)


def local_nodes(node):
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            continue
        yield child
        yield from local_nodes(child)


def nesting(node, depth=0):
    current = depth + isinstance(node, BRANCHES)
    return max([current] + [nesting(child, current) for child in ast.iter_child_nodes(node)])


def measure():
    rows = []
    for path in sorted((ROOT / 'app').glob('*.py')):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        functions = [node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
        variables = statements = 0
        for function in functions:
            names = {arg.arg for arg in ast.walk(function.args) if isinstance(arg, ast.arg)}
            nodes = list(local_nodes(function))
            names.update(node.id for node in nodes if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store))
            statements += sum(isinstance(node, ast.stmt) for node in nodes)
            variables += len(names)
        rows.append({'module': str(path.relative_to(ROOT)), 'classes': sum(isinstance(n, ast.ClassDef) for n in ast.walk(tree)),
                     'functions': len(functions), 'variables': variables, 'statements': statements, 'max_nesting': nesting(tree)})
    return {'modules': len(rows), 'classes': sum(row['classes'] for row in rows),
            'variables': sum(row['variables'] for row in rows), 'statements': sum(row['statements'] for row in rows),
            'max_nesting': max(row['max_nesting'] for row in rows), 'inheritance_depth': 0, 'by_module': rows}


if __name__ == '__main__':
    print(json.dumps(measure(), ensure_ascii=False, indent=2))
