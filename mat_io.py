"""公共工具：MAT/文件读写、路径与摘要，以及终端进度显示。"""
import csv
import hashlib
import json
from pathlib import Path
import sys
import time
import h5py
import numpy as np
from scipy.io import loadmat
from tqdm import tqdm


# ====================================================================
# 文件、MAT 数据与路径工具
# ====================================================================

def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(8*1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def iq_digest(x):
    x = np.asarray(x)
    canonical = x.astype('<c8' if x.dtype.itemsize == 8 else '<c16', copy=False)
    return hashlib.sha256(canonical.tobytes()).hexdigest()


def json_read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def json_write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix+'.part')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    tmp.replace(path)


def csv_write(path, records, fields):
    with Path(path).open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(records)


def fresh_directory(path):
    path = Path(path).resolve()
    if path.exists() and (not path.is_dir() or any(path.iterdir())):
        raise ValueError(f'输出目录非空，拒绝覆盖。请换一个输出目录：{path}')
    path.mkdir(parents=True, exist_ok=True)
    return path


def resolve(base, value):
    p = Path(value)
    return p.resolve() if p.is_absolute() else (Path(base)/p).resolve()


def child(base, relative):
    base = Path(base).resolve()
    p = (base/relative).resolve()
    if base not in p.parents:
        raise ValueError('产物路径必须位于其根目录内')
    return p


def discover(paths, base):
    found = []
    for value in paths:
        p = resolve(base, value)
        if not p.exists():
            raise FileNotFoundError(p)
        if p.is_dir():
            found.extend(sorted(x for x in p.rglob('*') if x.is_file() and x.suffix.lower() == '.mat'))
        elif p.suffix.lower() == '.mat':
            found.append(p)
        else:
            raise ValueError(f'输入必须是 MAT 文件或其目录：{p}')
    found = sorted(set(p.resolve() for p in found))
    if not found:
        raise ValueError('输入目录中没有MAT文件')
    return found


class MatIQ:
    """Complex row/column vector, MATLAB v5 or HDF5 v7.3; Nx2 is not guessed."""
    def __init__(self, path, sample_rate_hz, iq_key='iq'):
        self.path = Path(path)
        self.handle = None
        self.sample_rate_hz = sample_rate_hz
        try:
            if h5py.is_hdf5(self.path):
                self.handle = h5py.File(self.path, 'r')
                data = self.handle
                self.raw = data[iq_key]
            else:
                data = loadmat(self.path, variable_names=[iq_key, 'fs', 'Fs', 'sampleRateHz', 'sample_rate_hz'])
                self.raw = np.asarray(data[iq_key])
            shape = self.raw.shape
            if len(shape) not in (1, 2) or (len(shape) == 2 and min(shape) != 1):
                raise ValueError(f'{iq_key}必须为复数行/列向量，不自动解释多通道或N×2：{shape}')
            self.length = int(np.prod(shape))
            for key in ('fs', 'Fs', 'sampleRateHz', 'sample_rate_hz'):
                if key in data:
                    stored = np.asarray(data[key])
                    if stored.size != 1 or not np.isclose(float(stored.item()), sample_rate_hz, rtol=1e-9, atol=1e-6):
                        raise ValueError(f'{self.path.name}内{key}与sample_rate_hz不一致')
        except Exception:
            self.close()
            raise

    def read(self, start, stop):
        if not 0 <= start < stop <= self.length:
            raise ValueError('IQ读取范围越界')
        shape = self.raw.shape
        raw = np.asarray(self.raw[start:stop] if len(shape) == 1 else
                         self.raw[0, start:stop] if shape[0] == 1 else self.raw[start:stop, 0])
        if raw.dtype.names:
            if not {'real', 'imag'} <= set(raw.dtype.names):
                raise ValueError('HDF5复数字段需要real/imag')
            dtype = np.complex64 if raw['real'].dtype.itemsize <= 4 else np.complex128
            x = raw['real'].astype(dtype)
            x.imag = raw['imag']
        else:
            x = raw.reshape(-1)
        if x.dtype not in (np.dtype('complex64'), np.dtype('complex128')) or not np.isfinite(x).all():
            raise ValueError('IQ必须为有限的complex64或complex128向量')
        return np.ascontiguousarray(x)

    def close(self):
        if self.handle is not None:
            self.handle.close()
            self.handle = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def read_mat_fields(path, keys):
    """Read selected metadata only, supporting MATLAB v5 and v7.3."""
    if h5py.is_hdf5(path):
        with h5py.File(path,'r') as data:
            return {key:np.asarray(data[key]) for key in keys if key in data}
    data=loadmat(path,variable_names=list(keys))
    return {key:data[key] for key in keys if key in data}


def read_snr(path):
    """只读取 SNR 元数据；兼容大小写别名，冲突或非法值直接报错。"""
    data = read_mat_fields(path, ('snr_db', 'SNR_dB'))
    values = []
    for key, raw in data.items():
        value = np.asarray(raw)
        if value.size != 1 or value.dtype.kind not in 'iuf' or not np.isfinite(float(value.item())):
            raise ValueError(f'{Path(path).name} 的 {key} 必须是有效数值标量')
        values.append(float(value.item()))
    if not values:
        return None
    if any(not np.isclose(value, values[0], rtol=1e-9, atol=1e-9) for value in values[1:]):
        raise ValueError(f'{Path(path).name} 的 SNR 别名数值冲突')
    return values[0]


# ====================================================================
# 终端消息、进度与入口异常处理
# ====================================================================

# VS Code and redirected UTF-8 logs use the same encoding.
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")

def message(text):
    tqdm.write(str(text), file=sys.stdout)

def heading(title, **details):
    message('\n' + '=' * 64)
    message('  ' + title)
    message('=' * 64)
    for key,value in details.items(): message(f'  {key}: {value}')

def track(items, total, label, weight=None, unit='段'):
    """Advance only after caller has processed an item; always close on failure."""
    interactive=sys.stdout.isatty()
    if not interactive: message(f'  {label} | 开始，共 {total} {unit}')
    done=0; started=time.perf_counter()
    with tqdm(total=total,desc=label,unit=unit,file=sys.stdout,
              dynamic_ncols=True,ascii=True,mininterval=0.25,
              disable=not interactive,
              bar_format='{desc} |{bar}| {percentage:5.1f}% {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}]') as bar:
        for item in items:
            yield item
            amount=weight(item) if weight else 1
            done+=amount;bar.update(amount)
    if not interactive: message(f'  {label} | 完成 {done}/{total} {unit}，耗时 {time.perf_counter()-started:.1f}s')

def run(main):
    started=time.perf_counter()
    try:
        main()
    except KeyboardInterrupt:
        message('\n已中止。部分输出可能已写入；重新运行前请选择空的输出目录。')
        raise SystemExit(130)
    except (ValueError,FileNotFoundError,FileExistsError,PermissionError) as exc:
        message(f'\n运行未完成：{exc}')
        raise SystemExit(1)
    else:
        message(f'\n全部完成 | 总耗时 {time.perf_counter()-started:.1f} 秒')
