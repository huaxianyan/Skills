---
name: prototype-design
description: 原型设计与评审的一体流程。先用 justskill-design 出可验证的 HTML 设计文件，再用 html-canvas 把多个方案摆上画布做对比、批注与采纳，读回反馈迭代，最后按批准的稿实现。做原型、画界面、做 A/B 方案、设计评审、把 HTML 原型摆上看板时使用。触发语句：「做个原型」「先出三版看看」「摆上看板对比」「设计评审」「这个页面怎么改」「把原型发我看看」。
---

# 原型设计

从一句想法到能评审的页面，再到可实现的稿。两个工具分工：justskill-design 管设计与改稿，html-canvas 管对比与反馈。

## 前置

- Node 22 以上。
- `justskill-design` 技能已装，命令是 `node <justskill-design>/design.mjs <verb>`。
- `html-canvas` CLI 可用：`npx --yes github:tt-a1i/html-canvas`，或 clone 后 `npm link`；也可以直接用 `node <html-canvas>/bin/html-canvas.mjs`。
- 工作目录放在项目里，产物与项目一起提交。

两个工具的完整命令见各自技能正文。本技能只列原型流程里用得到的部分。

## 什么时候走这套

- 新产品、新功能，或要改一屏的布局与流程：走。
- 改一句文案、换一个颜色、补一个状态：直接改，不拆解，也不开看板。
- 用户已经说清要什么、只差实现：跳过设计与评审，直接写代码。

## 与 justskill-design 的优先级

两个技能同时可用时，本技能是原型、多方案对比与设计评审的入口。`justskill-design` 只当命令工具用：

- 设计文件的编辑命令按它执行：`new`、`add`、`set`、`move`、`remove`、`validate`、`export`、`serve`。
- 单文件实时编辑用它的 `serve`。
- 多方案对比与评审用 `html-canvas` 看板，不走它的产品流程。
- 只改一个现有设计文件时，直接按 `justskill-design` 改，不开看板。

两份技能同时被读进来时，以本节为准。

## 六步

### 1. 想法与拆解

用一句话复述产品与用户。列出第一版的最小范围：一屏到五屏，每屏一个任务；空、加载、错误状态；每屏展示什么数据；明确不做什么。

问题控制在两三个，只问会改变屏幕的。用户已经说过的不要重复问。

### 2. 确认范围

把拆解压成一条消息，问一句「就按这个做？」。用户确认或说「你定」之后进入设计。

### 3. 出设计文件

```sh
node <justskill-design>/design.mjs new design/design.html --name home --size 390x844
node <justskill-design>/design.mjs add design/design.html --in home__root --html - <<'HTML'
<div data-id="home__card" data-type="frame" style="padding:16px"></div>
HTML
node <justskill-design>/design.mjs validate design/design.html --json
```

一屏一页，元素带 `data-id` 与 `data-type`。改动用 `set`、`move`、`remove`，不要整文件重写。画布用 `serve` 打开：

```sh
node <justskill-design>/design.mjs serve design/design.html
```

### 4. 做变体，摆上看板

方向不明确时，同一屏做二到四版。每版一个独立设计文件，方便各带各的评审元数据：

```sh
node <justskill-design>/design.mjs new design/variants/A.html --name search --size 390x844
node <justskill-design>/design.mjs new design/variants/B.html --name search --size 390x844
```

导出成独立 HTML，放进看板目录：

```sh
node <justskill-design>/design.mjs export design/variants/A.html --page search -o prototypes/01-搜索/A.html
node <justskill-design>/design.mjs export design/variants/B.html --page search -o prototypes/01-搜索/B.html
```

在每个导出文件的 `<head>` 里补评审元数据：

```html
<meta name="canvas-width" content="390">
<meta name="canvas-height" content="844">
<meta name="canvas-description" content="搜索快捷键常驻，滚动时不消失。">
<meta name="canvas-parent" content="base.html">
```

