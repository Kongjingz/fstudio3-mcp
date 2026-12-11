# fstudio3-mcp

面向 **繁易 (Flexem) FStudio 3** 组态软件的开源 MCP Server 与工程 Skill。  
An open-source Model Context Protocol (MCP) server and engineering Skill for **Flexem FStudio 3** HMI projects.

---

## 为什么做这个项目 / Why fstudio3-mcp?

通过差分逆向真实工程（已验证 **FStudio 3 v3.0.15725.0**），繁易触摸屏工程目录完全采用**明文开放结构**，可被程序化安全读写：

| 文件 / 目录 | 格式 | 作用 |
| :--- | :--- | :--- |
| `*.fsprj` | .NET DataContract XML | 工程元数据（软件版本、样式、主题色） |
| `HMI/Frame/<Category>/*.wcfg` | UTF-8 XML (`http://schemas.flexem.com/fs/model/1`) | 画面布局、控件属性与寄存器绑定 |
| `HMI/System/ConnectInfo.cfg` | XML | 本地 HMI 与外部 PLC 通信连接配置 |
| `HMI/System/fs2.s3db` | SQLite 3 | 窗口索引（`WindowsInfo`）、变量标签（`VariableTagDetailsV2`）、报警与配方表 |

### 已验证的地址编码规则 / Verified Register Encoding
- **`LB`（本机位寄存器）**：`<RegisterId>254</RegisterId>` + `<AddressWidth>Bit</AddressWidth>`
- **`LW`（本机字寄存器）**：`<RegisterId>65791</RegisterId>` + `<AddressWidth>Word</AddressWidth>`
- **地址偏移**：偏移为 `0` 时省略 `<MainAddress>`；非零时在 `<RegisterId>` 前插入 `<MainAddress>N</MainAddress>`（严格遵循 .NET `DataContractSerializer` 字段顺序与 `xmlns:a` 命名空间声明）。

---

## 快速开始 / Quick Start

需要 Python 3.10+：

```bash
pip install -e .
```

### 配置到 AI 客户端 / MCP Client Configuration

在 **Cursor**、**Claude Code**、**Codex** 等支持 `stdio` MCP 的客户端中添加：

```json
{
  "mcpServers": {
    "fstudio3": {
      "command": "fstudio3-mcp"
    }
  }
}
```

也可将 `skills/fstudio3-hmi/SKILL.md` 复制到客户端的 Skills 目录，让 AI 在修改画面时自动遵守工业 HMI 排版与地址防冲突规范。

---

## 可用工具清单 / MCP Tools (v0.2.0)

| 工具名 | 类型 | 说明 |
| :--- | :--- | :--- |
| `inspect_project` | 只读 | 读取工程版本、主题与全部基本窗口概览 |
| `list_screens` | 只读 | 列出全部画面（`Basic` / `Common` / `Keyboard` / `System`） |
| `get_screen_controls` | 只读 | 解析指定画面中的所有控件、坐标、文本与解码后的寄存器地址 |
| `check_address_conflicts` | 只读 | 扫描全部基本窗口，输出寄存器占用清单并检测重复绑定 |
| `clone_control` | 写入 | 以已有控件为模板，在指定坐标克隆新控件，支持设置文本与新地址（如 `LB11`） |
| `set_control_address` | 写入 | 直接修改已有控件的本地寄存器地址（支持 `LB<n>` / `LW<n>`） |

---

## 开发与测试 / Development

```bash
python tests/test_smoke.py
```

## 路线图 / Roadmap

- [x] 解析工程结构、基本窗口与控件清单
- [x] 保留 .NET XML 命名空间安全克隆控件并已通过 FStudio 3 真机编译
- [x] 支持本地 `LB` / `LW` 地址解码、修改与冲突扫描
- [ ] 扩展外部 PLC 寄存器映射（Modbus / 三菱 / 汇川 / 西门子）
- [ ] 支持新建基本窗口并同步写入 `fs2.s3db` 的 `WindowsInfo`
- [ ] 支持批量读写 `VariableTagDetailsV2` 变量标签表

## License

[MIT](./LICENSE)
