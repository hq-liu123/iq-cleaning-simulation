from pathlib import Path
import json
from docx import Document
from docx.shared import Pt,Cm,RGBColor
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.enum.text import WD_ALIGN_PARAGRAPH

root=Path(__file__).resolve().parent
out=root/"实验结果"
s=json.loads((out/"汇总.json").read_text(encoding="utf8"))
d=Document()
sec=d.sections[0]
sec.page_width=Cm(21);sec.page_height=Cm(29.7)
sec.left_margin=sec.right_margin=Cm(2.1)
sec.top_margin=sec.bottom_margin=Cm(1.8)
for name,size,color in [("Normal",11,"203544"),("Title",22,"000000"),("Heading 1",18,"174B55"),("Heading 2",13,"185966")]:
    st=d.styles[name];st.font.name="Microsoft YaHei";st.font.size=Pt(size);st.font.color.rgb=RGBColor.from_string(color)
    st.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"),"微软雅黑")
    pf=st.paragraph_format;pf.space_before=Pt(3);pf.space_after=Pt(6);pf.line_spacing=1.22
    pr=st.element.get_or_add_pPr()
    for b in pr.findall(qn("w:pBdr")):pr.remove(b)
footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.RIGHT
footer.add_run("第一轮数据清洗仿真实验    /    ")
fld=OxmlElement("w:fldSimple");fld.set(qn("w:instr"),"PAGE");footer._p.append(fld)
p=d.add_paragraph
def h(x): d.add_heading(x,2)
def page(x): d.add_heading(x,1).paragraph_format.page_break_before=True
def table(headers,rows):
    tb=d.add_table(rows=0,cols=len(headers))
    for i,row in enumerate([headers,*rows]):
        for cell,t in zip(tb.add_row().cells,row):
            cp=cell.paragraphs[0];cp.paragraph_format.space_after=Pt(3)
            rr=cp.add_run(str(t));rr.font.size=Pt(10)
            rr.bold=i==0
            sh=OxmlElement("w:shd");sh.set(qn("w:fill"),"CDE3E6" if i==0 else ("EEF3F4" if i%2 else "FFFFFF"))
            cell._tc.get_or_add_tcPr().append(sh)
def fig(file,caption,w):
    par=p();par.alignment=WD_ALIGN_PARAGRAPH.CENTER
    par.add_run().add_picture(str(out/"图"/file),width=Cm(w))
    cap=p(caption);cap.runs[0].font.size=Pt(9)
