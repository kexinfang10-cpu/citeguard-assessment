# -*- coding: utf-8 -*-
# citecheck.py
# 检查论文参考文献是不是真的（防止 chatgpt 编文献！！）
# 小王 2025.7
#
# 用法：python citecheck_legacy.py
# 会读 refs.bib，结果输出到 report.csv
#
# TODO: 有时候会卡住不动，不知道为什么
# TODO: 结果好像不太对？？全是疑似编造。。。可能chatgpt编的太多了

import requests
import re
import time
import csv
from difflib import SequenceMatcher
from tqdm import tqdm

EMAIL = "xiaowang_nlp@example.com"
API = "http://api.crossref.org/work"

# ========== 1. 读 bib 文件 ==========
f = open("refs.bib",encoding="utf-8")
text = f.read()

def read_braced_field(block, field_name):
    field_start = re.search(rf"\b{re.escape(field_name)}\s*=\s*\{{", block)
    if field_start is None:
        raise ValueError(f"找不到以左花括号开始的 {field_name} 字段")

    start = field_start.end()
    depth = 1

    for i in range(start, len(block)):
        if block[i] == "{":
            depth += 1
        elif block[i] == "}":
            depth -= 1

        if depth == 0:
            return block[start:i]

    raise ValueError(f"{field_name} 字段缺少配对的右花括号")

def latex_to_text(value):
    replacements = {
        r'{\"o}': "ö",
        r'{\"u}': "ü",
        r"{\'e}": "é",
        r"\{": "{",
        r"\}": "}",
        r"\&": "&",
    }

    result = []
    i = 0

    while i < len(value):
        for source, replacement in replacements.items():
            if value.startswith(source, i):
                result.append(replacement)
                i += len(source)
                break
        else:
            char = value[i]
            if char not in "{}":
                result.append(char)
            i += 1

    return "".join(result)

papers = []
for block in text.split("@")[1:]:
    if block.lstrip().lower().startswith("comment{"):
        continue
    paper = {}
    paper["key"] = block.split("{")[1].split(",")[0]
    paper["title"] = latex_to_text(read_braced_field(block, "title"))
    paper["author"] = read_braced_field(block, "author")
    y = re.search(r'year\s*=\s*\{?(\d+)', block)
    paper["year"] = y.group(1)
    papers.append(paper)

print("一共读到", len(papers), "篇文献")
# print(papers)


# ========== 2. 一些小工具 ==========
def first_author(authors):
    # bibtex 里多个作者是用 and 隔开的
    first = authors.split(" and ")[0]
    if "," in first:
        # "He, Kaiming" 这种格式
        return first.split(",")[0].strip()
    else:
        # "Kaiming He" 这种格式
        return first.split(" ")[-1]


def xiangsidu(a, b):
    return SequenceMatcher(None, a, b).ratio()


def search(title):
    for i in range(3):
        try:
            r = requests.get(API, params={"query": title, "mailto": EMAIL},
                             headers={"User-Agent": "citecheck/0.1 (mailto:" + EMAIL + ")"})  # crossref要求带上联系方式
            data = r.json()
        except:
            print("出错了，等一会重试")
            time.sleep(100)
    return data["message"]["items"]


# ========== 3. 主程序 ==========
for p in tqdm(papers):
    try:
        items = search(p["title"])
        best = items[0]
        score = xiangsidu(p["title"], best["title"][0])
        same_author = first_author(p["author"]) == best["author"][0]["family"]
        same_year = p["year"] == best["published"]["date-parts"][0][0]

        if score < 0.9:   # 相似度大于0.9就认为是同一篇
            if same_author and same_year:
                status = "可信"
            else:
                status = "存疑"
        else:
            status = "疑似编造"
        reason = ""
    except Exception as e:
        # 查不到就是编的
        status = "疑似编造"
        reason = str(e)

    with open("report.csv", "w") as out:
        w = csv.writer(out)
        w.writerow(["key", "title", "status", "reason"])
        w.writerow([p["key"], p["title"], status, reason])

    time.sleep(1)  # crossref 限速，一秒一个，别删！！

print("搞定！结果在 report.csv")
