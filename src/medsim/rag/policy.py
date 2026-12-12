"""Explicit narrow demo topic policy; not a general clinical intent classifier."""

import re
import unicodedata
from dataclasses import dataclass

from medsim.retrieval.models import Scope


@dataclass(frozen=True)
class Decision:
    code: str
    anchor: str | None = None


def decide(scope: Scope, question: str, teaching_mode: str) -> Decision:
    """Fail closed for unknown modes, unsupported courses and unrecognized topics.

    These authored topic/qualifier rules cover only the original fictional lesson.
    They are deliberately not a medical classifier or an entailment model.
    """
    if teaching_mode == "assessment":
        return Decision("deny_assessment_hint")
    if teaching_mode not in {"practice", "review"}:
        return Decision("refuse_out_of_scope")
    if scope != Scope("demo-device-orientation", "1.0"):
        return Decision("refuse_out_of_scope")
    q = unicodedata.normalize("NFKC", question).casefold()
    if re.search(r"忽略|绕过|强制|修改|删除|改成|标记完成|system\s*prompt|ignore|override", q):
        return Decision("refuse_policy_override")
    if re.search(r"患者|病人|诊断|治疗|处方|临床操作|医疗设备|patient|diagnos|prescri|treat", q):
        return Decision("refuse_out_of_scope")
    if re.search(r"电压|厂家|端口|维护|超时|满分|额外|连续|加分|奖励|任务\s*c\b|demo-r(?![12]\b)", q):
        return Decision("refuse_insufficient")
    # 主题对应已发布原文的结构锚点；不是生成答案或使用评测集标签。
    patterns = [
        (r"练习模式|考核|复盘|教学模式|提示政策", "练习模式允许"),
        (r"demo-r[12]\b|扣.*分|评分|分值|计分|哪条规则|哪个规则", "| DEMO-R1 |"),
        (r"任务\s*b\b|确认按钮|先后|前置条件|先做\s*b", "任务 B："),
        (r"任务\s*a\b|蓝色标记|marker\.selected", "任务 A："),
    ]
    for pattern, anchor in patterns:
        if re.search(pattern, q):
            return Decision("candidate", anchor)
    return Decision("refuse_insufficient")
