# Story Ledger · 长篇故事台账

[中文](#中文) · [Try the example](#install-and-try) · [Report a problem](https://github.com/lucha0404/story-ledger/issues/new)

**Who has the key after you rewrite chapter one?** Story Ledger is a Python library that rebuilds a story's current state from the changes you record for each chapter.

In the [example](examples/revise.py), Mira finds a key and a map in chapter one. In chapter two she gives Sol the key. Remove the map from chapter one and replay the story. The question of who drew the map disappears, and Sol still has the key.

第一章里米拉捡到钥匙和地图，第二章把钥匙交给索尔。改稿时删掉第一章的地图，台账会重新计算。地图和「谁画了地图」这条伏笔消失了，钥匙仍在索尔手里。这个 [Python 示例](examples/revise.py)可以直接运行。

## Install and try

Use Python 3.10 or newer and Git. The library has no runtime dependencies. The first installation downloads the build tools.

```sh
git clone https://github.com/lucha0404/story-ledger.git
cd story-ledger
```

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe examples/revise.py
```

**macOS / Linux**

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
python examples/revise.py
```

The [example](examples/revise.py) uses a temporary file. It removes a map from chapter one, then checks that chapter two still gives Sol the key.

## Save a story

```python
from pathlib import Path
from story_ledger import StoryLedger

story = StoryLedger(Path("story.json"))
story.load()
story.apply_chapter_update(1, {
    "summary": "Mira finds a key.",
    "objects": {"key": {"holder": "Mira"}},
    "open_threads": ["What does the key open?"],
})
print(story.to_prompt_context())
```

- Pass a positive chapter number and a non-empty `summary`. Each update saves automatically. Reusing a number replaces that chapter's entire update.
- `characters` and `objects` map names to attributes. Later chapters replace individual attributes. A `relationships` entry looks like `{"pair": ["Mira", "Sol"], "state": "allies"}`. Pair order is interchangeable.
- Use lists of strings for `facts`, `retracted_facts`, `open_threads` and `resolved_threads`. Match the original wording exactly to retract or resolve an entry.
- Supply the changes yourself. The library does not read manuscripts, detect contradictions or rewrite later chapters. Review later updates after a revision. Use one writer per file.

## 中文

把每章发生的变化记录在本地文件里。改写前面的章节后，工具会按章节顺序重新计算人物、关系、道具、事实和未解伏笔。无需联网调用模型。

**安装和试用**　准备 Git 和 Python 3.10 或更新版本，按上面的命令下载项目，再选择对应系统的命令安装和运行。首次安装需要联网下载打包工具。示例会在临时文件里删去第一章的地图和相关悬念，验证第二章的钥匙仍归索尔。

**记录章节**　参考上面的代码。每次传入正整数章节号和非空摘要 `summary`，工具会自动保存。再次写入同一章会整章替换，请把本章仍有效的内容一起传入。

- `characters` 和 `objects` 按名称记录属性，后面的章节只覆盖更新的属性。人物关系 `relationships` 用两个人名 `pair` 和状态 `state` 表示。
- 用 `facts` 和 `open_threads` 记录事实和伏笔。用 `retracted_facts` 和 `resolved_threads` 撤销事实或收回伏笔，文字需与原记录相同。
- 章节变化由你提供。工具不会自动读稿、识别矛盾或修改后续章节。改稿后请复核后文，同一文件一次只让一个程序写入。

## Tests · 测试

Use `.\.venv\Scripts\python.exe` instead of `python` on Windows PowerShell. 在 Windows PowerShell 中请把下面的 `python` 换成 `.\.venv\Scripts\python.exe`。

```sh
python -m pip install pytest
python -m pytest -q
```

[MIT License](LICENSE)
