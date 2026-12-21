# fresh60b（r853）EXIF 剥离 + manifest 更新 + SHA 重验 · r863

- 执行：`exif-scrub-r863`（2026-12-21 +08；未 commit）
- 触发：`reports/fusion/qa/PRIVACY_AUDIT_r860.md` **P1-2**（fresh60b 的 `freshb_001/002.jpg` EXIF 含个人邮箱+手机号；另有描述含人名）
- 授权：用户已同意剥 EXIF。**只去元数据、不动图片内容**。
- 写入范围：`data/real_ehs_fresh_test_r853/`（`images/`、`manifest.json`、`_work/` 证据）与本报告；未改其它文件、未 commit。
- 结论：**fresh60b 交付 60 张现在 60/60 无 EXIF、无 GPS；其中 20/60 因带元数据被无损剥离（另 40 张本来干净、字节未动）；解码像素 60/60 逐位一致；manifest 已更新并保留 `original_sha256`；新图 SHA 与 r785 / r786 / r801 / 全库 exclusion index 的交集全部 = 0。**

## 0. 一句话数字

| 项 | 结果 |
| --- | --- |
| 60 张中剥离前有 EXIF 的 | **20**（与 r860 一致） |
| 实际改写文件 | **20**；其余 40 张 `no_exif_noop`、sha256 不变 |
| 剥离的 EXIF 字段 | **62 种 tag / 123 个字段实例**（Artist×12、Copyright×8、ImageDescription×8、ExifIFD 37 个在 007、……） |
| 其它元数据 | XMP×2（007、011）；Photoshop/IPTC APP13×3（007、010、014）；APP0 `Adobe_CM`×1（007）；COM×0；**GPS×0** |
| 元数据里的联系 PII（掩码见 §3） | email：**3 张**（001、002、007）；phone：**2 张**（001、002）；人名：**007** 的 EXIF/IPTC/XMP 描述（已随元数据剥除） |
| 新 manifest sha256 | **`a4c0ecc3a8d72154a7e1c9e08871098b852e1ee9efd51a313d1a6be918e3d687`** |
| 旧 manifest sha256 | `7692d220f6d44e931af75209f5f4fbd25d26a74387330aac38341abf6b40a8ee` |
| 新 `_work/verify.json` sha256 | `7fee64039f57bafc8bce392a6f24554181d3100b7b59723a13e4b1bedd51df5d` |
| SHA 交集 | **r785=0、r786=0、r801=0、三者并集=0、全库 exclusion index（12,701 sha）=0、独立全库重扫（11,778 图）=0** |
| 可读 / 尺寸 / 像素 | 60/60 可读；60/60 尺寸、mode 不变；**60/60 解码像素逐位一致（bit-identical）**；零重编码 |

## 1. 方法：JPEG 段级无损剥离（不是 PIL 重存）

任务要求“别丢图片内容（像素应保持，只去元数据）”。任何 JPEG 重编码（哪怕 quality=95 / keep qtables）都会改变解码像素；本机也没有 `piexif`/`exiftool`。因此采用**无损 JPEG 段级剥离**（等价 `jpegtran -copy none` 的精简白名单版）：

- **原样保留**：SOI/EOI、`JFIF/JFXX` APP0、`ICC_PROFILE` APP2（38 张，全部保留）、`Adobe` APP14（2 张，CMYK 的 `freshb_060` 必需）、以及所有编码段 `DQT/SOF/DHT/DRI/SOS/熵编码数据/...`。
- **丢弃**：EXIF APP1、XMP / XMP-extension APP1、Photoshop/IPTC APP13、COM、其它 APPn（含 007 的 `Adobe_CM` APP0），以及 EOI 之后的 trailing bytes（本批 60 张为 0）。
- 不改 `DQT/SOF/SOS`，**不重压缩、不改 quality、不做色度抽样转换、不改变像素值**。PIL 仅用于：解码读像素、读 EXIF/XMP/IPTC、重算 width/height、剥离后再解码做逐位比对。
- 验证证明：每张图计算 `sha256(mode|WxH|tobytes())`，剥离前后 **60/60 相等**（含 CMYK `freshb_060`，mode=CMYK 保留）；60/60 尺寸/mode 不变。
- Orientation：全批只有 `freshb_010`=1（正常）与 `freshb_027`=0（无效值），**没有 2–8 需要转置的值** → 不需要旋转像素；剥掉 EXIF 后解码方向与原图一致。

