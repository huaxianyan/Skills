---
name: project-conventions
description: 新建或接手项目、查历史、任务收尾更新进度、维护 AGENTS.md 或准备交接时使用。也用于 GitHub 与凭据、真机操作、耗时命令、清理产物、配置环境和代码注释。仅按本次任务读取对应章节。
---

# 项目开发规范与交接

接手项目先查跨项目档案，再核对工作区和进度记录。续做同一任务时只核对变化。任务收尾按约定更新进度记录，连同改动提交推送；改到 AGENTS.md 时同步私有归档。只读咨询和评审不建档、不改文件。

## 按任务读取

执行前读取对应参考文件。只处理一项就只读该项。新建项目另有 [目录模板](references/new-project/)，交接可用 [进度模板](references/handoff-template.md)。

- [连接 GitHub、使用 SSH、读取凭据或处理泄露](references/credentials.md)
- [新建或接手项目，核对历史记录与现场](references/onboarding.md)
- [创建或更新 AGENTS.md、同步私有归档](references/project-instructions.md)
- [查阅、更新或归档进度，准备交接](references/progress.md)
- [新增或审查代码注释](references/comments.md)
- [运行耗时命令、设置超时或处理超时](references/timeouts.md)
- [操作真机、安装应用或更改设备状态](references/devices.md)
- [从设备取材，管理测试文件、缓存或构建产物](references/cleanup.md)
- [安装工具、配置环境或确定工具版本](references/environment.md)

## 操作边界

- 凭据只交给工具使用，不读取或输出私钥、令牌和口令。访问 GitHub 优先用 SSH。
- 真机重启、卸载、清除数据或修改系统状态须当次授权。覆盖安装失败先停下，不自行卸载。修改仓库保护或权限也要单独确认。
- 耗时操作先说明预期，命令设置超时。超时后按约定停下报告。仅清理本次创建且可再生的临时产物。
- 默认不写注释。确有必要时用英文说明业务背景、环境限制或非直觉取舍。
- 只提交本次改动。公开文档不写本机私有信息。交接说明现状、已完成项、阻塞项和下一步。
