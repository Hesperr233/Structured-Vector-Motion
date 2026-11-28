# C-MVP v0.1 · G1 冻结状态说明

| 项目 | 内容 |
| --- | --- |
| 版本 | `c-video-repair-contract@0.1`，草案修订 `R1-002` |
| 状态 | G1 **FROZEN**。本页解释冻结记录与原始契约头部 DRAFT 标签的关系。 |
| 冻结依据 | [g1-freeze.json](g1-freeze.json)（`state: FROZEN`）是正式状态依据。 |

## 状态冲突说明

G1 冻结后，[g1-freeze.json](g1-freeze.json) 与[策划分派](../planning/video-repair-v0-dispatch.md)已标记 FROZEN，而四份契约文件的头部仍标记 DRAFT。这不是未冻结，而是冻结时保留的既有文本状态。处理规则如下：

1. **G1 冻结记录是正式状态依据。** 四份契约的冻结状态以 [g1-freeze.json](g1-freeze.json) 的 `state: FROZEN`、`approval` 与 `contract_documents` 为准，不以契约头部文字为准。
2. **原始契约文本的 DRAFT 标签是冻结时保留的历史提案状态。** 契约头部写于 G1 提案阶段，冻结时未改写头部文字，以保持四份契约文件的字节不变。
3. **四份契约文件的 SHA 不可改变。** 它们的 SHA-256 已由 [g1-freeze.json](g1-freeze.json) 的 `contract_documents` 绑定，任何字节改动都会使冻结绑定失效。
4. **新的实施状态由独立 G2 报告记录。** 契约本身不再承载实施与验收状态，见 [r1-002-g2-status.md](r1-002-g2-status.md)。
5. **后续修改冻结契约必须经过正式版本修订。** 不得直接改写这四份契约文件；如需变更，须以新的草案修订走完整冻结流程。

## 冻结绑定

以下为 [g1-freeze.json](g1-freeze.json) `contract_documents` 登记的四份契约文件 SHA-256，与冻结提交工作区的文件字节一致：

| 文件 | SHA-256 |
| --- | --- |
| requirements-v0.1.md | `sha256:a818c2078f1bf9d888e7a02f1870fa938c78a30b22870240dc9925d91530fa96` |
| pipeline-contract-v0.1.md | `sha256:aedb34b569281fb26229b1a2c28f496610019b76b061e537bf5ffadfe9e9c0c2` |
| acceptance-criteria-v0.1.md | `sha256:d3cba76517f01924eb72ce76c6702a3264b6524dfe6a8b35b905cb343453a6e7` |
| integration-boundary.md | `sha256:a10394ce97cbc858d600b38f6120f705fb7a6e611ba0ab3fbc0693415a1e2254` |
