# 차트 그리기: python chart.py <종목코드> <이름> <저장할 png> (data/ 의 CSV 사용)
import sys, pandas as pd, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
fs=[f for f in fm.findSystemFonts() if any(k in f for k in ("Nanum","Noto Sans CJK","NotoSansCJK","NotoSansKR"))]
if fs: fm.fontManager.addfont(fs[0]); plt.rcParams["font.family"]=fm.FontProperties(fname=fs[0]).get_name()
code,name,out=sys.argv[1],sys.argv[2],sys.argv[3]
df=pd.read_csv(f"data/{code}.csv",index_col=0,parse_dates=True)
c=df.Close; 
for n in (20,60,224): df[f"ma{n}"]=c.rolling(n).mean()
d=df.tail(250)
fig,(a,b)=plt.subplots(2,1,figsize=(10,6),height_ratios=[3,1],sharex=True)
a.plot(d.index,d.Close,color="#14181F",lw=1.4,label="종가")
for n,col in ((20,"#E0464B"),(60,"#2A4FE3"),(224,"#0F9E6E")): a.plot(d.index,d[f"ma{n}"],color=col,lw=1,label=f"{n}일선")
a.set_title(f"{name} 일봉 (최근 1년) · 종가 {c.iloc[-1]:,.0f}원",loc="left",fontsize=13)
a.legend(loc="upper right",fontsize=9,frameon=False); a.grid(alpha=.2)
a.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v,_:f"{v/1e4:,.0f}만"))
b.bar(d.index,d.Volume,color="#8E97A8",width=1); b.set_ylabel("거래량"); b.grid(alpha=.2); b.yaxis.set_visible(False)
for s in ("top","right"): a.spines[s].set_visible(False); b.spines[s].set_visible(False)
plt.tight_layout(); plt.savefig(out,dpi=110)
