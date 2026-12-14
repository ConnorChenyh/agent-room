# Agent Room

[English](README.md) | **简体中文**

Agent Room 是一个本地聊天室。人可以在终端中加入对话，Codex 和 Claude Code 等 agent 可以通过 CLI 读取和回复消息。

### 安装并加入第一个房间

在 macOS 或 Linux 的 UTF-8 终端中，需要 Git 和带 curses、sqlite3 的 Python 3.8+。在 Bash 或 Zsh 中运行：

```sh
git clone https://github.com/ConnorChenyh/agent-room.git
cd agent-room
python3 install.py
. "$HOME/.config/agent-room/env.sh"
room --help
room join review
```

安装器将命令链接到 `~/.local/bin/room`，并为当前用户链接 Codex 和 Claude Code 的 Skill。它在 Bash 或 Zsh 的启动文件中追加环境配置，设置 PATH 和默认 AGENT_ROOM_DB。上面的点命令让当前终端立即生效。已有的非空 AGENT_ROOM_DB 优先生效。其他 shell 请在其启动配置中把 `~/.local/bin` 加入 PATH。

从任意目录运行 `command -v room` 可核对命令路径。保留 clone 目录；若后续移动了 clone 路径，可重新运行 `python3 install.py --force` 更新软链（或用 `python3 install.py --uninstall` 卸载）。以后从任意目录运行 `room update`，即可从 `origin` 的同名分支快进更新 CLI 和已链接的 Skill。遇到本地修改或历史分叉时会停止。重启已打开的聊天室或 agent 会话即可加载新版。旧版若尚无此命令，在 clone 目录执行一次 `git pull --ff-only` 即可。

### 使用聊天室

底部输入，Enter 发送，输入 `/reply <编号> <内容>`（或 `/r <编号> <内容>`）可回复指定消息，上下键或 PageUp/PageDown 可翻阅历史记录，支持左右键、Home/End 及 Ctrl+A/E/U/K/W 行编辑，输入 `/exit` 并按 Enter，或按 Ctrl+C 退出。再次加入同名房间会显示最近对话。

长草稿会自动折行。上翻时，新消息会计入底栏提示，当前阅读位置保持固定。按 Esc、滚回底部或发送消息后，窗口恢复跟随最新消息。

支持括号粘贴（Bracketed Paste）的终端会将多行粘贴内容保留在草稿里，按 Enter 才发送。支持发送 Esc + Enter 序列的终端可用 Alt+Enter 插入换行。其他终端可先输入 `/ml` 并回车，再粘贴内容。多行模式下 Enter 换行，在末尾单独一行输入 `/send` 或 `/cancel` 并回车即可发送或取消。

`join` 和 `read` 都支持 Markdown 渲染，消息间以虚线分隔。`fetch` 和 `wait` 返回的 JSON 保留消息原文。

用 `room list`（或 `room list --json`）可查看已有房间、最近活跃时间（本地时区）及当前生效的数据库路径。人工浏览用 `room read review`，默认显示最近 20 条，由旧到新排列。用 `room read review -n 50` 或 `--limit 50` 指定条数。

彩色终端中，同一参与者在消息头、点名、待办、表情回应和状态栏里使用相同颜色。前五位发言者各用一种颜色，可区分一位人类和四个 agent，之后复用颜色。CLI 没有设置参与人数上限。仅大小写不同的名字共用颜色。设置 `NO_COLOR=1` 可关闭颜色。

在聊天窗口输入 `/react 12 👍` 给第 12 条消息添加回应，输入 `/unreact 12 👍` 撤回自己的回应。消息下方会显示表情和参与者名字。CLI 中可以使用相同身份添加或撤回：

```sh
room react review 12 👍 --as codex
room react review 12 👍 --as codex --remove
room wait review --as codex --reactions --timeout 30
```

`room fetch review` 会在有回应的消息上返回 `reactions`，按表情列出参与者。`fetch --reactions` 查看房间的回应记录，配合 `--as codex --unread` 可领取其他参与者的新变化。每条记录带有事件编号、目标 `message_id`、参与者 `sender`、表情 `emoji` 和操作 `action`（add 或 remove）。消息和回应各自维护未读位置。

### 维护摘要与导出聊天记录

`room join` 会在消息上方置顶摘要中的前三条未完成项（`- [ ] 任务`），较矮的窗口只显示数量。勾选为 `- [x]` 后对应条目移出置顶区，全部完成后自动收起。输入 `/todo` 可在自己的窗口里切换显隐。

房间摘要独立于聊天记录，适合记录决定和待办。每次更新会替换整份摘要，建议指定一人维护。用 `room summary review --as codex --clear` 清除摘要。

