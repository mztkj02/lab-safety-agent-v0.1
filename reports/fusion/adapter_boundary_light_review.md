# adapter 边界轻量复核
1218noon@b3c9c2c；只读；sidecar pytest：53 passed。

结论：无阻断性绕过，原R1已关。单条/列表/映射均走_normalize_observation；非法source/check_type/zone/bbox/ID、错source_image或SHA/尺寸、显式None、重复ID均拒；已有轴拒覆盖；输入不变。

残留（非阻断，confirmed前宜修）：
1) location仅精确黑名单："unknown area"/"未知区域"/"N/A"可过。复现：location="unknown area"（合法bbox/ID）→adapter接受→shadow candidate=1。
2) source_image=" "过非空检查。
3) bbox 120与120.0得不同ID，同区可双计。
4) 未知字段（如spill_or_obstruction）随obs透传。

后续：location语义/规则防御；bbox归一；source_image strip；obs字段白名单。provenance另列。
