"""在独立临时目录测试常见输入格式与无标签行为，不使用正式结果。"""
import sys, tempfile, hashlib, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from common import *
import h5py
import numpy as np
from scipy.io import loadmat, savemat
from engine import load_blocks,truth

def task(**cfg):
    state=server.start(cfg)
    folder=server.STORE/state['id']
    while server.active:time.sleep(.2)
    if server.stat(folder)['status']!='done':
        raise AssertionError((folder/'运行日志.txt').read_text('utf8')[-700:])
    report=Path(state['path'])
    assert (report/'清洗报告.html').is_file()
    return report,read(folder/'结果.json')['stats']

def main(temp):
    data=temp/'新数据';data.mkdir()
    dest=temp/'自选输出';dest.mkdir()
    server.STORE=temp/'测试记录';server.STORE.mkdir()
    x=loadmat(demo()['tiny'])['iq'].reshape(-1)
    path=data/'复数分列.mat'
    savemat(path,dict(I=x.real,Q=x.imag,sample_rate_hz=48000,frame_samples=2048))
    h=data/'复数结构.mat'
    with h5py.File(h,'w',userblock_size=512) as f:
        a=np.zeros((1,len(x)),dtype=[('real','<f8'),('imag','<f8')]);a['real']=x.real;a['imag']=x.imag
        f.create_dataset('IQ',data=a)
        f['Fs']=48000;f['blockSamples']=2048;f['frame_labels']=[1,0,2,0]
    with h.open('r+b') as f:
        f.write(b'MATLAB 7.3 MAT-file, Workbench synthetic HDF5 sample'.ljust(116,b' ')+b'\x00'*8+b'\x00\x02IM')
    for p in [path,h]:
        blocks,fs,*other=load_blocks(p,DEFAULT)
        assert fs==48000 and np.array_equal(blocks.reshape(-1),x)
    assert truth(h,DEFAULT,4,False)[0]==[1,0,1,0] and truth(h,DEFAULT,4,True)[0]==[None]*4
    assert truth(path,DEFAULT,4,False)[0]==[None]*4
    try:load_blocks(path,{**DEFAULT,'block':1033})
    except ValueError as e:assert '整分' in str(e)
    else:raise AssertionError('未阻止截断')
    (data/'坏样本.mat').write_bytes(b'corrupt')
    before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in data.iterdir()}
    folder,stats=task(mats=[str(data)],text=False,iq=False,method='exact',out=str(dest),skip=True)
    assert stats['dup']['输入块数']==8 and stats['dup']['唯一块']==3
    assert len(list((folder/'03_冗余清洗/唯一IQ').glob('*.mat')))==3
    assert folder.parent==dest and len(read(folder/'统计汇总.json')['warnings'])==1
    folder,stats=task(mats=[str(path)],text=False,dup=False,removed=True)
    assert stats['iq']['总块数']==4 and stats['iq']['准确率'] is None
    assert len(list((folder/'01_IQ清洗').rglob('*.mat')))==4
    assert before=={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in data.iterdir()}
    folder,stats=task(mats=[],text=True,dup=False,iq=False,fields=['IQ文件','采样率Hz'],required=['采样率Hz'],raw=False,
           paste='one.mat，采样率为 48 kHz\n忽略内容\nother.mat',ignore='忽略内容',split='line',cleanOnly=True)
    assert stats['text']['记录数']==2 and stats['text']['实际导出']==1 and stats['text']['需核对']==1
    assert '原文' not in server.details(folder,dict(kind='text'))['items'][0]
    print('PASS: I/Q, HDF5, labels, bad block, custom output, skip, unlabelled IQ, source hashes, text filters')

if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=APP/'验证',prefix='输入检查_') as td:
        main(Path(td))
