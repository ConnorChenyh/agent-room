# Agent Room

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
