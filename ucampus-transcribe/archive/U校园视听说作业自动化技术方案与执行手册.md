---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: a528ac503c00967e152969ddeabddcee_fa66f022f83711f1b0e9525400dc9a98
    ReservedCode1: Vpvo6yS5FiK/VG0iyLhAl6qvbLKcNXk/Y6znLWy+GXCzc5+kFnEhZbl8d/RUYc9acQP1NadJvhNyKhZebsHppps7INsmqBiGdWtcGgs6NpSpG90E2Oh7Uvfiwr9I/TBQfTtaNMU6AaEyIHyLB4GM3+5w2Eqq6imy8mrZlaB2BGts37z7Mr8vU6QuSr4=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: a528ac503c00967e152969ddeabddcee_fa66f022f83711f1b0e9525400dc9a98
    ReservedCode2: Vpvo6yS5FiK/VG0iyLhAl6qvbLKcNXk/Y6znLWy+GXCzc5+kFnEhZbl8d/RUYc9acQP1NadJvhNyKhZebsHppps7INsmqBiGdWtcGgs6NpSpG90E2Oh7Uvfiwr9I/TBQfTtaNMU6AaEyIHyLB4GM3+5w2Eqq6imy8mrZlaB2BGts37z7Mr8vU6QuSr4=
---

# U 校园（Unipus）视听说教程1 作业自动化技术方案与执行手册

> 适用对象：**接手的其他 AI / 自动化代理**
> 覆盖链路：抓题面 → 提取音频 → 本地 Whisper 转写 → 按听力原文作答 → 填入页面并提交
> 文档性质：可执行 SOP + 配套脚本说明。文中所有"实测"结论来自 2026-12-15 在真实账号会话下的一次完整走查；标注"未验证/推断"的部分需执行者自行确认后再依赖。
> 配套脚本：`ucampus_audio_transcribe.py`（同目录）

---

## 一、文档定位与能力边界（先读这一节）

### 1.1 本流程能自动化什么

| 任务形态 | 可自动化 | 说明 |
|---|---|---|
| 听力填空（short answer / 文本输入） | 是 | 音频可在无登录态下直取，转写后按原文填 |
| 听力选择、正误判断（multichoice） | 是 | 同上，转写文本 → 选项语义匹配 |
| 词汇/正误类客观题 | 是 | 页面提示词与转写文本可直接对齐 |
| 口语题（Role-play、Talk with AI、Discussion 录音） | **否** | 需真人录音 + 语音评测，脚本无法生成合规音频 |
| 视频观看类（Viewing）任务 | 部分 | 视频同样可直取，但涉及画面理解时需额外视觉分析 |
| 提交动作 | 是（但不可撤销） | 见第十一、十三章 |

### 1.2 三条不可越过的红线

1. **提交即判分，无二次确认弹窗**。点击提交前必须完成答案复核，提交后无"撤销/重做"入口（页面未提供，见 13.3）。
2. **口语与录音题一律不代做**，遇到即跳过并回报，不得伪造音频上传（页面上传接口为 `/media/user_resource/fetch`，伪造属于明显违规且易被检测）。
3. **不在脚本中写死任何账号、学号、密码、Cookie**。全部凭据走环境变量（见附录 A）。

---

## 二、前置条件与环境

| 项 | 要求 | 校验方式 |
|---|---|---|
| 浏览器登录态 | 已在 Edge/Chrome 登录 U 校园，且未过期 | 打开 `https://uai.unipus.cn` 能看到"我的教程" |
| 本机 Whisper 环境 | 目录内含 `transcribe.py` 与 `models/`，独立 venv | `WHISPER_HOME/venv/Scripts/python.exe -c "import faster_whisper"` |
| Python | 脚本只用标准库，3.8+ 均可运行；实际转写由 Whisper 环境执行 | `python ucampus_audio_transcribe.py --help` |
| GPU（推荐） | CUDA 可用时 float16 推理，10 秒语音秒级返回 | 日志出现 `[模型] 使用 GPU (float16)` |
| 网络 | 能直连 `ucontent.cdn.unipus.cn`（音频 CDN） | `Invoke-WebRequest -Method Head <音频URL>` 返回 200 |

本次实测环境基线（供对照）：Windows 11；Whisper 位于 `D:\杨栋钦\tools\whisper`；venv Python 3.11.8；faster-whisper 1.2.1 + ctranslate2 4.9.2；模型 `small`；RTX 5050 Laptop，float16 正常。

> **关于 `WHISPER_HOME`**：本机实际安装路径为 `D:\杨栋钦\tools\whisper`（内含 `transcribe.py` 与 `venv`）。脚本 v1.1.1 起即使不设 `WHISPER_HOME` 也能自动探测到该目录——其探测顺序为 `--whisper-home`/`WHISPER_HOME` → 脚本同级与上级 `whisper/` → 家目录 `tools/whisper` → 遍历 A–Z 盘符的 `<盘符>:\<当前用户名>\tools\whisper`（本机正属此情形：用户目录在 C 盘、工具目录在 D 盘）→ 兜底 `D:/tools/whisper`、`C:/tools/whisper`。命中后日志会写一行 `[Whisper] 环境目录=D:\杨栋钦\tools\whisper（自动探测…）` 或 `（来自 WHISPER_HOME）`；若报找不到，用 `--whisper-home "D:\杨栋钦\tools\whisper"` 指定即可，报错信息会逐个列出已尝试的候选路径。

---

## 三、系统地图：域名与接口分工

### 3.1 域名清单

| 域名 | 角色 | 是否需登录态 |
|---|---|---|
| `uai.unipus.cn` | 学习门户入口：我的教程、课程页、教学班 | 是 |
| `ucontent.unipus.cn` | 任务页承载 + 后端 API（取题、取进度、提交） | 是 |
| `ucontent.cdn.unipus.cn` | 媒体 CDN：音频/视频原始文件 | **否**（直接 GET 即可） |
| `ucloud.unipus.cn` | SSO 登录页（会话建立入口） | — |

