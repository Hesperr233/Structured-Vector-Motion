# SVM C 板块独立审查 R1-002-G3 · 最新候选最终审查

**结论：CHANGES_REQUIRED。候选 7ecdd36 的 G1 冻结、H1–H5 留出集、B5 Motion、三路媒体、非回归与两次 CI 运行均已独立核实为通过，但候选 CLI `verify` 命令的对外语义与冻结契约 §5 不一致（永远返回 BLOCKED），且 G1 审批人身份为普通字符串而非真实用户数字签名。上述两点需策划线/治理层定界确认后方可签收，故不给 PASS。**

本报告不继承旧报告 `docs/reviews/c-video-repair-r1-002.md`（BLOCKED @ 6d874f0）的结论。审查 Agent 仅发现、验证证据并给出结论，未修改实践线、文档线、CI 线任何文件，未合并 PR。

---

## 1. 审查对象与绑定 SHA

| 对象 | SHA | 核验 |
| --- | --- | --- |
| 基线 main | `e3d9e70f0fd5f35e963ca4e7d8083bf5b8f14105` | `git rev-parse` 一致 |
| Contract SHA | `4a90852501e5c58ab037d0cee23cbffd6ad90aee` | `codex/r1-002-g1`，`git cat-file -t` = commit |
| Implementation SHA | `7ecdd3693dafc4410f6621765eea7153736fc9d2` | `origin/agent/c-impl-r1`，已推送 |
| CI SHA | `6a728fb984662d8f09a8f64119687cde415f2822` | `agent/c-ci-r1` 历史，两 CI run head_sha 一致 |

三个 SHA 均已 `git cat-file -t` 确认为 `commit`。CI 工作流 `video-repair.yml` 固定 `IMPLEMENTATION_SHA=7ecdd36…`、`CONTRACT_SHA=4a90852…`（非 `github.sha` 动态取值），与任务给定一致。

### 1.1 CI Run URL