脚本：`data/real_ehs_fresh_test_r853/_work/exif_scrub_r863/scrub_exif_r863.py`（stages: `inventory → apply → manifest → verify`）。
文件大小：60 张合计 `15,936,623 → 15,916,894` 字节（**−19,729 B**，纯元数据），最大单张 007 减少 10,118 B。

> 说明：没有采用“PIL 读像素 → quality=95 重存”的方案，因为它会引入有损差异；无损段剥离严格更强（像素逐位相同），同时完全达成“无 EXIF/GPS/Artist/Copyright/phone/email”的目标。

## 2. 剥离前的准备与备份

先备份（`_work/exif_scrub_r863/`，均在改写图片前写入）：

- `manifest.before.json` — 原 manifest 逐字节副本，sha256 `7692d220…40a8ee`（原 `_work/verify.json` 也备份为 `verify.before.json`，sha256 `efca80d0…b9cf1e`）。
- `exif_inventory_before.json` / `exif_inventory_before.md` — 逐图逐字段的原 EXIF/XMP/IPTC/段清单：字段名、IFD、长度、值 sha256、**掩码/截断**预览；含每个文件的旧 sha256、bytes、width/height/mode、像素 sha256。**不保存原始邮箱/电话**；公开 `Artist` 署名按 attribution 保留；007 描述里的个人姓名不落盘。
- 原图 exif 清单覆盖：60/60 张；20 张有 EXIF；逐段列出 `EXIF/XMP/Photoshop_IRB/APP0_other/ICC/JFIF/Adobe`。

## 3. 剥了哪些字段、哪些图

### 3.1 受影响（改写）的 20 张

| 文件 | 旧 sha256（前 12） | 新 sha256（前 12） | bytes | 丢弃段 |
| --- | --- | --- | --- | --- |
| freshb_001 | 35c6b179ff9c… | 51c395838bf1… | 107948 → 107812 | EXIF |
| freshb_002 | edfa6276dab1… | 51473208e5a5… | 126091 → 125955 | EXIF |
| freshb_007 | ad6e35d1de10… | d6457f745255… | 1781038 → 1770920 | APP0_other, EXIF, Photoshop_IRB, XMP |
| freshb_008 | 15d3399bc427… | 98698b977452… | 132628 → 132386 | EXIF |
| freshb_010 | 4170982c749e… | b8cf8af3e709… | 134700 → 134500 | EXIF, Photoshop_IRB |
| freshb_011 | bc24769c2868… | c3c1f58b37f5… | 71313 → 64138 | EXIF, XMP |
| freshb_012 | fc822e830cdf… | a36b8836622c… | 196557 → 196467 | EXIF |
| freshb_014 | 974848f8862b… | dd6bd9334f41… | 92763 → 92431 | EXIF, Photoshop_IRB |
| freshb_016 | c2e87bbaf8d5… | c9ae2e736c47… | 257460 → 257328 | EXIF |
| freshb_026 | 081c6388851f… | f7fbfc44789b… | 133457 → 133373 | EXIF |
| freshb_027 | 9a19f5a0ea3d… | d9d21a75580f… | 147192 → 147102 | EXIF |
| freshb_029 | 5a5887d79f79… | 7bd108fcf2f5… | 145506 → 145188 | EXIF |
| freshb_035 | ec475c87cbfa… | bc6276f18f04… | 367429 → 367349 | EXIF |
| freshb_038 | 64bb461243b4… | 2de17547f381… | 111085 → 110953 | EXIF |
| freshb_040 | a330025c06dd… | 986b4eee7165… | 131247 → 131191 | EXIF |
| freshb_041 | 97bbe906c830… | 7318f7ba5c78… | 138162 → 138106 | EXIF |
| freshb_043 | 0839fa281f67… | 567f5ab5a319… | 118816 → 118756 | EXIF |
| freshb_046 | 8659026a71b1… | eca4cb4da745… | 203023 → 202841 | EXIF |
| freshb_054 | d2089543dcba… | 05005935ebbe… | 396554 → 396506 | EXIF |
| freshb_057 | 09a8166f288c… | e6de401e2726… | 486628 → 486566 | EXIF |

