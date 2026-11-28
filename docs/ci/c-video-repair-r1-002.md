# C 板块 R1-002 独立验收记录

## 最新结论（2026-11-28 更新，CI 测试线 R1-002-G2）

在 G1 冻结契约（`c-video-repair-contract@0.1` / R1-002）下，针对实现候选 `7ecdd3693dafc4410f6621765eea7153736fc9d2` 的**正式冻结独立验收全部 PASS**：

- 冻结 A 留出集 H1–H5：独立验收 PASS（FROZEN）。
- 冻结 B Motion 样例 B5：独立验收 PASS（FROZEN），96 帧全部满足媒体门槛。
- 开发样例 N0、S1–S5、开发 B5：独立复核 PASS（DEVELOPMENT 限定）。
- 全量回归（格式、lint、类型、完整单元测试、Golden A/B、正式管线测试）在三套运行中全部 PASS。
- 旧报告中的 BLOCKED 为 G1 冻结前的历史结果，保留于文末历史记录章节，不计入本轮裁决。
- 本轮全部证据与下列最新 SHA 绑定；未将任何旧 SHA 的绿色结果计入本轮。

## 证据身份（SHA 绑定）

| 对象 | SHA |
| --- | --- |
| PR #2 head（CI 代码，`agent/c-ci-r1`） | `6a728fb984662d8f09a8f64119687cde415f2822` |
| 实现候选（`agent/c-impl-r1`） | `7ecdd3693dafc4410f6621765eea7153736fc9d2` |
| 冻结契约分支（`codex/r1-002-g1`） | `4a90852501e5c58ab037d0cee23cbffd6ad90aee` |
| G1 冻结记录摘要（`docs/c-video-repair/g1-freeze.json`，CI 计算的 `freeze_sha256`） | `sha256:a41ad69df296bc843d26b39c7e8d6d6b1557969e7d4dafc217c8b898d749b2ee` |
| G1 留出集封存摘要（`holdout_seal_sha256`） | `sha256:3c3d6e7f4b0bbfa431e3c0c9c8beea631ac601a9358694fd9e8dcc39569911f0` |
| G1 冻结策略摘要（`policy_sha256`） | `sha256:bea69ee8b29333903e3b96b6033da00ce9ed1c07840deee060c14b9f54233b83` |
| G1 审批绑定提案提交（`approved_proposal_commit`） | `497c08e1057ed1c1cbc6c5cc68af59c9404b4e90` |
| G1 审批记录 | `APPROVE_G1`，2026-11-27T13:43:40+08:00，`Codex planning lane (delegated by repository user)` |
| 基准 `origin/main` | `e3d9e70f0fd5f35e963ca4e7d8083bf5b8f14105`（CI 分支领先 10 个提交、落后 0） |

PR #2 当前 head 即 `6a728fb`，与三次正式运行完全一致。

## 最新正式 CI 运行

