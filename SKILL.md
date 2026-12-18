---
name: codex-session-resume
description: 把 Codex CLI 的会话（~/.codex/sessions/**/rollout-*.jsonl）导入为 Qoder CLI 可 -r/--resume 的原生 session，实现跨工具接力。当用户用自然语言要求“列出/查看当前或所有工作区的 Codex 会话”“转换/导入指定或最新的 Codex 会话”“恢复/接力/继续/接管/resume codex 会话”，或提到 codex CLI session、rollout-*.jsonl、Codex 历史记录、跨 CLI 交接上下文时使用。调用后由 agent 自动运行脚本完成列表、筛选与转换，不要让用户手动执行命令。
---

# Codex 会话接力（resume Codex CLI session in qodercli）

将 Codex CLI 的 rollout JSONL 转换成 Qoder CLI 原生 session 文件，写入
`~/.qoder/projects/<cwd-slug>/<qoder-session-id>.jsonl`，之后用
`qodercli --resume <qoder-session-id>` 即可加载完整历史并继续对话。

Codex 原始数据只读，不会被修改。

## 自然语言触发与自动执行（必须遵守）

用户不需要自己敲脚本；只要用自然语言表达下列意图，agent 就应当加载本 SKILL，并**立即调用脚本自动完成**，不要把命令交给用户手动执行：

| 用户自然语言（示例） | 自动执行 |
| --- | --- |
| “列出当前工作区的 Codex 会话” / “看看这里有哪些 codex session” | `python3 <脚本目录>/codex_to_qoder.py list --cwd "$PWD"` |
| “列出所有 Codex 会话” / “看看别的目录的 codex 会话” | `list --all`（或 `list --cwd <指定目录>`） |
| “转换/导入指定 Codex 会话”（给了 id、id 前缀、序号、标题、路径） | `convert <对应 SESSION>`，输出结果与恢复命令 |
| “转换/导入最新（最近）的 Codex 会话” / 未指定且只有一个匹配 | `convert latest`（或在 `<cwd>` 下 `convert <唯一会话>`） |
| “恢复/接力/继续/resume 那个 Codex 会话” | 先 `convert`，再给出恢复命令（见下文“告知用户如何接力”） |
| “对当前 Codex 会话继续做 XXX” | 先 `convert`，把 `qoder_session_id` 与续跑命令交给用户，或按用户要求用非交互方式续跑 |

执行规则：

- 先解析脚本路径：优先使用**本 SKILL.md 同级目录**下的 `scripts/codex_to_qoder.py`（安装后通常为 `~/.qoder/skills/codex-session-resume/scripts/codex_to_qoder.py`，项目级为 `<project>/.agents/skills/codex-session-resume/scripts/codex_to_qoder.py`）。
- 默认工作区取当前 `PWD`；用户说“指定会话”时，按用户给的 id / id 前缀 / 标题 / 列表序号 / rollout 路径匹配；用户说“最新/最近/默认”或当前工作区只有一个会话时，直接转换，不必反问。
- 只有存在多个候选且无法从用户描述确定目标时，才先展示列表让用户选。
- 列表用 `--json` 便于准确解析也可以，但向用户展示时整理为易读的 id、标题、时间、首条消息。
- 工具调用被当前权限模式阻止时，才向用户说明权限原因并退化为给出手动命令；在正常可执行权限下必须自己完成。

## 首次安装后立即调用（同一会话，无需重启）

新机器上用户可能会说“安装 <GitHub 链接> 中的技能，并列出当前工作区的 Codex 会话”。这类请求由仓库 `README.md` 的“一句话安装并使用”协议处理；若你已把仓库拉到本地（如 `/tmp/codex-session-resume`），可直接：

```bash
bash /tmp/codex-session-resume/install.sh --list
# 或转换指定会话
bash /tmp/codex-session-resume/install.sh --convert latest --last-turns 8
```

`install.sh --list` 会先安装到 `~/.qoder/skills/codex-session-resume/`，再立即执行 `codex_to_qoder.py list --cwd "$PWD"`。安装完成后，即使**当前会话的 Skill 列表尚未刷新**，也可以直接读取安装目录下的本 `SKILL.md` 并运行其中的脚本；后续新会话会自动发现本技能。

## 脚本

脚本目录：本技能目录下的 `scripts/`（安装后通常为 `~/.qoder/skills/codex-session-resume/scripts/`；项目级安装为 `<project>/.agents/skills/codex-session-resume/scripts/`）。

- `codex_to_qoder.py list [--cwd DIR] [--all] [--json]`：列出 Codex 会话（默认只看当前目录）。
- `codex_to_qoder.py convert [SESSION] [选项]`：转换并生成 Qoder session，输出 JSON（含 `qoder_session_id`、`cwd`、`chars`、`estimated_tokens`）。
- `resume.sh [SESSION] [--cwd DIR] [-- <qodercli 参数>]`：转换后直接 `exec qodercli --resume`（一条命令搞定）。