完整 64 位新旧 sha、逐字段清单见 `manifest.json` 各项与 `exif_inventory_before.json`。其余 40 张本来就是 **无 EXIF/XMP/IPTC/COM**（只有部分带 ICC/JFIF/Adobe 颜色段），**一个字节未动**，sha256 不变。

丢弃元数据段合计：**EXIF 20、XMP 2、Photoshop_IRB 3、APP0_other 1 = 26 段**（+ staging 另计，见 §6）。
保留下来的元数据段（无 PII）：`ICC_PROFILE` 38、`JFIF` 5、`Adobe` 2（`freshb_060` CMYK 与 `freshb_007` 的 APP14；均非 EXIF）。

### 3.2 EXIF 字段覆盖（62 种 tag / 123 个实例；完整表见 `exif_inventory_before.md`）

| 类别 | 字段（出现张数） |
| --- | --- |
| 署名 / 描述 / 设备 | **Artist ×12**、**Copyright ×8**、**ImageDescription ×8**、Make / Model / Software / DateTime ×1（均在 007）、UserComment ×1（007）、XPTitle / XPAuthor / XPKeywords / XPSubject ×1（011） |
| 相机 / 拍摄参数（ExifIFD） | 007 的 37 个：ExifVersion、ExposureTime、FNumber、ISOSpeedRatings、ShutterSpeedValue、ApertureValue、ExposureBiasValue、MaxApertureValue、FocalLength、FocalLengthIn35mmFilm、LensSpecification、LensModel、BodySerialNumber、DateTimeOriginal、SubsecTimeOriginal、FocalPlaneXResolution/YResolution/ResolutionUnit、Flash、LightSource、MeteringMode、ExposureProgram、ExposureMode、WhiteBalance、SceneCaptureType、GainControl、Contrast、Saturation、Sharpness、SubjectDistanceRange、DigitalZoomRatio、SensingMethod、FileSource、SceneType、ExifImageWidth/Height、UserComment（共 37；以 `exif_inventory_before.json` 为准） |
| 其它 IFD0/ExifIFD 杂项 | YCbCrPositioning ×15、ExifOffset ×5、ResolutionUnit/XResolution/YResolution 各 ×5、ExifImageWidth/Height ×2、DateTimeOriginal ×2、SubsecTimeOriginal ×2、LightSource ×2、Orientation ×2（010=1、027=0）、ColorSpace ×1（010）、Rating / RatingPercent ×1（011）、0xEA1C ×1（011）、ImageWidth/ImageLength ×1（027） |
| GPS | **0 张（无 GPS IFD、无 GPS tag）** |

### 3.3 元数据里的 PII（仅掩码；不复述原值）

| 文件 | 类型 | 位置 | 掩码 |
| --- | --- | --- | --- |
| freshb_001.jpg | email | `EXIF.IFD0.Copyright` | `p***@***.com` |
| freshb_001.jpg | phone | `EXIF.IFD0.Artist`（姓名 + 9 位手机号） | `#########` |
| freshb_002.jpg | email | `EXIF.IFD0.Copyright` | `p***@***.com` |
| freshb_002.jpg | phone | `EXIF.IFD0.Artist`（姓名 + 9 位手机号） | `#########` |
| freshb_007.jpg | email | `XMP`（`Iptc4xmpCore:CiEmailWork`，工作邮箱） | `l***@***.gov` |

额外：**freshb_007** 的 EXIF `ImageDescription`（同时在 IPTC Caption 2:120 与 XMP `dc:description` 里有镜像）含一名学生、一名教师与两名美国官员的**真实姓名**；`UserComment` 为摄影者署名。XMP 还带 `Iptc4xmpCore` 的 **工作邮箱、工作街道地址、城市/州/邮编/国家、工作 URL** 共 8 个联系字段，以及相机序列号、镜头、日期、编辑历史等。这些全部随 `EXIF`/`XMP`/`Photoshop_IRB`/`APP0_other` 段被移除；描述里的人名、地址、邮箱值**未写入本报告或证据文件**（只留掩码 + 归一化值 sha256），公开摄影者署名沿用 manifest attribution。
（r860 说“另有几张描述含人名”：在**图片元数据**里只有 `freshb_007` 的 EXIF/IPTC/XMP 描述有此问题，已随 EXIF 剥除；`manifest.description` 里的姓名属另一层，见 §7 残留。）

