import sys
import urllib.request

ids = sys.argv[1:]
for i in ids:
    try:
        url = "https://export.arxiv.org/api/query?id_list=" + i
        body = urllib.request.urlopen(url, timeout=12).read().decode("utf-8", "ignore")
        ok = i in body and "<entry>" in body
        print(("OK   " if ok else "MISS ") + i, flush=True)
    except Exception as e:
        print("FAIL " + i + " " + type(e).__name__, flush=True)
