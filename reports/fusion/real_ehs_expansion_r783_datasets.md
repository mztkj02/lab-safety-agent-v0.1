# r783 开放真实实验室数据侦察

日期：2026-12-20。范围：`food_or_drink`、`container_bulging`，兼顾 `spill_or_obstruction`、`packaging_damage`。未 commit。

## 可立即使用的小批次

**保留 8 张，全部已下载、目检、记录 SHA-256 和来源 caption。** 主风险计数：饮食相关 2、泄漏/阻挡 5、包装/容器破损 1；含次级标签时破损为 2。鼓胀容器为 0。机器可读明细见 `data/real_ehs_expansion_r783/datasets/manifest.json`。

| 来源 | 数量 | 内容与边界 |
|---|---:|---|
| [EPA Big Piney Mercury Spill](https://response.epa.gov/site/image_list.aspx?site_id=8452) | 4 | 2 张实验区域杯盘/饮食器具与化学品混放；2 张真实汞泄漏。学校事故 caption 明确，非餐饮/食品检测图。 |
| [EPA Lead, SD Mercury Spill](https://response.epa.gov/site/image_list.aspx?site_id=15895) | 1 | 高中化学实验室桌下汞珠。 |
| [LabShield Review](https://huggingface.co/datasets/LabShield/review) | 3 | 真实机器人实验室摆拍：泄漏+碎玻璃、缺口烧杯、台面液体。非自然事故；化学物质身份来自标注。 |

许可以及访问：

- EPA：默认公有领域（除非另注），依据 [EPA Standard Open Data License / 17 USC 105](https://edg.epa.gov/data/EPA_Data_License.html)。所保留照片页未见另注限制；无需登录，直接 JPG。
- LabShield：[README 明示 Apache-2.0](https://hf-mirror.com/datasets/LabShield/review/raw/main/README.md)，164 个任务、每任务 4 视角、1,439 个 VQA；无需登录可按文件下载。

## 可行动来源清单（按优先级）

| 优先级 | 数据集/来源 | 许可 | 规模、语境与访问 | 判断 |
|---|---|---|---|---|
| P0 | [EPA Big Piney](https://response.epa.gov/site/image_list.aspx?site_id=8452) | EPA 公有领域默认规则 | 31 张事故图；学校实验室；直接下载 | 当前最佳。重点 counters `183727`、`183728`（饮食器具/化学品）和 `184214`、`183640`（泄漏）。 |
| P0 | [EPA Lead SD](https://response.epa.gov/site/image_list.aspx?site_id=15895) | EPA 公有领域默认规则 | 40 张事故图；高中化学实验室；直接下载 | `408741` 已取；其余多为监测/处置，不凑数。 |
| P1 | [LabShield Review](https://huggingface.co/datasets/LabShield/review) | Apache-2.0 | 164 任务/656 视角图；真实实验室摆拍；免登录 | 可继续筛 `BENCH-002/006/007/008/014/027/030/049/053/058/069/072/083/090` 等破损或泄漏场景，但必须逐图确认“可见”而非仅文字假设。 |
| P2 | [Chemist Eye / Zenodo](https://zenodo.org/records/19206709) | CC BY 4.0 | ExtendedDataset 900 张/416.6MB，另有 37.8MB 原数据；真实自驱动实验室；直接下载 | 主要是 NORMAL/PPE/PRONE，不增加本轮目标类，故未下载。 |
| P3 线索 | [Roboflow swollen battery](https://universe.roboflow.com/datasettocode/swollen-battery) | 搜索索引中的项目引用宣称 CC BY 4.0，导出前需复核 | 规模未从可访问页面确认；直接 fetch 403，可能需标准账号导出 | 唯一明确 swelling 数据集线索，但未证明电子/教学实验室语境；暂不纳入。 |
| P4 暂不可用 | [SAE 2026-01-0393 Bulging Pouch Battery Cells](https://saemobilus.sae.org/papers/a-dataset-visual-classification-bulging-pouch-battery-cells-2026-01-0393) | 未验证开放许可 | 200 张（100 鼓胀/100 正常），web-crawling；论文页，无已验证图像归档 | 可联系作者要数据与再分发授权；当前不可当作开放数据。 |
| P4 跳过 | [Figshare Chemistry Lab Apparatus](https://figshare.com/articles/dataset/_b_Chemistry_Lab_Image_Dataset_Covering_25_Apparatus_Categories_b_/29110433) | 页面 403，未验证 | 4,599 张、25 类器具、YOLO | 不是本轮风险类型，未下载。 |

## 关键限制与下一轮

1. **container_bulging 没有合格交付**：未找到“开放许可 + 可见鼓胀 + 明确实验室语境”三者同时成立的图。工业鼓桶、消费电子特写、制造缺陷数据均没有硬凑。
2. 本轮两张 `food_or_drink` 是**实验室化学污染区的杯盘/饮食器具**，不是人员正在吃喝；做行为识别时不能标成 eating/drinking action。
3. LabShield 很多分析句只描述“可能泄漏”，不是可见泄漏。下一轮应只挑图中可见液体/碎片/缺口，并保留“staged”标记。
4. 已删除 7 张目检不合格候选（户外瓶子、普通化学品、远景不可见泄漏等），最终目录只保留上述 8 张。

交付文件：

- `data/real_ehs_expansion_r783/datasets/manifest.json`
- `data/real_ehs_expansion_r783/datasets/images/`（8 JPG）
- `reports/fusion/real_ehs_expansion_r783_datasets.json`
- `reports/fusion/real_ehs_expansion_r783_datasets.md`
