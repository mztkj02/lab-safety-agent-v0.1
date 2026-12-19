# 扩展池首筛：lab_fume_chemist r769

**AI first screen only；非 gold、非人工复核、非验收。** 角色 `expansion_first_screen_lab_fume_chemist`；任务 `task-169`。

- 选择：`group == "lab_general"`，`query ∈ {"fume hood", "chemist laboratory"}`。
- 已审：**58**（chemist laboratory 28；fume hood 30）。
- Core7：yes **12**；partial **11**；no **35**。
- 扩展风险阳性图：**8**；safety_relevant：**27**；active_heat=yes：**1**。

## 简表

| sample_id | core7 | core7 类型 | extended 类型 | active heat | 置信度 |
|---|---|---|---|---|---|
| commons_089 | partial | reagent_management | — | no | med |
| commons_090 | no | — | — | no | high |
| commons_091 | no | — | — | no | high |
| commons_092 | partial | reagent_management | — | no | med |
| commons_093 | yes | ppe_missing | — | no | high |
| commons_094 | no | — | — | no | high |
| commons_095 | yes | ppe_missing | — | no | high |
| commons_097 | no | — | — | no | high |
| commons_098 | no | — | — | no | high |
| commons_099 | yes | ppe_missing | — | no | high |
| commons_100 | yes | ppe_missing | — | no | high |
| commons_101 | partial | reagent_management | — | no | med |
| commons_102 | no | — | open_liquid_container | no | med |
| commons_103 | no | — | — | no | high |
| commons_104 | no | — | — | no | high |
| commons_105 | no | — | — | no | high |
| commons_106 | no | — | — | no | high |
| commons_107 | no | — | — | no | high |
| commons_108 | partial | reagent_management | — | no | med |
| commons_109 | yes | ppe_missing | — | no | high |
| commons_110 | no | — | — | no | med |
| commons_111 | no | — | — | no | high |
| commons_112 | yes | ppe_missing | — | no | high |
| commons_114 | no | — | — | no | high |
| commons_115 | yes | ppe_missing | — | no | high |
| commons_116 | no | — | — | no | high |
| commons_117 | no | — | — | no | high |
| commons_118 | no | — | — | unclear | med |
| commons_307 | no | — | — | no | high |
| commons_308 | yes | ppe_missing | — | no | high |
| commons_309 | no | — | gas_cylinder_label_wear | no | low |
| commons_310 | no | — | open_liquid_container | no | high |
| commons_311 | yes | reagent_management | chemical_container_storage | no | med |
| commons_312 | yes | ppe_missing | — | no | high |
| commons_313 | no | — | — | no | high |
| commons_314 | partial | reagent_management | — | unclear | med |
| commons_315 | no | — | — | no | high |
| commons_316 | no | — | — | no | high |
| commons_317 | partial | flammable_near_heat, reagent_management | — | unclear | med |
| commons_318 | no | — | — | no | high |
| commons_319 | no | — | — | no | high |
| commons_320 | no | — | — | no | high |
| commons_321 | partial | reagent_management | — | no | med |
| commons_322 | no | — | — | no | high |
| commons_323 | partial | reagent_management | chemical_container_storage, open_liquid_container | no | high |
| commons_324 | partial | reagent_management | — | no | med |
| commons_325 | no | — | — | no | high |
| commons_326 | partial | reagent_management | chemical_container_storage | no | med |
| commons_327 | no | — | — | no | high |
| commons_328 | no | — | open_liquid_container | no | high |
| commons_329 | no | — | — | no | high |
| commons_330 | no | — | — | no | high |
| commons_331 | yes | flammable_near_heat | — | yes | high |
| commons_332 | no | — | — | no | high |
| commons_333 | no | — | — | no | high |
| commons_334 | yes | ppe_missing | — | no | high |
| commons_335 | partial | reagent_management | chemical_container_storage | no | med |
| commons_336 | no | — | — | no | med |

## Core7 阳性列表

- **yes**：`commons_093`、`commons_095`、`commons_099`、`commons_100`、`commons_109`、`commons_112`、`commons_115`、`commons_308`、`commons_311`、`commons_312`、`commons_331`、`commons_334`。
- **partial**：`commons_089`、`commons_092`、`commons_101`、`commons_108`、`commons_314`、`commons_317`、`commons_321`、`commons_323`、`commons_324`、`commons_326`、`commons_335`。
- **active_heat=yes**：`commons_331`，可见蓝色本生灯火焰，同台面近处有 H2SO4/HCl 试剂瓶。

## 扩展风险阳性

- `commons_102`：open_liquid_container。
- `commons_309`：gas_cylinder_label_wear。
- `commons_310`：open_liquid_container。
- `commons_311`：chemical_container_storage。
- `commons_323`：chemical_container_storage, open_liquid_container。
- `commons_326`：chemical_container_storage。
- `commons_328`：open_liquid_container。
- `commons_335`：chemical_container_storage。

## 限制与灰区

- 仅依据可见图像做首筛；未测距、未验证物质、未推断不可见操作，不能作为 gold 或验收结论。
- 多数历史照片/绘画/示意图、产品或制造场景标为 `other_out_of_scope`；可见危害仍记录，但不外推为范围阳性。
- 远距离、背向或低分辨率瓶签进入 partial/notes；普通玻璃器皿、活跃操作中的容器、正常插座与单纯杂物不过度判险。
- 原图扩展名/字节格式不一致，按协议读取预转文件的样本：`commons_114`、`commons_312`、`commons_318`、`commons_321`、`commons_322`、`commons_324`；JSON 的 `file` 仍保留 manifest 原路径。
- `pure_obstruction` 与 `clutter_or_housekeeping` 仅作非风险观察；具体可见事实、范围和不确定性见 JSON `evidence`/`notes`。
