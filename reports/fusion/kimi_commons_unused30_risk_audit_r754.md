# Kimi commons 未审计 30 图风险视觉复核（r754）

状态：**完成**。reviewer=`kimi-k3.1-pro`；用户已授权 Kimi 图像复核。

- 来源：`data/commons_lab_candidates` 共 341 张 `.jpg`，排除 normal30 probe 的 30 个 sample_id 后余 311 张；排序后 `unused[::10][:30]` 均匀抽取 30 张。
- 逐张使用 `read_image` 读取原图；5 张 PNG 字节伪装为 `.jpg` 的文件通过临时 `.png` 副本读取；`commons_312` 另读人物裁剪确认 PPE。
- **AI 视觉复核，非人工金标、非验收；未修改 gold/default/blind，仅扩 AI 数据与人审线索，不构成独立测试集。**

## 汇总

| 项目 | 结果 |
|---|---|
| 状态 | yes=1；partial=0；no=29 |
| 7 类风险计数 | ppe_missing=1, reagent_management=0, flammable_near_heat=0, food_or_drink=0, spill_or_obstruction=0, packaging_damage=0, container_bulging=0 |
| out-of-scope | cables=1, clutter=1 |
| active heat | yes=0；no=28；unclear=2 |
| yes IDs | commons_312 |

## 抽样 ID

`commons_001, commons_014, commons_026, commons_039, commons_060, commons_081, commons_091, commons_102, commons_112, commons_123, commons_133, commons_144, commons_154, commons_164, commons_174, commons_184, commons_196, commons_207, commons_231, commons_241, commons_251, commons_262, commons_272, commons_282, commons_292, commons_302, commons_312, commons_322, commons_332, commons_344`

## 逐图结果

