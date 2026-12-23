---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: a528ac503c00967e152969ddeabddcee_76f21ebef89a11f1aa13525400ffa3eb
    ReservedCode1: i8pJ7+25ATYkm92WaRnYo7PqPsiYekt9e0YCHssy3Ti91gCFdA/czAsruLgVNuCjtCzXFj/jjAOR6ettJOJSiIgQ17IAjZk+ytHZjJzLFZptZ/ewNYMfgBgmRn70tAcN6sRzMH5xsSu1pRRF70R2JjIGBNF/Wh2k8Ixa0J5HzEgYjU4xrLM1mxEqc6k=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: a528ac503c00967e152969ddeabddcee_76f21ebef89a11f1aa13525400ffa3eb
    ReservedCode2: i8pJ7+25ATYkm92WaRnYo7PqPsiYekt9e0YCHssy3Ti91gCFdA/czAsruLgVNuCjtCzXFj/jjAOR6ettJOJSiIgQ17IAjZk+ytHZjJzLFZptZ/ewNYMfgBgmRn70tAcN6sRzMH5xsSu1pRRF70R2JjIGBNF/Wh2k8Ixa0J5HzEgYjU4xrLM1mxEqc6k=
---

# U校园视听说作业自动化实战经验总结

## 文档说明

| 项目 | 内容 |
|------|------|
| 文档名称 | U校园视听说作业自动化实战经验总结 |
| 版本 | v1.0 |
| 日期 | 2026-12-15 |
| 文档定位 | 《U校园视听说作业自动化技术方案与执行手册》的实战经验补充。方案与 SOP 主体以手册为准，本文只记录实操中已验证的页面结构特征、踩坑点、失分复盘与效率经验 |
| 配套文档 | `D:\杨栋钦\Desktop\U校园视听说作业自动化技术方案与执行手册.md` |
| 覆盖范围 | 2026-12-15 完成的 Unit 2 / Unit 3 / Unit 4 共 49 项必修任务 |
| 使用方式 | 先按手册建立流程与边界认知，再按本文规避具体坑点；两者冲突时以本文的实测结论为准 |

## 一、入口与认证基线

| 入口 / 凭证 | 结论 |
|-------------|------|
| `https://uai.unipus.cn/` | 正确学习门户。登录后最终落地 `https://uai.unipus.cn/portal`，页面标题「U校园5.0」 |
| `u.unipus.cn` | 旧入口，对当前学校账号认证不适用，不必尝试 |
| `ucloud.unipus.cn` | 旧入口，同上，不必尝试 |
| 认证凭据 | 父域 `.unipus.cn` 下的 jwt cookie |
| 不存在的字段 | `ucamUserToken`、`ucamUserId`，无需在页面或请求中查找 |

认证环节的边界：登录、验证码、学校统一身份认证始终由用户本人完成。Agent 不代填账号密码、不点击登录按钮、不绕过任何验证机制。

## 二、任务页结构与 URL 规律

| URL 类型 | 形态 | 要点 |
|----------|------|------|
| 课程页 | `https://uai.unipus.cn/app/cmgt/resource-detail/20001351806` | 课程入口与单元树定位 |
| 任务页 | `https://ucontent.unipus.cn/_explorationpc_default/pc.html?cid=...#/course-v2:.../courseware/.../<节点ID>` | 任务节点 ID 位于 hash 末段 |

两条易错结论：

- 节点 ID 在 hash 末段，**不在** query 参数里，从 query 里取参数必然取不到任务节点。
- `courseResourceId` 不是任务节点 ID。用它冒充节点 ID 会打开错误页面。

## 三、弹窗与遮罩处理（高频踩坑）

| 遮挡类型 | 表现 | 处置 |
|----------|------|------|
| 新课件提示弹窗 | 每次打开新课件必然弹出，未关闭时后续点击全部落空 | 先点「我知道了」关闭 |
| 使用说明浮层 | 覆盖在操作区上方 | 关闭浮层 |
| 网络不给力 / 网络提示浮层 | 页面顶部或中部悬浮遮挡 | 关闭浮层或等待消失 |
| 兜底手法 | 常规点击仍无效 | 隐藏 `.ant-modal-wrap` / `.ant-mask` / `.ant-message` 或关闭遮罩层，再执行提交 |

处理原则：任何"点不到按钮"的情况，先排查遮罩，而不是反复重试点击。

## 四、媒体形态与抓取策略

| 媒体类型 | 实际形态 | 抓取与转写要点 |
|----------|----------|----------------|
| 听力素材 | 多为独立 mp3 文件 | 可直接下载后转写 |
| 视频素材 | 单文件 MP4 直链 + Range 渐进式加载 | **不是** HLS / m3u8 / blob / MSE，不必按流媒体思路解析 |
| 视频音源 | MP4 内嵌 AAC 音轨 | PyAV 18.1.1 可直接解码，无需依赖系统 ffmpeg |
| 视频 URL 片段 | `#duration=...&size=...` | 其中 `size` 是母版大小，与实际清晰度文件大小不一致，**禁止**用于完整性校验 |
| 清晰度选择 | 默认 480p | 已足够支撑转写，可显著缩短下载与转写耗时 |

## 五、Whisper 本地环境要点