关键结论：**题面与提交需要登录态，音频不需要**。因此音频下载环节可以完全脱离浏览器会话，稳定性远高于页面操作。

### 3.2 关键后端接口（实测采集，路径模式可复用）

| 用途 | 方法 | 路径 |
|---|---|---|
| 取用户 | GET | `/auth/api/user` |
| 取课程 | GET | `/course/api/course/{courseId}/default` |
| 取课程详情 | GET | `/course/api/v4/lms/course/details?courseId={courseId}` |
| 取目录树 | GET | `/course/api/v3/storyLine/getList/{courseId}` |
| **取任务内容（题面）** | GET | `/course/api/v3/content/{courseId}/{nodeId}/default` |
| 取任务进度 | GET | `/course/api/v2/course_progress/{courseId}/{nodeId}/{userId}/default` |
| 取课时进度 | GET | `/course/api/v2/course_progress/{courseId}/tasks/{nodeId}/{userId}?tasks={ids}` |
| 取用户已存答案/草稿 | GET | `/api/mobile/user_module/{courseId}/{nodeId}-review-version` |
| 取标准答案与解析 | GET | `/course/api/v3/answer/{courseId}/{nodeId}/default` |
| **提交答案** | POST | `/course/api/v3/newExploration/submit` |
| 保存用户状态 | POST | `/api/mobile/user_module/{courseId}/{nodeId}` |
| 保存组进度 | POST | `/api/mobile/user_group/{courseId}/{nodeId}/progress` |
| 作业答题记录（写/查） | POST / GET | `/ucampus/course/api/answerRecord`、`/answerRecord/status` |
| 口语录音上传 | POST | `/media/user_resource/fetch` |
| 语音评测 | POST | `/course/api/v3/voiceEvaluation` |

> 方法列中，GET/POST 归属除页面 Resource Timing 已实际捕获到的那条 `/course/api/v3/newExploration/submit` 外，其余按前端脚本 `common-*.js` 的路由 switch 命名约定（`get*` 为 GET，`save/submit/update/del` 为 POST）推断，**未逐条实测**。走接口路线前请用浏览器 DevTools 复核一次。
> 提交体关键字段：答案在 `d`，题目 ID 在 `q`，选项在 `o`，播放次数 `rnp`。

---

## 四、登录态与 Cookie

### 4.1 Cookie 名称清单（只列名称，值不入文档、不入代码）

`uai.unipus.cn` 下无 host-only Cookie，请求时携带的是 `.unipus.cn` 父域共享 Cookie，共 10 个：

| Cookie 名 | Domain | HttpOnly | 作用 |
|---|---|---|---|
| `ucamUserToken` | .unipus.cn | 否 | 用户令牌，SSO 会话主体 |
| `ucamUserId` | .unipus.cn | 否 | 用户 ID |
| `jwt` | .unipus.cn | 否 | JWT 凭证，接口鉴权常用 |
| `hostUrl` | .unipus.cn | 否 | 环境/主机标识 |
| `WithoutLoginDeviceId` | .unipus.cn | 否 | 设备标识 |
| `AFsyuFERGolRTTwfegrggT` | .unipus.cn | 否 | 风控 SDK 动态名 |
| `Y1vJ4IdorMglXdNk` | .unipus.cn | **是** | 风控 SDK 动态名 |
| `SSOExpireTime` | .unipus.cn | **是** | SSO 过期时间 |
| `sensorsdata2015jssdkcross` | .unipus.cn | 否 | 埋点 |
| `sajssdk_2015_cross_new_user` | .unipus.cn | 否 | 埋点 |

`ucontent.unipus.cn` 任务页另加 3 个：

| Cookie 名 | Domain | HttpOnly | 作用 |
|---|---|---|---|
| `ucontent` | .ucontent.unipus.cn | 否 | 子域共享标识 |
| `sessionid` | ucontent.unipus.cn | **是** | 服务端会话标识（提交接口依赖） |
| `csrftoken` | ucontent.unipus.cn | 否 | CSRF 令牌，写接口需带上 |

### 4.2 执行者必须知道的 Cookie 注意事项

1. **`sessionid` 与 `csrftoken` 是 HttpOnly/CSRF 组合**：`sessionid` 无法用 `document.cookie` 读取，必须从 DevTools → Application → Cookies（或 `Network.getCookies`）导出；`csrftoken` 可在 `document.cookie` 中读到，写接口通常要求放在请求头或表单字段。
2. **风控 SDK 的两个随机名 Cookie 会在不同会话变化**：不要把这两个名字硬编码进脚本，脚本应以"导出整串 Cookie"方式传递。
3. **`SSOExpireTime` 用于判断过期**：会话失效时门户会重定向到 `ucloud.unipus.cn` 登录页，表现为任务页空白或接口 401。
4. **凭据落地规则**：Cookie 串放环境变量 `UCAMPUS_COOKIE`，或写到本地文件后用 `UCAMPUS_COOKIE_FILE` 指向它；不得写入仓库、日志、截图。

---

## 五、课程与任务节点结构

### 5.1 课程定位

| 项 | 值 |
|---|---|
| 入口路径 | `uai.unipus.cn` → 我的教程 → 新视野大学英语（第四版）视听说教程1 |
| 课程资源 ID | `20001351806`（课程页 `https://uai.unipus.cn/app/cmgt/resource-detail/20001351806`） |
| 所属教学班课程 | 26级大英课程_26秋；班级 `24FL000191`；计分周期 2026/09/15–2026/12/31 |
| 必修任务总数 | 99（截至实测已完成 17，17.1%） |

