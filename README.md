# fstudio3-mcp

面向 **繁易 (Flexem) FStudio 3** 组态软件的开源 MCP Server 与工程 Skill，让 AI 助手能够直接读取、生成和修改触摸屏工程。  
An open-source Model Context Protocol (MCP) server and engineering Skill for **Flexem FStudio 3** HMI projects.

---

## 核心功能 / Features

- **工程与通信解析**：一键读取 FStudio 3 工程信息、已配置的 PLC 通信设备、画面列表、控件坐标与寄存器绑定。
- **控件快速复用**：基于现有标准控件模板，在指定坐标批量克隆新按钮、数值显示等控件并自动分配唯一 ID。
- **全品牌 PLC 寄存器库**：内置 **530 种** FStudio 3 官方 PLC 驱动寄存器映射（西门子、三菱、汇川、欧姆龙、台达、Modbus 等，共 8,475 个寄存器）及本机 `LB` / `LW`，支持自动扫描全工程重复绑定冲突。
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
| `list_supported_models` | 只读 | 检索全部 105 款繁易触摸屏型号与分辨率（含 `7`=FE3370C、`10`=FE6400WE、`15`=FE6156H 快捷预设） |
| `list_supported_plcs` | 只读 | 按品牌或型号检索全部 530 种 PLC 驱动及其支持的寄存器表 |
| `create_project` | 写入 | 基于本地模板库按尺寸或型号一键新建空白工程 |
| `inspect_project` | 只读 | 读取工程版本、主题、已连接设备与基本窗口概览 |
| `list_devices` | 只读 | 读取 `ConnectInfo.cfg` 中配置的本机与外部 PLC 通信列表 |
| `list_screens` | 只读 | 列出全部画面（`Basic` / `Common` / `Keyboard` / `System`） |
| `get_screen_controls` | 只读 | 解析指定画面中的所有控件、坐标、文本与寄存器地址 |
| `read_variable_tags` | 只读 | 读取 `fs2.s3db` 中的变量标签表（`VariableTagDetailsV2` 与节点树） |
| `check_address_conflicts` | 只读 | 扫描全部基本窗口，输出寄存器占用清单并检测重复绑定 |
| `create_screen` | 写入 | 新建空白基本窗口并同步注册到工程数据库 |
| `clone_screen` | 写入 | 整页克隆已有基本窗口（含布局与控件）生成新画面 |
| `clone_control` | 写入 | 以已有控件为模板，在指定坐标克隆新控件，支持设置文本与新地址（如 `LB11`、`Device1:M11`） |
| `set_plc_ip` | 写入 | 修改网络 PLC 的 IP 地址与 TCP 端口号 |
| `set_control_address` | 写入 | 修改已有控件的寄存器地址（支持 `LB<n>`、`LW<n>`、`Device1:X<n>`、`Device1:Y<n>`、`Device1:M<n>`、`Device1:D<n>`） |

---

## 对话示例 / Example Prompts

- “读取 `D:\Projects\MachineA` 的连接设备和基本窗口 1，列出所有按钮和数值显示的坐标与地址。”
- “检查这个 FStudio 3 工程里有没有重复绑定的寄存器地址。”
- “把基本窗口 1 里的 `START` 按钮克隆到 `(330, 280)`，文本改成 `STOP`，地址绑定到 `Device1:M11`。”

---

## License

[MIT](./LICENSE)
