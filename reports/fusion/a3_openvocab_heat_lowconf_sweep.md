# 热源 YOLO-World l 低阈值扫描（post-hoc dev诊断；零API）

- 同H4热源10词；conf0.01原检测缓存后离线阈值；跨类NMS0.5；43图GT10/8正例；post-hoc dev、非验收/不改默认。

| thresh | TP/10 | R | pred | anyhit | 零热源FP图/框 |
|---:|---:|---:|---:|---|---|
| 0.02 | 7 | 70.0% | 25 | 7/8 | 9/12 |
| 0.03 | 6 | 60.0% | 16 | 6/8 | 5/6 |
| 0.04 | 6 | 60.0% | 12 | 6/8 | 4/5 |
| 0.05 | 5 | 50.0% | 11 | 5/8 | 4/5 |
| 0.06 | 4 | 40.0% | 9 | 4/8 | 4/4 |
| 0.08 | 4 | 40.0% | 8 | 4/8 | 3/3 |
| 0.1 | 3 | 30.0% | 4 | 3/8 | 1/1 |
| 0.15 | 2 | 20.0% | 2 | 2/8 | 0/0 |
| 0.2 | 1 | 10.0% | 1 | 1/8 | 0/0 |
| 0.25 | 1 | 10.0% | 1 | 1/8 | 0/0 |

## 亮点阈值0.05 行
```json
[
 {
  "idx": "#01",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#02",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#03",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#05",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#06",
  "gt": 1,
  "pred": 1,
  "hits": [
   [
    "hot plate",
    0.3555
   ]
  ]
 },
 {
  "idx": "#07",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#08",
  "gt": 1,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#09",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#10",
  "gt": 1,
  "pred": 1,
  "hits": [
   [
    "heating mantle",
    0.0528
   ]
  ]
 },
 {
  "idx": "#11",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#12",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#13",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#14",
  "gt": 0,
  "pred": 2,
  "hits": [
   [
    "alcohol lamp",
    0.134
   ],
   [
    "alcohol lamp",
    0.0537
   ]
  ]
 },
 {
  "idx": "#16",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#17",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#18",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#19",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#20",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#21",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#22",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#23",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#24",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#25",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#26",
  "gt": 0,
  "pred": 1,
  "hits": [
   [
    "hot plate",
    0.0952
   ]
  ]
 },
 {
  "idx": "#27",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#28",
  "gt": 0,
  "pred": 1,
  "hits": [
   [
    "hot plate",
    0.0919
   ]
  ]
 },
 {
  "idx": "#29",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#30",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#31",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#32",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#33",
  "gt": 1,
  "pred": 1,
  "hits": [
   [
    "alcohol lamp",
    0.1333
   ]
  ]
 },
 {
  "idx": "#34",
  "gt": 1,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#35",
  "gt": 1,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#36",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#37",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#38",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#39",
  "gt": 1,
  "pred": 2,
  "hits": [
   [
    "hot plate",
    0.1682
   ],
   [
    "alcohol lamp",
    0.0814
   ]
  ]
 },
 {
  "idx": "#40",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#41",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#42",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#43",
  "gt": 3,
  "pred": 1,
  "hits": [
   [
    "alcohol lamp",
    0.0907
   ]
  ]
 },
 {
  "idx": "#44",
  "gt": 0,
  "pred": 0,
  "hits": []
 },
 {
  "idx": "#45",
  "gt": 0,
  "pred": 1,
  "hits": 
```
- 结论：若低阈值TP≥5但零热源FP>1（或误报多）→需安全门控/不采用；若有较好折中点，后续另做独立复核或人审，不直接改默认。