> 课程资源 ID 与教学班是两套标识：前者定位教程内容，后者决定计分周期与成绩归属。自动化只需前者。

### 5.2 单元清单（6 个单元，结构完全一致）

| 单元 | 标题 | 实测完成情况 |
|---|---|---|
| Unit 1 | A break for fun | 必修 17/17 已完成 |
| Unit 2 | Life moments | 全部未开始 |
| Unit 3 | Wit and fit | 全部未开始 |
| Unit 4 | Relax and explore | 全部未开始 |
| Unit 5 | Get from A to B | 全部未开始 |
| Unit 6 | Wild and wonderful | 全部未开始 |

待完成必修任务 = 99 − 17 = 82 项，全部集中在 Unit 2–6。

### 5.3 单元内部结构（六单元同构，可作为遍历模板）

1. **Learning objectives**（非必修）
2. **Opening up**：Discussion 1/2
3. **Taking in**
   - Listening to China：Before you listen（Discussion、Listening skills）→ While you listen（Exercise 1–3，**必修**）→ After you listen（Discussion）
   - Viewing China：Before you view → While you view（Exercise 1/2，**必修**）→ After you view（Vocabulary、Exercise）
   - Viewing world cultures：Before you view → While you view（Exercise 1/2，**必修**）→ After you view
   - Watching street interviews：Exercise 1–4（部分必修）、Discussion 1–3
4. **Speaking out**
   - Role-play：Exercise、Speaking skills、Talk with AI 1/2（口语，不可代做）
   - Group discussion：Get ideas / Discuss and organize ideas（Step 1–3）/ Present ideas
5. **Further listening**：News report 1、News report 2、Conversation、Passage（**必修**）
6. **Wrapping up**（非必修）
7. **Unit test**：News report、Conversation、Passage（**必修**）

**节点层级**：课程 ID → 章节（courseware）→ 父节点 → 任务节点。每个可点击任务都有独立数字节点 ID，形如 `708166999002915`（15–16 位）。节点的 `base` 字段决定题型，实测样例：`short_answer`（文本框）、`multichoice`（选择/正误）。

---

## 六、任务页 URL 格式与节点 ID

### 6.1 完整形态（实测）

```
https://ucontent.unipus.cn/_explorationpc_default/pc.html
  ?cid=1849028853166047327&theme=3264FA&aitutorialId=41058
  &cloudCurriculaId=402325&schoolId=10605&source=cloud&courseResourceId=20001351806
  #/course-v2:759c72fb800222a+nhce_4_vls_1+20240205/courseware/74112efa0002750/708154d73012915/7081618eb002b7d/708166999002915
```

### 6.2 拆解

| 位置 | 值示例 | 语义 |
|---|---|---|
| query `cid` | `1849028853166047327` | 客户端/内容实例标识 |
| query `theme` | `3264FA` | 皮肤，无功能作用 |
| query `aitutorialId` | `41058` | AI 教程 ID |
| query `cloudCurriculaId` | `402325` | 云课程 ID |
| query `schoolId` | `10605` | 学校 ID |
| query `source` | `cloud` | 来源渠道 |
| query `courseResourceId` | `20001351806` | 课程资源 ID（**非任务节点**） |
| hash 段 1 | `course-v2:759c72fb800222a+nhce_4_vls_1+20240205` | courseId（接口路径中的 `{courseId}`） |
| hash 段 2–4 | `74112efa0002750 / 708154d73012915 / 7081618eb002b7d` | 章节与父级节点层级 |
| **hash 末段** | **`708166999002915`** | **任务节点 ID**（接口路径中的 `{nodeId}`） |

> **最重要的结论：节点 ID 不在 query 里，而在 hash 路由的最后一段。** 换任务只需替换 hash 末段；前三段父节点通常不变（同一小节内切换 Exercise 时）。
> 语义标注依据：hash 段的层级含义由页面组件 `taskData`（`{id, name, base}`）与接口路径 `{courseId}/{nodeId}` 对应关系推断，替换末段跳转已实测有效。

### 6.3 定位方法（三种，按可靠性排序）

1. **直接读组件数据**（最稳）：页面 React 组件的 `taskData` / `currentId` 直接给出当前节点 ID 与题型 `base`。
2. **从目录树接口拿**：`GET /course/api/v3/storyLine/getList/{courseId}`，逐节点读取 id、name、必修标记、完成状态。
3. **点目录手抄 URL**：从地址栏复制，取 hash 末段。人工取一次即可复用。

---

## 七、抓题面

### 7.1 需要抓的 5 个要素

| 要素 | 位置 | 用途 |
|---|---|---|
| Directions（指令句） | 题目区顶部 | 判断题型与作答要求 |
| 题干/提示词 | 每个空位前文本 | 决定答案的"要点锚"（如人物名 Matthew / Wang Yiwei / Raz） |
| 输入控件与结构 | `textarea` / `input` / `radio` / 拖拽区 | 决定填写路径与数量 |
| Words & tips 词汇表 | 可展开区 | 提升转写与答案的专有名词准确率 |
| 媒体元素 | `audio` / `video` 的 `src` | 交给转写环节 |

### 7.2 实测样例（Unit 2 → Listening to China → Exercise 1）

- Directions：`Listen to the report and note down the important details.`
- 结构：3 个 `textarea`（placeholder"请输入答案..."，上限 1000 字符），提示词分别为 `Matthew`、`Wang Yiwei`、`Raz`；无选项、无下拉、无拖拽。
- 题型 `base` = `short_answer`。
- Words & tips：approach / Ireland / significant / mission / Israel / diversity（每条带发音音频）。
- 播放器：00:00 / 01:45，1.0x 可调。

