# codex-session-resume

把 **Codex CLI 的会话**（`~/.codex/sessions/**/rollout-*.jsonl`）转换为 **Qoder CLI 原生 session**，从而可以在 `qodercli` 中直接 `--resume` 继续之前的 Codex 对话，实现跨 CLI 的上下文接力。

- 纯 Python 3 标准库，无第三方依赖。
- Codex 原始 session 只读，不会被修改。
- 转换结果是 Qoder 原生 session 文件，可在 `qodercli --list-sessions` 看到，也可交互式继续对话。
- 附带 `SKILL.md`，可供 agent（qodercli / 其他支持 Agent Skills 的 CLI）自动识别并调用。

## 使用场景

1. **Codex 任务接力**：Codex 里跑了很长的实验/开发会话，想换到 qodercli 继续未完成的工作，又不想重新口头交接上下文。
2. **跨 CLI 迁移历史**：把 Codex 的对话、工具调用记录导入 Qoder，保留可追溯的历史，再让 Qoder 接力。
3. **给 agent 自动接入（自然语言触发）**：用户直接说“列出当前工作区的 Codex 会话”“转换指定 Codex 会话”“接力/resume 那个 codex 会话”，agent 通过本技能的 `SKILL.md` 自动执行列会话 → 转换 → 给出 resume 命令，无需用户手敲脚本。
4. **归档/审阅**：把 Codex rollout JSONL 转成 Qoder 可读的会话文件，方便用 `qodercli --resume` 打开查看历史。

## 30 秒上手

```bash
# 1) 安装技能（用户级，qodercli 全局可用）
./install.sh
# 或安装到某个项目： ./install.sh --project /path/to/project

# 2) 列出当前工作区的 Codex 会话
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

1. **qodercli（自动发现）**
   - 用户级：`./install.sh` → 安装到 `~/.qoder/skills/codex-session-resume/`
   - 项目级：`./install.sh --project [DIR]` → 安装到 `DIR/.agents/skills/codex-session-resume/`
   - 重启/新开会话后，skill 列表中会出现 `codex-session-resume`；用户用自然语言说“列出当前工作区的 Codex 会话”“转换指定 Codex 会话”“接力/resume/导入 codex 会话”时，agent 会自动匹配并运行脚本完成任务，不需要用户手动敲命令。

2. **其他支持 Agent Skills 的 CLI**（如 Claude Code 等）
   - 将本目录（至少 `SKILL.md` + `scripts/`）复制/软链到对应 skills 目录（例如 `~/.claude/skills/codex-session-resume/`、`~/.agents/skills/codex-session-resume/`）。

3. **没有 skill 机制的 agent**
   - 直接把 `SKILL.md` 作为工具说明加入 system prompt，或让 agent 按以下固定步骤执行：
     1. `python3 <repo>/scripts/codex_to_qoder.py list --cwd "$PWD" --json` 选会话；
     2. `python3 <repo>/scripts/codex_to_qoder.py convert <id>` 获取 `qoder_session_id`；
     3. 向用户输出 `qodercli -w <cwd> --resume <qoder_session_id>`（不要在当前 qodercli 会话内嵌套启动交互式 qodercli）。

`SKILL.md` 里写明了完整的 agent 执行流程、选项和注意事项；脚本也可以脱离 agent 直接命令行使用。

## 仓库结构

```
.
├── SKILL.md                    # Agent Skills 定义（agent 自动接入入口）
├── README.md                   # 使用场景 / 方法 / 接入说明
├── install.sh                  # 安装到 ~/.qoder/skills 或项目 .agents/skills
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

## 故障排查

- `qodercli --resume` 找不到 session：确认 cwd 与转换时一致（`qodercli --list-sessions` 应出现 `[Codex] ...` 标题），必要时用 `-w <cwd>`。
- 恢复后历史为空或报错：检查输出的 `qoder_session_path` 是否存在；用 `convert --dry-run` 查看解析统计。
- 提示 token 超限：用 `--last-turns 8`、`--no-tools` 或更小的 `--max-chars` 重新转换。
- `list` 没有列出目标会话：确认 Codex 会话的 `cwd` 与当前目录一致，或加 `--all`；也可直接传 rollout jsonl 路径。
