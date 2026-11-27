# JobSearch（apply-v2）

Ryan 的自动求职流水线：抓取岗位 → P2 选岗与选简历 → P1 填表提交 → 邮件同步回写状态；P4 把它们串成一条命令。

先读 `AGENTS.md`（布局、文档地图），再读 `HANDOFF.md`（当前状态）。规则在 `rules/`。

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/python -m playwright install chromium
cp config/local.toml.example config/local.toml   # 按本机修改
PYTHONPATH=src .venv/bin/python -m pytest tests/unit
PYTHONPATH=src .venv/bin/python -m apply.orchestrate --dry-run --n 5
```