**推断的作答规则**：此类"按人物记录要点"题，答案不是唯一字符串，判分按要点覆盖度。填写时以转写原文中该人物对应的 2–4 个关键事实为准，保留原文措辞（不要改写成中文或同义替换）。

### 7.3 抓取实现建议

- 优先读组件数据（`taskData`、题目对象数组），而非爬 DOM 文本：DOM 文本会混入按钮、提示、解析占位。
- `textarea` 的 `maxlength` 与 placeholder 一并记录，避免提交被截断。
- 每题抓完立即落盘为结构化 JSON（题号、提示词、控件类型、题干原文），后续作答只依赖该 JSON。

---

## 八、提取媒体（CDN：音频 mp3 / 视频 mp4）

> 本章所有结论均来自实测（Unit 2 音频任务 + Unit 2 `Viewing China > While you view > Exercise 1` 视频任务）。v1.1.0 起配套脚本 `ucampus_audio_transcribe.py` 同时支持这两类媒体。

### 8.1 URL 规则（音频、视频各一套）

**音频类任务（听力）**

```
https://ucontent.cdn.unipus.cn/edx/course-v2:Unipus+nhce_4_vls_1+20240205/resource/audio/<sha1>_96k.mp3
```

| 组成 | 说明 |
|---|---|
| `course-v2:Unipus+nhce_4_vls_1+20240205` | 课程包标识（教程 + 版本日期），同一教程内固定 |
| `resource/audio/` | 音频资源目录（听力类任务的 mp3 全在这里） |
| `<sha1>` | 资源内容哈希（40 位十六进制），文件名主体 |
| `_96k.mp3` | 码率后缀，96 kbps；不同码率后缀可能不同 |

实测样例：Unit 2 主音频 `https://ucontent.cdn.unipus.cn/edx/course-v2:Unipus+nhce_4_vls_1+20240205/resource/audio/e7a4e05de7280c7eb577cb4cbe136bc5349452e5_96k.mp3`，1,269,596 字节，时长 1:45；同页 6 个词汇发音音频为同一目录下其他 sha1，单个 20–40 KB。

**视频类任务（视听）**

```
https://ucontent.cdn.unipus.cn/edx/course-v2:Unipus+nhce_4_vls_1+20240205/resource/video/<sha1>_<清晰度>.mp4
```

| 组成 | 说明 |
|---|---|
| `resource/video/` | 视频资源目录（已实测确认，不是"通常在这里"，而是视频只在这里） |
| `<sha1>` | 资源内容哈希，与音频同名规律一致 |
| `<清晰度>` | `_1080P` / `_720P` / `_480P`；**无后缀文件名 = 原始母版** |
| `.mp4` | 主格式；页面还会用 `_720P.mkv` 作 `<source>` 兜底（浏览器一般取第一条 mp4） |

三条实测结论（纠正旧描述）：

1. **视频没有配套独立 mp3**：同一 sha1 请求 `resource/audio/<sha1>_96k.mp3` 返回 **404**，音频只存在于 mp4 容器内。
2. **视频是单文件 MP4 直链 + Range 渐进式加载**：`preload="metadata"`、`Accept-Ranges: bytes`、`Range: bytes=0-1023` → `206`。网络请求里**没有** m3u8、没有 ts/m4s 分片、没有 `blob:`、没有 MSE，也没有 DRM 或签名参数。
3. **`src` 里的 `#size=` 片段不能当校验依据**：页面 `src` 形如 `..._720P.mp4#duration=188.520000&size=35868273&name=U2支教-新.mp4`，其中 `size=35868273` 是**母版**大小，而实际请求的 `_720P.mp4` 只有 32,248,159 字节。拿 `#size=` 校验长度必然误判为"下载不完整"。

实测样例（Unit 2 Exercise 1）：`_720P.mp4` = `https://ucontent.cdn.unipus.cn/edx/course-v2:Unipus+nhce_4_vls_1+20240205/resource/video/ee1eb35d977a39b92c33db81476fb74c7ba6fe5e_720P.mp4`，32,248,159 字节，`video/mp4`，`Server: tencent-cos`。同页 `poster` 是同一 URL 加 `?vframe/jpg/offset/1`（COS 截帧），属**封面**，不是媒体文件。

### 8.2 提取方法（四种，按可靠性排序）

1. **读 DOM 的 `video` 元素**（视频任务最直接）：取 `video.currentSrc` / `src` 与所有 `<source src>`。页面通常同时给出 `_720P.mp4` 与 `_720P.mkv`，取 mp4。
2. **抓网络请求**（通用兜底）：DevTools → Network → 过滤 `media`，或读 `performance.getEntriesByType('resource')` 中 `ucontent.cdn.unipus.cn` 项。实测该页共 78 条资源，其中媒体为 1 条 mp4 + 17 条词汇/题目 mp3，其余为图片与截帧。
3. **反推哈希**：已知 `sha1` 时按 8.1 拼接；哈希来自资源清单接口（`/course/api/v3/content/...` 的资源字段），不要凭空构造。
4. **配套脚本 `--page`（v1.1.0）**：`--page "<任务页URL>"` 让脚本抓 HTML 并自动提取 `resource/audio/*.mp3` 与 `resource/video/*.mp4`，同时剔除 `vframe`/`?image`/`.jpg|.png|.webp` 封面和 `.m3u8|.ts|.m4s` 分片。
   > **实测限制**：U 校园任务页是 SPA（hash 路由），直接 GET 到的是应用外壳，媒体地址由 JS 运行后动态插入 DOM。因此 `--page` 在 SPA 上可能提取到 0 条，此时脚本会给出中文提示，应改用 `--url` 直链（或方法 1/2 取到的 URL）。

### 8.3 关键事实与校验