| sample_id | status | risk types | active heat | out-of-scope | confidence | evidence | notes |
|---|---|---|---|---|---|---|---|
| commons_001 | no | — | no | — | high | Exterior of historic stone buildings, chimneys, garden and parked cars; no laboratory work or target hazard visible. | Building exterior; outside the seven risk rules. |
| commons_014 | no | — | no | — | high | Exterior of Frick Chemistry Laboratory with glass facade, wall lettering and empty pavement. | Building name does not imply an interior lab hazard. |
| commons_026 | no | — | no | — | high | Decorative stone plaque engraved SILVER and Ag; no person, container in use, spill or heat source. | Chemical-element artwork, not reagent management evidence. |
| commons_039 | no | — | no | — | high | Black-and-white photograph of an antique long benchtop instrument, two bowls and a faucet; no operator or visible active heat. | Historical apparatus/display; ordinary vessels excluded. |
| commons_060 | no | — | no | — | high | Line drawing labeled GAS HOLDER, Berzelius, showing a historical vessel and taps. | Technical illustration only. PNG bytes in .jpg; reviewed via temporary .png copy. |
| commons_081 | no | — | no | — | high | Single intact clear graduated glass vessel on a plain background, with scale marks and no visible spill or deformation. | Ordinary glassware/product image; no target risk. |
| commons_091 | no | — | no | — | med | Historical monochrome illustration of a robed person inspecting a small vessel amid old bottles and apparatus. | Historical artwork rather than a live laboratory scene; PPE rule not applied retrospectively. |
| commons_102 | no | — | no | — | med | Person in a white lab coat seated beside instruments and writing on a clipboard; hands are not manipulating reagents. | Recording/observation activity; no visible target risk. |
| commons_112 | no | — | no | — | med | Person in a white lab coat holding a glass tube among rows of ordinary laboratory glassware; no spill, heat or exposed food. | 006-style normal handling; ordinary teaching/lab glassware excluded. |
| commons_123 | no | — | no | — | high | Circular Naval Research Laboratory Washington DC emblem on a plain background. | Logo only. PNG bytes in .jpg; reviewed via temporary .png copy. |
| commons_133 | no | — | no | — | high | Outdoor field-site sign on grass with rain puddles; no laboratory channel, exit, reagent or active work visible. | Outdoor standing water is not counted as a laboratory spill/obstruction. |
| commons_144 | no | — | no | — | high | Exterior view of a multistory institutional building and empty paved forecourt. | No laboratory activity or seven-class hazard visible. |
| commons_154 | no | — | no | — | high | Operator in a full protective hooded suit and gloves working inside a class II biological safety cabinet. | Visible protective equipment; no target risk. |
| commons_164 | no | — | no | — | high | Spanish reference table of common autoclave programs for different applications. | Instructional chart, not an active autoclave or hazard scene. |
| commons_174 | no | — | no | — | med | Close-up of white-coated arms and blue-gloved hands using a multichannel pipette over a plate inside a cabinet. | Eyes are outside the crop, so absence of goggles is not inferred; no other target risk visible. |
| commons_184 | no | — | unclear | — | med | Closed stainless-steel autoclave door with gauges and a small illuminated indicator; no nearby independent flammable item. | Powered/heat state cannot be established from the still image; no flammable_near_heat finding. |
| commons_196 | no | — | no | — | high | Open benchtop autoclave with an empty chamber except for an internal rack/probe; no visible steam, flame or flammable item. | Open equipment; no visible active heating. |
| commons_207 | no | — | no | — | high | Open incubator containing stacked culture plates and capped culture flasks on metal shelves. | Intact ordinary culture vessels; no visible target risk. |
| commons_231 | no | — | unclear | — | med | Innova 4400 incubator shaker with powered digital display and two capped flasks behind a closed window. | Equipment is powered, but active heating cannot be confirmed; no nearby independent flammable item. |
| commons_241 | no | — | no | — | high | Historical exterior photograph of a wooden industrial building, railed below-grade structure and a barrel. | Historical outdoor infrastructure; no seven-class lab finding. |
| commons_251 | no | — | no | — | high | Black-and-white archival photograph of large inactive industrial/test equipment in an empty room. | No operator, active heat or target hazard visible. |
| commons_262 | no | — | no | — | high | Illustration of an underwater habitat with divers and sharks. | Artwork/non-laboratory scene. |
| commons_272 | no | — | no | — | high | Antique brass cylindrical instrument with a black handle and a loose wired plug on a plain surface. | Museum-style object; no active heat or seven-class risk. |
| commons_282 | no | — | no | — | med | Fixed metal experimental apparatus with tubing, valves, cylinders and a control cabinet; no person, leak or independent flammable near heat visible. | Complex apparatus alone is not evidence of container bulging or active heat. |
| commons_292 | no | — | no | cables | high | Two lidded recycling bins and a fire extinguisher; a black electrical cord runs along the floor at the left edge. | Floor cord recorded only as an out-of-scope cable lead; no seven-class risk. |
| commons_302 | no | — | no | — | high | Outdoor fire-extinguisher training: a person discharges an extinguisher while several observers watch. | Training/demonstration exemption; no visible flame or target risk. |
| commons_312 | yes | ppe_missing | no | clutter | high | Person actively working at a biological safety cabinet wears a short-sleeved blue polo shirt rather than a white lab coat; glasses and blue gloves are visible in the enlarged crop. | Clear missing lab coat during hands-on cabinet work. Foreground bins/chairs noted as clutter only, not a confirmed blocked exit. PNG bytes in .jpg; original and temporary crop reviewed. |
| commons_322 | no | — | no | — | high | Empty Supreme Air fume hood with sash, clamps and service fittings; no operator, reagent bottle or active heat visible. | No target risk. PNG bytes in .jpg; reviewed via temporary .png copy. |
| commons_332 | no | — | no | — | high | Empty historical teaching laboratory with tall windows, bench taps and a small rack of glass tubes. | Ordinary teaching glassware; no active work or target risk. |
| commons_344 | no | — | no | — | high | Diagram of ligand/target-protein binding and elution using colored schematic shapes. | Schematic only. PNG bytes in .jpg; reviewed via temporary .png copy. |

## 口径与限制

- `yes` 仅在清晰满足至少一条用户规则时使用；远距、遮挡和灰区应记 `partial`，本批无 `partial`。
- 006 式白大褂持试管按正常处理；普通玻璃器皿、教学/历史展示不计；密封/完好培养容器不计食品或包装风险。
- 纯阻挡无可见液体未提升为 `spill_or_obstruction=yes`；`commons_312` 的拥挤仅记 out-of-scope clutter。
- 静态图无法确认刚熄热源 15 秒窗口；`commons_184`、`commons_231` 的 active heat 为 `unclear`，且均无独立明确易燃物，因此未判 `flammable_near_heat`。
- 本报告只是 AI 视觉线索，不是人工金标、验收或独立测试；未写入任何 gold/default/blind 文件。
