# DevTerm

DevTerm 是一个在终端里编辑、编译和运行 C/C++ 的编辑器。它支持语法高亮、行号、自动缩进和多文件项目。Release 中每个平台各有一个可执行文件，内置 Zig 0.15.2 的 C/C++ 编译器与运行库。首次编译会将工具链解包到当前用户的缓存目录。

## 运行

在 GitHub Releases 中选择 Linux x86-64、Linux ARM64、macOS Intel、macOS Apple Silicon 或 Windows x64 文件。安装包构建通过后，Release 会附上 `SHA256SUMS`。

Linux 示例：

```sh
chmod +x devterm-x86_64-linux
./devterm-x86_64-linux main.cpp
```

在 macOS 上，把文件名替换为 `devterm-aarch64-macos` 或 `devterm-x86_64-macos`。当前 CI 使用 PyInstaller 提供的临时签名，没有 Apple Developer ID 公证。macOS 可能要求在「系统设置 → 隐私与安全性」中确认打开。Windows 使用 Windows Terminal 或 PowerShell 运行 `.\devterm-x86_64-windows.exe main.cpp`。

从源码运行需要 Python 3.12 和 PATH 中的 GCC/G++。安装 requirements-release.txt 中的依赖可启用 Tree-sitter 语法树分析，发布包已内置这些依赖。Windows 还需要 `windows-curses`。

```sh
python3 devterm.py main.cpp
python3 devterm.py --build devterm.json
python3 devterm.py --run devterm.json
```

源码运行可使用系统 GNU GCC/G++，并用 DEVTERM_GCC 和 DEVTERM_GXX 指定路径。官方单文件发布包内置 Zig。

## 快捷键

| 操作 | macOS（配置终端映射后） | 通用键位 |
| --- | --- | --- |
| 编译 | ⌘B | Ctrl+B 或 F9 |
| 编译并运行 | ⌘R | Ctrl+R 或 F5 |
| 保存 | ⌘S | Ctrl+S |
| 编译设置 | ⌘, | F6 |
| 补全标识符 | | Ctrl+Space 或 F8 |
| 新建文件 | ⌘N | Ctrl+N / F4 |
| 打开文件 | ⌘O | Ctrl+O |
| 手动输入路径或新建文件 | | F2 |
| 全选当前文件 | ⌘A | Ctrl+A |
| 复制选区或当前行 | ⌘C | Ctrl+C |
| 搜索当前文件 | ⌘F | Ctrl+F |
| 查找下一个匹配 | | F3 |
| 循环切换文件 | | Ctrl+P |
| 关闭当前标签页 | | Ctrl+W |
| 打开或收起侧栏 | | F11 |
| 切换输入焦点 | | F1 |
| 向左或向右扩选 | | Shift+← / Shift+→ |
| 跳到行首或行尾 | ⌘← / ⌘→ | Home / End |
| 选到行首或行尾 | ⌘Shift+← / ⌘Shift+→ | Shift+Home / Shift+End |
| 退出 | | Ctrl+Q |

DevTerm 启动时会检测终端的扩展键盘协议，在支持的终端中自动识别传入的 Command 组合键。底部快捷键栏会显示当前模式。终端拦截的组合键需要在终端设置里映射。在 iTerm2 的 **Settings → Profiles → Keys → Key Mappings** 为 DevTerm 使用的配置添加以下映射。每项选择 **Send Hex Code**，输入对应的字节。

| 按键 | 字节 |
| --- | --- |
| ⌘B | `0x1b 0x62` |
| ⌘R | `0x1b 0x72` |
| ⌘S | `0x1b 0x73` |
| ⌘O | `0x1b 0x6f` |
| ⌘N | `0x1b 0x6e` |
| ⌘A | `0x1b 0x61` |
| ⌘C | `0x1b 0x63` |
| ⌘F | `0x1b 0x66` |
| ⌘, | `0x1b 0x2c` |
| ⌘← | `0x1b 0x5b 0x48` |
| ⌘→ | `0x1b 0x5b 0x46` |
| ⌘Shift+← | `0x1b 0x5b 0x31 0x3b 0x32 0x48` |
| ⌘Shift+→ | `0x1b 0x5b 0x31 0x3b 0x32 0x46` |

左向行首快捷键先跳到缩进后第一个非空白字符前，再按一次跳到行的最左端。选到行首的快捷键使用同样的规则。复制会保留选区。没有选区时会复制当前整行，并带上该行已有的换行符。macOS 和 Windows 使用系统剪贴板，其他平台需要终端支持 OSC 52。输入、粘贴或删除会替换或移除选中的文字。单独按 Esc 可清除选区。 Ctrl+Z 撤销最近一次编辑，macOS 的扩展键盘模式也支持 ⌘Z。每个文件保留最近 200 次编辑的撤销记录，保存时会一并写入本机的 DevTerm 配置目录，退出后重新打开同一份文件仍可撤销。文件在其他程序中修改后，DevTerm 会从新的内容开始记录。