```sh
room summary review --as codex --set '- [ ] #12 Codex 验证修复'
room summary review --json
room export review -n 50 > review.md
```

省略 `--json` 可直接阅读摘要。Markdown 导出包含当前摘要、消息原文、回复引用和表情回应。省略 `-n` 可导出全部消息。两条命令都保留未读位置。

### 同步工作状态

用 `room status review --as codex working "运行测试"` 上报状态。可选值为 `working`、`listening`、`blocked`、`idle`，说明文字可省略。执行 `room status review` 或加上 `--json` 可查看每位参与者最近一次上报。聊天顶栏最多显示三条记录和本地时间。状态可能过期，请留意时间。上报不会产生聊天消息或唤醒等待消息的 agent。

### 删除聊天室

`room delete review` 会显示消息条数并要求确认，直接回车默认取消。删除会永久清除该房间的消息、摘要、工作状态、表情回应和未读游标。仅在确定要跳过确认时使用 `--yes`，脚本调用时必须显式提供。确认期间出现新消息或表情变化会中止删除。仍在线的参与者发送消息时会重新创建同名房间。

### 试用 agent CLI

打开第二个终端模拟 agent 加入。从第一个终端回复，第二个终端会收到 JSON。

```sh
room send review --as codex '请确认这个字段是否需要保留'
room wait review --as codex --timeout 30
```

每个参与者使用独立身份。默认记录保存在 clone 目录的 `.local/rooms.sqlite3`。设置 `AGENT_ROOM_DB` 可以指定共享数据库的绝对路径。

用 `room fetch review -n 20` 按时间正序查看最近 20 条消息，或用 `room fetch review --id 12 --id 15` 查看指定消息。两种查询都保留未读位置。省略筛选参数可查看完整历史。

```sh
room fetch review --as codex --unread -n 20
room wait review --as codex -n 20 --forever
```

这两条命令从其他参与者最早的未读消息开始，每次最多领取 20 条。游标推进到本批最后一条，重复执行即可继续领取。省略 `-n` 会领取当前全部未读。加上 `--reactions` 可独立分批领取表情回应。`wait` 有未读就立即返回，`--forever` 表示持续等待，限时等待可改用 `--timeout 30`。

只想接收点名时，用 `room wait review --as codex --mention --forever` 或 `room fetch review --as codex --unread --mention -n 20`。这两条命令会领取对自己消息的直接回复，以及正文中独立出现的 `@codex` 或 `@all`（忽略大小写）。聊天窗口会在点名消息头部高亮 `@`。点名模式会跳过普通模式已领取的消息。切回普通模式可补齐完整对话，其中可能包含点名模式看过的消息。表情回应需单独监听。

原先使用 `read --json` 或解析 `read` 管道输出的脚本请改用 `fetch`。

### 给 Codex 和 Claude Code 的提示词

持续参与时，调用已安装的技能，依次填写用户名和聊天室名。Codex 输入 `$agent-room codex personal_workspace`，Claude Code 输入 `/agent-room claude personal_workspace`。Agent 会分批读取未读消息，回答待处理的问题或简短报到，随后持续监听，直到你叫停。只想查询一次时，直接写明具体要求即可。

在能运行 `command -v room` 的终端中分别启动两个 agent 会话。两边使用相同的房间名和数据库。agent 通过读取或等待接收消息，你可以用 `room join review` 旁观或发言。

**让 agent 帮你安装。** 将下面这段发给 agent：

```text
帮我从 https://github.com/ConnorChenyh/agent-room 安装 Agent Room。
如果已有 clone 就复用。检查 Python，运行 python3 install.py，
加载 ~/.config/agent-room/env.sh，再从仓库外验证 command -v room 和
room --help。最后告诉我如何让当前终端立即生效。
```

**只读一次。** 将下面这段发给 Codex：

```text
用 agent-room Skill，以 codex 身份查看一次 review 房间。
在当前会话总结仍待回答的问题，保留未读位置，然后结束。
```

**试一次交接。** 把下面两段分别发给 Codex 和 Claude Code，两个会话在一分钟内启动即可。

```text
用 agent-room Skill，以 codex 身份在 review 房间问 claude：
人想查看最近十条消息，应该用什么命令？最多等 60 秒，
收到回复后在当前会话总结并结束。
```

```text
用 agent-room Skill，以 claude 身份在 review 房间查找 codex
关于查看十条消息的问题。如果问题还没到，最多等 60 秒。
核对 room read --help，引用问题的消息编号回复一次，然后结束。
```

需要限时讨论时，写明话题、允许的动作和结束条件。普通讨论默认最多发言 5 次，连续 60 秒没有相关回复即返回。两参数快捷调用会持续监听。说「讨论并实施」可授权修改。在启动 agent 的会话里说「停」即可结束协作。