## 4. manifest 更新

`data/real_ehs_fresh_test_r853/manifest.json`（原 66,344 B → 90,972 B，含逐项溯源字段）：

- **每项**：重算 `sha256`、`bytes`、`width`、`height`；新增
  - `original_sha256`（剥离前的旧 sha，用于溯源；未改动的 40 张与 `sha256` 相同）
  - `exif_scrubbed: true`（**全部 60 项**：表示该项已通过 EXIF 清洗门禁；是否真的改了字节看下一项）
  - `exif_scrubbed_action: "metadata_stripped"`（20 张）或 `"no_exif_noop"`（40 张）
  - `exif_fields_removed: [...]`（20 张；如 001=`["Artist","Copyright","YCbCrPositioning"]`；007=44 个）
  - `metadata_removed: [...]`（如 007=`["APP0_other","EXIF","Photoshop_IRB","XMP"]`；011=`["EXIF","XMP"]`）
- **顶层新增 `exif_scrub`**：round/issue/script/method、`manifest_sha256_before`、`n_exif_present_before=20`、`n_modified=20`、`n_already_clean_noop=40`、`n_gps_before=0`、`n_xmp_before=2`、`n_iptc_photoshop_before=2`（解析到 IPTC 数据集的张数：007/014）、`n_photoshop_app13_before=3`（007/010/014）、`files_*`、`exif_field_counts_before`、`dropped_metadata_kind_counts`、`attribution_note`、`evidence`、`staging_extra`。
- **顶层 `notes`** 追加一条 r863 说明；**`verification`** 重写为 r863 验证（原字段保留 + `exif_gate` + 全库重扫信息）。
- **未改动**：`title / license / license_family / license_url / artist / page / description / query / query_group / commons_category / original_width / original_height / other_queries` 等 60 项全部逐字段比对一致（独立 QA：0 个意外变更）；`counts_by_*`、`n`、`exclusion` 未动。
- 旧 manifest / 旧 verify 仍保留在 `_work/exif_scrub_r863/manifest.before.json` / `verify.before.json`；`_work/verify.json` 已替换为 r863 结果，`_work/exif_scrub_r863/verify_r863.json` 为同内容副本。
- 新 manifest 自身 sha256：**`a4c0ecc3a8d72154a7e1c9e08871098b852e1ee9efd51a313d1a6be918e3d687`**（在 verification 块落盘后计算，`_work/verify.json` 的 `manifest_sha256_after` 与之一致）。
- `_work/verify.json` sha256：`7fee64039f57bafc8bce392a6f24554181d3100b7b59723a13e4b1bedd51df5d`。

> 注意：`reports/fusion/resident_optimizer/risk_recall/fresh60b_risk_frozen_r857_prereg.md` 里引用的是**旧** manifest sha（`7692…`）；本任务写入范围不含该文件，未改它。合入后应给该预注册加注“r863 剥 EXIF 后 manifest 更新为 `a4c0…`，内容/顺序/标注状态未变，仅图片字节与 manifest 自身 sha 变化”。README 未提 manifest sha，无需同步。

## 5. 重验（全部通过；`errors=0`）

`_work/verify.json`（schema `fresh-testset-r853-verification-v2`，`round: r863-exif-scrub`）要点：

