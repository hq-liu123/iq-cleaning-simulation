"""启动本地程序。服务退出或再次打开时不驻留额外进程。"""
from pathlib import Path
import runpy, sys, traceback
from datetime import datetime
home = Path(__file__).resolve().parent
try:
    runpy.run_path(str(home/'server.py'), run_name='__main__')
except Exception:
    with (home/'启动日志.txt').open('a',encoding='utf-8') as log:
        print(datetime.now().isoformat(), file=log)
        traceback.print_exc(file=log)
    if sys.stderr:traceback.print_exc()
    sys.exit(1)
