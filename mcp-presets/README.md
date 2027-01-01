# MCP 预设与本机工具清单

按项目类型按需配置，保持最小集合，避免无关 MCP 占满工具列表和上下文。

## 1. 通用开发预设（`general.mcp.json`）

| 级别 | MCP | 用途 | 配置方式 |
|---|---|---|---|
| 推荐 | `context7` | 实时查询开源库/框架最新文档，防止 AI 编造过时 API | 直接接入远程端点 `https://mcp.context7.com/mcp`（免本地部署） |

## 2. 游戏开发预设（Godot + Blender，`gamedev-godot-blender.mcp.json`）

| 级别 | MCP | 用途 | 配置方式 |
|---|---|---|---|
| 必装 | `blender` (`blender_mcp`) | 操作本机 Blender 4.5 建模、调光、查场景与渲染 | 本机装 Blender 4.5 + 对应 Blender MCP 插件，将 JSON 中 `command` 改为安装 `blender_mcp` 的 Python 绝对路径（零云端密钥） |
| 必装 | `context7` | 查询 Godot 4.4 / Three.js / Vite / Blender Python API | 同上 |
| 选配 | `codebase-memory-mcp` | 大型代码库符号图谱与调用链检索 | 代码量变大后按需安装 |

### 游戏项目新电脑常见本机工具清单

- **必装**：Godot 4.4.1 标准版（含 `_console.exe`）、Blender 4.5、Python 3.10+、PowerShell 7 (`pwsh`)
- **按需**：`rclone`（外置大母版云同步）、`Node.js + pnpm`（Web 验证壳）、`FFmpeg`（验收视频录制）
