# C-MVP v0.1 · R1-002 G2 集成状态记录

| 项目 | 内容 |
| --- | --- |
| 版本 | `c-video-repair-contract@0.1`，草案修订 `R1-002` |
| 状态 | **G2 集成中**。本页记录 G1 冻结后的集成状态。 |
| 冻结依据 | [g1-freeze.json](g1-freeze.json)（`state: FROZEN`）。 |

**CI 的任一 job 通过不表示整个项目通过。** 正式验收通过以独立 `verify` 的 `SUCCESS` 与 G3 独立审查签收为准。

## 证据身份

| 对象 | SHA |
| --- | --- |
| G1 冻结 | `4a90852501e5c58ab037d0cee23cbffd6ad90aee` |
| G1 批准提交 | `497c08e1057ed1c1cbc6c5cc68af59c9404b4e90` |
| H1–H5 封存清单 | [g1-holdout-seal.json](g1-holdout-seal.json)，`sha256:3c3d6e7f4b0bbfa431e3c0c9c8beea631ac601a9358694fd9e8dcc39569911f0` |
| B Document | `sha256:8f22b6a806194b89b9f01849db79b2889dfa8e8642f3baa28eaae7f6dd30a004` |
| Implementation | `7ecdd3693dafc4410f6621765eea7153736fc9d2`（`agent/c-impl-r1`） |
| CI | `6a728fb984662d8f09a8f64119687cde415f2822`（`agent/c-ci-r1`） |

## H1–H5 封存

| 用例 | seed | 必测指标 |
| --- | ---: | --- |
| H1 | 419281 | M1 |
| H2 | 913763 | M2 |
| H3 | 306511 | M3 |
| H4 | 537233 | M4 |
| H5 | 786433 | M1–M4 |

各用例的输入、写入授权、配置、参考与评分掩膜的 SHA 见 [g1-holdout-seal.json](g1-holdout-seal.json)。

## Actions 与运行

| 运行 | URL |
| --- | --- |
| G1 Ubuntu 开发证据 | https://github.com/Hesperr233/Structured-Vector-Motion/actions/runs/45944429654/artifacts/15173978955 |
| PR #2 独立验收 Checks | https://github.com/Hesperr233/Structured-Vector-Motion/pull/2/checks |

## 已实现能力

- G1 冻结记录、H1–H5 封存清单与独立留出生成器（[g1-freeze.json](g1-freeze.json)、[g1-holdout-seal.json](g1-holdout-seal.json)、`tools/video_repair_r1_holdout.py`）。
- A/B 双规格：A 2 秒 / 24 帧 / 12 fps / 256 × 256 RGB8；B 8 秒 / 96 帧 / 12 fps / 640 × 360 RGB8，`MotionEvaluator` FINAL + `SVGRenderer` + resvg `0.44.0`。
- 实践线实现（`prototype/video_restoration`，含 `formal_media.py`）与 B Document 来源。
- CI 线独立测试与工作流（`tests/test_video_repair_*.py`、`.github/workflows/video-repair.yml`，固定 `IMPLEMENTATION_SHA` / `CONTRACT_SHA`）。
- 独立 oracle（轮廓 IoU、质心、梯度、时间与授权护栏）及三路媒体逐帧解码。

## 尚未独立审查的能力

- 正式 staged 状态机：`SUCCESS` 发布、`partial` 退出码 5、失败处理与原子交接。
- H1–H5 正式留出验收（G1 冻结后尚未在冻结清单上跑完）。
- S4/H4 独立慢漂移样例与固定整段拖尾评分区证据。
- 完整色彩传递函数与逐帧 PSNR ≥ 40 dB、MAE ≤ 2.0 DN 门槛的逐帧达标。
- 三路媒体完整同步播放的人工审查。

## 当前未决问题

- G2 正式 CI 在冻结快照上的完整结果与 `acceptance-report.json`。
- G3 独立审查与策划线签收。
- 契约 / 实现 / CI 三方 SHA 对接后的最终验收状态。

以上未决项在 G3 签收前不构成整体通过。
