using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("清洗工作台")]
[assembly: AssemblyDescription("运行本机 IQ、文本和冗余数据清洗软件")]
[assembly: AssemblyProduct("清洗工作台")]
[assembly: AssemblyVersion("1.0.0.0")]

class StudioLauncher
{
    [STAThread]
    static int Main()
    {
        Application.EnableVisualStyles();
        try {
            string root = AppDomain.CurrentDomain.BaseDirectory;
            string home = Path.Combine(root, "清洗工作台");
            string py = Path.Combine(home, "runtime", "pythonw.exe");
            if (!File.Exists(py) || !File.Exists(Path.Combine(home, "boot.py")))
                throw new FileNotFoundException("找不到工作台程序或自带运行环境。请把启动器和“清洗工作台”文件夹放在同一目录。");
            foreach (string name in new string[] { "01_IQ数据清洗", "02_文本清洗", "03_冗余数据清洗" }) {
                if (!Directory.Exists(Path.Combine(root,name)))
                    throw new DirectoryNotFoundException("缺少模块目录 " + name + "。请保留三项清洗方案与仿真实验的原目录结构。");
            }
            ProcessStartInfo start = new ProcessStartInfo(py,"-s -E -B -X utf8 boot.py");
            start.WorkingDirectory = home;
            start.UseShellExecute = false;
            start.CreateNoWindow = true;
            using (Process proc = Process.Start(start)) {
                if (proc == null) throw new Exception("启动失败，请使用“清洗工作台”目录的备用启动程序。");
                if (proc.WaitForExit(2500) && proc.ExitCode != 0)
                    throw new Exception("运行环境未正确启动。请查看“清洗工作台”目录的启动日志，或运行备用启动程序。");
            }
            return 0;
        } catch (Exception e) {
            MessageBox.Show(e.Message, "清洗工作台", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return 1;
        }
    }
}