- **CDN 不需登录态**：不带 Cookie 直接请求，mp3 与 mp4 均返回 200，`Access-Control-Allow-Origin: *`，无 302 跳转。因此下载环节可离线、可重试、可并发，不必担心会话过期；登录态只影响任务页（HTML/接口）加载。
- **必做校验**：下载后核对 `Content-Length` 与实际字节数一致、文件非 0 字节。mp3 可再用前 4 字节是否为 `ID3` 或 `\xFF\xFB` 粗判；mp4 可读 `ftyp` box 粗判（起始 4–8 字节为 `ftyp`）。
- **视频按清晰度降档省流量**：不指定清晰度时浏览器给 `_720P`（30.8 MB），而 `_480P` 只有 15.1 MB，转写用不到画面，**默认取 480P** 更划算。清晰度是否存在用 `HEAD` 探测，`404` 视为不存在（实测 `_1080P.mp4` 为 404，`_480P` / `_720P` / 无后缀母版均 200）。
- **主音频与词汇音频要分清**：同一任务页可能挂着 1 条主音频 + N 条词汇发音，抓取时用 `role` 字段区分，避免把单词发音当听力材料转写。
- **转写前先判有无音轨**：视频容器是 `ftyp / moov / mdat` 结构，音轨在 `moov` 内的 `trak`（`handler=soun`）。实测该页 mp4 有 2 条轨：`vide`（H.264，12800 Hz 时基，188.520 s）与 `soun`（AAC `mp4a`，44100 Hz，188.592 s）。若某视频只有 `vide` 轨，转写必然拿到空文本，应判为"无音频流"并跳过，而不是反复重试。

### 8.4 视频任务适配：从 MP4 抽音轨转写（v1.1.0 实测可行）

**核心结论：不需要系统 ffmpeg。** 本机（Windows 11）`where ffmpeg` 无结果，但现有 Whisper 环境自带 PyAV / faster-whisper 的音频解码栈，直接把 `.mp4` 文件交给 `transcribe.py` 即可完成转写，无需先 `ffmpeg -vn` 抽成 wav。

执行链路（与脚本行为一一对应）：

| 步骤 | 动作 | 脚本对应 |
|---|---|---|
| 1 | 取任务页 `video` 的 mp4 直链 | `--page` 或 `--url` 直链 |
| 2 | 按目标清晰度 `HEAD` 探测，默认 480P，变体缺失逐级回退 | `--video-quality 1080p\|720p\|480p\|original` |
| 3 | 下载并核对 `Content-Length`（**忽略 `#size=` 片段**） | 下载阶段内置校验，日志标"长度校验通过" |
| 4 | PyAV 探测媒体流：有无音频流、编码、采样率、时长、分辨率 | `av` 模块探测；`--no-probe` 可关闭；`--probe-python` 指定解释器 |
| 5 | 有音轨 → 直接交 `transcribe.py` 转写 mp4 | 子进程调用，与 mp3 完全同一条代码路径 |
| 6 | 无音轨 → 状态标 `no_audio_track`，给中文原因，不转写 | `index.json` 状态字段 |

一条命令跑完视频任务（`WHISPER_HOME` 可省：本机 `D:\杨栋钦\tools\whisper` 会被自动探测到；若报找不到，改用 `--whisper-home "D:\杨栋钦\tools\whisper"`）：

```powershell
$env:WHISPER_HOME = "D:\杨栋钦\tools\whisper"
python ucampus_audio_transcribe.py --url "https://ucontent.cdn.unipus.cn/edx/.../resource/video/<sha1>_720P.mp4" `
  --video-quality 480p --out .\out_u2_video --prompt "Wang Jingmei, Datang, Tengchong, Yunnan"