| Run | 工作流 | head_sha | 结论 |
| --- | --- | --- | --- |
| [45947611289](https://github.com/Hesperr233/Structured-Vector-Motion/actions/runs/45947611289) | Video repair R1 | `6a728fb…` | success |
| [45947611278](https://github.com/Hesperr233/Structured-Vector-Motion/actions/runs/45947611278) | CI（通用回归矩阵） | `6a728fb…` | success |

两 run 均经 GitHub API（curl）独立核验：`event=pull_request`、`status=completed`、`conclusion=success`、`head_branch=agent/c-ci-r1`、`head_sha=6a728fb984662d8f09a8f64119687cde415f2822`。注意：PR #2 当前 head 已推进到 `56e6de76`（在 `6a728fb9` 之后追加了报告更新提交），但两 run 的 head_sha 仍为任务指定的 `6a728fb9`。

### 1.2 G1 Seal SHA 与冻结记录摘要

| 字段 | SHA | 独立核验 |
| --- | --- | --- |
| holdout_seal_sha256 | `sha256:3c3d6e7f4b0bbfa431e3c0c9c8beea631ac601a9358694fd9e8dcc39569911f0` | = `g1-holdout-seal.json` 字节 SHA（`Get-FileHash` 一致） |
| document_sha256 | `sha256:8f22b6a806194b89b9f01849db79b2889dfa8e8642f3baa28eaae7f6dd30a004` | = `document.svm.json` 字节 SHA（一致） |
| freeze_sha256（g1-freeze.json 字节） | `sha256:a41ad69df296bc843d26b39c7e8d6d6b1557969e7d4dafc217c8b898d749b2ee` | = `g1-freeze.json` 字节 SHA（一致，与 CI 报告同） |
| policy_sha256 | `sha256:bea69ee8b29333903e3b96b6033da00ce9ed1c07840deee060c14b9f54233b83` | 见 §2 说明 |

### 1.3 B5 三路媒体与工件 SHA（冻结正式样例）

| 工件 | SHA-256 |
| --- | --- |
| before.mp4 | `sha256:a9c9b53426daef719fed53649da9bf78018a2aa404f5911a0bce8468cbd82bd4` |
| after.mp4 | `sha256:d0241aaf61950334a2159d79bd4d5cf83d57f9aa86f4bc20a0643d4d6a19d57b` |
| comparison.mp4 | `sha256:bc7081cfe5c757d5952a59a5893a628ad2163aef01c5f20e507e3d775ac25cf2` |
| run-manifest.json | `sha256:ebce3efebb4bbdc6789d3143d5893a30faf0b6b2ffcb410af8e2132c075069fa`（metrics_sha256 字段） |
| metrics.json | `sha256:ebce3efebb4bbdc6789d3143d5893a30faf0b6b2ffcb410af8e2132c075069fa` |
| acceptance-report.json | `sha256:6175614faa74c30843bb8ad8fa5948131a7a3076d432b74ba20752967eac59e1` |

B5 `run_id=run:c51f258b0fda831ab080a98913047b66c879254c4cd69d80a2e7ffc5283945eb`，`code_sha=7ecdd36…`，`contract_state=FROZEN`，`acceptance_status=PASS`，`last_stage=verify`，`unresolved_pixels=0`，`media_verified=true`。

---

## 2. A · G1 核验 — 冻结成立，但审批人身份需注明

`g1-freeze.json`（@ `4a90852`）关键事实：

- `state=FROZEN`，`approval.decision=APPROVE_G1`，`approved_at=2026-11-27T13:43:40+08:00`。
- `holdout_seal_sha256` 与 `g1-holdout-seal.json` 字节 SHA 一致（§1.2 已独立复算）。
- `document_sha256` 与 `document.svm.json` 字节 SHA 一致（§1.2 已独立复算）。
- `motion`：96 tick（0–95）、12 ticks/s、640×360、`quality=FINAL`、`stale_frames=0`。
- 固定工具：Linux `ubuntu-24.04` + ffmpeg/ffprobe `n8.0.1-48-g0592be14ff-20260116`（libx264 core 165）+ resvg `0.44.0`；Windows 校准 ffmpeg `9.0.2-essentials_build`。
- 阈值：M1–M4 单项 ≥30%（0.3）、组合 ≥20%（0.2）、媒体 MAE ≤2.0 DN、PSNR ≥40 dB。
- H1–H5 的 `config_sha256`、`bundle_digest`、`input_sha256`、`reference_sha256` 在 `g1-holdout-seal.json` 与 CI `holdout-a/report.json` 中逐一一致（抽查 H1/H3/H5 通过）。

**G1 核验结论：冻结记录自洽、摘要可独立复算。**

**必须注明的身份点（P2-1）**：`approval.approved_by = "Codex planning lane (delegated by repository user)"`。这是普通字符串，不是真实用户的数字签名或受保护身份的密码学凭证。当前契约不含独立签名机制，身份主张依赖 `codex/r1-002-g1` 分支的提交溯源。若项目治理要求真实用户身份确认，此项需单独确认，不能把字符串验证等同于数字签名。

**policy_sha256 说明**：`g1-freeze.json` 未给出 policy 文件的独立路径；`policy_sha256` 为冻结体规范化摘要（CI 报告与 interface-analysis 均如此表述）。本审查以字节级复算了 holdout seal、document、freeze 三份摘要并一致；policy 摘要的规范化投影算法未在本审查中独立重实现，作为记录项保留。

---

## 3. B · 实践核验 — PASS（冻结留出集 + B5）

依据 CI 冻结证据（`official-gate/video-gate/`）与本审查独立复核：

- **H1–H5 冻结留出集**：`holdout-a/report.json` `overall=PASS`、`qualification=FROZEN`；H1（M1）、H2（M2）、H3（M3）、H4（M4）、H5（M1–M4）各自 `overall=PASS`，`code_sha=7ecdd36…`，各 `run_id`、`semantic_digest`、`metrics_sha256`、`acceptance_report_sha256` 齐备。
- 指标改善：M1–M4 修复后均为 0（improvement 1.0），输入值见 CI 报告（如 B5 M1 2.75→0、M2 9.17→0、M3 1.29→0、M4 3.21→0）。
- **B5**：`formal-b/report.json` `overall=PASS`、`qualification=FROZEN`；96 ticks FINAL、0 stale、0 unresolved；15 项空间/运动护栏（Q/T）全 PASS，`Q1/Q9 changed=0`（ROI 外零变化）、Q10 变化比例 ≤0.25。
- 五阶段 `ingest/repair/export/evaluate` 退出码 0；冻结验收由 CI 独立发布器写 `acceptance-report.json` 并置 manifest `SUCCESS`。
- 数据安全：CI 隔离重跑（参考移出后重跑）`sealed_fixture_unchanged`、输入工件未变、`repair_without_reference` 均 PASS；候选评分与独立 oracle M1–M4 交叉核对（容差 1e-9）全 PASS。

**实践核验结论：PASS。**

---

## 4. C · 媒体核验 — PASS（本审查独立执行）

用 G1 冻结的独立解码滤镜（`scale=in_color_matrix=bt709:in_range=tv:out_range=full,format=rgb24`）对 B5 三路媒体完整解码：

| 项 | before.mp4 | after.mp4 | comparison.mp4 |
| --- | --- | --- | --- |
| 编码/像素格式 | h264 / yuv420p | h264 / yuv420p | h264 / yuv420p |
| 尺寸 | 640×360 | 640×360 | 1280×360 |
| 帧数 / fps / 时长 | 96 / 12/1 / 8.0s | 96 / 12/1 / 8.0s | 96 / 12/1 / 8.0s |
| 范围/矩阵/transfer | tv / bt709 / iec61966-2-1 | tv / bt709 / iec61966-2-1 | tv / bt709 / iec61966-2-1 |
| 完整解码（-xerror） | 通过，66355200 字节 | 通过，66355200 字节 | 通过，132710400 字节 |

三路同步核验：comparison 左半幅 vs before 逐帧 maxMAE=0.105 DN、右半幅 vs after 逐帧 maxMAE=0.087 DN（两次独立编码的量化差，远低于门槛）；before vs after 每帧变化像素 7329–58812（修复集中在 ROI）。逐帧 MAE/PSNR 门槛（≤2.0 DN、≥40 dB）由 CI 独立解码实测达标（B5 before 最大 MAE 1.384 DN、最低 PSNR 40.71 dB；H1–H5 亦达标），本审查独立复算了三路同步与完整解码。

**媒体核验结论：PASS。**

---

## 5. D · CI 核验 — PASS

- 两 run（45947611289、45947611278）均 `conclusion=success`、`head_sha=6a728fb…`（§1.1 已独立核验）。
- 工作流 `video-repair.yml` 固定三 SHA：`CI_SHA`、`IMPLEMENTATION_SHA=7ecdd36…`、`CONTRACT_SHA=4a90852…`。
- 两份 Actions Artifact：正式 `15176270420`（video-repair-acceptance-status）、开发 `15174949720`（video-repair-r1-002-evidence），本地存在对应 `archives/*.zip`。
- 独立 Oracle：CI 自带 `test_video_repair_r1_oracle.py`，不导入、不调用候选评分代码；冻结模式由 `test_video_repair_r1_formal.py` + `video_repair_r1_publish.py` 执行并发布，**不调用候选 verify**。
- 失败/跳过项：CI 报告声明 SKIPPED=无、NOT RUN=无（冻结验收 Job 显式断言前置 Job success 后执行）。

**CI 核验结论：PASS。**

---

## 6. E · Core 非回归核验 — PASS（本审查独立执行）

在候选 `7ecdd36…` checkout（`.c-impl-r1` worktree）独立运行：

```
python -m unittest discover -s tests -v   →  Ran 429 tests in 295.236s  OK（0 失败 0 错误）
```

覆盖 Golden A/B、Motion、Motion Revision、SVGRenderer、Editor、Temporal Correspondence/Identity、POP 等。候选相对 main 仅改动 `prototype/video_restoration/` 下 13 个文件（`git diff --name-only` 确认无 `svm/ schema/ spec/ tests/ .github/` 改动），Core 边界保持，Motion 动画编辑未被破坏。

**非回归核验结论：PASS。**

---

## 7. F · verify 接口核验 — 关键差异（P1）

候选 CLI 的 `verify` 命令与 CI 独立验收之间存在结构性差异：

- **候选 verify（诊断入口）**：[formal_pipeline.py](../../.c-impl-r1/prototype/video_restoration/formal_pipeline.py#L478-L494) 将 `G1_contract_freeze` 固定为 `NOT_RUN`、`actual="DRAFT"`（L480 硬编码字符串），`independent_CI_holdouts` 固定为 `NOT_RUN`；`overall = "CHANGES_REQUIRED" if failed else "BLOCKED"`（L494），`independent_acceptance=False`（L510）。因此候选 verify **结构上永远不返回 0、永远不发布 SUCCESS**。开发样例 N0/S1–S5/B5 上实测均为退出 7／BLOCKED（候选自证 + interface-analysis）。
- **CI 独立验收（正式发布方）**：不调用候选 verify，由 `test_video_repair_r1_formal.py` 完成策略校验、独立 oracle 评分、独立媒体解码与护栏检查，再由 `video_repair_r1_publish.py` 在全部通过后原子发布 `independent_acceptance=true` 的验收报告与 `SUCCESS` 清单。

**判断**：冻结契约 `pipeline-contract-v0.1.md` §1 将 `verify` 命令标为「待实现，由 CI 线拥有独立验证逻辑」，§5 规定「只有 verify 的 0 表示验收通过」。当前状态是：CI 线以独立程序承担了验证逻辑并发布 SUCCESS，符合 §1 的分工；但候选 CLI 暴露的同名 `verify` 命令不满足 §5 的「返回 0 = 通过」语义，且候选把 `G1_contract_freeze` 的 `actual` 硬编码为 `DRAFT`，导致即使 G1 已 FROZEN，候选 verify 也永远显示 DRAFT。这个同名命令的语义矛盾没有被冻结契约文本正式关闭，消费者可能把候选 `verify` 的 BLOCKED 误读为「验收失败」。

**F 核验结论：候选 verify 与 CI 独立验收的分工符合契约 §1 的「由 CI 线拥有独立验证逻辑」，但候选 CLI 暴露的同名 verify 命令与 §5 退出码语义不一致，需策划线正式定界。本审查不自行忽略此差异，判为 P1。**

---

## 8. 缺陷分级

### P1（必须修复/定界后复审）

- **P1-1 verify 接口语义**：候选 CLI `verify` 命令永远返回 BLOCKED/退出 7，与冻结契约 §5 的 verify 语义（返回 0 = 验收通过）不一致；候选将 `G1_contract_freeze` 的 `actual` 硬编码为 `"DRAFT"`。文件 `prototype/video_restoration/formal_pipeline.py` L478–L494（SHA `7ecdd36…`）。复现：`python -m prototype.video_restoration verify …`，观察退出 7 与 `overall=BLOCKED`。需策划线定界：候选 verify 明示为诊断入口，或由 CI 独立程序作为唯一正式 verify 实现并明确其调用契约。

### P2（记录并排期）

- **P2-1 G1 审批人身份**：`g1-freeze.json` 的 `approved_by` 为普通字符串 `"Codex planning lane (delegated by repository user)"`，非真实用户数字签名。若治理要求真实用户身份确认，需单独确认。
- **P2-2 字段命名**：冻结后发布的 `acceptance-report.json` 沿用 `draft_revision=R1-002`，与 FROZEN 状态的命名关系待契约线修订。

### P3（非阻断建议）

- **P3-1 transfer 标记**：媒体 `color_transfer=iec61966-2-1`（sRGB）标记为名义值，无实际传递函数转换；G1 已用 `bt709 tv→full` 独立解码滤镜定为验收基准，transfer 标记与解码口径的关系可进一步明确。

---

## 9. 风险等级与阻断项

- **风险等级：中**。核心验收证据充分且全部通过；仅剩 verify 接口语义（P1）与审批人身份（P2）两项契约/治理层面的定界点。
- **阻断项**：无 P0。P1-1 为签收前必须定界关闭项。

---

## 10. 最终结论

**CHANGES_REQUIRED。**

本审查独立核实了候选 `7ecdd36…` 的正面事实：G1 已 FROZEN（holdout seal、document、freeze 三份摘要字节级一致）；H1–H5 冻结留出集与 B5 Motion 均 PASS（0 unresolved、ROI 外零变化）；三路媒体 96 帧/12fps/640×360 完整解码且三路同步；两次 CI 运行 success 且 head_sha 绑定 `6a728fb…`；429 项 Core 回归（含 Golden A/B、Motion、Motion Revision、SVGRenderer、Editor）独立通过；候选仅改动 `prototype/video_restoration`，未触碰 Core。

不予 PASS 的唯一实质原因是 **P1-1（F 节）**：候选 CLI `verify` 命令永远返回 BLOCKED，与冻结契约 §5 的 verify 退出码语义不一致，且 `G1_contract_freeze` 的 `actual` 被硬编码为 `DRAFT`，接口语义未被冻结契约文本正式关闭。此项需策划线定界（候选 verify 定位为诊断入口，或明确 CI 独立程序为唯一正式 verify 实现）后，方可进入签收。另需注明 P2-1：G1 审批人为普通字符串「Codex planning lane (delegated by repository user)」，非真实用户数字签名。

**重新签收条件（供策划线/实践线/CI 线）**：
1. 策划线正式定界并关闭 verify 接口语义（候选 `verify` 为诊断入口，或统一正式 verify 的实现与调用契约）。
2. 若治理要求真实用户身份确认，补充 G1 审批的真实用户身份凭证。
3. 上述定界后，候选 SHA 不变则无需重跑验收；若候选或契约再变更，须按新 SHA 重新核验受影响部分。

在上述条件满足前，不因实践线/CI 线/文档线的任何自评通过而自动给出 PASS。
