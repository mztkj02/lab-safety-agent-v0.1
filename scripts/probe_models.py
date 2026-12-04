import sys
from pathlib import Path

sys.path.insert(0, "src")

import os  # noqa: E402

from llm import get_llm  # noqa: E402

for model in ["glm-5.4", "glm-5.3", "glm-4.6", "glm-4.5", "glm-4v-flash"]:
    os.environ["SAFETY_LLM_MODEL"] = model
    try:
        llm = get_llm()
        answer = llm.analyze_images(
            '这张图里有没有人？只回 JSON {"people": true/false}',
            [Path("data/web_raw/8851786.jpg")],
            task="probe",
        )
        print(model, "OK", str(answer)[:80])
    except Exception as err:  # noqa: BLE001
        print(model, "FAIL", str(err)[:120])
