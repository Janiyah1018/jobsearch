# JobSearch（apply-v2）

Ryan 的自动求职流水线：抓取岗位 → P2 选岗与选简历 → P1 填表提交 → 邮件同步回写状态；P4 把它们串成一条命令。

先读 `AGENTS.md`（布局、文档地图），再读 `HANDOFF.md`（当前状态）。规则在 `rules/`。

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/python -m playwright install chromium
cp config/local.toml.example config/local.toml   # 只在本机和默认不同时才需要（Mac 默认即可）
bin/apply config                                 # 看本机解析出的路径 / 密钥位置（不显示密钥值）
bin/apply help                                   # 所有命令
bin/apply run --dry-run --n 5                    # P4 计划（不开浏览器、不调模型、不提交）
PYTHONPATH=src .venv/bin/python -m pytest tests/unit/test_config.py   # 只跑相关单测；全套约 21 分钟
```

`bin/apply <命令>` 等于 `PYTHONPATH=src .venv/bin/python -m apply <命令>`。命令：`run`（P4）、`runs`、`excel-done`、`job`（单岗位 P1）、
`fill`、`p2`、`mail-sync`、`snapshot`、`excel-write`、`metrics`、`wd-peek`、`config`。

配置：`config/settings.toml`（进 git，相对路径默认值）< `config/local.toml`（不进 git，本机差异）< 环境变量（旧的 `APPLY_*` 名字照用，
或通用的 `APPLY_<段>_<键>`）。代码只通过 `src/apply/config.py` 取路径；简历母版只在 `config/templates.json` 定义。
