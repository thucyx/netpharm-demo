"""Supplementary panel for the original illustrated main figure."""
def build_overview(root, tasks):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch
    from matplotlib.font_manager import FontProperties
    plt.rcParams.update({'font.sans-serif':['Microsoft YaHei','SimHei'],'axes.unicode_minus':False,'pdf.fonttype':42})
    fig=plt.figure(figsize=(16,9),facecolor='white'); ax=fig.add_axes([0,0,1,1]);ax.set(xlim=(0,16),ylim=(0,9));ax.axis('off')
    ink='#342D42';purple='#684B88';rose='#97496A';mint='#30665F'
    def t(x,y,s,n=18,c=ink,b=False,**kw):ax.text(x,y,s,fontsize=n,color=c,weight='bold' if b else 'normal',va='top',**kw)
    def box(x,y,w,h,c,e):ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.02,rounding_size=.13',facecolor=c,edgecolor=e,lw=1.3))
    def head(x,y,l,title,c):
        box(x,y-.35,.40,.44,c,c);t(x+.20,y+.01,l,20,purple,True,ha='center');t(x+.55,y+.02,title,23,b=True)
    def chart(x,y,w,h):
        a=fig.add_axes([x/16,y/9,w/16,h/9]);a.spines[['top','right']].set_visible(False);a.spines[['left','bottom']].set_color('#BDB3C7');a.tick_params(labelsize=13,colors='#625B69');a.set_facecolor('none');return a
    ax.text(.15,8.85,'从疾病严重程度到治疗随访',fontproperties=FontProperties(family='SimSun',weight='bold',size=34),va='top',color=ink)
    t(15.8,8.7,'新增矩阵分析 / 原始程序能力实测',17,purple,True,ha='right');ax.plot([.15,15.85],[8.17,8.17],color='#CFBFD5',lw=2)
    box(.15,3.75,6.25,4.15,'#FFFBFC','#E7C9D3');head(.38,7.61,'E','轻重分组：银屑病皮肤','#F7D8E3')
    v=tasks['ps_severity']['results']['IL6'][0]['values']
    t(.43,6.96,'GSE78097  ·  治疗前样本  ·  IL6',17,rose,True)
    a=chart(.92,4.55,2.85,1.95);ys=[v['mild_mean'],v['severe_mean']];a.bar([0,1],ys,color=['#B8DECF','#E9ABC4'],width=.58);a.set_ylim(0,5.7);a.set_xticks([0,1],['轻症 n=14','重症 n=13']);a.set_ylabel('表达均值',fontsize=14)
    for x,y in enumerate(ys):a.text(x,y+.12,f'{y:.3f}',fontsize=17,ha='center',color=ink,weight='bold')
    t(4.04,6.35,'重症 − 轻症',18,rose,True);t(4.05,5.83,f"{v['severe_minus_mild']:+.3f}",31,rose,True);t(4.04,5.08,'独立分组比较\n非同人病程轨迹',15,linespacing=1.7)
    t(.46,4.08,'组间均值差；未额外推断显著性',15,c='#625B69')
    box(6.72,3.75,9.13,4.15,'#FBF8FF','#D4C3E7');head(6.96,7.61,'F','治疗随访：患者内配对','#E5D8F4')
    t(7.01,6.96,'GSE11903  ·  银屑病 / 依那西普  ·  IL6',17,purple,True)
    a=chart(7.52,4.58,7.75,1.95);v=tasks['ps_followup']['results']['IL6'][0]['values'];xs=[1,2,4,12];ys=[v[str(x)]['mean_change'] for x in xs];a.plot(xs,ys,'o-',color='#A17DBF',ms=9,lw=2.5);a.axhline(0,color='#B9ADC5',ls='--');a.set_ylim(-.13,.01);a.set_xlim(.1,12.6);a.set_xticks(xs,[f'{x} 周' for x in xs]);a.set_ylabel('配对平均差',fontsize=14)
    for x,y in zip(xs,ys):
        off=(0,-30) if x in [1,4] else (8,10)
        a.annotate(f"{y:+.3f}\nn={v[str(x)]['pairs']}",(x,y),xytext=off,textcoords='offset points',ha='center',fontsize=12,color=purple)
    t(7.02,4.08,'随访 − 本人基线；按真实周数定位，不绘制虚构患者轨迹',15,c='#625B69')
    head(.18,3.28,'G','多疾病随访与原始程序对照','#DDEAF8')
    t(15.8,3.23,'IL6 / 205207_at   ·   A 与 B 均 skipped，0 行',17,purple,True,ha='right')
    box(.15,2.38,15.7,.48,'#EEE8F5','#EEE8F5')
    for x,label in [(.4,'疾病 / 组织'),(4.4,'研究'),(7.2,'治疗 / 随访'),(11.8,'配对人数'),(14.1,'新版平均差')]:t(x,2.78,label,17,b=True)
    for i,(key,label) in enumerate([('ra','类风湿关节炎 · 滑膜'),('cd_colon','克罗恩病 · 结肠'),('cd_ileum','克罗恩病 · 回肠'),('uc','溃疡性结肠炎 · 结肠')]):
        task=tasks[key];v=next(iter(task['results']['IL6'][0]['values'].values()));y=2.21-i*.43
        ax.plot([.2,15.8],[y-.32,y-.32],color='#E5DFEB',lw=.7)
        t(.4,y,label,17,b=True);t(4.4,y,task['study'],16);t(7.2,y,('利妥昔单抗' if key=='ra' else '英夫利昔单抗')+' / '+task['window']+'周',16);t(12.1,y,str(v['pairs']),18,b=True);t(14.25,y,f"{v['mean_change']:+.3f}",21,rose if v['mean_change']<0 else mint,True)
    t(.3,.31,'A：原代码与原目录；B：原代码登记同一研究。均值差沿用各研究表达单位，不作跨研究幅度排名。',14,c='#625B69')
    for ext in ['pdf','svg','png']:fig.savefig(root/f'report/figures/study-overview.{ext}',dpi=180,facecolor='white')
    plt.close(fig)
    import xml.etree.ElementTree as ET
    source=ET.parse(root/'report/figures/cross-study-evidence.svg').getroot()
    extension=ET.parse(root/'report/figures/study-overview.svg').getroot()
    source.set('x','0');source.set('y','170');source.set('width','1600');source.set('height','1000');source.set('viewBox','0 94 1600 1000')
    extension.set('x','0');extension.set('y','1185');extension.set('width','1600');extension.set('height','736.11');extension.set('viewBox','0 78 1152 530')
    ns='{http://www.w3.org/2000/svg}'
    poster=ET.Element(ns+'svg',{'width':'1600','height':'1930','viewBox':'0 0 1600 1930'})
    ET.SubElement(poster,ns+'rect',{'width':'1600','height':'1930','fill':'white'})
    title=ET.SubElement(poster,ns+'text',{'x':'10','y':'80','font-family':'SimSun,serif','font-weight':'700','font-size':'47','fill':'#342D42'})
    title.text='疾病表达证据：跨研究复核与治疗随访'
    subtitle=ET.SubElement(poster,ns+'text',{'x':'10','y':'131','font-family':'Microsoft YaHei,sans-serif','font-size':'23','fill':'#684B88'})
    subtitle.text='病例对照 · 疾病严重程度 · 患者内配对 · 原始程序能力验证'
    ET.SubElement(poster,ns+'line',{'x1':'10','x2':'1590','y1':'155','y2':'155','stroke':'#CFBFD5','stroke-width':'2'})
    poster.extend([source,extension])
    ET.ElementTree(poster).write(root/'report/figures/complete-study-overview.svg',encoding='utf-8',xml_declaration=True)
