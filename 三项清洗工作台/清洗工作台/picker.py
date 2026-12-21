from tkinter import Tk,filedialog
import sys,json
from pathlib import Path
root=Tk()
root.withdraw()
root.attributes('-topmost',True)
kind=sys.argv[1]
opts=dict(parent=root,initialdir=str(Path(__file__).resolve().parents[1]))
if kind=='dir':
    result=[filedialog.askdirectory(title='选择文件夹',mustexist=True,**opts)]
else:
    types=[('MAT 数据','*.mat')] if kind=='mats' else [('文本和标签','*.txt *.csv *.json *.jsonl *.tsv *.md *.log')]
    result=filedialog.askopenfilenames(title='选择文件，可按 Ctrl 多选',filetypes=types,**opts)
root.destroy()
print(json.dumps([v for v in result if v],ensure_ascii=False))
