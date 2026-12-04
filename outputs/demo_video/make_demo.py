import cv2, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

ROOT = r"D:\JuniorAutumn\交叉项目训练-生物信息学概论与实践\大作业2026\第四组项目-原始baseline对照版\netpharm-demo"
OUT = os.path.join(ROOT, "outputs", "demo_video")
W, H, FPS = 1280, 720, 30
font = r"C:\Windows\Fonts\NotoSansSC-VF.ttf"
font_bold = r"C:\Windows\Fonts\simhei.ttf"
def F(size, bold=False): return ImageFont.truetype(font_bold if bold else font, size)
def txt(d, xy, s, size, fill=(244,242,250), bold=False, anchor=None): d.text(xy, s, font=F(size,bold), fill=fill, anchor=anchor)
def roundbox(d, box, r, fill, outline=None, width=1): d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)
def fit(im, size):
    iw,ih=im.size; sw,sh=size; scale=max(sw/iw,sh/ih); im=im.resize((int(iw*scale),int(ih*scale)),Image.Resampling.LANCZOS); return im.crop(((im.width-sw)//2,(im.height-sh)//2,(im.width-sw)//2+sw,(im.height-sh)//2+sh))
fig={}
for n in ['cross_study','candidate_heatmap','sensitivity']:
    p=os.path.join(ROOT,'outputs','analysis','figures',n+'.png')
    if os.path.exists(p): fig[n]=Image.open(p).convert('RGB')
chapters=[
 (0,8,'疾病表达证据','从一个问题开始：候选靶点的变化，能否被独立研究重复？','疾病表达证据检索与靶点支持分析'),
 (8,18,'先把问题说清楚','我们不把“有变化”直接说成“有效”。\n先锁定疾病、组织、比较关系，再追溯每一条统计证据。','任务边界：疾病 × 组织 × 比较'),
 (18,31,'一条证据链','研究筛选、基因标准化、效应量与校正 P，\n每一步都保留来源与缺失状态。','GSE54456  RNA-seq    GSE14905  微阵列'),
 (31,43,'跨研究复核','单研究显著，只是候选。\n两项独立研究同向且显著，才进入更稳的支持区。','18 个单研究显著候选  →  13 个获独立同向支持'),
 (43,53,'冲突也要被看见','IL6 在两项研究中方向相反。\n这不是要被抹平的噪声，而是需要被解释的证据。','IL6：方向冲突  /  CACNG3：统计信息不完整'),
 (53,64,'从静态表达走向任务扩展','我们进一步加入轻重分组与治疗前后随访，\n把“表达变化”放回具体时间窗口和配对样本中。','severity  ·  follow-up  ·  多疾病/组织查询'),
 (64,74,'最后留下什么','可复核的结果、清晰的边界、以及一条不会过度承诺的结论。','不把表达关联解释为治疗有效性或因果机制'),
 (74,82,'NetPharm Demo','疾病表达证据检索与靶点支持分析\n第四组 · 原始 baseline 对照版','Evidence first. Claims bounded.')]
def base():
    im=Image.new('RGB',(W,H),(21,38,48)); d=ImageDraw.Draw(im)
    for i in range(0,W,80): d.line((i,0,i,H),fill=(35,61,71),width=1)
    for j in range(0,H,80): d.line((0,j,W,j),fill=(35,61,71),width=1)
    return im
def frame(t):
    for i,(a,b,title,body,label) in enumerate(chapters):
        if a<=t<b:
            p=(t-a)/(b-a); im=base(); glow=Image.new('RGBA',(W,H),(0,0,0,0)); gd=ImageDraw.Draw(glow); x=int(120+980*p); gd.ellipse((x-140,-80,x+140,220),fill=(175,93,133,45)); im=Image.alpha_composite(im.convert('RGBA'),glow.filter(ImageFilter.GaussianBlur(35))).convert('RGB'); d=ImageDraw.Draw(im)
            txt(d,(86,76),f'{i+1:02d}  /  {label}',18,(173,218,208),True); txt(d,(86,145),title,52,(248,247,250),True)
            y=250; reveal=min(1,max(0,(p-.12)/.55))
            for k,line in enumerate(body.split('\n')):
                if k/max(1,len(body.split('\n')))<=reveal+0.01: txt(d,(90,y),line,27,(224,222,232)); y+=52
            roundbox(d,(760,170,1190,555),28,(248,246,250),(150,132,170),2)
            if i in [2,3,4] and 'cross_study' in fig: im.paste(fit(fig['cross_study'],(390,280)),(800,210)); d=ImageDraw.Draw(im); sx=805+int(360*p); d.ellipse((sx-32,300,sx+32,364),outline=(181,83,130),width=5); d.line((sx,220,sx,500),fill=(181,83,130),width=3)
            elif i==5 and 'candidate_heatmap' in fig: im.paste(fit(fig['candidate_heatmap'],(380,270)),(805,215)); d=ImageDraw.Draw(im)
            elif i==6 and 'sensitivity' in fig: im.paste(fit(fig['sensitivity'],(380,270)),(805,215)); d=ImageDraw.Draw(im)
            else:
                cs=[(825,300),(975,300),(1125,300)]
                for q,c in enumerate(cs):
                    d.ellipse((c[0]-34,c[1]-34,c[0]+34,c[1]+34),fill=(226,216,237),outline=(113,81,143),width=3); txt(d,c,['↗','⌁','✓'][q],38,(91,70,119),True,'mm')
                    if q<2: d.line((c[0]+38,c[1],cs[q+1][0]-38,cs[q+1][1]),fill=(113,81,143),width=4)
            roundbox(d,(86,585,1190,655),18,(36,30,48)); txt(d,(112,620),label,22,(238,228,243),True,'lm'); d.line((86,690,1190,690),fill=(73,86,96),width=3); d.line((86,690,86+int(1104*(t/82)),690),fill=(181,83,130),width=5); return np.array(im)[:,:,::-1]
    return np.array(base())[:,:,::-1]
path=os.path.join(OUT,'netpharm_demo_fancy.mp4'); w=cv2.VideoWriter(path,cv2.VideoWriter_fourcc(*'mp4v'),FPS,(W,H))
for n in range(int(82*FPS)): w.write(frame(n/FPS))
w.release()
with open(os.path.join(OUT,'netpharm_demo_narration.txt'),'w',encoding='utf-8') as f:
    f.write('NetPharm Demo 配音稿（建议语速：每分钟 150–170 字；重音落在章节标题和数字上）\n\n')
    for a,b,title,body,label in chapters: f.write(f'[{a:02d}s–{b:02d}s] {title}\n{body.replace(chr(10)," ")}\n画面提示：{label}\n\n')
print(path)
