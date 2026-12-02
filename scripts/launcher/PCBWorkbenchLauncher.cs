using System;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Windows.Forms;

namespace PCBWorkbenchLauncher
{
    internal static class Program
    {
        [STAThread]
        private static int Main(string[] args)
        {
            string baseDir = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
            string root = baseDir;
            string entry = Path.Combine(root, "knowledge_catalog.py");
            if (!File.Exists(entry))
            {
                // Support living under scripts\launcher\ inside the repository.
                DirectoryInfo parent = Directory.GetParent(baseDir);
                if (parent != null && parent.Parent != null)
                {
                    string candidate = parent.Parent.FullName;
                    if (File.Exists(Path.Combine(candidate, "knowledge_catalog.py")))
                    {
                        root = candidate;
                        entry = Path.Combine(root, "knowledge_catalog.py");
                    }
                }
            }
            if (!File.Exists(entry))
            {
                MessageBox.Show(
                    "未找到 knowledge_catalog.py，请确认启动器位于项目根目录或 scripts\\launcher\\ 下。",
                    "PCB 压合排查工作台",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error
                );
                return 1;
            }

            bool restart = false;
            bool keepAlive = false;
            bool lanMode = false;
            foreach (string a in args)
            {
                if (string.Equals(a, "--restart", StringComparison.OrdinalIgnoreCase)) restart = true;
                if (string.Equals(a, "--keep-alive", StringComparison.OrdinalIgnoreCase)) keepAlive = true;
                if (string.Equals(a, "--lan", StringComparison.OrdinalIgnoreCase)) lanMode = true;
            }

            // Fast path: if workbench is already running and not restarting, pop the window immediately.
            if (!restart && !lanMode && ProbeHealth("http://127.0.0.1:8765/api/health"))
            {
                OpenAppWindow("http://127.0.0.1:8765/");
                return 0;
            }

            string pyw = ResolvePythonw(root);
            if (string.IsNullOrEmpty(pyw))
            {
                MessageBox.Show(
                    "未检测到 .venv\\Scripts\\pythonw.exe 或系统 Python 3.11+。\n请先创建虚拟环境并安装依赖：\npython -m venv .venv && .venv\\Scripts\\pip install -r requirements/requirements-core.txt",
                    "PCB 压合排查工作台",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Warning
                );
                return 1;
            }

            string extra = (keepAlive || lanMode) ? "--keep-alive" : "--auto-exit-on-close";
            if (lanMode) extra += " --lan";
            if (restart) extra += " --restart";

            var psi = new ProcessStartInfo
            {
                FileName = pyw,
                Arguments = string.Format(
                    "-X utf8 -B \"{0}\" web --desktop --reuse-running --auto-port {1}",
                    entry,
                    extra
                ),
                WorkingDirectory = root,
                UseShellExecute = false,
                CreateNoWindow = true,
                WindowStyle = ProcessWindowStyle.Hidden
            };

            try
            {
                Process.Start(psi);
                return 0;
            }
            catch (Exception ex)
            {
                MessageBox.Show(
                    "启动工作台失败：" + ex.Message,
                    "PCB 压合排查工作台",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error
                );
                return 1;
            }
        }

        private static string ResolvePythonw(string root)
        {
            string venvPyw = Path.Combine(root, ".venv", "Scripts", "pythonw.exe");
            if (File.Exists(venvPyw)) return venvPyw;

            string pathEnv = Environment.GetEnvironmentVariable("PATH") ?? "";
            foreach (string dir in pathEnv.Split(';'))
            {
                string trimmed = dir.Trim();
                if (string.IsNullOrEmpty(trimmed)) continue;
                string cand = Path.Combine(trimmed, "pythonw.exe");
                if (File.Exists(cand)) return cand;
            }
            return null;
        }

        private static bool ProbeHealth(string url)
        {
            try
            {
                var req = (HttpWebRequest)WebRequest.Create(url);
                req.Timeout = 400;
                req.ReadWriteTimeout = 400;
                using (var resp = (HttpWebResponse)req.GetResponse())
                {
                    return resp.StatusCode == HttpStatusCode.OK;
                }
            }
            catch
            {
                return false;
            }
        }

        private static void OpenAppWindow(string url)
        {
            string[] browsers = new[]
            {
                @"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                @"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                @"C:\Program Files\Google\Chrome\Application\chrome.exe",
                @"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
            };
            foreach (string b in browsers)
            {
                if (File.Exists(b))
                {
                    Process.Start(b, string.Format("--app={0} --window-size=1380,880", url));
                    return;
                }
            }
            Process.Start(new ProcessStartInfo(url) { UseShellExecute = true });
        }
    }
}
