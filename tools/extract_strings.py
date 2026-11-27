"""Developer tool: list UI strings passed to tr() that have no English translation.

    python tools/extract_strings.py          # prints missing keys
    python tools/extract_strings.py --all    # prints every key
"""
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def collect() -> list[str]:
    keys: list[str] = []
    for folder in ("ui",):
        for name in sorted(os.listdir(os.path.join(ROOT, folder))):
            if not name.endswith(".py") or name == "lang_en.py":
                continue
            tree = ast.parse(open(os.path.join(ROOT, folder, name), encoding="utf-8").read())
            for node in ast.walk(tree):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "tr"
                        and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                    if node.args[0].value not in keys:
                        keys.append(node.args[0].value)
    # strings translated indirectly (tables of values)
    from ui.battery_tabs import ChargerTab
    from ui.profiles import DEFAULT_PROFILES
    for s in list(ChargerTab.PHASES.values()) + [p["note"] for p in DEFAULT_PROFILES]:
        if s not in keys:
            keys.append(s)
    return keys


if __name__ == "__main__":
    from ui.lang_en import EN
    keys = collect()
    show_all = "--all" in sys.argv
    missing = [k for k in keys if show_all or k not in EN]
    for k in missing:
        print(repr(k))
    unused = [k for k in EN if k not in keys]
    print(f"# {len(keys)} keys, {len([k for k in keys if k not in EN])} missing, {len(unused)} unused", file=sys.stderr)
    for k in unused:
        print("# unused:", repr(k), file=sys.stderr)
