---
name: fstudio3-hmi
description: Flexem FStudio 3 HMI engineering skill for inspecting screens, cloning standard controls, and enforcing industrial UI layout & register conventions.
---

# FStudio 3 HMI Engineering Skill

## 1. 安全修改原则
- 修改任何 `.wcfg` 画面前，先确认目标工程已备份或处于 Git 版本控制下。
- 优先使用母版工程中的标准控件作为 `clone_control` 的模板，确保样式、字体和动作属性与企业规范一致。

## 2. 画面排版规范（以 1024x600 为例）
- **顶部状态栏**：`Y = 0 ~ 50`，放置设备名称、当前模式、系统时间、报警滚动条。
- **底部导航栏**：`Y = 540 ~ 600`，统一高度 `55px`，按钮间距 `10px`。
- **主操作区**：`Y = 60 ~ 530`，同类手动按钮对齐网格，最小触控尺寸不小于 `80 x 45`。

## 3. 地址与寄存器防冲突规则
- 操作前先调用 `get_screen_controls` 检查已有控件的 `RegisterId` 与 `DeviceId`。
- 禁止在未确认地址偏移规则的情况下覆盖未知寄存器。
