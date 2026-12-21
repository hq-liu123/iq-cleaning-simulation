"""根据本轮逐块核验表绘制报告。单位为块，各表按同一批预测统计。"""
import json,sys,csv,hashlib
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics as pm
from 配置 import ROOT as root
(root/'output/pdf').mkdir(parents=True,exist_ok=True)
def load(p):return json.loads((root/p).read_text('utf8'))
def pct(v):return f'{100*v:.2f}%'
def signed(v):return (str(v) if v<=0 else '+'+str(v))+' dB'
N='#112F4A'; ink='#18364E'; grey='#526A7E'; lt='#E1E9F0'; pale='#F3F7FA'; blue='#1A5CBA'; aqu='#007768'; red='#AF3A2E'; gold='#9B550B'; white='#FFFFFF'
for name,f in [('H','msyh.ttc'),('B','msyhbd.ttc'),('A','arial.ttf'),('D','arialbd.ttf')]:
    pm.registerFont(TTFont(name,'C:/Windows/Fonts/'+f,subfontIndex=0))
W,H=A4;L=39;R=W-L;U=R-L
pdf=root/'output/pdf/第四轮IQ数据清洗仿真报告.pdf'
c=canvas.Canvas(str(pdf),pagesize=A4,pageCompression=1)
c.setTitle('第四轮IQ数据清洗仿真报告');c.setAuthor('IQ 数据清洗与筛选实验')
def text(x,y,s,sz=10,col=ink,font='H',a='left',maxw=None):
    s=str(s)
    if maxw and pm.stringWidth(s,font,sz)>maxw: sz=maxw/pm.stringWidth(s,font,sz)*sz
    width=pm.stringWidth(s,font,sz);lo=x-(width if a=='right' else width/2 if a=='center' else 0)
    assert lo>=0 and lo+width<W+0.2,(s,lo,width)
    c.setFillColor(HexColor(col));c.setFont(font,sz)
    {'left':c.drawString,'right':c.drawRightString,'center':c.drawCentredString}[a](x,H-y,s)
def box(x,y,w,h,col,rad=0):
    c.setFillColor(HexColor(col))
    c.roundRect(x,H-y-h,w,h,rad,fill=1,stroke=0)
def line(x,y,x2,y2,col=lt,width=.7):
    c.setStrokeColor(HexColor(col));c.setLineWidth(width);c.line(x,H-y,x2,H-y2)
def p(y,s,sz=10.5,col=ink,x=L,w=U,gap=18):
    row=''
    for a in s:
        if a=='\n' or (pm.stringWidth(row+a,'H',sz)>w and a not in '，。、）％；。') :
            text(x,y,row,sz,col)
            row='';y+=gap
        if a!='\n':row+=a
    if row:text(x,y,row,sz,col)
    return y
def sec(y,s):
    box(L,y-12,3.6,14,blue,1);text(L+11,y,s,13.3,N,'B')
def head(num,tag,title,cap):
    text(L,37,'方案三 V2.0    /    第四轮仿真实验',9.8,blue,'B')
    text(R,37,tag,9.6,grey,'H','right')
    line(L,49,R,49)
    text(L,88,title,23,N,'B');text(L,113,cap,10.5,grey,'H',maxw=U)
    line(L,795,R,795)
    text(L,814,'IQ 数据清洗与筛选     /     JavaDaima_new 合成数据',8.6,grey)
    text(R,815,f'{num:02}   /   04',10,N,'D','right')
def table(y,heads,lines,ws,rh=28,emph=(),caution=(),sz=10):
    scale=U/sum(ws); ws=[a*scale for a in ws]
    for i,row in enumerate([heads]+lines):
        top=y+i*rh
        if i==0:box(L,top,U,rh,N)
        elif i%2==0:box(L,top,U,rh,pale)
        if i:line(L,top+rh,R,top+rh,lt,.45)
        x=L
        for k,(s,w) in enumerate(zip(row,ws)):
            col=white if not i else (red if (i,k) in caution else (blue if k in emph else ink))
            ft='B' if (not i or k in emph or (i,k) in caution) else 'H'
            text(x+10 if k==0 else x+w/2,top+rh/2+3.5,s,sz if i else sz-.4,col,ft,'left' if k==0 else 'center',w-10)
            x+=w
    return y+rh*(1+len(lines))
def note(y,h,title,s,style='blue'):
    fg,bg={'blue':(blue,'#EDF4FF'),'red':(red,'#FEF2EC'),'green':(aqu,'#E9F7F4')}[style]
    box(L,y,U,h,bg,7)
    text(L+14,y+23,title,11.4,fg,'B')
    yy=p(y+43,s,10.2,ink,L+14,U-28,16)
    assert yy<y+h-5,(title,yy,y+h)
def end():c.showPage()
