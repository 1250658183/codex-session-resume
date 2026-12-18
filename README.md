# codex-session-resume

把 **Codex CLI 的会话**（`~/.codex/sessions/**/rollout-*.jsonl`）转换为 **Qoder CLI 原生 session**，从而可以在 `qodercli` 中直接 `--resume` 继续之前的 Codex 对话，实现跨 CLI 的上下文接力。

- 纯 Python 3 标准库，无第三方依赖。
- Codex 原始 session 只读，不会被修改。
- 转换结果是 Qoder 原生 session 文件，可在 `qodercli --list-sessions` 看到，也可交互式继续对话。
- 附带 `SKILL.md`（标准 Agent Skills 格式），安装后 qodercli 可自动识别自然语言意图并执行。

## 一句话安装并使用（新机器 / 给 Agent）

在**没有安装过本技能**的电脑上，直接对 qodercli（或任何能执行命令的 Agent）说：

> 安装 https://github.com/1250658183/codex-session-resume 中的技能，并列出当前工作区的 Codex 会话。

也可以替换成其他目标，例如：

> 安装 https://github.com/1250658183/codex-session-resume 中的技能，并转换最新的 Codex 会话。

### 收到这句话的 Agent 请按此执行

1. 获取仓库（当前会话无需预先加载本技能，也无需用户手动操作）：

   ```bash
   git clone --depth 1 https://github.com/1250658183/codex-session-resume.git /tmp/codex-session-resume
   ```

2. 一条命令完成安装 + 首次调用（`install.sh --list` 会安装到 `~/.qoder/skills/codex-session-resume/` 并立即列出当前 `$PWD` 的 Codex 会话）：

   ```bash
   bash /tmp/codex-session-resume/install.sh --list
   ```

   对应其他请求：

   ```bash
   bash /tmp/codex-session-resume/install.sh --list --all
   bash /tmp/codex-session-resume/install.sh --list --cwd /path/to/workspace
   bash /tmp/codex-session-resume/install.sh --convert latest
   bash /tmp/codex-session-resume/install.sh --convert <SESSION> [转换选项]
   ```

3. 安装后继续在当前会话里响应用户的后续自然语言请求（如“转换指定会话”“接力恢复那个 Codex 会话”）：新技能通常在下一次新开会话时才会出现在 Skill 列表中；本会话若尚未刷新，**直接读取 `~/.qoder/skills/codex-session-resume/SKILL.md` 并按其中的“自然语言触发与自动执行”规则运行脚本**，不要让用户重复安装或手动敲命令。

4. 如果用户只说“安装技能”不带其他任务，执行 `bash /tmp/codex-session-resume/install.sh` 即可（安装命令会打印当前会话立即使用脚本的方法）。

不用 clone 也可以直接一行安装（脚本会自动从 GitHub 拉取仓库）：

```bash
curl -fsSL https://raw.githubusercontent.com/1250658183/codex-session-resume/main/install.sh | bash -s -- --list
```

## 使用场景

1. **Codex 任务接力**：Codex 里跑了很长的实验/开发会话，想换到 qodercli 继续未完成的工作，又不想重新口头交接上下文。
2. **跨 CLI 迁移历史**：把 Codex 的对话、工具调用记录导入 Qoder，保留可追溯的历史，再让 Qoder 接力。
3. **新机器一句话接入**：用户给出 GitHub 链接并说“安装其中的技能，并列出当前工作区的 Codex 会话”，Agent 自动完成获取仓库 → 安装 → 在本文档/`SKILL.md` 指导下立即列出会话，无需用户手动执行脚本。
4. **已安装后的自然语言交互**：用户直接说“列出当前工作区的 Codex 会话”“转换指定会话”“接力/resume 那个 Codex 会话”，agent 通过 `SKILL.md` 自动执行列会话 → 转换 → 给出 resume 命令。
5. **归档/审阅**：把 Codex rollout JSONL 转成 Qoder 可读的会话文件，方便用 `qodercli --resume` 打开查看历史。