如果逗号组合键被全局设置占用，可使用 F6。终端配置也可以先将自己的同名绑定改到其他组合键，再使用上表的应用绑定。

在 C/C++ 源文件和头文件中，输入 `(`、`[`、`{` 或引号会补上配对符号。输入右侧符号时，光标会跳过已有的配对符号。在 `{}` 中按 Enter 会展开代码块并缩进一层。输入常见的具名 struct、class、union 或 enum 定义时，左大括号会配对补上右大括号和分号。输入时光标旁会显示 C/C++ 关键字、当前文件中识别到的函数和变量，以及已导入头文件中识别到的声明。头文件名来自当前目录和编译器的实际搜索路径。候选排序会参考光标附近的声明、已导入头文件以及本次编辑中选过的候选。用 ↑ / ↓ 切换、Tab 或 Enter 确认，Esc 暂时关闭，继续输入后会重新显示。Ctrl+Space 或 F8 也可以手动打开候选菜单。支持括号粘贴模式的终端会把粘贴内容作为一次编辑处理。在 C/C++ 行首缩进处粘贴多行代码时，DevTerm 按目标行对齐代码块，让各行保留相对缩进。行中粘贴及带有多行字面量或续行的代码按原缩进插入。可用 F7 直接粘贴系统剪贴板。Linux 桌面需要 wl-paste、xclip 或 xsel 之一，纯终端也可用终端自身的粘贴快捷键。

## 智能体侧栏

F11 打开侧栏，单击编辑区或侧栏切换键盘焦点，F1 也可切换。侧栏内 Enter 发送、Ctrl+C 停止、Esc 返回编辑区。输入 `/provider deepseek`、`/provider openai`、`/provider codex` 或 `/provider custom` 选择服务，`/model 名称` 指定模型，`/status` 检查配置，`/new` 清空当前对话。输入 `/file 问题` 会附上当前编辑区的完整内容，包括未保存的改动。普通对话由 Codex.cpp 的持续会话处理，可以调用项目工具。用 `/edit 修改要求` 提交当前文件并预览完整替换内容，输入 `/accept` 应用或 `/reject` 放弃。应用后可在编辑区按 Ctrl+Z 撤销。

输入 `/` 选择命令，输入 `@` 搜索当前文件所在目录下的文件。用方向键选择，Tab 或 Enter 确认，也可以点击候选。发送时会附上所选文件的磁盘内容，每个文件上限 128 KiB。粘贴超过 10 行或 1000 个字符会折叠为 `[Pasted N Lines]`，退格可整体删除。

在编辑区 240 毫秒内连按两次 Tab 打开补全输入框，Enter 提交当前文件和光标位置，Esc 取消。结果沿用 `/accept` 和 `/reject`。

输入 `/terminal 任务` 让模型建议一条命令。核对命令和目录后按 Ctrl+G，输入 RUN 并回车，以当前用户权限运行。Ctrl+C 拒绝或中止。命令限时 30 秒，保留前 16 KiB 输出。输入 `/result` 把输出发给模型分析。

在侧栏输入 `/model` 后按 Enter 或 Tab。DeepSeek、OpenAI、自定义服务会实时查询当前服务的模型目录。输入关键词筛选，用 ↑ ↓ 和 Enter 或鼠标选择。输入 `/model refresh` 可重新查询。服务未提供目录时可用 `/model 模型名` 手动指定。Codex 订阅直接输入模型名。切换模型保留当前原生会话。

`/sessions` 列出会话，`/resume ID` 恢复，`/fork` 创建分支，`/plan on` 开启规划。用 `/settings` 和 `/team` 打开设置。原生工具请求确认时，Ctrl+G 后输入 RUN 允许一次，Ctrl+C 拒绝。原生工具会操作磁盘文件，`/undo` 撤销智能体支持的文件修改。编辑区 Ctrl+Z 和 `/edit` 仍作用于编辑缓冲区。

用 `/permissions` 选择只读、工作区写入（默认）或完整访问。选择 `danger-full-access` 后核对目录，按 Ctrl+G，输入 RUN 并回车。侧栏显示 FULL ACCESS 时，智能体可以用当前系统账户的权限执行命令、联网、修改工作区外的文件，无需逐次批准。用 `/permissions workspace-write` 恢复默认权限。新建、恢复、分叉会话或重启后需要重新授权。规划和审查模式维持只读。

集成包通过 `python scripts/package.py --backend /path/to/codex-ide` 构建。运行源码或基础包时可以设置环境变量 `DEVTERM_BACKEND` 指向后端。模型认证沿用 Codex.cpp 的本机配置。侧栏需要至少 70 列。

