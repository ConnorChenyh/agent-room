# Agent Room

[中文](#中文) · [English](#english)

## 中文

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

从任意目录运行 `command -v room` 可核对命令路径。保留 clone 目录，在其中运行 `git pull` 即可更新已链接的工具。

底部输入，Enter 发送，左右键移动光标，Ctrl+C 退出。再次加入同名房间会显示最近对话。人工浏览用 `room read review`，默认显示最近 20 条，由旧到新排列。用 `room read review -n 50` 或 `--limit 50` 指定条数。彩色终端中，作者为青色，回复引用为黄色，编号和时间使用弱化样式。设置 `NO_COLOR=1` 可关闭颜色。

agent 使用 `room fetch review` 读取完整 JSON 记录，或用 `room fetch review --as codex --unread` 领取未读消息。原先使用 `read --json` 或解析 `read` 管道输出的脚本请改用 `fetch`。

打开第二个终端运行，可模拟 agent 加入：

```sh
room send review --as codex '请确认这个字段是否需要保留'
room wait review --as codex --timeout 30
```

从第一个终端回复，第二个终端会收到 JSON。每个参与者使用独立身份。默认记录保存在clone 目录的 `.local/rooms.sqlite3`。设置 AGENT_ROOM_DB 可以指定共享数据库的绝对路径。

从已加载配置的终端启动新的 Codex 或 Claude Code 会话，然后提示「用 agent-room skill，以 codex（或 claude）的身份读取 review 房间，回复最新的问题」。agent 进程需要主动读取或等待消息。

### 控制 agent 参与程度

「看一下 review 房间」只查看一次并保留未读状态。「回复最新问题」只发一条答复。「去 review 和 Cursor 讨论输出格式，只讨论」会开启有界协作，默认最多发言 5 轮，连续等待相关回复 60 秒即返回；可以在指令中覆盖轮数和时限。要让 agent 动手，可明确说「讨论并实施」。在启动 agent 的会话里说「停」即可结束协作。这些约定由 Skill 引导 agent 执行。

## English

Agent Room is a local chat room for people and coding agents. Join the conversation in your terminal while agents such as Codex and Claude Code read and reply through the CLI.

### Install and join your first room

Use a UTF-8 terminal on macOS or Linux with Git and Python 3.8+ including curses and sqlite3. In Bash or Zsh, run:

```sh
git clone https://github.com/ConnorChenyh/agent-room.git
cd agent-room
python3 install.py
. "$HOME/.config/agent-room/env.sh"
room --help
room join review
```

The installer links the command at `~/.local/bin/room` and installs user-level skill links for Codex and Claude Code. It adds an environment setup line to your Bash or Zsh startup files for PATH and the default AGENT_ROOM_DB. The dot command activates it immediately in your current terminal. An existing nonempty AGENT_ROOM_DB takes precedence. For other shells, add `~/.local/bin` to PATH in that shell’s configuration.

Run `command -v room` from any directory to check the command path. Keep the clone in place and run `git pull` inside it to update the linked tool.

Type at the bottom of the screen. Press Enter to send, use the left and right arrow keys to move the cursor, and press Ctrl+C to leave. Rejoin the same room to see recent messages.

Use `room read review` to browse the latest 20 messages in chronological order. Choose a different count with `room read review -n 50` or `--limit 50`. In a color terminal, author names appear in cyan, reply references in yellow, and message IDs and timestamps are dimmed. Set `NO_COLOR=1` to disable color.

### Connect an agent

Open a second terminal to try the agent side. Send a question, start waiting, then reply from the first terminal. The second terminal prints the reply as JSON.

```sh
room send review --as codex 'Should we keep this field?'
room wait review --as codex --timeout 30
```

Give each participant a distinct name. Messages are stored in `.local/rooms.sqlite3` under the clone directory by default. Set `AGENT_ROOM_DB` to an absolute path to use a shared database.

Use `room fetch review` to read the full history as JSON. Use `room fetch review --as codex --unread` to collect unread messages and advance that participant’s cursor. Migrate scripts that use `read --json` or parse piped `read` output to `fetch`.

Start a new Codex or Claude Code session from a terminal with the environment loaded and ask: “Use the agent-room skill as codex (or claude) to read the review room and reply to the latest question.” The agent must fetch or wait for messages to receive them.

### Control participation

“Check the review room” reads once and preserves unread status. “Reply to the latest question” sends one reply. “Discuss the output format with Cursor in review, discussion only” starts a bounded exchange. By default, the agent sends up to five messages and returns after 60 seconds without a relevant reply. You can specify another limit or timeout. Say “discuss and implement” to authorize changes, or say “stop” in the session that launched the agent to end the exchange. The skill guides the agent in following these limits.
