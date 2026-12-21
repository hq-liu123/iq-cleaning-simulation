"""面向日常文件的启动入口，适用 TXT、MD、LOG、CSV、TSV、JSON 及 JSONL。"""
import argparse,os,sys,csv
from datetime import datetime
from pathlib import Path
from 文本清洗 import BASE, EXTENSIONS,collect,cell,export
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('path',nargs='?');ap.add_argument('--no-open',action='store_true')
    args=ap.parse_args();src=args.path
    if not src:
        import tkinter as tk
        from tkinter import filedialog
        gui=tk.Tk();gui.withdraw()
        src=filedialog.askopenfilename(title='选择 IQ 文本说明文件或标签表',filetypes=[('IQ 文本',' '.join('*'+e for e in sorted(EXTENSIONS)))])
        gui.destroy()
        if not src:return
    path=Path(src).resolve()
    root=path if path.is_dir() else path.parent
    output=BASE/'清洗结果'
    if path.is_dir() and output.is_relative_to(path):
        ap.error('请选择仅含待处理资料的子目录。')
    paths=sorted(p for p in (root.rglob('*') if path.is_dir() else [path]) if p.suffix.lower() in EXTENSIONS and p.is_file())
    if not paths:ap.error('未找到支持的文本文件')
    dest=output/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    dest.mkdir(exist_ok=False,parents=True)
    rows=collect(paths,root)
    if not rows:ap.error('没有记录')
    errors=export(rows,dest)
    with (dest/'需核对.csv').open('w',newline='',encoding='utf-8-sig') as fp:
        wr=csv.writer(fp);wr.writerow(['来源','位置','情况','原文'])
        for r in rows:
            if r['问题'] or not any(v is not None for v in r['字段'].values()):
                wr.writerow([cell(r['来源']),cell(r['位置']),cell(' / '.join(r['问题']) or '无关或没有提取到字段'),cell(r['原文'])])
    print(dest)
    if not args.no_open:os.startfile(dest/'原文对照.html')
    if errors:print('部分原始数据存在异常，请检查需核对.csv。')
if __name__=='__main__':main()
