# 外部采集 r775 总结（热源+教学场景 50候选；缺失4类3轮无效）

- **B路 CommandCode高速DeepSeek采集**：`data/real_ehs_expansion_r775/heat` **50张**（A活性热源31+B教学动手19；全部real_photo；开放许可CC/PD；哈希去重0重复；来源/作者/许可齐备）。
- **Lead首筛**：**yes1**（extheat_015 甲苯蒸馏：加热+甲苯易燃同台≤50cm）；**partial7**（004/007/013/016/017/029/034：active/易燃物灰区）；**no42**；out_of_scope2（021/042历史照）；PPE按r773豁免→教学场景全不计PPE风险。
- **8条阳性=首筛候选→待3裁判+第三票共识；尚未写gold/consensus/holdout**。
- **A路缺失4类**：3轮102张（generic/分类/实验室词）全部无效（食品检测室/牛蛙/街道碎瓶/博物馆/工业污染清理/军方演练/火箭石灰岩）→有效0；不纳入605池、不计阴性；4类仍0覆盖（`real_ehs_expansion_r775_missing_attempts.md`）。
- holdout仍r774（47；yes4/partial18/no25；仅热源3+试剂20）；**非验收**。
- 下一步：8条热源候选送共识（可DS多会话/其他裁判）；4类缺口需校内自拍图/视频或其他授权来源。
