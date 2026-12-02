import json
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
d = json.load(open("results/synthesis_r56.json", encoding="utf-8"))
for k in ("R29_d vs q_48窗口", "R30_c vs t_48窗口"):
    r = d[k]
    print(k, "A位", r["A位"], "B位", r["B位"], "校正 %.1f%%" % (r["校正胜率"] * 100),
          "n", r["n"], "p %.4g" % r["p"])
for t in ("dq", "ct"):
    r = d["R34_第二判者"][t]
    print("R34", t, "A位", r["A位"], "B位", r["B位"], "校正 %.1f%%" % (r["校正胜率"] * 100),
          "p %.4g" % r["p"])
print("R28", d["R28_位置偏置_cvt"])