| 检查 | 结果 |
| --- | --- |
| manifest / 文件数 | 60 / 60，`image_files_match=true`，`recompute_errors=[]` |
| 逐项 sha256/bytes/dims 重算 | 60/60 通过（与 manifest 一致） |
| 池内唯一性 | unique sha256 60、unique title 60、unique page 60 |
| 可读 / 尺寸 / mode | 60/60；尺寸 60/60 与剥离前相同；mode 相同（含 `freshb_060` CMYK） |
| **像素一致** | **60/60**：`sha256(mode|WxH|tobytes())` 剥离前后逐位相等（无重编码） |
| **EXIF-free** | **60/60**：`len(Image.getexif())==0`、`'exif' not in info`、无 EXIF APP1 段；原始字节中 `Exif\0\0` 出现 0 次 |
| GPS-free | 60/60；无 GPS IFD/段 |
| XMP / Photoshop / COM / 其它可丢段 | 60/60 都为 0 残留；`xmpmeta`、`Photoshop 3.0` 原始字节 0 次；EOI 后 trailing 0 |
| 保留段 | 仅 `ICC_PROFILE` 38、`Adobe` 2、`JFIF` 5（非 PII） |
| 文本元数据 PII | 0（已没有任何 EXIF/XMP/IPTC 文本字段）；旧 PII 归一化值哈希在**新文件全字节**中命中 **0** |
| 旧 PII 原文残留 | 0（对旧 email/phone 的归一化 sha 做全文件正则候选比对） |
| 误报说明 | `freshb_060` 的 **ICC 二进制**（约 600 KB CMYK profile）有 15 处随机数字串被 phone 正则命中（非电话、非可读文本，已确认不等于旧 PII）；`freshb_031` 的**熵编码像素数据**有 1 处 8 字节随机串形似 email（`O5@…` 形态，压缩字节，不是元数据）。二者都不是联系信息；文本元数据命中=0。 |

**SHA256 交集（新池）**：

| 对照集合 | 集合大小 | 交集 |
| --- | ---: | ---: |
| r785（holdout manifest + bbox pilot） | 71 | **0** |
| r786（merged_boxes_r786） | 56 | **0** |
| r801（fresh60 manifest） | 60 | **0** |
| r785 ∪ r786 ∪ r801 | — | **0** |
| `_work/exclusion_index.json` 全库（data/+reports/ 既有图片 + JSON 引用 sha） | 12,701 | **0** |
| 独立全库重扫（本次重新遍历 data/+reports/，排除 r853，`.jpg/.jpeg/.png/.webp`） | 11,778 图 / 10,205 sha | **0** |

- 新池 60 个 sha 互不重复；新旧 sha 交集 = 40（正是 40 张未改动的图，预期）；20 张改写图的新 sha 与旧 sha 不同且均不在任何对照集合。
- 独立 QA 脚本（`_work/exif_scrub_r863/qa_independent_r863.py`）用 PIL 再查一遍：60/60 可读、尺寸 60/60、像素一致 60/60、`getexif()` 全 0；并检查 **整个 r853 目录（含 `_work/staging`、`contact_sheets`）226 张 jpg：有 EXIF 的 = 0**。
- 可复跑（只读）：`python data/real_ehs_fresh_test_r853/_work/exif_scrub_r863/qa_independent_r863.py`。`verify` 子命令会刷新 `verified_at` 从而改 manifest sha，复核请用 QA 脚本，不要随手重跑 `verify`。

## 6. 额外防护：`_work/staging` 的 156 张候选也剥了（不计入 60 张交付集）

r860 指出 `_work/staging/` 里也有同样邮箱/电话的原图。实测比审计说的更多：**156 张候选中 37 张有 EXIF、3 张有 XMP、2 张有 IPTC、4 张有 Photoshop APP13、1 张有 APP0_other、2 张有 COM**，其中 **3 张含 email、3 张含 phone**（`c01_p140988848/849` = freshb_001/002 的原图，同邮箱+手机；`c02_p64976638` = freshb_007 原图的 XMP 工作邮箱；`x10_p43328700` 的 Copyright 含两个电话号码）。为防“同目录残留”，**用同一无损段剥离把这 38 张也处理了**（37 含 EXIF + `c08_p13131430` 仅含 2 个 COM 注释）。

