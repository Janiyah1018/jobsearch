# 一次性文件清理清单（已执行可删项）

Ryan 于 2026-11-12 17:41 ET（America/New_York）确认：「删可删的，不确定的留着」。
已只删除当时清单里标为「可删」的一次性文件；所有「不确定」项、以及点名保留的文件都还在。旧项目 `E:\自动投递工作` 未触及。

端到端的 `run_*.py` 仍是试跑修复的唯一实现（`src` 尚未改），继续保留。

---

## 本次删除结果

### Box

删除 **1,182 个文件，99,418,062 字节（约 94.8 MiB）**。文件系统用量下降 103,493,632 字节（约 98.7 MiB，含目录块等开销）。`/workspace` 目录内容从约 360.7 MB / 9,020 文件减到约 261.3 MB / 7,843 文件。

删除内容：

- `/workspace/realtest/e2e-2026-11-11/apply/` 下各岗位的截图、日志、`result.run*.json`、干跑附加文件、`submit.attempted`、探针脚本等。**保留了全部 `run_*.py`（18 个）和全部 `result.json`（含 `hp-iq-swe/run10/`、`run12_dry/` 里的两份）**，因此没有整目录删除岗位文件夹。
- 同一次试跑的 `jd_cache/`、`feed_jobs.json`、`excel_write/`、`tracker_snapshot.xlsx`、`scrape.log`、`scrape_stats.json`、`scraper/` 副本。
- `morning_sync/` 整个目录。
- `p2/backup-*`、`sync_outgoing*`、`sync_src/` 整个目录。`p2/templates/`、`candidates.json`、`candidates.csv`、`jd_cache/`、`attempted_urls.txt` 等未动。
- `batch2/`、`batch3/`、`submit/`、`dryrun/` 里除 `result.json` 以外的所有文件（截图、日志、源码快照、Excel 暂存等）。这四个目录现在各自只剩下 `result.json`（分别为 15 / 31 / 9 / 6 份）。
- `/workspace/realtest/` 根目录的 JD 文本、日志、`cap.png`、`sr.png`、`dom.html`、探针脚本、`jobs.json`、`costs.txt`、`submit.py`。`TEST_SUMMARY_2026-11-10.md` 和 `overnight_status.md` 保留。
- `/workspace/excel-update/`、`/workspace/apply-v2-bak/`、`/workspace/tmp-scraper/` 整个目录。
- `/workspace/apply-demo/all_info.txt.bak-20261109`。`all_info.txt` 和 `Ryan Zhou Resume.pdf` 保留。
- `/workspace/apply-v2/runs/integration/`、`/workspace/apply-v2/.pytest_cache/`。
- `/tmp/read_tracker.py`、`inventory_pc.py`、`apply-v2-*-out.txt`、`ashby_form.py`。

删除后核对：保留清单 121 项 SHA256 全部一致；`run_*.py` 仍为 18 个，`/workspace/realtest/**/result.json` 仍为 77 个。Chrome 配置、`.secrets`、`apply-v2` 的 `src` / `.venv` / `docs` / `memory`、`ApplyPilot/`、`uploads/` 均在。

### 电脑 `E:\自动投递工作流v2`

删除 **21 个文件，261,243 字节（约 255 KiB）**：

