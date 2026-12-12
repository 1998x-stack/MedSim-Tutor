# 数据来源清单

来源候选为此前调研所得，当前提交没有重新下载或逐页核验。下载前核对链接、版次、授权及地域适用性，记录 SHA256、日期、许可证和文件类型。默认不再分发原文。

| 来源 | 入口 | 用途 | 处理 |
|---|---|---|---|
| Open RN Nursing Skills 2e | https://www.ncbi.nlm.nih.gov/books/NBK596735/ | 英文护理技能教材 | CC BY 4.0 候选，核查具体章节及例外 |
| WS/T 313-2019 | https://std.samr.gov.cn/hb/search/stdHBDetailed?id=998D2DF610649B80E05397BE0A0A5F0D | 中文手卫生标准 | 官方来源下载，授权待核验 |
| WHO technical manual | https://www.who.int/publications/i/item/9789241598606 | 教学观察参考 | 2009 年版权单独核验 |
| WHO five moments | https://www.who.int/publications/m/item/five-moments-for-hand-hygiene | 情境设计 | 不默认再分发 |
| CDC | https://www.cdc.gov/clean-hands/hcp/training/ | 教学资料 | 检查第三方内容及使用条件 |
| AHA 2025 | https://professional.heart.org/en/science-news/2025-aha-guidelines-for-cpr-and-ecc | 后续 CPR | 不默认再分发 |
| Synthea | https://synthea.mitre.org/downloads | 合成病例 | 后续独立校验 |
| AISHELL-1 | https://www.openslr.org/33 | 普通话 ASR | Apache 2.0 候选，确认分发说明 |
| CMB | https://github.com/FreedomIntelligence/CMB | 模型辅助评测 | 核查数据许可；不导入 RAG |

P1 先导入 1 份中文标准及 1 份英文教材章节，目标 50–100 单元、50 评测例；有教师再发布医学内容。不要混用不同地区的指南。原始资料与派生数据默认本地保存；合成教学数据必须标记 simulation_only。