## 安装方式

```bash
# 用户级安装：~/.qoder/skills/codex-session-resume
./install.sh

# 安装并立即列出当前工作区的 Codex 会话
./install.sh --list

# 安装并立即转换会话（参数透传给 convert）
./install.sh --convert 01a2726e-b89c-7042-8f11-891c13be92a7 --last-turns 8

# 项目级安装：<DIR>/.agents/skills/codex-session-resume（默认 DIR=$PWD）
./install.sh --project [DIR]
./install.sh --project DIR --list

# 从远程仓库安装（等价于 clone 后执行 ./install.sh）
./install.sh --url https://github.com/1250658183/codex-session-resume.git --list
```

安装选项要写在 `--list` / `--convert` 之前；`--list` / `--convert` 之后的所有参数会原样传给 `codex_to_qoder.py`。

## 30 秒上手（手动命令行）

```bash
# 1) 安装技能（用户级，qodercli 全局可用）
./install.sh

# 2) 列出当前工作区的 Codex 会话（也可以直接 ./install.sh --list 一步完成）
python3 ~/.qoder/skills/codex-session-resume/scripts/codex_to_qoder.py list --cwd "$PWD"

# 3) 转换指定会话（session id / id 前缀 / rollout jsonl 路径 / latest）
python3 ~/.qoder/skills/codex-session-resume/scripts/codex_to_qoder.py convert 01a2726e-b89c-7042-8f11-891c13be92a7
# 输出里的 qoder_session_id 就是后续 resume 用的 id

# 4) 在会话所属工作区恢复
cd /path/to/workspace && qodercli --resume <qoder_session_id>

# 或者一条命令完成“转换 + 恢复”
bash ~/.qoder/skills/codex-session-resume/scripts/resume.sh 01a2726e-b89c-7042-8f11-891c13be92a7
```

不安装也可以直接用仓库里的脚本：`python3 scripts/codex_to_qoder.py ...`。

## 用法详解

### 1. 列出 Codex 会话

```bash
python3 scripts/codex_to_qoder.py list --cwd "$PWD"   # 只看当前工作区（默认）
python3 scripts/codex_to_qoder.py list --all          # 所有工作区
python3 scripts/codex_to_qoder.py list --json         # 机器可读
```

输出包含 session id、轮数、大小、更新时间、工作区 cwd、首条用户消息、Codex goal 状态等。

### 2. 转换会话

```bash
python3 scripts/codex_to_qoder.py convert <SESSION> [选项]
```

`SESSION`：完整 session id、id 前缀、rollout jsonl 路径，或 `latest`（默认，当前目录最新）。

| 选项 | 默认 | 说明 |
| --- | --- | --- |
| `--max-chars N` | `120000` | 总字符预算（0 不限）。超出时自动按比例缩小工具输入/输出截断长度 |
| `--tool-output-chars N` | `500` | 单个工具输出最大字符数（保留头尾） |
| `--tool-input-chars N` | `300` | 单个工具输入最大字符数 |
| `--last-turns N` | `0` | 只导入最后 N 轮用户消息（0 表示全部） |
| `--no-tools` | 关 | 只保留人类消息与助手回复，不带工具调用/结果 |
| `--cwd DIR` | Codex 会话 cwd | 生成 session 归属的工作区目录 |
| `--out-id UUID` | 随机 UUID | 指定 Qoder session id |
| `--dry-run` | 关 | 只统计不写文件 |
| `--force` | 关 | 允许覆盖已存在的同 id session |
| `--include-internal` | 关 | 保留 Codex 内部 goal 续跑提示（默认跳过） |
| `--codex-home DIR` | `~/.codex` | Codex 配置根目录（或环境变量 `CODEX_HOME`） |
| `--qoder-root DIR` | `~/.qoder` | Qoder 配置根目录（或环境变量 `QODER_CONFIG_DIR`） |

转换成功输出 JSON，主要字段：

