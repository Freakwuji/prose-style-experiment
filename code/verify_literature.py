import json
import urllib.request
from pathlib import Path

LIT = Path(r"D:\My World\Study\项目\文风\docs\literature.json")


def main():
    rows = json.loads(LIT.read_text(encoding="utf-8"))
    bad = []
    for r in rows:
        rid = r["id"]
        try:
            if rid.startswith("arxiv:"):
                aid = rid.split(":", 1)[1]
                url = "https://export.arxiv.org/api/query?id_list=" + aid
                body = urllib.request.urlopen(url, timeout=30).read().decode("utf-8", "ignore")
                ok = aid in body and "<entry>" in body
            else:
                doi = rid.split(":", 1)[1]
                url = "https://api.crossref.org/works/" + doi
                body = urllib.request.urlopen(url, timeout=30).read().decode("utf-8", "ignore")
                ok = '"DOI"' in body or '"title"' in body
            print(("OK   " if ok else "MISS ") + rid)
            if not ok:
                bad.append(rid)
        except Exception as e:
            print("FAIL " + rid + " " + type(e).__name__)
            bad.append(rid)
    print(f"\n验证 {len(rows)} 条，失败 {len(bad)} 条")
    if bad:
        print("失败清单：", bad)


if __name__ == "__main__":
    main()
