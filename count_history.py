# -*- coding: utf-8 -*-
"""شمردن سیگنال‌های قبلی و گذاشتن عدد شروع توی auto_state.json

  python count_history.py result.json   خروجی JSON از Telegram Desktop (Export chat history)
  python count_history.py --git         از تاریخچه‌ی git فایل auto_state.json (ممکنه کمتر بشماره)
  آخرش --save بزنید تا ذخیره بشه؛ قبلش ورکفلوها رو متوقف کنید.
"""
import json
import re
import subprocess
import sys
from collections import Counter

from auto import STYLES, load_state, save_state


def strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from strings(value)


def from_export(path):
    with open(path, encoding="utf-8") as f:
        messages = json.load(f)["messages"]
    names = {tag: name for name, (_, tag, _) in STYLES.items()}
    counts = Counter()
    for message in messages:
        words = set(re.findall(r"#\w+", " ".join(strings(message)).replace("\u200c", "ZWNJ")))
        words = {w.replace("ZWNJ", "\u200c") for w in words}
        body = " ".join(strings(message))
        if "استراتژی" not in body or "تایم‌فریم" not in body:   # کارت سود و خلاصه شمرده نمی‌شن
            continue
        counts.update(names[w] for w in words if w in names)
    return counts


def from_git():
    def git(*args):
        return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", check=True).stdout

    seen = Counter()
    for commit in git("log", "--format=%H", "--", "auto_state.json").split():
        try:
            log = json.loads(git("show", f"{commit}:auto_state.json")).get("log", [])
        except (subprocess.CalledProcessError, ValueError):
            continue
        seen |= Counter(tuple(item) for item in log)
    counts = Counter()
    for item, n in seen.items():
        counts[item[1]] += n
    return counts


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--save"]
    if not args:
        sys.exit(__doc__)
    found = from_git() if args[0] == "--git" else from_export(args[0])
    for name, n in found.most_common():
        print(f"{STYLES.get(name, (name,))[0]}: {n}")
    if not found:
        sys.exit("چیزی پیدا نشد؛ عددها تغییر نکردن.")
    if "--save" in sys.argv:
        state = load_state()
        counts = state.setdefault("count", {})
        for name, n in found.items():
            counts[name] = max(n, counts.get(name, 0))
        save_state(state)
        print("ذخیره شد.")