- 影响：**38/156** 改写；**156/156** 无 EXIF、无 GPS；**156/156** 解码像素逐位一致；与旧 PII 哈希命中 0；仅保留 ICC 70 / JFIF 20 / Adobe 2；`staging.json` 的 `sha256`/`bytes` 已同步，并加 `original_sha256` / `exif_scrubbed` / `exif_scrubbed_action`；`staging.before.json` 备份。
- `_work/staging.json` sha256：`6ab08e0c…c7b95` → **`ad0ed3a180aa77db0db8dd48730fcbab25dee0dce74c3d08926b05de5e4bc326`**。
- 证据：`staging_inventory_before.json/.md`、`staging_apply_log.json`、`staging_verify_r863.json`（`ok=true, errors=0`）。
- `_work/contact_sheets/*.jpg` 10 张本来就没有 EXIF，未动。`_work/` 仍**不是交付集**、不应随包发布（见 §7）。

## 7. 残留风险 / 未动项（诚实边界）

1. **`manifest.description` / `title` 仍含人名**：`freshb_007 / 029 / 031 / 043 / 045` 的 `description` 含具名个人（另 026 的 credit）；`artist` 60/60 保留（CC BY/BY-SA 的公开署名义务，r860 明确“不应删除”）。这些是 **manifest 文本 / 公开许可署名**，r863 **未改**（任务只授权剥 EXIF；改描述会影响署名/来源记录）。若要进一步最小化公开摘要里的姓名，需用户另行决定并单独一轮（可只改展示摘要，保留完整 attribution/CREDITS 以满足许可）。图内 EXIF/XMP/IPTC 里的同样人名已随元数据剥掉。
2. **`_work/` 不要随包发布**：`_work/staging` 已剥，但 `_work/search_cache/*.json`、`_work/screening.json` 等仍含 Wikimedia Commons API 的公开 extmetadata（部分含作者公开邮箱/姓名/描述；`staging.json` 也含描述/署名等 extmetadata，但无邮箱）——不是本次图片 EXIF，但若整目录外发仍是 PII 面。建议发布时只带 `images/` + `manifest.json` + `README_r853.md`（+ 本报告），或在 `.gitignore`/打包清单里排除 `data/real_ehs_fresh_test_r853/_work/`；要做 EXIF 门禁时连 `_work` 一起扫。
3. **旧 manifest sha 的引用**：`fresh60b_risk_frozen_r857_prereg.md` 仍写旧 sha `7692…`（不在本任务写入范围）；需补一行 supersede 说明（内容/顺序/标注状态未变，只是图片字节和 manifest 自身 sha 变了）。
4. **原图未保留**（有意）：带 PII 的旧图不留副本；回滚需要从 Wikimedia 重下旧 sha 的缩略图。旧 sha 全在 `manifest.before.json` / 每项 `original_sha256`，旧 EXIF 字段/掩码在 `exif_inventory_before.json`。
5. **误报**：`freshb_060` ICC 二进制 15 处 phone-like、`freshb_031` 熵编码 1 处 email-like（随机字节，非元数据）；已单列，不当作 PII。没有对图片做“可读文本/OCR 层 email/phone”扫描（本次只做元数据；视觉内容不在 EXIF 范围）。
6. **未做人脸/车牌检测**：与 r860 相同，不能宣称图片一定无人脸/车牌；本次只处理 EXIF/元数据里的姓名与联系方式。
7. **`_work/staging` sha 已变**：只在 `staging.json` 里同步；未发现其它文件引用 staging 的 sha（`grep` 过）。`staging.json` 仍是候选池记录，不是交付清单。
8. **`verify` 会改 manifest sha**：重跑 `scrub_exif_r863.py verify` 会更新 `verified_at` → 新 manifest sha；本报告记录的是当前落盘值 `a4c0…`。只读复核请用 `qa_independent_r863.py`。
9. 没有 commit（按任务）；`_work/staging` 之外我没有动任何 r853 以外的数据；r785/r786/r801 仅只读比对。

## 8. 以后入库图片都应过 EXIF 门禁（硬规则）

**从 r863 起，任何图片进入数据集 / 评测池 / 发布包之前都必须先过 EXIF 门禁；不过门禁不得入库、不得发布。**

门禁清单（最小充分集）：

