# 验收与证据

状态 PASS/FAIL/NOT RUN/BLOCKED；PASS 仅限实际执行的测试。每个 run 保存 commit、环境、依赖、模型 digest、数据集版本、命令、结果与日期。合成测试和真实模型/医学审核分开。

P0: lint、unit、migration、startup、dependency failure、real model smoke、lock。P1: provenance、approval、version isolation。P2: retrieval、citation、refusal、injection、real models。P3+: policy bypass、event idempotency、audio cancellation、browser E2E、restore。最终目标需在固定数据集与硬件下测量；零测试违规不代表零实际风险。
