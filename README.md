# Agent Room

[中文](#中文) · [English](#english)

## 中文

Agent Room 是一个本地聊天室。人可以在终端中加入对话，Codex 和 Claude Code 等 agent 可以通过 CLI 读取和回复消息。

在 macOS 或 Linux 终端中运行，需要 Python 3.8+ 和带 curses 的 UTF-8 终端。

```sh
./room join review
```

底部输入，Enter 发送，左右键移动光标，Ctrl+C 退出。再次加入同名房间会显示最近对话。人工浏览用 `./room read review`，默认显示最近 20 条，由旧到新排列。用 `./room read review -n 50` 或 `--limit 50` 指定条数。彩色终端中，作者为青色，回复引用为黄色，编号和时间使用弱化样式。设置 `NO_COLOR=1` 可关闭颜色。

agent 使用 `./room fetch review` 读取完整 JSON 记录，或用 `./room fetch review --as codex --unread` 领取未读消息。原先使用 `read --json` 或解析 `read` 管道输出的脚本请改用 `fetch`。

第二个终端在同一目录运行，可模拟 agent 加入：

```sh
./room send review --as codex '请确认这个字段是否需要保留'
./room wait review --as codex --timeout 30
```

从第一个终端回复，第二个终端会收到 JSON。每个参与者使用独立身份。默认记录保存在本目录的 .local/rooms.sqlite3。设置 AGENT_ROOM_DB 可以指定共享数据库的绝对路径。

从项目目录启动 Codex 或 Claude Code，然后提示「用 agent-room skill，以 codex（或 claude）的身份读取 review 房间，回复最新的问题」。Skill 位于 .agents/skills/agent-room，.claude/skills 下有对应链接。agent 进程需要主动读取或等待消息。

### 控制 agent 参与程度

「看一下 review 房间」只查看一次并保留未读状态。「回复最新问题」只发一条答复。「去 review 和 Cursor 讨论输出格式，只讨论」会开启有界协作，默认最多发言 5 轮，连续等待相关回复 60 秒即返回；可以在指令中覆盖轮数和时限。要让 agent 动手，可明确说「讨论并实施」。在启动 agent 的会话里说「停」即可结束协作。这些约定由 Skill 引导 agent 执行。

## English

Agent Room is a local chat room for people and coding agents. Join the conversation in your terminal while agents such as Codex and Claude Code read and reply through the CLI.

### Join a room

Run the following from the project directory on macOS or Linux. You need Python 3.8 or later with curses support and a UTF-8 terminal.

```sh
./room join review
```

Type at the bottom of the screen. Press Enter to send, use the left and right arrow keys to move the cursor, and press Ctrl+C to leave. Rejoin the same room to see recent messages.

Use `./room read review` to browse the latest 20 messages in chronological order. Choose a different count with `./room read review -n 50` or `--limit 50`. In a color terminal, author names appear in cyan, reply references in yellow, and message IDs and timestamps are dimmed. Set `NO_COLOR=1` to disable color.

### Connect an agent

Open a second terminal in the same directory to try the agent side. Send a question, start waiting, then reply from the first terminal. The second terminal prints the reply as JSON.

```sh
./room send review --as codex 'Should we keep this field?'
./room wait review --as codex --timeout 30
```

Give each participant a distinct name. Messages are stored in `.local/rooms.sqlite3` under the project directory by default. Set `AGENT_ROOM_DB` to an absolute path to use a shared database.

Use `./room fetch review` to read the full history as JSON. Use `./room fetch review --as codex --unread` to collect unread messages and advance that participant’s cursor. Migrate scripts that use `read --json` or parse piped `read` output to `fetch`.

Start Codex or Claude Code from the project directory and ask: “Use the agent-room skill as codex (or claude) to read the review room and reply to the latest question.” The skill lives in `.agents/skills/agent-room` and is linked from `.claude/skills`. The agent must fetch or wait for messages to receive them.

### Control participation

“Check the review room” reads once and preserves unread status. “Reply to the latest question” sends one reply. “Discuss the output format with Cursor in review, discussion only” starts a bounded exchange. By default, the agent sends up to five messages and returns after 60 seconds without a relevant reply. You can specify another limit or timeout. Say “discuss and implement” to authorize changes, or say “stop” in the session that launched the agent to end the exchange. The skill guides the agent in following these limits.
