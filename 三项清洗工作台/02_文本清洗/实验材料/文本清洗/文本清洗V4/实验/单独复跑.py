"""在新目录复跑最终 5 万条。原结果与输入文件不覆盖。"""
import sys,subprocess,os,datetime,json
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parent
target=root/'单独复跑'/datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
env=dict(os.environ,PYTHONUTF8='1',TEXT_TEST_OUT=str(target))
for args in [['最后测试集.py'],['对照验证.py','最终测试'],['复算.py']]:
    subprocess.run([sys.executable,'-B',str(here/args[0]),*args[1:]],env=env,check=True)
for name in ['对照结果/最终测试汇总.json','新测试/最后测试清单.json']:
    assert json.loads((target/name).read_text('utf8'))==json.loads((root/'最终验证'/name).read_text('utf8'))
print('清单和两版指标与原实验相同。',target)
if not os.environ.get('NO_OPEN'):os.startfile(target/'对照结果')
