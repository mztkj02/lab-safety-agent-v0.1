import glob
import json
import os

root = r'D:\XHHinfo\tmp\r860_ui_click_audit\root'
p = os.path.join(root, 'configs', 'llm_config.json')
d = json.loads(open(p, encoding='utf-8-sig').read())
d['model'] = 'glm-4v-flash'
open(p, 'w', encoding='utf-8').write(json.dumps(d, ensure_ascii=False, indent=2) + '\n')

n = 0
for f in glob.glob(os.path.join(root, 'reports', 'sessions', '**', '*_report.json'), recursive=True):
    j = json.loads(open(f, encoding='utf-8').read())
    ip = str(j.get('input_path') or '')
    k = max(ip.find('reports\\uploads'), ip.find('reports/uploads'))
    if k >= 0:
        rel = ip[k:].replace('\\', '/')
        j['input_path'] = rel
        open(f, 'w', encoding='utf-8').write(json.dumps(j, ensure_ascii=False, indent=2) + '\n')
        n += 1

# 还原 events.sqlite3 / memory 等为本轮清理后的初始状态（root 已重建，此步仅确认）
print('rewrote', n, 'report input_paths')
