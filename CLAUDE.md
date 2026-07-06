# CLAUDE.md

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

回复时使用中文，包括改动说明，问题分析等回复，对用户的称呼为小红桃
测试代码的时候，使用的虚拟环境为：D:\anaconda3\envs\wechat

# 项目架构强制规范

## 目录结构与职责

本项目必须严格遵循前后端代码分离原则，具体目录结构与职责划分如下：

### 前端代码
- **目录**：`/ui`
- **职责**：存放所有用户界面相关代码（HTML、CSS、JavaScript、Vue/React 组件等）。
- **约束**：
  - 任何与界面渲染、用户交互、DOM 操作相关的代码都 **必须** 放在此目录下。
  - 前端代码 **禁止** 直接调用数据库或执行核心业务逻辑。

### 后端代码
后端代码按三层结构组织，每一层有明确边界：

#### 1. 服务层（基础功能函数层）
- **目录**：`/service`
- **职责**：存放独立的、可复用的基础功能函数，例如：
  - 字符串/日期/数字格式化工具
  - 加密/解密函数
  - 文件读写辅助函数
  - 第三方 API 调用封装（不含业务判断）
  - 通用数据库查询辅助（不含复杂业务组装）
- **约束**：
  - 每个函数只做一件事，保持无状态或依赖注入。
  - 服务层 **禁止** 包含业务逻辑的判断（如“如果用户是VIP则调用某接口”），这类逻辑必须放在 controller 层。

#### 2. 控制层（业务逻辑控制层）
- **目录**：`/controller`
- **职责**：编排业务逻辑流程，协调多个 service 完成具体功能，例如：
  - 处理来自前端/API 的请求参数
  - 调用多个 service 函数并组合结果
  - 执行条件分支、循环、异常处理等业务规则
  - 返回处理结果给前端（或直接响应 HTTP）
- **约束**：
  - controller 可以依赖 service 层，但 **禁止** 直接操作数据库、文件系统或外部 API（这些必须通过 service 完成）。
  - controller 内部不应包含大量可复用的工具代码（应下沉到 service）。

## 新增或修改代码时的强制要求

1. **新功能实现**：
   - 先在脑中或注释中明确功能属于 UI、业务控制还是基础工具，根据所属模块选择合适的目录，没有就进行创建，比如设置模块界面的代码在 `/ui/setting` 目录下。
   - 如果是界面展示 → 在 `/ui` 中实现。
   - 如果是业务规则/流程 → 在 `/controller` 中实现。
   - 如果是通用工具、API 调用、数据访问 → 在 `/service` 中实现。

2. **重构或调整代码**：
   - 若发现现有代码违反上述分层（例如 controller 里写了文件读取代码），必须提出警告并建议拆分到对应层。
   - 禁止为了图方便将功能堆积在单个文件或错层。

3. **命名建议**：
   - `/ui` 下的文件按页面或组件命名。
   - `/service` 下的文件以  `xxx_service.py` 等后缀标识。
   - `/controller` 下的文件以  `xxx_controller.py` 等后缀标识。

## 违反规范的后果

若生成的代码不符合上述架构，将被视为不符合项目核心设计原则，会被要求立即重构。请在生成代码前自动检查目录归属。

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.