```json
{
  "qoder_session_id": "6c760939-...",
  "qoder_session_path": "/root/.qoder/projects/<slug>/<uuid>.jsonl",
  "cwd": "/path/to/workspace",
  "source_session_id": "01a2726e-...",
  "items": 1613,
  "chars": 137895,
  "estimated_tokens": 82737,
  "title": "..."
}
```

映射关系会记录在 `~/.qoder/codex-session-resume/index.json`。

### 3. 在 qodercli 中恢复

```bash
# 交互式（需在生成 session 时记录的工作区 cwd 下，或显式 -w）
cd <cwd> && qodercli --resume <qoder_session_id>
qodercli -w <cwd> --resume <qoder_session_id>

# 非交互一次性续跑
qodercli -w <cwd> --resume <qoder_session_id> -p "继续未完成的工作"

# 保留导入快照，另开分支会话
qodercli -w <cwd> --resume <qoder_session_id> --fork-session
```

也可以直接用 `scripts/resume.sh`：

```bash
bash scripts/resume.sh [SESSION] [--cwd DIR] [-- <额外 qodercli 参数>]
```

## 工作原理（方法）

Codex rollout 与 Qoder session 都是 JSONL 事件流，但结构不同。转换器读取 Codex 的 `response_item`，重建为 Qoder 的事件链：

| Codex 事件 | Qoder 事件 |
| --- | --- |
| `response_item` / `message` (role=user) | `user`（人类消息，带 `promptId`/`humanInput`） |
| `response_item` / `message` (role=assistant) | `assistant`（`text` content block） |
| `custom_tool_call`（如 `exec`） | `assistant` 的 `tool_use`（input 保存为 `{"code": "..."}`） |
| `custom_tool_call_output` | `user` 的 `tool_result`（解包 `{"output": ..., "exit_code": ...}`） |
| `function_call` / `function_call_output` | `assistant.tool_use` / `user.tool_result`（如 `clock.sleep`） |
| `local_shell_call` / `local_shell_call_output` | `assistant.tool_use` / `user.tool_result` |
| 会话元数据 | 开头 `workspace-directories` / `runtime-config` / `worktree-state`；结尾 `ai-title`（`[Codex] <thread_name>`）、`last-prompt` |

同时：

- 每个事件后写入 `active-leaf`，并用 `uuid`/`parentUuid` 串成线性分支，Qoder 才能正确加载历史。
- 第一条 user 消息是 `<codex-session-handoff>` 前置说明，标明来源 session、工作区、导入时间、截断策略，以及 Codex thread goal 的 objective/status。
- 自动跳过噪声：`developer` 系统提示、`<environment_context>`、`<codex_internal_context>` 重复 goal 续跑提示、加密的 `reasoning`、`token_usage` 等。
- 文件写入 `~/.qoder/projects/<slug>/<qoder_session_id>.jsonl`，`slug` 为 cwd 中所有非字母数字字符替换为 `-`（与 qodercli 1.2.1 一致）。
- 默认按字符预算截断工具输入/输出，避免撑爆模型 context（默认约 12 万字符 ≈ 7~8 万 tokens）；人类消息与助手文本不截断。

## 给后续 Agent 的接入说明

仓库根目录的 `SKILL.md` 就是标准 Agent Skills 格式（YAML frontmatter：`name`、`description` + Markdown 指令）。接入方式：

1. **qodercli（一句话自动发现/安装）**
   - 用户给出仓库链接并说“安装…中的技能，并列出当前工作区的 Codex 会话”时：按本文档“一句话安装并使用”执行 `install.sh --list`，安装到 `~/.qoder/skills/codex-session-resume/` 并立即完成首次调用。
   - 当前会话若未刷新 skill 列表，直接读取 `~/.qoder/skills/codex-session-resume/SKILL.md` 后按其规则执行（脚本可立即运行，不需要重启）。
   - 之后的新会话会自动发现 `codex-session-resume`；用户说“列出当前工作区的 Codex 会话”“转换指定会话”“接力/resume codex 会话”等自然语言时，agent 会自动触发。
   - 项目级安装：`./install.sh --project [DIR]` → `DIR/.agents/skills/codex-session-resume/`。

