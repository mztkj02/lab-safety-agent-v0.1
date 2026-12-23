from pathlib import Path
import sys
import os
from getpass import getpass


import webbrowser
from http.client import HTTPConnection
import json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
import model_profiles_r888 as mp
import secret_store_r896 as ss


URL = "https://api.deepseek.com"
MODEL = "deepseek-flash"


def connect():
    profiles = mp.load_profiles()["profiles"]
    saved = next((p for p in profiles if p["base_url"].rstrip("/") in (URL, URL + "/v1") and p["model"] == MODEL), None)
    original = (saved or {}).get("api_key") or ""
    key = original
    while True:
        if not key:
            key = getpass("请粘贴 DeepSeek API Key，按回车验证（输入隐藏，留空退出）：")
            if not key.strip():
                raise SystemExit("已取消，原配置保留。")
        key = key.strip().strip(chr(34) + chr(39)).strip()
        if key.lower().startswith("bearer "):
            key = key[7:].strip()
        if not key.startswith("sk-") or not key.isascii() or not key.isprintable() or " " in key:
            print("格式不正确，只需粘贴以 sk- 开头的完整密钥。")
            key = ""
            continue
        try:
            client = mp.build_llm_callable(dict(fields, name="DeepSeek Flash", id="probe", api_key=key),
                                           timeout=25, max_retries=0, rate_limit_retries=0)
            reply = client.complete_json("你是连接测试助手。", '只返回 JSON：{"ok":true}')
            if not isinstance(reply, dict) or reply.get("ok") is not True:
                raise SystemExit("连接测试未获得预期结果，原配置保留。")
            break
        except Exception as exc:
            if "401" not in str(exc) and "鉴权失败" not in str(exc):
                raise SystemExit("连接失败，原配置保留。请检查网络、余额和服务状态。") from None
            print("DeepSeek 拒绝了此密钥（401）。请换用有效的新密钥。")
            key = ""
    if saved:
        pid = saved["id"]
        if key != original or not saved["enabled"] or any(saved.get(k) != v for k,v in fields.items()):
            mp.update_profile(pid, enabled=True, api_key=key, **fields)
    else:
        pid = mp.add_profile(name="DeepSeek Flash", api_key=key, **fields)["id"]
    mp.set_active_default(pid)
    os.environ.update(SAFETY_LLM_PROVIDER="openai", SAFETY_LLM_BASE_URL=URL,
                      SAFETY_LLM_MODEL=MODEL, SAFETY_LLM_API_KEY=key)
    print("DeepSeek Flash 连接成功。请保留此窗口。")


if __name__ == "__main__":
    conn = HTTPConnection("127.0.0.1",8024,timeout=3)
    try:
        conn.request("GET","/api/status")
        status = json.loads(conn.getresponse().read())
        if status.get("backend",{}).get("mode") == "api" and "local_weights" in status:
            webbrowser.open("http://127.0.0.1:8024/")
            sys.exit(0)
        raise SystemExit("8024 端口已占用，请先关闭该端口上的旧程序。")
    except ConnectionRefusedError:
        pass
    finally:
        conn.close()
    ss.prepare_local_vault(ROOT)
    connect()
    from app.server import create_app
    from werkzeug.serving import make_server
    with make_server('127.0.0.1',8024,create_app(ROOT),threaded=True) as server:
        webbrowser.open('http://127.0.0.1:8024/')
        server.serve_forever()


