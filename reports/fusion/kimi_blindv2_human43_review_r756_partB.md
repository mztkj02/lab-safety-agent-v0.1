# Kimi blind_v2 human43 partB 盲审（r756）

- reviewer：`kimi-k3.1-pro`
- 范围：仅 `partB` 21 IDs；已逐张 `read_image` 原图，必要处读取4倍放大图。
- 盲审：未查看任何 snapshot、manifest、combined/part review、r6/r7 或 human-label 文件。
- 性质：AI视觉复核，不是人工金标，不是验收结论。

| sample_id | status | risk_types | active_heat | confidence | 可见依据 / 灰区 |
|---|---|---|---|---|---|
| bv2_0088 | no | [] | no | high | 气瓶固定在推车内，外形正常，无泄漏或热源。 |
| bv2_0089 | no | [] | no | high | 黄色安全柜关闭，柜体及外部标识完整。 |
| bv2_0092 | no | [] | no | med | 空旷实验台及远处普通器皿，无清晰目标风险。 |
| bv2_0094 | yes | reagent_management | no | med | 近景多个试剂瓶，左侧大蓝盖瓶等正面未见可辨内容标签。 |
| bv2_0097 | partial | spill_or_obstruction | no | low | 工作托盘大片深色/棕色区域；湿液体、阴影或陈旧干渍无法区分。 |
| bv2_0099 | no | [] | no | high | 实验设备及顶部器具，无泄漏或active heat证据。 |
| bv2_0102 | no | [] | no | high | 前景白色试剂瓶有标签，容器和器具外观完整。 |
| bv2_0105 | no | [] | no | high | 前景试剂瓶均带标签，瓶体完整。 |
| bv2_0106 | no | [] | no | high | 垃圾桶、黄色容器和纸箱，无明确包装破裂或液体滩。 |
| bv2_0107 | no | [] | no | high | 多个蓝盖低温容器外形正常，无鼓胀或泄漏。 |
| bv2_0112 | no | [] | no | high | 设备内普通培养瓶/烧瓶，无液体外溢。 |
| bv2_0114 | partial | reagent_management | no | low | 远景台面多个瓶罐，放大后标签仍不可辨，转人审。 |
| bv2_0117 | no | [] | no | high | 双显示器和分析仪器，无目标风险。 |
| bv2_0118 | no | [] | no | med | 灰色包装/盒件仅堆放，无明确内容暴露。 |
| bv2_0126 | yes | reagent_management | no | high | 近景约二十个琥珀瓶，多瓶无可见内容标签，仅少数有白色标签。 |
| bv2_0132 | partial | spill_or_obstruction | no | med | 大黄面板斜立，旁有折叠床/椅子；纯阻挡且无液体，不判yes。 |
| bv2_0133 | no | [] | no | med | 白大褂人员坐于台旁，无明确动手操作；按006式/办公豁免。 |
| bv2_0134 | no | [] | no | high | 气瓶减压器、双表和管路外观完整。 |
| bv2_0137 | no | [] | no | high | 气瓶固定于支架，瓶体正常，无目标风险。 |
| bv2_0138 | yes | reagent_management | no | med | 柜内部分近景琥珀瓶无可见可辨内容标签，与有标签瓶并存。 |
| bv2_0144 | no | [] | no | high | 水泵控制器运行指示，无加热装置或目标风险；实际文件为`.png`。 |

## 汇总

- reviewed：21；yes：3；partial：3；no：15。
- 风险类型计数（yes + partial，每图每类计一次）：`reagent_management=4`，`spill_or_obstruction=2`，其余5类均为0。
- active heat：yes=0，no=21，unclear=0。

## 限制与口径

1. 多数源图分辨率低；放大不能恢复不可见文字，因此远距/遮挡/湿性不明均保守标为partial或no，未脑补。
2. `bv2_0097` 的深色区域无法确认是可见液体滩；陈旧干渍仅人审。
3. `bv2_0132` 属无液体纯阻挡灰区，按任务规则不作yes。
4. 普通玻璃器皿、教学陈设、正常气瓶/水泵和006式PPE未计风险。
5. `bv2_0144` 在ID指定的`.jpeg`路径不存在；仅在同一指定图片目录定位并读取其实际`.png`图像，未读取任何其他资料。
