# JobSearch（apply-v2）· code/

Ryan 的自动求职流水线：抓取岗位 → P2 选岗与选简历 → P1 填表提交 → 邮件同步回写状态；P4 把它们串成一条命令。

这里是代码目录。项目根（`~/Documents/JobSearch`，git 根）放 Ryan 的文件夹 `tracking/ applications/ resumes/ profile/ rules/ archive/`，
程序数据在隐藏的 `.data/`（state、runs、secrets、scraper）。先读 `AGENTS.md`（布局、文档地图），再读 `HANDOFF.md`（当前状态）。规则在项目根的 `rules/`。

```bash
cd ~/Documents/JobSearch/code
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/python -m playwright install chromium
cp config/local.toml.example config/local.toml   # 只在本机和默认不同时才需要（Mac 只开 live_excel_write）
bin/apply config                                 # 看本机解析出的路径 / 密钥位置（不显示密钥值）
bin/apply help                                   # 所有命令
bin/apply run --dry-run --n 5                    # P4 计划（不开浏览器、不调模型、不提交）
.venv/bin/python -m pytest tests/unit/test_config.py   # 只跑相关单测；全套约 21 分钟
```

在项目根就写 `code/bin/apply <命令>`；它等于 `cd code && PYTHONPATH=src .venv/bin/python -m apply <命令>`。命令：`run`（P4）、`runs`、
`excel-done`、`job`（单岗位 P1）、`fill`、`p2`、`mail-sync`、`tracker`、`snapshot`、`excel-write`、`metrics`、`wd-peek`、`config`。

配置：`config/settings.toml`（进 git，相对路径默认值）< `config/local.toml`（不进 git，本机差异）< 环境变量（旧的 `APPLY_*` 名字照用，
或通用的 `APPLY_<段>_<键>`）。代码只通过 `src/apply/config.py` 取路径（`config.code_root()` = 本目录，`config.project_root()` = 上一级）；
简历母版只在 `config/templates.json` 定义。
