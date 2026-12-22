"""產生可供 CloudFormation 驗證的獨立推論範本，不連線或變更 AWS。"""

import sys
from pathlib import Path
from textwrap import indent


def render():
    root = Path(__file__).resolve().parent
    template = (root / "bedrock-bridge.yaml").read_text(encoding="utf-8")
    code = (root / "bedrock_bridge.py").read_text(encoding="utf-8")
    compile(code, "index.py", "exec")
    marker = "          # BRIDGE_SOURCE"
    if template.count(marker) != 1 or "def handler(event, context)" not in code:
        raise ValueError("無法建立推論範本")
    return template.replace(marker, indent(code, "          "))


if __name__ == "__main__":
    target = Path(sys.argv[1])
    with target.open("x", encoding="utf-8") as out:
        out.write(render())
