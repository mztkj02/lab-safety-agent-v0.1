import sys
from pathlib import Path

sys.path.insert(0, "src")
from llm import get_llm  # noqa: E402

llm = get_llm()
answer = llm.analyze_images(
    '这张实验室图里有没有人没戴护目镜？只回 JSON {"goggles": true/false}',
    [Path("data/web_raw/8851786.jpg")],
    task="probe",
)
print(type(answer).__name__, str(answer)[:400])
