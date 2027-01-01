# Agent Kit — 极简、可验证、可共享的 AI 协作套件

一套面向 **Antigravity / Codex / Claude Code** 的脱敏通用规则、精选 Skill 与零依赖检测脚本。核心理念：**少写长篇道德约束文档，多用确定性脚本和分层证据兜底**。

> 本套件**不包含**任何个人盘符、用户名、密钥、公司业务规则或特定网络限制（如计费网络下的查询限流约定）。这些私有内容请放在本地忽略文件 `rules/local-anchors.md` 中。

## 懒人一键法：直接复制提示词发给你的 Codex / Antigravity

> **建议先只读分析再合并**，不要直接覆盖你现有的全局规则。

### 场景 1：安全接入本机全局（Codex / Antigravity / Claude Code 通用）

```text
请先只读浏览 <agent-kit 路径或仓库地址> 中的 README.md、docs/methodology.md、rules/global-core.md、skills/ 和 scripts/。
按以下 3 步帮我安全接入本机，严禁直接覆盖我现有的全局配置：
1. 先检查我本机现有的全局规则（如 ~/.codex/AGENTS.md 或 Antigravity rules）、已有 skills 与 hooks，列出“保留什么、新增什么”，把我原有的个人路径/公司规则整理进 rules/local-anchors.md 保留下来；
2. 先展示合并方案并运行安装脚本的 DryRun（-DryRun / --dry-run）给我看改动清单，经我确认后再实际写入；
3. 写入完成后跑一遍自测校验结果，并简洁告诉我后续如何把 templates/ 接到我的项目里。
```

### 场景 2：不动全局，只给某个项目接入基础检测（Hook + 文档索引）

```text
请参考 <agent-kit 路径或仓库地址>/templates/，在不改动我本机全局配置的前提下，帮我给当前项目接入基础检测：
1. 接入 .agents/hooks/pre-commit 与 pre-commit-guard.py（按本项目技术栈微调，并用 git config core.hooksPath .agents/hooks 激活）；
2. 按需接入 docs-index.py 校验核心活文档的 4 字段 Frontmatter（不强行翻新历史归档）；
3. 跑通所有 --self-test，完成后停在未提交状态由我审阅。
```

## 目录结构

```text
agent-kit/
├── LICENSE                         # MIT 开源协议
├── README.md
├── docs/
│   ├── README.md                   # 由 templates/docs-index.py 自动生成的索引表
│   └── methodology.md              # 完整方法论：4 大失效模式、4 级检测演进、Docs-as-Code 与隔离
├── rules/
│   ├── global-core.md              # 通用全局铁律（反顺从、证据分级、交付纪律、2 轮熔断）
│   ├── local-anchors.example.md    # 本机私有覆盖层模板（复制为 local-anchors.md，已忽略）
│   └── orca-manager-prompt.md      # 多 Agent / Orca 总管通用 8 行系统提示词模板
├── skills/                         # 6 个高复用通用 Skill（零业务耦合）
│   ├── tdd/SKILL.md
│   ├── unslop/SKILL.md
│   ├── adversarial-review/SKILL.md
│   ├── ai-harness-audit/SKILL.md
│   ├── clarify-scope/SKILL.md
│   └── delivery-review/SKILL.md
├── templates/                      # 可直接拷进任何新项目的零依赖检测模板
│   ├── AGENTS.project.example.md   # 新项目精简 AGENTS.md 填空模板（≤ 120 行）
│   ├── pre-commit                  # 随 Git 提交的 hook 入口（配 core.hooksPath 生效）
│   ├── pre-commit-guard.py         # 密钥 / 敏感文件 / 大文件 / 文档元数据提交守卫
│   ├── docs-index.py               # 4 字段 Frontmatter 校验 + 自动生成 docs/README.md
│   └── safety-guard.py             # Agent 运行时高危命令拦截（PreToolUse）
├── mcp-presets/                    # 脱敏 MCP 配置预设与工具清单
│   ├── README.md
│   ├── general.mcp.json
│   └── gamedev-godot-blender.mcp.json
└── scripts/
    ├── install-windows.ps1         # Windows 一键安装（支持 -DryRun）
    ├── install-unix.sh             # macOS / Linux 一键安装（支持 --dry-run）
    └── audit-sanitize.py           # 共享前自动脱敏扫描脚本
```

## 3 分钟上手

### 1. （可选）创建本机私有覆盖层

复制 `rules/local-anchors.example.md` 为 `rules/local-anchors.md`（被 `.gitignore` 忽略），填入你自己的工作区路径、工具位置、个人仓提交流程或网络限制。安装脚本会自动把它拼接到全局规则末尾。

### 2. 一键安装到本机

**Windows (PowerShell 7)**：

```powershell
# 先演练预览（不修改任何本机文件）
pwsh -NoProfile -File scripts/install-windows.ps1 -DryRun

# 确认无误后正式安装
pwsh -NoProfile -File scripts/install-windows.ps1
```

**macOS / Linux**：

```bash
bash scripts/install-unix.sh --dry-run
bash scripts/install-unix.sh
```

安装脚本会：
- 将 `rules/global-core.md`（+ 可选 `rules/local-anchors.md`）同步到 Antigravity 与 Codex 全局规则文件，并核对正文 SHA-256 一致；
- 将 6 个通用 Skill 复制到对应 Skills 目录（不删除你原有的其他 Skill）；
- 将 `templates/safety-guard.py` 复制到 hooks 目录，并提示接入方式。

### 3. 在新项目中接入「基础检测 4 件套」

1. 复制 `templates/pre-commit` 与 `templates/pre-commit-guard.py` 到项目 `.agents/hooks/`；
2. 复制 `templates/docs-index.py` 到项目 `pipeline/docs-index.py`（或任意脚本目录）；
3. 执行原生 Git 命令启用受控 hook（零第三方依赖，以后随 Git 同步）：

```bash
git config core.hooksPath .agents/hooks
```

> 换新电脑克隆项目后，重新执行一次上面这条命令（或放进项目 `doctor` 脚本里自动执行）即可生效。

### 4. 配置 MCP

按场景参考 [mcp-presets/README.md](mcp-presets/README.md)。

### 5. 分享前脱敏自检

```bash
python -B scripts/audit-sanitize.py
```

## 可选生态推荐

- **`z-skills`**（`z-spec` / `z-execute` / `z-debug` / `z-explore` / `z-init` / `z-deploy`）：完整的规格驱动工作流套件。为避免版本漂移与版权混杂，本套件不直接捆绑上游正文，有需要可按上游仓库单独安装。