`SESSION` 可以是完整 session id、id 前缀、rollout jsonl 路径，或 `latest`（默认，当前目录最新）。

## 标准流程（在当前 qodercli 会话中被调用时）

设本技能目录为 `SKILL_DIR`（通常是 `~/.qoder/skills/codex-session-resume`，项目级是 `<project>/.agents/skills/codex-session-resume`），或改为直接使用 `codex_to_qoder.py` 的绝对路径：

1. 查看可选会话：

```bash
python3 "$SKILL_DIR/scripts/codex_to_qoder.py" list --cwd "$PWD"
```

若匹配多个会话，展示 id、轮数、首条用户消息、goal 状态，让用户选择；用户明确给了 id/路径就直接用。

2. 转换（默认策略：保留全部人类消息与助手回复，工具输入/输出按字符预算截断，总预算约 12 万字符 ≈ 7~8 万 tokens，避免撑爆 context）：

```bash
python3 "$SKILL_DIR/scripts/codex_to_qoder.py" convert <SESSION>
# 会话很长时只导入最近几轮，或不要工具记录：
python3 "$SKILL_DIR/scripts/codex_to_qoder.py" convert <SESSION> --last-turns 8
python3 "$SKILL_DIR/scripts/codex_to_qoder.py" convert <SESSION> --no-tools
# 想要更完整（更大 token 开销）：
python3 "$SKILL_DIR/scripts/codex_to_qoder.py" convert <SESSION> --max-chars 300000 --tool-output-chars 1200
```

常用选项：`--max-chars`（总字符预算，0 不限）、`--tool-output-chars`（默认 500）、`--tool-input-chars`（默认 300）、`--last-turns N`（只导最后 N 轮用户消息）、`--no-tools`、`--out-id`、`--cwd`（session 归属工作区，默认取 codex 会话的 cwd）、`--dry-run`、`--force`。

3. 告知用户如何接力（当前会话里不要直接嵌套启动交互式 qodercli）：

```bash
# 在会话工作区交互式恢复
cd <cwd> && qodercli --resume <qoder_session_id>
# 或等价写法
qodercli -w <cwd> --resume <qoder_session_id>
# 非交互一次性续跑
qodercli -w <cwd> --resume <qoder_session_id> -p "继续未完成的工作"
# 想保留导入快照不被新对话改动，可加 --fork-session
```

也可以让用户在终端直接 `! bash ~/.qoder/skills/codex-session-resume/scripts/resume.sh <SESSION>`。

## 转换器行为

- 读取 `response_item` 历史：`message`（user/assistant 文本）、`custom_tool_call`/`function_call`/`local_shell_call` 与其 output，重建为 Qoder 的 user / assistant / tool_use / tool_result / active-leaf 事件链，并生成 `ai-title`（`[Codex] <thread_name>`）与 `last-prompt`，因此会出现在 `qodercli --list-sessions` 中。
- 自动跳过：`developer` 系统提示、`<environment_context>`、`<codex_internal_context>`（重复的 goal 续跑提示）、加密的 `reasoning`、token_usage 等噪声。Codex thread goal 的 objective/status 会写入开头的 `<codex-session-handoff>` 前置消息（作为第一条 user 消息，说明来源与截断情况）。
- `exec` 工具调用保存为 `{"code": "<JS 代码（截断）>"}`；`exec` 输出会解包 `{"output": ..., "exit_code": ...}` 只保留正文。
- 转换结果与映射记录在 `~/.qoder/codex-session-resume/index.json`（qoder_session_id → codex session 路径/工作区/字符数）。
- 每次转换生成新的 Qoder session id；重复转换不会覆盖已有会话。默认不会复用旧导入。

## 注意事项

- Qoder 按工作区 cwd 的 slug（路径中所有非字母数字字符替换为 `-`）定位 session；恢复时必须在原 cwd 或用 `-w <cwd>`，否则 `--resume` 找不到。
- 如果用户想“在本 qoder 会话里直接接力”而不新开 session，可以转换后用脚本/直接读取生成结果，或让用户提供重点；此时加载的是历史快照，后续修改仍以当前会话操作为准。
- 会话过大（> 2MB 或轮数很多）优先用 `--last-turns` 或更小的 `--max-chars`；续跑后模型若需要早期细节，可直接读原始 `~/.codex/sessions/.../rollout-*.jsonl`。
- 若 `qodercli --resume` 报错或历史空：检查 `qoder_session_path` 是否存在、cwd 是否一致（`qodercli --list-sessions` 应出现 `[Codex] ...` 标题），必要时重跑 `convert --dry-run` 看统计。