| 运行 | 工作流 | 结论 |
| --- | --- | --- |
| [45947611289](https://github.com/Hesperr233/Structured-Vector-Motion/actions/runs/45947611289) | Video repair R1（正式视频验收） | success |
| [45947611278](https://github.com/Hesperr233/Structured-Vector-Motion/actions/runs/45947611278) | CI（通用回归矩阵） | success |
| [45947611224](https://github.com/Hesperr233/Structured-Vector-Motion/actions/runs/45947611224) | Video restoration experiment | success |

三次运行均为 `pull_request` 事件、attempt 1、head SHA `6a728fb984662d8f09a8f64119687cde415f2822`、分支 `agent/c-ci-r1`，创建于 2026-11-27T05:44Z。

### 运行与步骤核验（第一阶段）

- 视频验收运行 3 个 Job 全部 success：`Video scoring and fixture self-tests`、`R1-002 candidate A and B evidence`、`Formal video repair acceptance`。
- `Formal video repair acceptance` 的三路 checkout 校验通过：CI SHA、Implementation SHA、Contract SHA 与上表逐一相等（工作流 [video-repair.yml](https://github.com/Hesperr233/Structured-Vector-Motion/blob/6a728fb984662d8f09a8f64119687cde415f2822/.github/workflows/video-repair.yml) 中固定 pin，非 `github.sha` 动态取值）。
- 通用 CI 运行 4 个矩阵 Job 全部 success：`windows-latest / Python 3.11`、`windows-latest / Python 3.12`、`ubuntu-latest / Python 3.11`、`ubuntu-latest / Python 3.12`。
- 视频实验运行 2 个 Job 全部 success：`Video fixture and oracle`、`Video codec round trip`。
- **SKIPPED：无。** 所有 Job 的全部已上报 Step 结论均为 success；不存在 `skipped`、`cancelled`、`failure` 结论。
- **NOT RUN：无。** 无任何 Job 处于未运行状态；`acceptance` Job 通过 `Check prerequisite jobs` 显式断言前置两 Job 均为 success 后执行。
- 说明：GitHub 步骤列表存在编号间隙（如 oracle Job 的 7–10、compatibility Job 的 13–20），对应 action 内部子步骤，GitHub API 不展开上报，不属于 SKIPPED 判定。

## 正式证据核验（第二阶段）

Artifact：`video-repair-acceptance-status`（id 15176270420，约 0.92 MB）与 `video-repair-r1-002-evidence`（id 15174949720，约 3.0 MB），均未过期。以下结论全部来自对 Artifact 内 `report.json`、`run-manifest.json`、`metrics.json`、`acceptance-report.json` 的独立解析。

### G1 冻结门禁

- `video-gate/g1-policy/report.json`：`overall=PASS`、`qualification=FROZEN`，`phase=policy`（`--policy-only` 预检）。
- 独立程序校验了冻结记录的完整绑定：state=`FROZEN`、schema v1、契约版本、`draft_revision=R1-002`、`APPROVE_G1` 审批、`policy_sha256` 等于冻结体规范化摘要、封存摘要一致、四份契约文档摘要逐一匹配、媒体独立解码滤镜（BT.709 tv→full RGB24）与审批一致。
- H 系列与 B 的冻结运行均复算出相同 `freeze_sha256` 与 `holdout_seal_sha256`，工具版本精确等于 G1 固定值：ubuntu-24.04、ffmpeg/ffprobe `n8.0.1-48-g0592be14ff-20260116`（libx264 core 165）、resvg `0.44.0`。

### H1–H5 冻结留出集（独立验收）

全部 `overall=PASS`，各 stage（ingest/repair/export/evaluate/repair_without_reference）退出码 0，`sealed_fixture_unchanged` PASS。M 指标与阈值（improvement 全部为 1.0）：

| 用例 | 要求指标 | 结果 | 阈值 |
| --- | --- | --- | --- |
| H1（缺陷） | M1 | PASS | 0.3 |
| H2（闪烁） | M2 | PASS | 0.3 |
| H3（拖影） | M3 | PASS | 0.3 |
| H4（组合） | M4 | PASS | 0.3 |
| H5（组合，全指标） | M1、M2、M3、M4 | 全部 PASS | 0.2 |

每例 15 项空间/时间护栏（Q1/Q9、Q7/Q8、Q10、Q2、Q3、Q4、T4、Q5、Q6、T1、T2、T3、T5、T6、T7）全部 PASS，`Q1/Q9 changed=0`（ROI 外零像素改动）。候选评分与独立 oracle 的 M1–M4 交叉核对（`candidate_score_matches_oracle_M*`）全部 PASS；该 oracle 由 CI 测试线自带的 `test_video_repair_r1_oracle.py` 实现，不导入、不调用候选评分代码。

### N0 像素不变性

`overall=PASS`（DEVELOPMENT 限定）：`no_degradation_identity` PASS（before/after 像素恒等），before.mp4 与 after.mp4 SHA 相同（`sha256:ec51e3d3702f857aa8f5925ccb14edcad7901d13b00acab4494d52edeb7336ef`），媒体检查 PASS。

### B Motion 冻结验收

`video-gate/formal-b/report.json`：`overall=PASS`、`qualification=FROZEN`。B5 用例：

- `motion_source` PASS：96 ticks（640×360、12 fps、FINAL、0 stale 帧），Document SHA 与 G1 冻结一致（`sha256:8f22b6a806194b89b9f01849db79b2889dfa8e8642f3baa28eaae7f6dd30a004`）。
- 四项 M 指标（阈值 0.2，improvement 全部 1.0）：

| 指标 | 输入值 | 输出值 | 结果 |
| --- | --- | --- | --- |
| M1（误差，DN） | 2.7518 | 0.0 | PASS |
| M2（闪烁步进，DN） | 9.1719 | 0.0 | PASS |
| M3（通道残差，DN） | 1.2944 | 0.0 | PASS |
| M4（外观方差，DN） | 3.2090 | 0.0 | PASS |

- 候选评分与独立 oracle M1–M4 交叉核对全部 PASS；`no_unresolved_pixels` PASS（0 未解析像素，repair 退出 0）；`same_environment_replay_without_reference` PASS。
- 空间/运动护栏 15 项全部 PASS；`Q1/Q9 changed=0`；B5 `Q10` 最大 ROI 变化比例 0.2340 ≤ 0.25。
- 发布的 `acceptance-report.json` 含 `independent_acceptance: true`，run_id `run:c51f258b0fda831ab080a98913047b66c879254c4cd69d80a2e7ffc5283945eb`，报告摘要 `sha256:6175614faa74c30843bb8ad8fa5948131a7a3076d432b74ba20752967eac59e1`。

### 媒体误差（独立 ffprobe + 全帧 RGB 解码）

三路媒体（before/after/comparison）逐帧误差门槛 ≤ 2.0 DN、≥ 40 dB，全部满足、无失败帧。抽样实测：H1 before 面板最大逐帧 MAE 0.933 DN、最低 PSNR 40.50 dB；B5 before 面板最大逐帧 MAE 1.384 DN、最低 PSNR 40.71 dB。容器检查（faststart、digest、MP4、流清单、编解码、尺寸、RGB8 色彩、帧数、fps、PTS、时长、rotation、完整解码、帧误差上限）14 项全为真；A 系列 24 帧 12 fps、B 系列 96 帧 12 fps，零音轨。旧报告的 BT.709 传输问题已由 G1 冻结的独立解码滤镜（`scale=in_color_matrix=bt709:in_range=tv:out_range=full,format=rgb24`）显式固定为验收基准。

### Manifest 与验收报告

每例 `run-manifest.json` 记录 `code_sha=7ecdd36…`、run_id、semantic_digest、input/mask/config/reference/run manifest 摘要与三路媒体 SHA，独立程序复算全部一致。冻结 PASS 后由 CI 独立发布程序（`video_repair_r1_publish.py`）原子写入 `acceptance-report.json` 并将 manifest 置为 `SUCCESS/last_stage=verify`；发布前复核 manifest 身份五元组（run_id、semantic_digest、metrics_sha256、clip_id、profile_id）、`unresolved_pixels=0`、媒体 SHA 与独立解码证据一致。各冻结用例验收报告摘要：H1 `sha256:7a04c968…`、H2 `sha256:b176a754…`、H3 `sha256:5219d782…`、H4 `sha256:fb6c2828…`、H5 `sha256:b726e77a…`、B5 `sha256:6175614f…`。

**特别说明：** 冻结模式（A-holdout 与 `--require-frozen` B）的独立验收完全由 CI 测试程序（`tests/test_video_repair_r1_formal.py`）执行并在通过后自行发布验收报告；该模式下**不运行候选 CLI 的 `verify` 命令**，本报告不将候选 verify 标记为已在冻结模式运行。候选 verify 仅在开发样例中以记录性探针运行（见接口回归章节）。

## A/B 产物 SHA

冻结验收 before/after 媒体摘要（comparison 及开发样例摘要见对应 report.json）：

| 用例 | before.mp4 | after.mp4 |
| --- | --- | --- |
| H1 | `sha256:0808a4b0b2cd52f32a88cd9201a4e6914c52927d9f288526bd8dcb6dbc0ba0e4` | `sha256:9b1c278ef89b960fe6337d7f1d86d7bf96228ac39f48f8b8ac4b7f4359d9cebc` |
| H2 | `sha256:0816b2a488844e632d5fc9eba124fec4296556b05c9a262dd0f9f8990477f763` | `sha256:130d5f69e65ecbf4f98a92647005f1037ba20a0ea9a48fdeaac98a6af660a48b` |
| H3 | `sha256:6db2f586147d9681c24a7a09e7ab8af46a6f36bf457ae5f21c887def32722ec1` | `sha256:96bf3de725918bd2f328da2d6feae5e6f76a08d342ef0316334db90c870cb776` |
| H4 | `sha256:e3200867dc3dfe8e3005e4d3018b09e2fcaa9d691e1cff1f992fe1f46cdacb0b` | `sha256:205ba149900e01565d2d1d41f04fbdf418ca903c9b8c4b4a45a174113e267f02` |
| H5 | `sha256:fd3cf77851267f7a80f1fab2a27fb384a4cd3b5b6245cc4f6b0210dbb64b3f8a` | `sha256:cc5bc334cce54f31023c07b26cd822b0186478fc62af1d2ab5a18a57d3642d32` |
| B5 | `sha256:a9c9b53426daef719fed53649da9bf78018a2aa404f5911a0bce8468cbd82bd4` | `sha256:d0241aaf61950334a2159d79bd4d5cf83d57f9aa86f4bc20a0643d4d6a19d57b` |

## 全量回归结果

- 通用 CI（运行 45947611278）：4 个矩阵 Job 全部 success。各 Job 均执行 ruff format --check、ruff check、pyright、`python -m unittest discover -s tests -v`（含 Golden A/B）以及 Golden D–J、样式展示、SVG 导入、Geometry Backend 冒烟。 Golden A/B 未删除、未削弱。
- 正式验收 Job 在实现 SHA 上的回归（运行 45947611289 `Run regression checks at the implementation SHA`）：在 `7ecdd36…` checkout 上断言 HEAD 相等后执行 ruff format --check、ruff check、pyright、compileall（含 `prototype/video_restoration`）、完整 unittest、以及正式 fixture/media/pipeline 三套单元测试，全部 success。
- 保留的原型兼容性回归（`compatibility.json`，17 项检查）：全部 PASS；其 `gate=BLOCKED` 为设计内行为——该回归固定使用旧 DRAFT 文档快照（`52180bd…`）的开发输入，不参与正式冻结裁决。

## 候选 verify 接口回归（第四阶段，配合实践线调查）

- **候选 verify 实际行为：** 开发样例 N0、S1–S5、开发 B5 上的候选 `verify` 一致返回退出码 7、`overall=BLOCKED`，并发布与 run-manifest 中 `acceptance_report_sha256` 摘要一致的报告（CI 校验 digest、run_id、metrics_sha256 一致，且 `(exit==0) ⟺ (status=="SUCCESS")`）。各开发用例的报告 SHA 均已记录在 development-a/b report.json 的 `candidate_verification` 字段（development-a 六项、development-b 一项）。
- **CI 独立验收程序行为：** 冻结模式下不调用候选 verify；由 `test_video_repair_r1_formal.py` 完成策略校验、checkout SHA 校验、工具版本精确比对、stage 驱动、独立 oracle 评分、独立媒体解码与护栏检查，再由 `video_repair_r1_publish.py` 在全部通过后原子发布 `independent_acceptance: true` 的验收报告。发布函数拒绝非 FROZEN、非 PASS、身份不匹配或媒体漂移的发布。
- **外部验收凭据的身份校验：** G1 审批以内容绑定方式校验——`decision=APPROVE_G1`、非空 `approved_by`、`holdout_seal_sha256` 一致、`policy_sha256` 等于冻结体规范化摘要、ISO 时间戳可解析，并绑定 `approved_proposal_commit=497c08e…`。当前契约不含独立密码学签名机制，身份主张依赖契约分支（`codex/r1-002-g1` @ `4a90852…`）上的提交溯源。等策划线决定接口（签名/凭据体系）后再添加正式门禁；本轮未降低任何既有门槛。

## 已解决缺陷（相对旧 BLOCKED 报告）

1. 契约未冻结 → G1 已冻结并经 CI 校验（state FROZEN、审批与策略摘要绑定齐全）。
2. 无正式 CI 基线与冻结阶段入口 → 三次正式运行存在且成功，`--require-frozen` 正式阶段已执行。
3. 验收必选产物缺失（before.mp4/after.mp4）→ 冻结运行的三路媒体齐备并附 SHA，`if-no-files-found: error` 生效。
4. `partial` 退出 0 的虚假成功信号 → 正式管线中 repair 允许退出码收紧为 {0,5}，冻结用例全部退出 0 且 0 未解析像素；发布语义由独立程序强制（`unresolved_pixels != 0` 拒绝发布）。
5. S2/S5 ROI 变化比例超 0.25 → 冻结与开发运行 Q10 最大 0.2340，全部 PASS。
6. M3 判定 NOT RUN、缺冻结 holdout → H3/H5 M3 以冻结封存样例实测 PASS，improvement 1.0。
7. 旧 BT.709 transfer 与草案 sRGB 不符 → G1 冻结将 BT.709 tv→full 独立解码滤镜显式定为验收基准。
8. 状态机正式语义 NOT RUN → staged ingest/repair/export/evaluate、必选产物缺失拒绝、SUCCESS 发布语义均由 CI 实测并 PASS。

## 未解决问题

1. 候选 CLI `verify` 在开发上下文返回 `BLOCKED`（退出 7）的对外语义待策划线定界；冻结验收不依赖它，但接口一致性待正式门禁。
2. 外部验收凭据目前为内容哈希绑定 + 提交溯源，无密码学签名；是否引入签名机制由策划线决定。
3. `acceptance-report.json` 中 `draft_revision` 字段名沿用于冻结后发布（值为 R1-002），命名与冻结状态的关系待契约线下次修订处理。
4. 保留的原型兼容性回归按设计仍挂 DRAFT 门禁（`gate=BLOCKED`），其切换时机由契约线决定。
5. G3 申请不在 CI 线职权内：本轮候选 `7ecdd36…` 的正式证据全部有效，满足申请前提，是否申请由策划线决定。

## 复现与工件

正式证据由 CI 在 ubuntu-24.04 上以固定工具链（ffmpeg/ffprobe `n8.0.1-48-g0592be14ff-20260116`、resvg 0.44.0、Python 3.12）产出；关键命令：

```text
python -m pip install -e "./implementation[dev,geometry,svg,trace,analysis]" "Pillow==12.3.0" "numpy==2.5.4"
python tests/test_video_repair_r1_formal.py --candidate implementation --contract contract \
  --expected-candidate-sha 7ecdd3693dafc4410f6621765eea7153736fc9d2 \
  --expected-contract-sha 4a90852501e5c58ab037d0cee23cbffd6ad90aee \
  --profile A-holdout --output video-gate/holdout-a
python tests/test_video_repair_r1_formal.py --candidate implementation --contract contract \
  --expected-candidate-sha 7ecdd3693dafc4410f6621765eea7153736fc9d2 \
  --expected-contract-sha 4a90852501e5c58ab037d0cee23cbffd6ad90aee \
  --profile B --require-frozen --output video-gate/formal-b
```

视频专项作业上传三路媒体、代表性证据、运行 manifest、指标与验收报告；必选证据缺失时 `if-no-files-found: error` 使上传失败。若实践线产生新候选，必须同步更新 `IMPLEMENTATION_SHA` 并重新执行完整正式验收；本报告结论仅对上列 SHA 组合有效。[PR #2 的运行记录](https://github.com/Hesperr233/Structured-Vector-Motion/pull/2/checks)

## 历史记录（G1 冻结前，2026-11-26 及之前）

以下为旧报告原文，结论 **BLOCKED** 属历史结果，描述的是 DRAFT 契约与候选 `a8f211b…`/CI 分支早期状态，不再反映当前裁决，仅作追溯保留。

验收结论为 **BLOCKED**。本轮已运行实践候选的开发样例与 Motion B 样例，并记录违反草案门槛的实测结果。G1 的冻结文件、留出集和正式阶段入口仍缺，当前证据不足以申请 G3。

### 证据身份（历史）

| 对象 | SHA |
| --- | --- |
| 合并的 `origin/main` | `e3d9e70f0fd5f35e963ca4e7d8083bf5b8f14105` |
| CI 线同步前 | `6f3bb8bbb70fbe29a90252757da664045a1b0c0e` |
| 合并提交 | `f1efbd4c896262d12e07b3dc919a6f3d405b5fb5` |
| 最新契约文档分支快照 | `52180bd1e71b3b23b2e7cbbe2e236b05f944f2a3`，`c-video-repair-contract@0.1 / R1-002 DRAFT` |
| 最新实践远端候选 | `a8f211bea533c2101200db620fe6d8ee47b4ecf8` |
| CI 代码 | 以各工作流工件的 `ci_sha` 为准，从实际 test checkout 读取 |

fetch 后，CI 分支比 main 多 4 个独立提交、少 16 个提交。普通 merge 保留原提交和 Golden A/B 等测试。候选和文档按完整远端 SHA 分离检出，视频专项工作流在同一次运行校验实现、契约和 CI 代码的三个 SHA。最新文档分支与 main 的四份契约文件内容相同，二者都标记 DRAFT。

### 覆盖与裁决（历史）

| 范围 | 已验证 | 正式状态 |
| --- | --- | --- |
| A / S1、S2、S3、S5 | 24 帧、256 × 256 RGB8、12 fps。分别运行缺陷、闪烁、拖影和旧组合场景，重新计算 PNG/Mask 证据和逐帧媒体误差。旧合成器的 S5 没有单独的慢漂移注入。 | FAIL。原型清单和媒体属性与草案不符。S3、S5 实际以退出 0 返回 `partial`，S2、S5 的 ROI 变化比例超过 0.25。 |
| A / N0 | 用关闭全部现有退化后的独立样例检查像素不变性和媒体。 | 像素检查 PASS。正式清单和媒体检查 FAIL。 |
| A / S4、H1–H5 | 当前无独立慢漂移样例、冻结 holdout 或固定整段拖尾评分区证据。 | BLOCKED。实际样例和正式 M3 判定 NOT RUN。 |
| B / 来源 | 从实践候选重新运行 8 秒、96 帧、12 fps、640 × 360 Document。再用 MotionEvaluator FINAL 和 SVGRenderer 独立求值，重放 resvg 0.44.0，校验无 stale、SVG、栅格及掩膜。 | 来源重放 PASS。正式 B 总体 BLOCKED。 |
| B / 修复 | 重算导出帧和掩膜摘要、检查 ROI 外和输入保护。原型修复与离线 PNG 目录物理分开。 | ROI 外像素不变 PASS。修复读取的 source manifest 仍包含 clean 和评测摘要。独立记录 46 帧、20,237 个未解析像素，`partial` 退出 0。 |
| Q/T | 独立 oracle 实现轮廓 IoU、质心、邻帧对应、梯度和时间/授权护栏，并用分析样例自测。 | 当前候选缺冻结的输出轮廓分割规则、可靠供体计数和正式阶段写域记录。相应护栏 BLOCKED。B 变化比例和未解析像素检查 FAIL。 |
| 媒体 | 独立 ffprobe 和全帧 RGB 解码检查每路 PTS、帧率、尺寸、时长、零音轨、范围、传递函数、对照双半幅、SHA、逐帧 MAE 和 PSNR。阈值分别为 ≤ 2.0 DN、≥ 40 dB。 | B 三路完整回读，旧 BT.709 transfer 与草案 sRGB transfer 不符。A 部分帧也未达到逐帧误差门槛。 |
| 状态机 | 旧格式不得作正式成功，带拒绝像素的 partial 必须返回 5。旧兼容测试继续验证输入覆盖保护、非法数据、缺工具及工具失败。 | 正式 staged ingest/repair/export/verify、必选产物缺失拒绝和 SUCCESS 发布语义 NOT RUN。缺工具时报告 BLOCKED，已实测的兼容失败保留 FAIL。 |

### 复现与工件（历史）

本地使用 Windows、Python 3.12.14、新装的完整项目 extras、FFmpeg/ffprobe 9.0.2、resvg 0.44.0。Linux 以带 SHA-256 校验的固定 FFmpeg 构建和 resvg 0.44.0 验证。以下命令在 CI 工作树运行，将候选和各个新输出目录替换为实际路径。

```text
python -m pip install --upgrade pip
python -m pip install -e ".[dev,geometry,svg,trace,analysis]"
python -m ruff format --check .
python -m ruff check .
python -m pyright
python -m compileall -q svm tests
python -m unittest discover -s tests -v
python tests/test_video_repair_candidate.py --candidate <candidate> --output <compatibility>
python tests/test_video_repair_r1_synthetic.py --candidate <candidate> --output <profile-A>
python tests/test_video_repair_r1_motion.py --candidate <candidate> --output <profile-B> --resvg resvg
```

视频专项作业保留三路媒体、代表性 PNG、采样和运行 manifest、指标、验收报告与失败日志。专项门禁保留已完成的测量和未运行项，必选证据缺失时返回非零。[PR #2 的运行记录](https://github.com/Hesperr233/Structured-Vector-Motion/pull/2/checks)