## 命令面板与阅读模式

按 F10 打开命令面板，输入名称筛选命令，按 ↑ / ↓ 选择、Enter 执行。支持传递扩展组合键的终端也可用 Ctrl+Shift+P。面板包含另存为、重载文件、关闭标签页、撤销、查找和编译运行等操作。文件在磁盘上被修改后可用 `reload` 重载，保存时会提示另存以避免覆盖外部修改。

在面板选 Reading mode，或运行 `devterm reading [文件或目录]`，可以浏览左侧目录树并预览右侧文件。Markdown 支持标题、列表、引用、表格和代码块。Tab 在目录树和预览区之间切换，Esc 返回编辑器。

编辑区内容超出视口时会出现滚动条。可以拖动滑块、单击轨道翻页，或照常使用滚轮。双击选中单词，三击选中行内容，Shift 加单击扩展选区。

## 语法高亮

DevTerm 会扫描当前文件所导入的头文件及其依赖，为识别到的类型、函数和宏着色。内置类型、命名空间、字面量和头文件路径也有独立的样式。()、[] 和 {} 按嵌套层级循环使用不同颜色，光标旁的配对括号会额外高亮。滚动到代码块内部时，已经滚出视野的作用域起始行会按从外到内的顺序固定在顶部，保留原始行号、缩进和整行内容。添加或移除 #include 后会更新高亮。头文件和较大源码的符号索引在后台更新，扫描时仍可继续编辑。声明优先通过 Tree-sitter 语法树识别，语法树恢复失败的区域由轻量扫描补充。复杂模板和同名符号的颜色仍可能有偏差。

## 编辑器设置

在支持鼠标报告的终端里，滚轮每格上下移动一行，Shift 加滚轮向左右移动。Page Up / Page Down 跳转一页。文末允许再滚动约半屏，键盘移动光标时尽量保留上下文。单击代码即可移动光标，按住鼠标左键拖动可以选中文字，再按 Ctrl+C 复制。Windows 终端如果拦截了鼠标，请取消终端自己的选区后再拖动。按 ⌘, 或 F6，用方向键或鼠标修改行号、自动补全、括号配对、自动缩进、缩进宽度、Tab 转空格、语法颜色和鼠标点选。设置会自动保存，Esc 返回编辑区。

## 多文件编辑与构建

不带路径启动时会打开空白的未命名 C++ 标签页。按 ⌘N 或 F4 可以再开一个。首次保存时，macOS、Windows 和支持图形对话框的 Linux 桌面会打开存储对话框。

按 ⌘O 或 Ctrl+O 打开文件，macOS 和 Windows 使用系统文件对话框，Linux 桌面通过 Zenity 或 KDialog 打开图形对话框。没有可用的桌面对话框时，会提示输入文件路径。打开的文件会加入顶部的标签栏。手动输入的路径不存在时，DevTerm 会先询问是否创建。用 Ctrl+P 循环切换文件或直接点击顶部标签，每个标签页保留自己的光标和未保存改动。⌘F 或 Ctrl+F 搜索当前文件，F3 跳到下一个匹配。

编辑器里的编译和运行只使用当前标签页的 C/C++ 文件。按 ⌘, 或 F6 可以设置当前文件的额外编译参数或链接参数。用 Ctrl+U 清空参数栏，Enter 保存。设置保存在当前文件目录的 .devterm 中，例如 main.cpp 对应 .devterm/main.cpp.json。

在命令行运行 `devterm --build devterm.json` 或 `devterm --run devterm.json` 可以构建多文件项目。示例配置如下。

```json
{
  "name": "hello",
  "sources": ["src/main.cpp", "src/helper.c"],
  "c_flags": ["-std=c17", "-Wall", "-Wextra", "-g", "-Iinclude"],
  "cpp_flags": ["-std=c++17", "-Wall", "-Wextra", "-g", "-Iinclude"],
  "link_flags": []
}
```

每个源文件按其语言编译。项目包含 C++ 时会用 C++ 驱动链接，跨语言函数的声明需使用 `extern "C"`。路径和编译器选项都相对于项目目录，编译器输出直接显示在终端，编译成功后可执行文件位于 `.devterm/build/`。没有项目配置时会编译当前源文件。

## 打包与发布

```sh
python3 -m pip install -r requirements-release.txt
python3 scripts/package.py
python3 tests/smoke_build.py ./dist/devterm-x86_64-linux
```

打包要在目标平台原生运行。脚本校验官方 Zig 压缩包的 SHA-256 后再把它打进可执行文件。GitHub Actions 为五个目标打包并运行单文件与混合语言项目测试。推送 `v*` 标签后，只有五个目标全部通过才会创建 Release 并附上可执行文件和校验和。Zig 发行包的许可证和各运行库声明随工具链保留。
