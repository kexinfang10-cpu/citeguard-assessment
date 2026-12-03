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
API = "https://api.crossref.org/works"

# ========== 1. 读 bib 文件 ==========
f = open("refs.bib",encoding="utf-8")
text = f.read()

# 对于有多层花括号的字段正确提取出相关信息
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

# 处理Latex转义符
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

# 识别第一作者
def first_author(authors):
   
   # 防止机构名中的and混淆，找到真正的分割and
    depth = 0
    first = authors.strip()

    for i, char in enumerate(authors):
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        elif depth == 0 and authors.startswith(" and ", i):
            first = authors[:i].strip()
            break

    # 检查是否为机构名
    if first.startswith("{") and first.endswith("}"):
        return latex_to_text(first), ""

    name = latex_to_text(first)

    #如果是“姓，名”的写法
    if "," in name:
        family, given = name.split(",", 1)
        return family.strip(), given.strip()

    # 简单的「名 姓」写法，从右边切一次
    parts = name.rsplit(maxsplit=1)
    if len(parts) == 2:
        given, family = parts
        return family, given #按顺序返回姓和名

    return name, ""

papers = []
for block in text.split("@")[1:]:
    
    # 添加：如果识别到是注释，则跳过该部分
    if block.lstrip().lower().startswith("comment{"):
        continue
    
    paper = {}
    # 读取关键字
    paper["key"] = block.split("{")[1].split(",")[0]
    
    # 读取标题，对标题部分字段进行正确处理
    paper["title"] = latex_to_text(read_braced_field(block, "title"))

    # 读取作者，对作者部分字段进行正确处理
    paper["author"] = read_braced_field(block, "author")
    paper["first_author_family"], paper["first_author_given"] = first_author(paper["author"])
    
    y = re.search(r'year\s*=\s*\{?(\d+)', block)
    paper["year"] = y.group(1)
    papers.append(paper)

# print("一共读到", len(papers), "篇文献")
# print(papers)
# raise SystemExit

# ========== 2. 一些小工具 ==========

def xiangsidu(a, b):
    return SequenceMatcher(None, a, b).ratio()


def search(title):
    for i in range(3):
        try:
            r = requests.get(API, params={"query": title, "mailto": EMAIL},
                             headers={"User-Agent": "citecheck/0.1 (mailto:" + EMAIL + ")"})  # crossref要求带上联系方式
            r.raise_for_status() # 检测是否请求异常，如果是返回4xx或者5xx就直接进入except
            data = r.json()
            return data["message"]["items"] # 如果成功了就直接返回，不用再进行第二三次请求
        except Exception as e:
            print(f"第 {i + 1} 次查询失败：{type(e).__name__}: {e}")
            time.sleep(100)
    raise RuntimeError("Crossref 查询在多次尝试后仍失败") # 三次循环结束明确报告请求失败

# items = search("Deep Residual Learning for Image Recognition")
# print("收到候选数量：", len(items))
# raise SystemExit

# ========== 3. 主程序 ==========
with open("report.csv", "w", encoding="utf-8", newline="") as out: # 文件只打开一次，然后循环写入每篇文献的比较信息[原来打开文件放在for循环里面就会导致覆盖]
    w = csv.writer(out)
    w.writerow(["key", "title", "status", "reason"])

    for p in tqdm(papers):
        try:
            items = search(p["title"])
            best = None
            score = -1.0

            # 改：循环遍历依次从所有候选里找到相似度最高的一项，避免选偏
            bib_title = " ".join(p["title"].split()) # 统一标题单词间的空格
            for item in items:
                titles = item.get("title") or []
                if not titles or not titles[0].strip():
                    continue

                candidate_title = " ".join(titles[0].split())
                candidate_score = xiangsidu(bib_title , candidate_title)
                
                if candidate_score > score:
                    best = item
                    score = candidate_score

            '''
            print(
                f'{p["key"]} | 相似度={score:.3f}\n'
                f'  BibTeX 标题：{p["title"]!r}\n'
                f'  Crossref 首条候选：{best["title"][0]!r}'
            )
            '''
            '''
            if p["key"] in {"abadi2016deep", "zhao2024semantic"}:
                print(p["key"], best.get("DOI"))
                for field in ("published", "published-print", "published-online", "issued"):
                    print(field, "=", best.get(field, "字段缺失"))
            '''
                
            same_author = p["first_author_family"] == best["author"][0]["family"] # 改：用之前已经找好的作者和候选作者比较
            
            
            same_year = p["year"] == str(best["published"]["date-parts"][0][0]) # 改：右侧年份要转换成字符串格式才能和左侧匹配进行比较

            if score > 0.9:   # 相似度大于0.9就认为是同一篇[改：之前大于小于号写反了！]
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

        w.writerow([p["key"], p["title"], status, reason])
        time.sleep(1)  # crossref 限速，一秒一个，别删！！

print("搞定！结果在 report.csv")