d.add_paragraph("第一轮数据清洗仿真实验报告","Title")
p("JavaDaima 合成 IQ 数据与 CycloTorch 循环谱　｜　2026 年 12 月 1 日")
p("目标是在原始数据块上识别纯噪声，并完整保存含信号或需复核的块。留出测试集共 399 块，联合判决剔除 176/185 个纯噪声块，保留全部 214 个含信号块。纯噪声剔除率为 95.14%，本轮观察到的含信号误删率为 0/214。")
h("数据与评价范围")
p("数据取自 JavaDaima.zip 中四类链路的合成 MAT 文件。逐文件读取复数 iq、采样率 fs、块长 blockSamples、snrDb 和逐块真值 labels。标签 0 表示纯噪声，1 表示块内含信号。采样率从 12 kHz 到 20 MHz，文件标称信噪比为 5、10、20 或 25 dB。按原始块长处理，保留原始采样率。")
table(["计数口径","数量","用途"],[["压缩包内 MAT","19 份","含一份重复记录"],["去除整份重复","18 份 / 569 块","按原始位置处理与导出"],["按 IQ 内容及采样率去重","548 块","每个相同块只计一次"],["标定组","146 噪声 + 3 含信号","只用 146 个噪声块估计参数"],["测试组","185 噪声 + 214 含信号","用于计算性能"]])
h("标定与测试如何隔离")
p("以每块前 128 个复采样点的摘要分组。用固定种子 20261201 从纯噪声的前缀组中随机抽取 100 组。同一前缀对应的块全部留在同一侧，因此另有 3 个含信号块随组留出。标定时只使用已知噪声，测试真值只用于事后统计。")
p("这是同一组合成记录内的分块留出验证。部分文件共享生成种子，块间仍可能相关。评价范围为本批合成数据的信号存在性，标签未提供普通和高价值的区分。")
page("循环谱计算与判决方法")
p("在 Windows CPU 上以 Python "+s["python"]+"、PyTorch "+s["torch"]+" 运行。直接调用本地 CycloTorch 的 CSC_ACP 对称平均循环周期图，采用 Hann 窗 128 点、步长 64 点、双边 FFT 128 点。每个 1024 点片段产生 15 个重叠窗。")
p("每个原始块取 1 至 4 个 1024 点片段，按可容纳的完整片段数决定数量并均匀选择起点，单片段从块首取样。计算 0、2、4、8、16、24、32 倍 fs/128 的循环频率。普通频率轴表示频率对的中点，α 表示两频率之间的间隔。")
fig("两块循环谱对照.png","图 1　F16 两个测试块的首片段。色标以各片段 α=0 行的平均功率谱密度为基准，灰白边缘为屏蔽的无效频率对。图中的颜色用于观察，判决使用线性数值。",14.2)
h("从每块特征到三种处理结果")
p("功率特征取全块 |IQ|² 的均值。循环特征对每个片段取有效非零 α 区内的最大循环谱幅值，除以该片段 α=0 行平均值，再对所选片段取均值。用标定噪声各自的中位数归一化两个特征，联合分取两者较大值。")
lo,hi=s["limits"]["score"]
p(f"在标定联合分中取经验 95% 和 99% 分位（向上取样本值），分别为 {lo:.5f} 和 {hi:.5f}。得分不超过下限则剔除，介于两者之间且不超过上限则保留待复核，高于上限则直接保留。比较时使用未舍入的门限。")
page("清洗结果与对照")
fig("F16_清洗前后.png","图 2　F16 原始记录共 300 块。上方展示前 12 块 I 分量的幅值范围和对应判决，灰色空档为剔除位置；底部色带覆盖整条记录。保留后的波形从独立 MAT 文件读回。",16.5)
h("在同一批测试块上比较三种规则")
table(["判决规则","噪声剔除 / 185","噪声复核","噪声直接保留","信号误删 / 214"],[[k,v[0][0],v[0][1],v[0][2],v[1][0]] for k,v in s["matrices"].items()])
p("三种规则各自在同一组标定噪声上设门限。联合规则保留了 9 个真实噪声块，其中 3 个进入复核。单用全块功率剔除了 182 个噪声块（98.38%），也保留了全部含信号块。本轮结果没有显示加入循环特征能提高噪声剔除率。")
h("实际导出与结论适用范围")
p("对 18 份去重记录的全部 569 个原始位置执行联合判决，剔除 335 块，直接保留 224 块，待复核 10 块。共导出 234 个独立 MAT 并逐个读回核对复数样值。导出包含标定组及重复出现的原始位置，因此文件数与留出测试集的保留数口径不同。")
p("本批信号块的标称信噪比均为正值，功率差异已能区分大部分样本。循环谱每块最多抽取四段，较长块中的短瞬态可能未被抽到。对于新生成种子、低信噪比或实测 IQ，需另行验证。")
import csv
def load_rows(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))
raw=load_rows(out/"逐块判决.csv")
audit=load_rows(out/"复核后结果"/"待复核块核对明细.csv")
page("两种剔除方式与最终交付")
p("同一份 IQ 有两个可比较的答案。生成器记录的 labels 说明块内实际含有什么。算法判决则记录仅观察该块 IQ 后会采取什么动作。前者可直接选数据，也可在算法跑完后核对其判断。下表统一按 569 个原始块位置计数。")
table(["处理方式","剔除块","输出块","输出中含信号","输出中纯噪声"],[
["直接按标签",352,217,217,0],["算法初判（含待复核）",335,234,217,17],["算法初判后复核临界块",345,224,217,7]])
h("直接按生成标签剔除")
p("逐一从原始 MAT 取 labels，值为 0 就剔除，值为 1 就保留。全部 569 块的处理和样点区间见《按真值标签筛选清单》。该方式需要事先知道真值，适合整理这批带标注的仿真样本。")
h("先按得分剔除，再核查临界块")
p("低于或等于下门限的 335 块直接剔除。两条门限之间有 10 块，逐块读回 IQ，按文件号、块号和样点区间与原始 MAT 对齐，核对采样值及原始标签。10 块均为纯噪声，复核后全部剔除。超过上门限的 224 块直接保留，其中 7 个纯噪声块没有进入临界区。")
p("以 F16 第 255 块为例，原始区间为 [685800, 688500)，算法得分为 1.17230，落在两条门限之间。生成标签为 0，复核确认剔除。全部临界位置列在下方，可对照复核明细中的未舍入分数。")
groups={}
for row in audit: groups.setdefault(row["文件"],[]).append(row["块号"])
p("复核位置　"+"　".join(fid+"（"+"、".join(numbers)+"）" for fid,numbers in groups.items()))
p("若只看 399 个去重测试块，联合初判剔除 176/185 个噪声块。真值复核后另剔除 3 个，共 179/185（96.76%），另有 6 个噪声块仍保留。214 个含信号块全部保留。复核后指标包含外部标签信息。")
page("输入数据逐文件清单")
p("JavaDaima 生成的 MAT 中，iq 为复数采样序列，fs 为采样率，blockSamples 和 blockMs 描述块长，snrDb 是标称信噪比，labels 是逐块真值。每份输入都按实际块长解析。F14 的文件内容与 F08 重复，二者共用一份输入副本。")
manifest=load_rows(out/"输入清单.csv")
table(["文件","波形","采样率 Hz","块长 点","SNR dB","噪声 / 信号块"],[
[r["id"],Path(r["archive_path"]).name.split("_")[0],int(float(r["fs"])),r["block_samples"],int(float(r["snr_db"])),
str(sum(v["truth"]=="0" for v in raw if v["file"]==r["canonical"]))+" / "+str(sum(v["truth"]=="1" for v in raw if v["file"]==r["canonical"]))] for r in manifest])
p("输入清单 CSV 另存源压缩包内的完整路径、源文件 SHA-256 和去重映射。样点索引从 0 开始并采用左闭右开区间，块号从 1 开始。")
page("输入输出与复现流程")
table(["阶段","使用的内容","得到的输出"],[
["1 读取和去重","JavaDaima 的 19 份 MAT 记录","18 份输入副本和输入清单"],
["2 提取与分组","原始 IQ、块边界、采样率","全块功率和非零循环特征，标定组及测试组"],
["3 标定与判决","标定组中 146 块已知纯噪声","两条门限，逐块判决、对照实验、汇总 JSON"],
["4 初次导出","直接保留与临界待复核块","234 份独立 MAT、18 张清洗前后图和一张循环谱对照图"],
["5 复核临界块","原始标签与初次导出的 IQ","10 行复核明细、569 行最终清单、224 份最终保留 MAT"],
["6 按标签整理","逐块读取原始 labels","569 行按真值标签筛选清单，标明 217 个含信号块"]])
h("在哪里找到一个输出块")
p("算法初判的文件位于 实验结果/保留块。复核后的文件位于 实验结果/复核后结果/保留块。MAT 内 iq 为原始复数采样列，fs 为采样率，start 与 stop 对应原记录上的位置，block 为块号。最终处理清单中的相对路径从复核后结果目录起算。剔除只影响输出，输入数据仍可回溯。")
h("如何核对与复现")
p("在本轮目录打开 README.md。按运行实验、绘制结果、复核与标签对照的顺序执行 Python 脚本，可得到初判、清洗图及最终清单。运行日志记录仿真环境和每份输入的处理进度，复核日志记录按标签核验的块数。完整逐块数字随报告提供为 CSV，全部原始样值和输出样值随报告提供为 MAT。")
p("实验运行于 2026 年 12 月 1 日。本报告于 12 月 2 日汇入标签对照及事后复核结果。")
d.save(root/"第一轮数据清洗仿真实验报告.docx")