1. **扫描**每张新图：PIL `getexif()` 必须为空；不存在 APP1 EXIF/XMP、APP13 Photoshop/IPTC、COM；无 GPS IFD；文本元数据（EXIF 文本 tag、XMP、IPTC、COM）中 email/phone 正则命中 = 0。**同时扫描 `_work/staging`**（或根本不打包 `_work`）。
2. **不干净就无损剥**（JPEG 段级白名单剥离，保留 ICC/JFIF/Adobe；不重编码），或拒收。**必须做“解码像素逐位一致 + 尺寸/mode 不变”比对**，并保留 `sha256(mode|WxH|tobytes())` 前后证据。
3. **署名留在 manifest**：`artist / license / license_url / page / title` 是许可义务，**不要**为了“去人名”删掉；EXIF/XMP 里的联系信息可以剥，公开署名必须保留。`description` 中的姓名要单独评估（见 §7）。
4. **更新 manifest**：重算 `sha256 / bytes / width / height`；每项写 `original_sha256`、`exif_scrubbed: true`、`exif_scrubbed_action`（`metadata_stripped` / `no_exif_noop`）、`exif_fields_removed`、`metadata_removed`；顶层写 `exif_scrub`（含 `manifest_sha256_before`、计数、证据路径）；同步更新 `verification`。
5. **重验**：60/60 可读 + 尺寸一致 + 像素一致 + EXIF/GPS/PII 全 0；新池 SHA 与所有参考集及全库 exclusion index 交集 = 0；记录**新 manifest sha256**。旧 manifest sha 的引用（预注册/README）要加注新 sha。
6. **版本化/可追溯**：保留 `manifest.before.json`、掩码 EXIF 清单、`verify.json`；**不要**把原始 PII 值写进报告/日志/清单；破坏性修改前先备份 manifest。
7. **发布纪律**：只发 `images/` + `manifest.json` + README/报告；`_work/`（staging、search cache、screening）默认不发布；`_work/staging` 已经一并剥过，但仍不作为交付集。
8. 建议把 `qa_independent_r863.py` 的检查思路固化成 `scripts/exif_gate.py` 并在 `scripts/recipe`/CI 里对 `images/` + manifest 跑（本任务只写 r853 与报告，未新增 scripts/）。门禁失败 → 阻断入库，而不是“先提交再说”。

## 9. 证据索引（均未 commit）

| 文件 | 内容 |
| --- | --- |
| `data/real_ehs_fresh_test_r853/manifest.json` | 新 manifest（sha256 `a4c0ecc3…e3d687`） |
| `data/real_ehs_fresh_test_r853/_work/verify.json`（同内容副本：`_work/exif_scrub_r863/verify_r863.json`） | r863 完整逐项验证（sha256 `7fee6403…d51df5d`） |
| `.../_work/exif_scrub_r863/manifest.before.json` | 原 manifest 备份（sha256 `7692d220…40a8ee`） |
| `.../_work/exif_scrub_r863/verify.before.json` | 原 verify 备份（sha256 `efca80d0…b9cf1e`） |
| `.../_work/exif_scrub_r863/exif_inventory_before.json` / `.md` | 原图 EXIF/XMP/IPTC/段清单（掩码值 + 字段 + 长度 + sha256 + 像素 sha256） |
| `.../_work/exif_scrub_r863/apply_log.json` | 60 张逐项剥离日志（旧/新 sha、bytes、丢弃段、像素一致） |
| `.../_work/exif_scrub_r863/qa_independent_r863.py` | 独立 QA（清单 diff、PIL/裸字节、交集、全 r853 扫描） |
| `.../_work/exif_scrub_r863/scrub_exif_r863.py` | 主脚本（inventory/apply/manifest/verify） |
| `.../_work/exif_scrub_r863/staging.before.json` / `staging_inventory_before.*` / `staging_apply_log.json` / `staging_verify_r863.json` | staging 额外剥离的全套证据 |
| `.../_work/exif_scrub_r863/scrub_staging_r863.py`、`dryrun_r863.py`、`inspect_exif.py`、`inspect_deep.py`、`probe_xmp.py`、`scan_pii_before.py` | 只读探针/干跑/额外脚本（值均掩码；探针原始输出 `_inspect_deep.out.txt` 已删除，避免把原始描述/PII 留在证据目录） |

复现（只读）：`cd D:\XHHinfo\projects\lab-safety-agent-v0.1` → `.\.venv\Scripts\python.exe data\real_ehs_fresh_test_r853\_work\exif_scrub_r863\qa_independent_r863.py`。
