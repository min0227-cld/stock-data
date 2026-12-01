# 캔들 차트 그리기: python chart.py <종목코드> <이름> <저장할 png> [보여줄 거래일 수, 기본 120]
# data/ 의 CSV 사용. 한국식 색: 상승 빨강, 하락 파랑.
import sys
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import Rectangle

fs = [f for f in fm.findSystemFonts() if any(k in f for k in ("Nanum", "Noto Sans CJK", "NotoSansCJK", "NotoSansKR", "malgun"))]
if fs:
    fm.fontManager.addfont(fs[0])
    plt.rcParams["font.family"] = fm.FontProperties(fname=fs[0]).get_name()

code, name, out = sys.argv[1], sys.argv[2], sys.argv[3]
days = int(sys.argv[4]) if len(sys.argv) > 4 else 120
UP, DN = "#E0464B", "#2A60E3"

df = pd.read_csv(f"data/{code}.csv", index_col=0, parse_dates=True)
for n in (20, 60, 224):
    df[f"ma{n}"] = df.Close.rolling(n).mean()
d = df.tail(days).reset_index()
x = range(len(d))

fig, (a, b) = plt.subplots(2, 1, figsize=(11, 6.5), height_ratios=[3.2, 1], sharex=True)
for i, r in d.iterrows():
    col = UP if r.Close >= r.Open else DN
    a.vlines(i, r.Low, r.High, color=col, lw=0.8)
    lo, h = min(r.Open, r.Close), abs(r.Close - r.Open)
    a.add_patch(Rectangle((i - 0.35, lo), 0.7, max(h, (r.High - r.Low) * 0.01 or 1), color=col))
    b.bar(i, r.Volume, color=col, width=0.7, alpha=0.75)
for n, col in ((20, "#F2A33A"), (60, "#7A5AF0"), (224, "#0F9E6E")):
    a.plot(x, d[f"ma{n}"], color=col, lw=1.2, label=f"{n}일선")

last = d.iloc[-1]
chg = (last.Close / d.Close.iloc[-2] - 1) * 100
a.set_title(f"{name}  {last.Close:,.0f}원  ({chg:+.2f}%)   일봉 · 최근 {days}거래일", loc="left", fontsize=13)
a.legend(loc="upper left", fontsize=9, frameon=False, ncol=3)
a.grid(alpha=0.2)
a.yaxis.tick_right()
a.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
b.yaxis.set_visible(False)
b.grid(alpha=0.2)
step = max(1, len(d) // 8)
b.set_xticks(list(x)[::step])
b.set_xticklabels([t.strftime("%m/%d") for t in d.Date][::step])
for ax in (a, b):
    for s in ("top", "left"):
        ax.spines[s].set_visible(False)
a.set_xlim(-1, len(d))
plt.tight_layout()
plt.savefig(out, dpi=120)