`canvas-parent` 写被比较或被继承的版本，没有就不写。看板目录里保留原始版本，不要覆盖。

开看板：

```sh
npx --yes github:tt-a1i/html-canvas ./prototypes --reuse --no-open
npx --yes github:tt-a1i/html-canvas url ./prototypes
```

把打印出的本机地址给用户，确认 `/api/board` 列出了预期文件。文件改动会自动刷新。

### 5. 读反馈，出下一版

用户在看板上标记采纳、弃用、保留，或在预览上钉批注。读回：

```sh
npx --yes github:tt-a1i/html-canvas feedback ./prototypes
```

也可以直接读 `.html-canvas/feedback.md`。

- 被采纳的版本复制成新的 `design/design.html`，作为下一轮的唯一设计源。
- 下一版从采纳稿改，新增变体的 `canvas-parent` 指向它。
- 被弃用的版本留在看板目录，方便回看。
- 决定不清楚时，指出还需要用户选的那一个点，不猜。

### 6. 收尾

`validate` 通过，按清单走一遍：计划的屏都在、状态齐全、文案与图片就位、token 一致。用户批准后，把设计文件当规格实现，不再重新设计。

## 目录

```text
design/
  design.html          # 已采纳的设计源，justskill-design 的格式
  variants/
    A.html             # 待比较的方案
    B.html
prototypes/
  01-搜索/
    A.html             # 导出的评审版，可加 canvas 元数据
    B.html
  .html-canvas/        # 看板状态，按项目决定是否入库
```

- `design/` 放设计源，`prototypes/` 放评审副本，两者不混。
- 组名用数字前缀控制顺序，例如 `01-搜索`、`02-列表`。
- 看板文件必须是自包含的 UTF-8 HTML，样式、脚本、图片都内联。
- 导出的评审文件包含源码，发给外部前确认内容可分享。

## 命令速查

| 目的 | 命令 |
| --- | --- |
| 新建设计文件 | `node <justskill-design>/design.mjs new design/design.html --name home` |
| 加元素 | `node <justskill-design>/design.mjs add design/design.html --in home__root --html -` |
| 改一处 | `node <justskill-design>/design.mjs set design/design.html home__title --text "标题"` |
| 校验 | `node <justskill-design>/design.mjs validate design/design.html --json` |
| 预览 | `node <justskill-design>/design.mjs preview design/design.html --page home` |
| 导出 | `node <justskill-design>/design.mjs export design/variants/A.html --page search -o prototypes/01-搜索/A.html` |
| 开看板 | `npx --yes github:tt-a1i/html-canvas ./prototypes --reuse --no-open` |
| 读反馈 | `npx --yes github:tt-a1i/html-canvas feedback ./prototypes` |
| 离线评审 | `npx --yes github:tt-a1i/html-canvas export ./prototypes --out review.html` |

## 边界

- 看板只读。不要用它改 HTML，也不要把 `.html-canvas/state.json` 当设计源。
- 设计源以 `design/design.html` 为准。评审副本可以带 canvas 元数据，不回写设计源。
- 一个设计文件里的页面是同一套设计的屏，不拿它当方案仓库；方案放 `design/variants/`。
- 预览可以运行脚本、可能发起网络请求，只放可信的原型。
- 导出的 `review.html` 是快照，离线改动随新副本回来，不同步回看板。

## 与相邻规范的分工

- `ui-copy`：界面文字该不该存在。
- `ui-visual-interaction`：视觉密度、容器、动效与反馈。
- `chinese-tech-writing`：文案的句子与排版。
- `android-modern-standards`：Android 组件与系统行为，不决定 Web 原型怎么画。
- `design-taste-frontend`：直接写前端页面时的视觉方向，不替代这里的评审流程。

## 来源

- 设计文件、编辑命令与产品流程取自 `justskill-design`。
- 多方案看板、批注与反馈格式取自 `html-canvas`（MIT）。
- 两者的分工与目录约定来自本机原型评审的实际流程。
