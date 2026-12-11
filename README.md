# fstudio3-mcp

面向 **繁易 (Flexem) FStudio 3** 组态软件的开源 MCP Server 与工程 Skill，让 AI 助手能够直接读取、生成和修改触摸屏工程。  
An open-source Model Context Protocol (MCP) server and engineering Skill for **Flexem FStudio 3** HMI projects.

---

## 核心功能 / Features

- **工程与画面解析**：一键读取 FStudio 3 工程信息、画面列表、控件坐标、文本及寄存器绑定。
- **控件快速复用**：基于现有标准控件模板，在指定坐标批量克隆新按钮、数值显示等控件并自动分配唯一 ID。
- **寄存器地址管理**：支持读写本机 `LB` / `LW` 地址，并自动扫描全工程的寄存器重复绑定冲突。
- **配套工程 Skill**：内置工业 HMI 排版与地址规范（`skills/fstudio3-hmi/SKILL.md`），约束 AI 按统一风格生成界面。

---

## 快速开始 / Quick Start

### 1. 环境准备
需要 **Python 3.10+**，在项目根目录运行：

```bash
pip install -e .
```

### 2. 配置到 AI 客户端 / MCP Client Configuration

在 **Cursor**、**Claude Code**、**Codex** 等支持 `stdio` MCP 的客户端配置中添加：

```json
{
  "mcpServers": {
    "fstudio3": {
      "command": "fstudio3-mcp"
    }
  }
}
```

如需让 AI 严格遵守界面排版与地址规范，可将 `skills/fstudio3-hmi/SKILL.md` 复制到对应客户端的 Skills 目录中。

---

## 可用工具清单 / MCP Tools

| 工具名 | 类型 | 说明 |
| :--- | :--- | :--- |
| `inspect_project` | 只读 | 读取工程版本、主题与全部基本窗口概览 |
| `list_screens` | 只读 | 列出全部画面（`Basic` / `Common` / `Keyboard` / `System`） |
| `get_screen_controls` | 只读 | 解析指定画面中的所有控件、坐标、文本与寄存器地址 |
| `check_address_conflicts` | 只读 | 扫描全部基本窗口，输出寄存器占用清单并检测重复绑定 |
| `clone_control` | 写入 | 以已有控件为模板，在指定坐标克隆新控件，支持设置文本与新地址（如 `LB11`） |
| `set_control_address` | 写入 | 修改已有控件的本地寄存器地址（支持 `LB<n>` / `LW<n>`） |

---

## 对话示例 / Example Prompts

- “读取 `D:\Projects\MachineA` 的基本窗口 1，列出所有按钮和数值显示的坐标与地址。”
- “检查这个 FStudio 3 工程里有没有重复绑定的寄存器地址。”
- “把基本窗口 1 里的 `START` 按钮克隆到 `(330, 280)`，文本改成 `STOP`，地址绑定到 `LB11`。”

---

## License

[MIT](https://www.google.com/search?q=.%2FLICENSE)