2. **其他支持 Agent Skills 的 CLI**（如 Claude Code 等）
   - 将本目录（至少 `SKILL.md` + `scripts/`）复制/软链到对应 skills 目录（例如 `~/.claude/skills/codex-session-resume/`、`~/.agents/skills/codex-session-resume/`），或用 `./install.sh --project` 安装到项目的 `.agents/skills/`。

3. **没有 skill 机制的 agent**
   - 直接把 `SKILL.md` 作为工具说明加入 system prompt，或让 agent 按以下固定步骤执行：
     1. `python3 <repo>/scripts/codex_to_qoder.py list --cwd "$PWD" --json` 选会话；
     2. `python3 <repo>/scripts/codex_to_qoder.py convert <id>` 获取 `qoder_session_id`；
     3. 向用户输出 `qodercli -w <cwd> --resume <qoder_session_id>`（不要在当前 qodercli 会话内嵌套启动交互式 qodercli）。

`SKILL.md` 里写明了完整的 agent 执行流程、自然语言意图映射、选项和注意事项；脚本也可以脱离 agent 直接命令行使用。

## 仓库结构

```
.
├── SKILL.md                    # Agent Skills 定义（agent 自动接入入口）
├── README.md                   # 一句话安装协议 / 使用场景 / 方法 / 接入说明
├── install.sh                  # 安装（本地或远程）并可立即 --list / --convert
├── LICENSE
├── scripts/
│   ├── codex_to_qoder.py       # 核心转换器：list / convert
│   └── resume.sh               # 转换并直接 exec qodercli --resume
└── tests/
    └── test_smoke.py           # 标准库 unittest 冒烟测试
```

## 测试

```bash
python3 -m unittest discover -s tests -v
```

## 兼容性与限制

- 已在 `qodercli 1.2.1`、Codex CLI `0.166.0`（`custom_tool_call`/`function_call`、`compacted`、thread goal 事件）上验证；Codex rollout 格式可能随版本变化，如遇新事件类型可在 `scripts/codex_to_qoder.py` 中扩展映射。
- 转换是**快照**：后续 Codex 侧新增内容不会自动同步到已生成的 Qoder session；需要最新进度时重新 `convert` 生成新 session（默认不会覆盖旧 session）。
- Codex 的加密 `reasoning` 与加密 compaction 内容无法还原，因此不导入；工具输入/输出默认截断，需要细节时可在续跑后读取原始 rollout 文件或增大 `--max-chars` 重新转换。
- Qoder 按工作区 cwd 的 slug 定位 session：恢复时必须在原 cwd 下或用 `qodercli -w <cwd>`，否则 `--resume` 找不到会话。
- 不修改 `~/.codex` 下的任何文件。
- `install.sh` 远程模式需要 `git`，或 `curl`/`wget` + `tar` 之一；默认分支为 `main`。

## 故障排查

- 一句话安装后当前会话没出现新 skill：这是 qodercli 技能列表在会话启动时加载所致；直接读取安装目录下的 `SKILL.md` 并运行 `scripts/codex_to_qoder.py` 即可，新开会话后会自动识别。
- 安装脚本无法拉取仓库：确认能访问 GitHub，或先手动 `git clone` 后执行本地 `./install.sh`。
- `qodercli --resume` 找不到 session：确认 cwd 与转换时一致（`qodercli --list-sessions` 应出现 `[Codex] ...` 标题），必要时用 `-w <cwd>`。
- 恢复后历史为空或报错：检查输出的 `qoder_session_path` 是否存在；用 `convert --dry-run` 查看解析统计。
- 提示 token 超限：用 `--last-turns 8`、`--no-tools` 或更小的 `--max-chars` 重新转换。
- `list` 没有列出目标会话：确认 Codex 会话的 `cwd` 与当前目录一致，或加 `--all`；也可直接传 rollout jsonl 路径。
