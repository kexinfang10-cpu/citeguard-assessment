# CiteGuard 引用核查器

CiteGuard 读取 `refs.bib` 中的参考文献，在 Crossref 检索候选记录，并比较标题、第一作者姓氏和出版年份。修复过程见 [FIX_LOG.md](FIX_LOG.md)。

## 安装和运行

在 Windows PowerShell 中打开仓库目录，确认能看到 `refs.bib`，然后运行：

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements_fixed.txt
.\.venv\Scripts\python.exe .\citecheck_legacy.py
```

## 查看结果

运行结束后，仓库目录会生成 `report.csv`。报告依次整理出每篇待检测文献的查询结果，内容为 `key`、`title`、`status` 和 `reason`。每次运行都会重新生成报告。
