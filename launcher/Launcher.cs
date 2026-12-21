using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

namespace AiHandwritingLauncher
{
    internal static class Program
    {
        [STAThread]
        private static int Main()
        {
            string root = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\', '/');
            string pythonw = Path.Combine(root, @".venv\Scripts\pythonw.exe");
            string app = Path.Combine(root, @"app\app.py");

            if (!File.Exists(pythonw) || !File.Exists(app))
            {
                string missing = !File.Exists(pythonw) ? pythonw : app;
                MessageBox.Show(
                    "AI 手写工坊的程序文件不完整，找不到：\n" + missing + "\n\n请确认整个文件夹被完整保留，不要单独移动 exe。",
                    "AI 手写工坊",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error);
                return 1;
            }

            try
            {
                ProcessStartInfo psi = new ProcessStartInfo();
                psi.FileName = pythonw;
                psi.Arguments = "\"" + app + "\"";
                psi.WorkingDirectory = root;
                psi.UseShellExecute = false;
                psi.CreateNoWindow = true;
                psi.WindowStyle = ProcessWindowStyle.Hidden;
                Process.Start(psi);
                return 0;
            }
            catch (Exception ex)
            {
                MessageBox.Show(
                    "启动 AI 手写工坊时出现问题：\n" + ex.Message,
                    "AI 手写工坊",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error);
                return 1;
            }
        }
    }
}
