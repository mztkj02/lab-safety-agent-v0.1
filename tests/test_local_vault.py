import json
import subprocess
import sys
from pathlib import Path


def test_vault_restart(tmp_path):
    src = Path(__file__).resolve().parents[1] / "src"
    def run(body):
        subprocess.run([sys.executable, "-c", f"import sys;sys.path.insert(0,{str(src)!r})\nimport secret_store_r896 as ss\nfrom pathlib import Path\nimport json,getpass\nss._dpapi=lambda *a,**kw:1/0\n" + body], cwd=tmp_path, check=True, timeout=30)

    run("""
replies=iter(['test-password-123']*2)
getpass.getpass=lambda _:next(replies)
ss.prepare_local_vault(Path.cwd())
Path('configs').mkdir()
Path('configs/llm_config.json').write_text(json.dumps({'api_key':ss.protect_secret('fake-only-123')}))
""")
    config = tmp_path / "configs/llm_config.json"
    before = config.read_bytes()
    assert b"fake-only-123" not in before and b"test-password" not in before
    assert json.loads(before)["api_key"].startswith("vault:v1:")
    run("""
replies=iter(['wrong-password-123','test-password-123'])
getpass.getpass=lambda _:next(replies)
ss.prepare_local_vault(Path.cwd())
token=json.loads(Path('configs/llm_config.json').read_text())['api_key']
assert ss.unprotect_secret(token)=='fake-only-123'
try:
    ss.unprotect_secret(token[:-8]+'AAAAAAAA')
except ss.SecretDecryptError:
    pass
else:
    raise AssertionError('tampering accepted')
""")
    assert before == config.read_bytes()