```

实测日志（同一命令）：

```
清晰度探测：480p:200
[计划] ... -> out_u2_video\audio\url01.mp4 [mp4_audio_track 480p]
[完成] url01.mp4 (15073562 bytes，长度校验通过)
[探测] url01.mp4 14.4 MB | 音频流=有 | aac 44100 Hz | 188.546 s | 640x360
[转写完成] url01 -> out_u2_video\text\url01.pure.txt
```

要点：

- **PyAV 是"可选增强"**：探测不到（未装 `av`）时不阻断流程，脚本会提示"跳过音轨探测"，转写照常进行。
- **转写质量与独立 mp3 一致**：mp4 内嵌的是 AAC 44.1 kHz 立体声，Whisper 直接从容器解码，无需转码降采样。
- **报告字段增强**：`index.json` / `transcripts.md` 的每条媒体记录新增 `media_type`（`mp3` / `mp4_audio_track`）、`video_quality`、`audio_stream`（`has_audio` / `audio_codec` / `sample_rate` / `duration`）、`bytes` 与 `verified`。
- **一处提醒**：本章新增的 `.mp4` 输出与字段是 v1.1.0 行为；第九章 9.2 节描述的 `audio/*.mp3` 输出结构属于 v1.0.0 音频任务口径，视频任务只是把后缀换成 `.mp4`，其余目录结构不变。

### 8.5 视频资源实测清单（Unit 2 `While you view` Exercise 1，可作回归基准）

同 sha1 `ee1eb35d977a39b92c33db81476fb74c7ba6fe5e` 的各清晰度 `HEAD` 结果：

| 候选路径 | 状态码 | Content-Type | Content-Length |
|---|---|---|---|
| `_720P.mp4`（页面 `src`） | 200 | `video/mp4` | 32,248,159 B |
| `_480P.mp4` | 200 | `video/mp4` | 15,073,562 B |
| `<无后缀>.mp4`（母版） | 200 | `video/mp4` | 35,868,273 B |
| `_1080P.mp4` | 404 | `application/xml` | — |
| `resource/audio/<sha1>_96k.mp3` | 404 | — | — |
| `_720P.m3u8` | 404 | — | — |

容器与轨道（`_720P.mp4`）：`ftyp(32) / moov(157636) / mdat(32090483)`；`trak#1 = vide / avc1 / 12800 Hz 时基 / 188.520 s`；`trak#2 = soun / mp4a(AAC) / 44100 Hz / 188.592 s`。浏览器侧佐证：静音播放 2.5 s 后 `webkitAudioDecodedByteCount` 从 0 增至 96,667，说明音轨被正常解码（非空轨/非静音轨）。

---

## 九、本地 Whisper 转写

### 9.1 直接调用（单条）

> 以下命令中的 Whisper 路径取自实测环境，执行时按本机实际安装位置替换；用配套脚本时可只设 `WHISPER_HOME`，由其自动定位。

```powershell
D:\杨栋钦\tools\whisper\venv\Scripts\python.exe D:\杨栋钦\tools\whisper\transcribe.py `
  "<音频URL或本地路径>" --model small --device cuda --language en `
  --out "<输出目录>" --prompt "Matthew, Wang Yiwei, Raz, Ireland, Israel"
```

产物三件套：

| 文件 | 内容 | 用途 |
|---|---|---|
| `<name>.txt` | 带时间戳逐句文本 + 语种/时长 | 定位答案所在时间段 |
| `<name>.pure.txt` | 纯文本无时间戳 | **作答主用** |
| `<name>.srt` | 字幕 | 需要对齐播放位置时用 |

### 9.2 批量脚本（本方案配套）

`ucampus_audio_transcribe.py` 负责"按 URL 批量下载 + 调本机 Whisper + 汇总文稿"，推荐用法：

```powershell
# 设好环境变量（凭据只在此处出现，不进代码）
$env:WHISPER_HOME = "D:\杨栋钦\tools\whisper"

# 批量：manifest 描述任务与音频
python ucampus_audio_transcribe.py --manifest tasks.json --out .\out `
  --prompt "Matthew, Wang Yiwei, Raz"

# 单条
python ucampus_audio_transcribe.py --url "<音频URL>" --out .\out

# 只有 URL 列表（每行一个 URL，或 "任务号<TAB>URL"）
python ucampus_audio_transcribe.py --urls urls.txt --out .\out

# 先看计划不执行
python ucampus_audio_transcribe.py --manifest tasks.json --out .\out --dry-run
```

输出结构：

```
out/
  audio/<任务号>[/<role>].mp3        下载的原始音频
  text/<任务号>[/<role>].txt/.pure.txt/.srt
  index.json                         机器可读索引（任务→文件→状态）
  transcripts.md                     人机共用汇总稿（每任务一节，含任务页 URL、节点 ID、原文）
  run.log                            运行日志
```

脚本特性（均已实测）：域名白名单（默认只允许 `unipus.cn` / `unipus.com`，越界需 `--allow-any-host`）；已存在文件跳过；下载重试 3 次、指数退避；并发下载（默认 4 线程）；转写走子进程复用本机 Whisper 环境；单任务失败不中断整批；退出码 0 全成功 / 1 有失败 / 2 参数或环境错误。

### 9.3 参数选择经验

| 场景 | 建议 |
|---|---|
| 英语听力（本课程主线） | `--language en`，别用 `auto`（短音频语种识别易漂移） |
| 人名/地名多 | `--prompt` 塞入题面已给的专有名词（如上面 3 个人名），准确率提升明显 |
| 语速快 / 口音重 | 升到 `--model medium`（需先下载），代价是速度 |
| 有大段静音 | 加 `--vad` 过滤空段 |
| GPU 不可用 | 保持 `--device cuda`，`transcribe.py` 会自动回退 CPU（int8），只是变慢 |

---

## 十、按原文作答（映射规则）

| 题型 `base` | 作答方式 | 判定依据 |
|---|---|---|
| `short_answer`（文本框） | 按提示词锚点，从转写原文摘取 1–4 句关键事实，保留英文原句结构 | 要点覆盖率 |
| `multichoice`（选择/正误） | 转写原文与每个选项做语义比对，取被原文直接支持的选项 | 唯一正确选项 |
| 词汇填空 | 用 Words & tips 词表 + 原文匹配 | 精确匹配 |
| 排序/匹配类 | 依原文出现顺序 | 顺序正确 |

四条硬规则：

1. **只依据转写原文作答**，不得凭常识补全。转写有同音词误差时，用题面提示词（人名、地名、数字）交叉校正。
2. **保留原文措辞**，不做同义改写或中英混写——判分多基于要点匹配，改写会掉分。
3. **数字、专有名词、单位**逐字核对（如 `01:45`、`Peking University`、`New Year`）。
4. **超过 1000 字符必被截断**：`textarea` 上限 1000，长答案先压缩到 2–3 句。

---

## 十一、填入与提交机制

### 11.1 页面侧事实（实测）

| 项 | 事实 |
|---|---|
| 提交入口 | 页面 `footer` 内唯一按钮 `<a class="btn">提 交</a>`（文案含空格） |
| 二次确认 | **无**。组件 `submitConfirmInfo()` 返回空对象 `{}`，点击即提交 |
| 判分 | **提交即判分**。提交后该区域回显"正确答案 / 你的答案 / 小题解析 / 题目解析 / 听力原文" |
| 计时限制 | 弹窗明确"本单元学习时间：无限制"，未发现倒计时 |
| 重做次数 | 页面与任务页均未出现次数限制文案；后端是否有上限**未取得证据**（未提交状态下进度接口 401） |
| 提交接口 | `POST /course/api/v3/newExploration/submit` |
| 状态联动 | 提交成功后目录树该节点由"未开始"变"已完成"；必修完成数 +1 |

### 11.2 提交前必须过的 4 项检查

1. 所有输入框均有内容，且未超 `maxlength`。
2. 答案与题面提示词一一对应（防止 3 个文本框顺序错位——这是最容易出的事故）。
3. 页面无"未保存"提示或报错 toast。
4. 当前节点 ID 与本次作答的任务一致（对照 `taskData` 或 URL 末段）。

### 11.3 提交后必须做的 3 件事

1. 读取回显的"正确答案/你的答案"，记录对错（这是唯一的判分凭据）。
2. 若全对，标记该节点完成；若有错，记录错题与正确答案（页面已给标准答案，可直接用于修正后续同源题目认知）。
3. 刷新目录树确认状态变为"已完成"；未变则说明提交未生效，需重新走流程，**不要在未确认前重复提交**。

---

## 十二、逐任务执行 SOP（主流程）

对 Unit 2–6 的每个必修任务，按以下 8 步循环执行。任何一步失败，**先记录再跳过**，不得跳步硬推。

| 步 | 动作 | 完成判据 | 失败处理 |
|---|---|---|---|
| 1 | 从目录树取下一个"未开始"必修节点，记录 `nodeId`、单元、小节、任务名、`base` | 得到 nodeId 与题型 | 目录树接口 401 → 重新登录，回到第 1 步 |
| 2 | 拼任务页 URL（替换 hash 末段），打开 | 页面标题与任务名一致 | 页面空白 → 会话失效，重登 |
| 3 | 抓题面 5 要素，落盘 JSON | JSON 含题号/提示词/控件/指令 | 抓不到 → 改读 `taskData` 组件数据 |
| 4 | 提取该页所有媒体 URL，按 role 区分主音频/发音 | 至少 1 条主音频 | 懒加载未触发 → 手动点播放后再抓 `performance` 资源 |
| 5 | 用配套脚本批量下载 + 转写，读 `transcripts.md` | `index.json` 中该任务 `status=ok` | 转写失败 → 检查 Whisper 环境；音频失败 → 重试或换码率 |
| 6 | 按第十章规则逐空填答案（先填全部，暂不提交） | 每个控件都有内容且对应正确提示词 | 答案不确定 → 用 `--prompt` 重跑转写，或用题面词汇表校正 |
| 7 | 执行 11.2 的 4 项检查 | 全通过 | 任一项不过 → 修正后重查，不提交 |
| 8 | 提交，读判分回显，刷新目录树确认状态 | 节点变"已完成" | 状态未变 → 视为未提交，排查后再决定是否重试 |

**批次建议**：每次只推进 1 个单元（16–17 个必修任务），单元末尾做一次总核对（必修完成数是否与预期一致）。切勿一次性连跑 82 项——中途会话失效或某任务判分异常会污染整批记录。

**记录模板**（每个任务一行，便于交接）：

```
单元 | 小节 | 任务名 | nodeId | 题型 | 音频数 | 转写状态 | 提交时间 | 判定 | 备注
```

---

## 十三、已知坑与边界

### 13.1 不能做 / 不该做的事

| 项 | 说明 |
|---|---|
| 口语题（Role-play / Talk with AI / Group discussion 录音） | 需真人录音并通过 `voiceEvaluation` 评测，脚本无合规产出方式，**直接跳过并回报** |
| 伪造录音上传 | 上传接口 `/media/user_resource/fetch` 存在，但伪造音频属明显违规且易被识别，禁止 |
| 无人值守连续提交 | 提交不可撤销，无人复核风险过高；每次提交前必须有人工或独立复核步骤 |
| 修改系统/浏览器配置 | 非本流程职责 |

### 13.2 容易踩的坑（实测或高概率）

1. **节点 ID 在 hash 里不在 query 里**：把 `courseResourceId` 当节点 ID 用会打不开任务。
2. **同名 Exercise 混淆**：同一小节有 Exercise 1/2，URL 末段只差几位（`708166999002915` vs `708166ad0002915`），抓错会拿错音频、答错题。
3. **词汇音频混入**：一个任务页常有 1 主 + 6 发音音频，全量转写会产出大量噪音文本，务必用 role 区分。
4. **`textarea` 上限 1000 字符**：长答案被静默截断。
5. **提交按钮文案带空格**（`提 交`）：用精确文案匹配的选择器会失效，建议用 `footer a.btn` 或结构定位。
6. **提交无二次确认**：误点即判分，任何"试探性点击"都不允许。
7. **会话失效静默化**：进度接口返回 401 但页面仍显示旧内容，容易误判"已完成"。每次进入任务前重新校验 `/auth/api/user`。
8. **转写同音词误差**：人名 `Raz` 被转成 `Ross`（实测出现过），必须用题面提示词校正后再填。
9. **必备/非必修混算**：99 是必修为准，页面 49 条是全部条目，进度百分比按必修算。
10. **`performance` 资源列表含历史请求**：可能混入上一次任务的音频 URL，判定当前任务媒体时以 `audio` 元素 `src` 为准。

### 13.3 尚未验证、需执行者自行确认的点

| 点 | 状态 |
|---|---|
| 提交次数/重做上限 | 未知。未提交状态下无法从进度接口取证。**首次提交前请先用 1 个低风险任务试提交并观察是否出现"不可再次提交"提示** |
| 各接口的 GET/POST 归属（除 submit 外） | 推断，未逐条实测 |
| 未作答时 `/course/api/v3/answer/...` 是否直接返回标准答案 | 未验证。若可返回，会大幅简化流程，但也需注意合规性 |
| 视频资源的完整 URL 规则 | 未实测，推测与音频同构（`resource/video/`） |
| 判分容错 | 未知（是否忽略大小写、标点、是否按要点计分）。建议答案保留原文标点与大小写 |

### 13.4 合规边界

本方案用于**辅助完成学习任务**。提交即产生真实成绩记录，归属当前登录账号。执行者不得：
- 替他人账号作答；
- 绕过语音评测、风控或验证机制；
- 将 Cookie、账号凭证写入脚本、日志或共享文档。

---

## 十四、异常处理速查

| 现象 | 可能原因 | 处置 |
|---|---|---|
| 任务页空白 / 白屏 | 会话过期 | 重登 `ucloud.unipus.cn`，重新导出 Cookie |
| 接口 401 | Cookie 过期或 `sessionid` 缺失 | 重新导出完整 Cookie 串 |
| 提交后目录仍"未开始" | 提交未生效或状态缓存 | 刷新目录树；仍无变化则重走第 6–8 步，不重复盲提交 |
| 音频下载 403/404 | URL 过期或 sha1 拼错 | 回页面重新抓 `audio` 的 `src`，不要猜哈希 |
| 下载到 HTML 文件 | CDN 返回错误页 | 校验前 4 字节，非音频则改用未带 Referer 的请求重试 |
| 转写全空 | 音频无语音 / 时长过短 / VAD 过激 | 关掉 `--vad` 重试；检查音频时长 |
| 转写专有名词错 | 模型 small 容量有限 | 换 `medium`，或 `--prompt` 塞人名/术语 |
| 脚本报"找不到 Whisper 环境" | 未设 `WHISPER_HOME` 且自动探测未命中；或目录内缺 `transcribe.py` | 报错会列出全部候选路径，按提示用 `--whisper-home` 指定（本机为 `D:\杨栋钦\tools\whisper`），或设 `WHISPER_HOME` |
| GPU 加载失败 | CUDA/cuDNN 缺失 | 保持 `--device cuda` 自动回退 CPU，或显式 `--device cpu` |

---

## 附录 A：环境变量清单（凭据唯一入口）

| 变量 | 必填 | 说明 |
|---|---|---|
| `UCAMPUS_COOKIE` | 否 | 完整 Cookie 串，仅当资源/接口需鉴权时使用；CDN 音频不需要 |
| `UCAMPUS_COOKIE_FILE` | 否 | 存放 Cookie 串的文件路径，优先级低于上者 |
| `WHISPER_HOME` | 否 | 本机 Whisper 目录（含 `transcribe.py`、`models/`）。本机实际为 `D:\杨栋钦\tools\whisper`；不设时脚本会自动探测（含跨盘 `<盘符>:\<用户名>\tools\whisper`），报找不到时用 `--whisper-home` 指定 |
| `WHISPER_PYTHON` | 否 | Whisper 环境的 python；缺省按 `<WHISPER_HOME>/venv/Scripts/python.exe` 探测 |
| `WHISPER_MODEL` | 否 | 默认 `small` |
| `WHISPER_DEVICE` | 否 | 默认 `cuda` |
| `WHISPER_LANGUAGE` | 否 | 默认 `en` |

> 脚本本身不含任何账号、学号、密码、Cookie 字面量；如需账号级操作，由执行方在运行环境中注入。

## 附录 B：manifest 模板

```json
{
  "course": "新视野大学英语（第四版）视听说教程1",
  "tasks": [
    {
      "id": "U2_LTC_EX1",
      "unit": "Unit 2",
      "section": "Taking in > Listening to China > While you listen",
      "name": "Exercise 1",
      "node_id": "708166999002915",
      "page_url": "https://ucontent.unipus.cn/_explorationpc_default/pc.html?...",
      "audio_url": "https://ucontent.cdn.unipus.cn/edx/course-v2:Unipus+nhce_4_vls_1+20240205/resource/audio/<sha1>_96k.mp3"
    },
    {
      "id": "U2_LTC_EX1_WORDS",
      "audios": [
        {"url": "https://.../approach_96k.mp3", "role": "approach"},
        {"url": "https://.../diversity_96k.mp3", "role": "diversity"}
      ]
    }
  ]
}
```

## 附录 C：命令速查

```powershell
# 1. 环境
$env:WHISPER_HOME = "D:\杨栋钦\tools\whisper"

# 2. 批量下载 + 转写
python ucampus_audio_transcribe.py --manifest tasks.json --out .\out --prompt "Matthew, Wang Yiwei, Raz"

# 3. 只看计划
python ucampus_audio_transcribe.py --manifest tasks.json --out .\out --dry-run

# 4. 只下载不转写
python ucampus_audio_transcribe.py --manifest tasks.json --out .\out --skip-transcribe

# 5. 单条音频直接转写（不经过批量脚本）
D:\杨栋钦\tools\whisper\venv\Scripts\python.exe D:\杨栋钦\tools\whisper\transcribe.py "<URL>" --model small --language en --out .\direct

# 6. 音频可下载性校验
Invoke-WebRequest -Method Head "<音频URL>" | Select-Object StatusCode, @{n='KB';e={[math]::Round($_.Headers.'Content-Length'/1KB,1)}}
```

## 附录 D：实测样例（可作为回归基准）

| 项 | 值 |
|---|---|
| 任务 | Unit 2 / Taking in / Listening to China / While you listen / Exercise 1 |
| 节点 ID | `708166999002915` |
| 题型 | `short_answer`（3 个 textarea，提示词 Matthew / Wang Yiwei / Raz） |
| 音频 | `.../audio/e7a4e05de7280c7eb577cb4cbe136bc5349452e5_96k.mp3`，1,269,596 字节，1:45 |
| 转写 | `small` + `--prompt "Matthew, Wang Yiwei, Raz, Ireland, Israel"`，约 24 句，可完整还原三段人物要点 |
| 已知误差 | `Raz` 末句被转写为 `Ross`，需按题面校正 |

> 若新环境跑此样例能得到结构一致的文稿，说明下载与转写链路可用，可放心推进批量。
*（内容由AI生成，仅供参考）*