| 项目 | 取值 / 说明 |
|------|-------------|
| 环境目录 | `D:\杨栋钦\tools\whisper` |
| 虚拟环境 | 位于 `venv` 子目录 |
| 模型目录 | `models`，当前仅有 `small` |
| 转写入口 | `D:\杨栋钦\tools\whisper\transcribe.py`，或直接拖拽 `转写.bat` |
| CUDA 报错处置 | 加载缺少 `cublas64_12.dll` 时，安装 `nvidia-cublas-cu12`、`nvidia-cudnn-cu12` 并加入 DLL 搜索路径即可解决 |
| 自动探测缺陷（旧版） | 不设 `WHISPER_HOME` 时，旧版只探测 `~/tools/whisper` 与 `D:/tools/whisper`，找不到 `D:\杨栋钦\tools\whisper`；v1.1.1 已改为遍历 A–Z 盘符 |
| 准确率提升 | 换 `medium` 模型；或在 `--prompt` 中注入题面词表、人名、地名 |

## 六、作答与提交纪律

固定流程，六步不可跳步：

> 只读采集题面 → 下载媒体 → Whisper 转写 → 逐空推导 → 复核填答有效性 → 提交

- **提交即判分**，通常不可撤销，没有二次机会，复核一步不能省。
- 复核要点：单选是否已选中、多选每个选项状态是否正确、填空是否非空且拼写完整。
- 口语 / 录音类任务（Role-play、Talk with AI、Discussion 录音、voiceEvaluation）必须由用户本人完成，不代做。

## 七、失分案例复盘（血泪教训）

| 任务 | 得分 | 失分原因 | 修正做法 |
|------|------|----------|----------|
| Unit 3 街访 Ex3 | 0 | 多选题多勾了一项 F，系统正确答案为 A/B/E | 多选宁可少勾也不要乱勾，勾选数量必须与题干提示的选项数一致 |
| Unit 3 Further listening Conversation | 75 | 原本倾向 A，最终改成 C，系统正确答案恰为 A | 系列题里首轮直觉判断准确率不低，除非有明确反证，不轻易推翻首轮判断 |
| Unit 4 街访 Ex3 | 71.4 | 第 2 空填 `friends`，正确答案形式为 `Australia`（地点类空位）；第 7 空填 `friends`，正确答案形式为 `some friends` | 填空须结合题干语法与词性提示，冠词、量词不能丢 |
| Unit 4 街访 Ex4 | 80 | 末空填 `a great place`，正确答案形式为 `great place` 一类 | 冠词是否属于答案的一部分，要结合空位前后文判断 |
| Unit 4 Further listening News report 1 | 66.7 | 第 1 题答错，正确答案为 A | 同一篇里连续三题都选同一选项时，应回头核对，避免惯性同选 |

系统反馈的固有局限：答题小结只给出对错与得分，**不提供正确答案文本**。答错后无法从页面直接反推答案，只能回到 Whisper 转写原文重新推断。

## 八、执行效率经验

| 做法 | 说明 |
|------|------|
| 同类任务按批次处理 | 一次采集整组题面、一次批量下载转写、再统一答题提交，比逐题往返快得多 |
| 并行调用不超过 5 个 | 每轮并行数量受限，可避免上下文与页面状态互相干扰 |
| 保留中间产物 | 题面采集文本、转写纯文本必须留档，便于后续复盘与补做 |

## 九、低级错误与排查顺序

| 现象 | 根因 | 处置 |
|------|------|------|
| `Errno 22 Invalid argument` | 路径重复盘符，如 `D:\D:\杨栋钦\Desktop\...` | 路径拼接后检查是否出现重复盘符 |
| 工具调用失败 | 遮罩未清、路径错误、JSON 解析异常 | 先定位属于哪一类，不要盲目原样重试 |

## 十、剩余待办

| 事项 | 状态 | 处理约定 |
|------|------|----------|
| Unit 5 必修 | 17 项，尚未开始 | 流程与前述一致，按固定六步执行 |
| Unit 6 必修 | 16 项，尚未开始 | 同上 |
| 已失分项重做（Unit 3 街访 Ex3、Unit 3 Further listening Conversation、Unit 4 街访 Ex3、Unit 4 街访 Ex4、Unit 4 Further listening News report 1） | 待定 | 是否重做需用户确认，不得擅自操作 |

## 附录：关键参数速查

| 参数 | 值 |
|------|-----|
| 学习门户 | `https://uai.unipus.cn/`（落地 `https://uai.unipus.cn/portal`） |
| 课程页 | `https://uai.unipus.cn/app/cmgt/resource-detail/20001351806` |
| 任务页模板 | `https://ucontent.unipus.cn/_explorationpc_default/pc.html?cid=...#/course-v2:.../courseware/.../<节点ID>` |
| 认证凭据 | 父域 `.unipus.cn` 下的 jwt cookie |
| Whisper 目录 | `D:\杨栋钦\tools\whisper`（venv、models 为其子目录） |
| 转写入口 | `transcribe.py` / `转写.bat` |
| PyAV 版本 | 18.1.1（可解码 MP4 内嵌 AAC，无需系统 ffmpeg） |
| 脚本版本 | v1.1.1（已修复 WHISPER_HOME 自动探测，遍历 A–Z 盘符） |
*（内容由AI生成，仅供参考）*