- 项目内 4 个 `__pycache__` 目录（`src\`、`src\apply\`、`src\apply\p2\`、`tests\`），共 125,733 字节。删除后项目内 `__pycache__` 为 0。
- `C:\Users\HUAWEI\AppData\Local\Temp\apply-v2-docs-sync\`（文档同步暂存，7 个文件，56,221 字节）。
- 同目录下本次盘点留下的 `apply-v2-read_tracker.py`、`apply-v2-inventory_pc.py`、`apply-v2-tracker-out.txt`、`apply-v2-inventory-out.txt`（79,289 字节）。

`resumes\` 仍为 116 个文件 / 16,278,392 字节；`runs\` 仍为 43 个文件 / 3,149,058 字节，与删除前完全相同。两份正在用的 Excel 仍在：`tracking\tech投递2027.xlsx`（30,002 字节）、`tracking\公司账号.xlsx`（7,111 字节）。`reference doc\archive\` 未删。未触及旧项目。

追踪表 N / O / P 列共检查 72 条相对路径：

- **70 条目标文件仍在。**
- **2 条在删除前就缺失，本次没有删过对应目录：**
  - P53：`../runs/greenhouse-8039992003/submission-confirmation.png`（Vestwell）
  - P54：`../runs/greenhouse-8199958/submission-confirmation.png`（Cloudflare）
  清理前的 `runs\` 清单里就没有这两个文件夹；它们不是这次删除造成的。

---

## 仍然保留（不确定项与必须保留项）

### 电脑

- 正在用的追踪表和账号表、`resumes\`、`runs\` 确认截图（以及上面两条缺失的 P 列链接，文件本身本来就不在）、`src\`、`docs\`、`config\`、`memory\`（含 `legacy`）、`reference doc\`（含 `archive` 备份）、`tests\`、`state\`、`.cursor\`、`README.md`、`AGENTS.md`、`.gitignore`。

### Box

- `/workspace/apply-v2/` 源码、文档、`memory/FORM_ANSWERS.md`、测试、`.venv`、`AGENTS.md`、`README.md`。
- `/workspace/realtest/e2e-2026-11-11/apply/` 下 18 个 `run_*.py` 与 16 个 `result.json`（岗位目录还在，只是去掉了截图和日志）。
- 该试跑根目录留下的 `README.md`、`apply_list.*`、`build_apply_list.py`、`candidates.*`、`exclude_urls.txt`、`run_p2.sh`、`run.log`、`templates.json`（当时未列入可删清单）。
- `batch2/`、`batch3/`、`submit/`、`dryrun/` 里一共 61 个 `result.json`。
- `/workspace/realtest/p2/templates/`、`candidates.json`、`candidates.csv`、`jd_cache/`、`attempted_urls.txt`、`resume_box.txt`、`run.log`、`SYNC_SRC_README.md`。
- `/workspace/realtest/TEST_SUMMARY_2026-11-10.md`、`overnight_status.md`。
- `/workspace/apply-demo/all_info.txt`、`Ryan Zhou Resume.pdf`。
- `/workspace/ApplyPilot/`、`/workspace/uploads/`。
- `/home/box/.apply-v2-profile/`、`/home/box/.secrets/apply-v2/`。

执行清理时在 `/tmp` 留下了 `do_cleanup_box.py`、`do_cleanup_pc.py`、`cleanup-keep-before.txt`、`cleanup-box-deleted.txt`；电脑 Temp 里还有 `do_cleanup_pc.py`。这些是本次删除脚本和哈希快照，不在原清单里，未自动再删。

### `run_*.py` 哈希（删除前后一致，18/18）

路径均相对于 `/workspace/realtest/e2e-2026-11-11/apply/`。下面是 SHA256 的前 16 位：

| 文件 | SHA256 前 16 位 |
|---|---|
| `run_one.py` | `c5c61d3542ea8ce3` |
| `affirm-it/run_affirm.py` | `3b868a43df949d20` |
| `bedrock-safety/run_bedrock.py` | `4dda474ad21ec1bc` |
| `clay-swe/run_clay.py` | `7a47615e1d59d5b1` |
| `dow-jones/run_dow_jones.py` | `abac8e06e2678797` |
| `enova/run_enova.py` | `a9e4374b4f8623ca` |
| `formulary/run_formulary.py` | `eaa6fcd9daa06204` |
| `gecko-fullstack/run_gecko.py` | `70cfa19a73cd8b81` |
| `genius-ai/run_genius.py` | `90a0d196e989d58c` |
| `hp-iq-swe/run_hp.py` | `1946d144b6e1022e` |
| `hp-iq-swe/run_hp_v2.pre_run11.py` | `1f8c489e23526b6c` |
| `hp-iq-swe/run_hp_v2.py` | `dccacf8839c50889` |
| `idme/run_idme.py` | `ee00447674f2f19d` |
| `notion-ios/run_notion_ios.py` | `c24dbb8d1fcd9716` |
| `notion-ios/run_notion_v2.py` | `71381ba2e57ecf08` |
| `nvidia-ai-ops/run_nvidia.py` | `582f7e1ee1dc579a` |
| `nyt-interactive/run_nyt.py` | `0d3bfd8e1ba61070` |
| `rilla-swe/run_rilla.py` | `8eda9e3df7424acf` |

`result.json`：77/77 仍在，删除前后 SHA256 全部一致。完整哈希记录在 box 的 `/tmp/cleanup-keep-before.txt`。
