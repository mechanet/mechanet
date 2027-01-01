// §91: MechaNet.exe and the installer, one source for both. The installer is the same program with the archive of the network inside.
// Started normally: runs the window program (net/app.mjs) without a black console, keeps an icon near the clock, does not let the computer fall asleep while it works.
// Installer: unpacks everything into the user's own folder (no administrator rights), makes shortcuts and the line in "Apps", starts the program. /to folder /quiet: for tests, without shortcuts.
// §159: /to folder /quiet /again: a newer version over a running one (net/update.mjs starts it): puts the files in place, starts the program, and if that one does not answer, returns the previous version.
// Compiled by build.mjs, which writes the number of the version from net/version.mjs instead of 0.0.0, with the C# compiler that is a part of Windows, therefore only C# 5.
using System; using System.Collections.Generic; using System.Diagnostics; using System.Drawing; using System.Globalization; using System.IO; using System.IO.Compression; using System.Net; using System.Reflection; using System.Runtime.InteropServices; using System.Text; using System.Threading; using System.Windows.Forms; using Microsoft.Win32;
[assembly: AssemblyTitle("MechaNet")] [assembly: AssemblyProduct("MechaNet")] [assembly: AssemblyVersion("0.0.0.0")]

static class Program {
    const string NAME = "MechaNet", VERSION = "0.0.0", KEY = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\MechaNet", BOOT = @"Software\Microsoft\Windows\CurrentVersion\Run"; static readonly string Exe = Application.ExecutablePath, Here = Path.GetDirectoryName(Exe);
    static Dictionary<string, object> texts;
    static Stream Inside(string n) { return Assembly.GetExecutingAssembly().GetManifestResourceStream(n); }
    static string T(string k) { if (texts == null) { using (var r = new StreamReader(Inside("texts.json"), Encoding.UTF8)) { var all = new System.Web.Script.Serialization.JavaScriptSerializer().Deserialize<Dictionary<string, object>>(r.ReadToEnd()); string l = CultureInfo.CurrentUICulture.TwoLetterISOLanguageName; texts = (Dictionary<string, object>)all[all.ContainsKey(l) ? l : "en"]; } } return (string)texts[k]; }

    [STAThread] static int Main(string[] a) {
        Application.EnableVisualStyles(); Application.SetCompatibleTextRenderingDefault(false); ServicePointManager.Expect100Continue = false; string to = null; bool quiet = false, remove = false, again = false;
        for (int i = 0; i < a.Length; i++) { if (a[i] == "/to" && i+1 < a.Length) to = Path.GetFullPath(a[++i]); else if (a[i] == "/quiet") quiet = true; else if (a[i] == "/remove") remove = true; else if (a[i] == "/again") again = true; }
        try { if (Inside("kit.zip") != null) return again && to != null ? Renew(to) : Setup(to, quiet); if (remove) return Remove(quiet); return new Tray().Work(quiet); } catch (Exception e) { if (quiet) { File.WriteAllText(Path.Combine(Path.GetTempPath(), "worknetwork_error.txt"), e.ToString()); return 1; } MessageBox.Show(T("i.fail").Replace("{x}", e.Message), T("w.title"), MessageBoxButtons.OK, MessageBoxIcon.Error); return 1; }
    }

    // --- installing
    static int Setup(string to, bool quiet) {
        bool usual = to == null; if (usual) to = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", NAME);
        if (quiet) { Unpack(to); if (usual) Shortcuts(to); return 0; }
        var f = new Form { Text = T("w.title"), FormBorderStyle = FormBorderStyle.FixedDialog, MaximizeBox = false, MinimizeBox = false, StartPosition = FormStartPosition.CenterScreen, AutoScaleMode = AutoScaleMode.Dpi, ClientSize = new Size(480, 190), Font = new Font("Segoe UI", 10), Icon = Icon.ExtractAssociatedIcon(Exe) };
        var t = new Label { Text = T("i.ask")+"\r\n\r\n"+to, Location = new Point(20, 18), Size = new Size(440, 110) }; var go = new Button { Text = T("i.go"), Size = new Size(130, 34), Location = new Point(190, 140) }; var no = new Button { Text = T("i.no"), Size = new Size(130, 34), Location = new Point(330, 140), DialogResult = DialogResult.Cancel }; var bar = new ProgressBar { Style = ProgressBarStyle.Marquee, Location = new Point(20, 146), Size = new Size(440, 20), Visible = false };
        f.Controls.AddRange(new Control[] { t, go, no, bar }); f.AcceptButton = go; f.CancelButton = no; Exception bad = null; bool busy = false, ok = false; f.FormClosing += (s, e) => { if (busy) e.Cancel = true; };
        go.Click += (s, e) => { go.Visible = no.Visible = false; bar.Visible = busy = true; t.Text = T("i.busy"); var w = new Thread(() => { try { Unpack(to); } catch (Exception x) { bad = x; } f.BeginInvoke((Action)(() => { busy = false; ok = bad == null; f.Close(); })); }); w.IsBackground = true; w.Start(); };
        Application.Run(f); if (bad != null) throw bad; if (ok) { Shortcuts(to); Process.Start(new ProcessStartInfo(Path.Combine(to, NAME+".exe")) { UseShellExecute = true, WorkingDirectory = to }); } return ok ? 0 : 2;
    }
    static void Unpack(string to) {
        string root = Path.GetFullPath(to).TrimEnd('\\')+"\\"; Stop(root); Extract(root);
    }
    static void Extract(string root) {
        Directory.CreateDirectory(root);
        using (var z = new ZipArchive(Inside("kit.zip"), ZipArchiveMode.Read)) foreach (var e in z.Entries) { string p = Path.GetFullPath(Path.Combine(root, e.FullName.Replace('/', '\\'))); if (!p.StartsWith(root, StringComparison.OrdinalIgnoreCase)) throw new IOException(e.FullName); if (e.Name == "") { Directory.CreateDirectory(p); continue; } Directory.CreateDirectory(Path.GetDirectoryName(p)); for (int i = 0; ; i++) try { e.ExtractToFile(p, true); break; } catch (IOException) { if (i > 20) throw; Thread.Sleep(500); } }      // files of the previous version are free only when it has closed
    }
    /// the new files are laid out beside the old ones first, so a full disk or a broken archive changes nothing. The old files are kept until the new version has answered
    static int Renew(string to) {
        string root = Path.GetFullPath(to).TrimEnd('\\')+"\\", box = Path.Combine(root, "data", "update")+"\\", fresh = box+"new\\", old = box+"old\\", bad = box+"bad.txt"; if (!File.Exists(root+"files.txt")) throw new IOException("there is no program in "+root); Drop(fresh); Drop(old); Extract(fresh);
        var was = File.ReadAllLines(root+"files.txt"); var now = File.ReadAllLines(fresh+"files.txt"); var gone = new List<string>(); var come = new List<string>(); foreach (var n in now) if (!File.Exists(fresh+n)) throw new IOException(n); Stop(root); string why = null;
        try { foreach (var n in was) if (File.Exists(Under(root, n))) { Move(Under(root, n), old+n); gone.Add(n); } foreach (var n in now) { Move(fresh+n, Under(root, n)); come.Add(n); } Unmark(root); } catch (Exception e) { why = e.Message; }
        if (why == null) { Run(root); if (!Answers(root, 90)) { why = "the new version does not answer"; Kill(root); File.WriteAllText(bad, VERSION); } }
        if (why != null) { foreach (var n in come) try { File.Delete(Under(root, n)); } catch (IOException) { } foreach (var n in gone) { if (File.Exists(Under(root, n))) File.Delete(Under(root, n)); Move(old+n, Under(root, n)); } Unmark(root); File.WriteAllText(box+"error.txt", why); Run(root); Drop(fresh); Drop(old); return 1; }
        File.Delete(bad); File.Delete(box+"error.txt"); Drop(fresh); Drop(old); Empty(root+"net"); using (var k = Registry.CurrentUser.OpenSubKey(KEY, true)) if (k != null && String.Equals(Convert.ToString(k.GetValue("InstallLocation")).TrimEnd('\\'), root.TrimEnd('\\'), StringComparison.OrdinalIgnoreCase)) k.SetValue("DisplayVersion", VERSION); return 0;
    }
    static string Under(string root, string n) { string p = Path.GetFullPath(root+n); if (!p.StartsWith(root, StringComparison.OrdinalIgnoreCase)) throw new IOException(n); return p; }
    static void Move(string a, string b) { Directory.CreateDirectory(Path.GetDirectoryName(b)); for (int i = 0; ; i++) try { File.Move(a, b); return; } catch (Exception e) { if (i > 40 || !(e is IOException || e is UnauthorizedAccessException)) throw; Thread.Sleep(500); } }
    static void Drop(string d) { for (int i = 0; Directory.Exists(d); i++) try { Directory.Delete(d, true); } catch (Exception) { if (i > 10) return; Thread.Sleep(300); } }
    /// a file that has been moved here keeps the permissions of the place it came from, so the marks "the locked room may read this folder" are not true any more: they are given again at the next start of the room
    static void Unmark(string root) { foreach (var d in Directory.GetDirectories(root)) if (!Path.GetFileName(d).Equals("data", StringComparison.OrdinalIgnoreCase)) foreach (var f in Directory.GetFiles(d, ".sandbox_ok*", SearchOption.AllDirectories)) File.Delete(f); }
    static void Run(string root) { Process.Start(new ProcessStartInfo(root+NAME+".exe", "/quiet") { UseShellExecute = false, WorkingDirectory = root }); }
    /// only the programs of this very folder
    static void Kill(string root) { foreach (var name in new[] { NAME, "node" }) foreach (var p in Process.GetProcessesByName(name)) try { string f = p.MainModule.FileName; if (f.StartsWith(root, StringComparison.OrdinalIgnoreCase) && !f.StartsWith(Path.Combine(root, "data")+"\\", StringComparison.OrdinalIgnoreCase)) { p.Kill(); p.WaitForExit(5000); } } catch (Exception) { } }
    static bool Answers(string root, int seconds) {
        for (int i = 0; i < seconds; i++) { Thread.Sleep(1000); try { int port; if (!int.TryParse(File.ReadAllText(Path.Combine(root, "data", "port")).Trim(), out port)) continue; var q = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:"+port+"/state"); q.Timeout = 5000; q.Proxy = null; using (var r = q.GetResponse()) using (var s = new StreamReader(r.GetResponseStream(), Encoding.UTF8)) if (s.ReadToEnd().Contains("\"version\":\""+VERSION+"\"")) return true; } catch (IOException) { } catch (WebException) { } } return false;
    }
    /// the version that is running is asked to close by itself: the work must be told goodbye, not cut off
    static void Stop(string root) {
        string f = Path.Combine(root, "data", "port"); int port; if (!File.Exists(f) || !int.TryParse(File.ReadAllText(f).Trim(), out port)) return;
        try { var q = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:"+port+"/quit"); q.Method = "POST"; q.Timeout = 5000; q.Proxy = null; q.Headers["X-Net"] = "1"; q.Headers["X-Dir"] = Uri.EscapeDataString(Path.Combine(root, "data")); q.ContentLength = 0; q.GetResponse().Close(); } catch (WebException) { return; }
        for (int i = 0; i < 40; i++) { bool on = false; foreach (var p in Process.GetProcessesByName("node")) try { if (p.MainModule.FileName.StartsWith(root, StringComparison.OrdinalIgnoreCase)) on = true; } catch { } if (!on) return; Thread.Sleep(300); }
    }
    /// this very copy was installed for the user, it is not a trial one in some folder
    static bool Installed() { using (var k = Registry.CurrentUser.OpenSubKey(KEY)) { var d = k == null ? null : k.GetValue("InstallLocation") as string; return d != null && Path.GetFullPath(d).TrimEnd('\\').Equals(Path.GetFullPath(Here).TrimEnd('\\'), StringComparison.OrdinalIgnoreCase); } }
    /// start together with Windows: only the icon, without the window. The tick in the window decides; the list "Startup apps" of Windows can switch it off too, and that is not touched
    static void Boot(bool on) { try { using (var k = Registry.CurrentUser.CreateSubKey(BOOT)) { string want = "\""+Exe+"\" /quiet"; if (!on) k.DeleteValue(NAME, false); else if (!want.Equals(k.GetValue(NAME) as string)) k.SetValue(NAME, want); } } catch (UnauthorizedAccessException) { } catch (System.Security.SecurityException) { } }
    static void Shortcuts(string to) {
        string exe = Path.Combine(to, NAME+".exe"); foreach (var d in new[] { Environment.SpecialFolder.DesktopDirectory, Environment.SpecialFolder.Programs }) { dynamic sh = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell")), l = sh.CreateShortcut(Path.Combine(Environment.GetFolderPath(d), "MechaNet.lnk")); l.TargetPath = exe; l.WorkingDirectory = to; l.Save(); }
        using (var k = Registry.CurrentUser.CreateSubKey(KEY)) { k.SetValue("DisplayName", "MechaNet"); k.SetValue("DisplayIcon", exe); k.SetValue("DisplayVersion", VERSION); k.SetValue("InstallLocation", to); k.SetValue("UninstallString", "\""+exe+"\" /remove"); k.SetValue("NoModify", 1); k.SetValue("NoRepair", 1); }
    }
    /// removes only what the installer has put (the list is in the archive) and Blender downloaded by the program. The folders with the wallets stay
    static int Remove(bool quiet) {
        if (!quiet && MessageBox.Show(T("i.remove"), T("w.title"), MessageBoxButtons.OKCancel, MessageBoxIcon.Question, MessageBoxDefaultButton.Button2) != DialogResult.OK) return 2; string root = Here.TrimEnd('\\')+"\\"; Stop(root);
        foreach (var n in File.ReadAllLines(Path.Combine(Here, "files.txt"))) { string p = Path.GetFullPath(Path.Combine(root, n)); if (p.StartsWith(root) && !p.Equals(Exe, StringComparison.OrdinalIgnoreCase)) try { File.Delete(p); } catch (DirectoryNotFoundException) { } }
        string data = Path.Combine(Here, "data"); if (Directory.Exists(data)) { foreach (var d in Directory.GetDirectories(data, "blender-*-windows-x64")) Directory.Delete(d, true); foreach (var n in new[] { "app.json", "port", "blender.zip" }) File.Delete(Path.Combine(data, n)); } Empty(Here);
        if (!quiet) { foreach (var d in new[] { Environment.SpecialFolder.DesktopDirectory, Environment.SpecialFolder.Programs }) File.Delete(Path.Combine(Environment.GetFolderPath(d), "MechaNet.lnk")); if (Installed()) Boot(false); Registry.CurrentUser.DeleteSubKey(KEY, false); }
        Process.Start(new ProcessStartInfo("cmd.exe", "/c ping -n 3 127.0.0.1 >nul & del \""+Exe+"\" & rmdir \""+Here+"\"") { CreateNoWindow = true, UseShellExecute = false, WorkingDirectory = Path.GetTempPath() }); return 0;      // a running program cannot delete itself; rmdir without /s takes only an empty folder
    }
    static void Empty(string d) { foreach (var x in Directory.GetDirectories(d)) { Empty(x); if (Directory.GetFileSystemEntries(x).Length == 0) Directory.Delete(x); } }

    // --- running
    /// the window of the program is drawn by Edge; it is known by its name. An ordinary tab of a browser has " - " and the name of the browser in its title, and such a window is never touched
    static class Page {
        delegate bool Each(IntPtr h, IntPtr x); delegate void Event(IntPtr hook, uint e, IntPtr h, int obj, int child, uint thread, uint time); static Event keep;
        [DllImport("user32.dll")] static extern bool EnumWindows(Each f, IntPtr x); [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n); [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n); [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h); [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
        [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int how); [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h); [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h, uint m, IntPtr a, IntPtr b); [DllImport("user32.dll")] static extern IntPtr SetWinEventHook(uint a, uint b, IntPtr dll, Event f, uint process, uint thread, uint flags);
        static bool Ours(IntPtr h) { var s = new StringBuilder(300); GetClassName(h, s, 300); if (s.ToString() != "Chrome_WidgetWin_1") return false; s.Length = 0; GetWindowText(h, s, 300); string t = s.ToString(); return t.StartsWith("MechaNet Client \u2013 ") && t.IndexOf(" - ") < 0; }
        static List<IntPtr> All() { var L = new List<IntPtr>(); EnumWindows((h, x) => { if (Ours(h)) L.Add(h); return true; }, IntPtr.Zero); return L; }
        /// the button "minimize" puts the window into the tray: it disappears from the taskbar, everything typed in it stays
        public static void Watch() { foreach (var h in All()) if (!IsWindowVisible(h)) PostMessage(h, 16, IntPtr.Zero, IntPtr.Zero); keep = (k, e, h, o, c, t, z) => { if (o == 0 && Ours(h)) ShowWindow(h, 0); }; SetWinEventHook(0x16, 0x16, IntPtr.Zero, keep, 0, 0, 0); }
        public static bool Show() { foreach (var h in All()) { if (IsIconic(h) || !IsWindowVisible(h)) ShowWindow(h, 9); SetForegroundWindow(h); return true; } return false; }
        public static void CloseHidden() { foreach (var h in All()) if (!IsWindowVisible(h)) PostMessage(h, 16, IntPtr.Zero, IntPtr.Zero); }
    }
    class Tray {
        [DllImport("kernel32.dll")] static extern uint SetThreadExecutionState(uint x); [StructLayout(LayoutKind.Sequential)] struct Last { public uint size, time; } [DllImport("user32.dll")] static extern bool GetLastInputInfo(ref Last x); [DllImport("shell32.dll")] static extern int SHQueryUserNotificationState(out int x); int beat; readonly object door = new object(); readonly Queue<string> lines = new Queue<string>(); Process node; NotifyIcon icon; string url; bool twin, quit, was; int falls; DateTime next;
        void Start(bool open) {
            var i = new ProcessStartInfo(Path.Combine(Here, "node", "node.exe"), "\""+Path.Combine(Here, "net", "app.mjs")+"\" --dir \""+Path.Combine(Here, "data")+"\" --tray 1 --boot "+(Installed() ? 1 : 0)+" --open "+(open ? 1 : 0)+(File.Exists(Path.Combine(Here, "network.json")) ? " --net \""+Path.Combine(Here, "network.json")+"\"" : "")) { UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardInput = true, StandardOutputEncoding = Encoding.UTF8, WorkingDirectory = Here };
            i.EnvironmentVariables["WORKNET_CHILD"] = "1"; node = Process.Start(i); node.OutputDataReceived += (s, e) => { if (e.Data != null) lock (door) lines.Enqueue(e.Data); }; node.BeginOutputReadLine();      // when this program ends, the pipe closes and the window program closes too
        }
        void Say(string what) { try { var q = (HttpWebRequest)WebRequest.Create(url+what); q.Method = "POST"; q.Timeout = 5000; q.Proxy = null; q.Headers["X-Net"] = "1"; q.ContentLength = 0; q.GetResponse().Close(); } catch (WebException) { } }
        void Open() { if (url != null && !Page.Show()) Say("show"); }
        /// §114: seconds since somebody touched the mouse or the keyboard. A film, a game or a presentation on the whole screen counts as "is here"
        static uint Idle() { var x = new Last { size = 8 }; if (!GetLastInputInfo(ref x)) return 0; int q; if (SHQueryUserNotificationState(out q) == 0 && q >= 2 && q <= 4) return 0; return unchecked((uint)Environment.TickCount-x.time)/1000; }
        /// §115: "none" - a computer without a battery
        static string Power() { var p = SystemInformation.PowerStatus; if ((p.BatteryChargeStatus & BatteryChargeStatus.NoSystemBattery) != 0 || p.BatteryChargeStatus == BatteryChargeStatus.Unknown) return "none"; return p.PowerLineStatus == PowerLineStatus.Offline ? "battery" : "mains"; }
        void Beat() { if (++beat % 7 != 0 || url == null) return; try { node.StandardInput.WriteLine("IDLE\t"+Idle()+"\t"+Power()); node.StandardInput.Flush(); } catch (IOException) { } catch (InvalidOperationException) { } }
        public int Work(bool quiet) {
            Start(!quiet); icon = new NotifyIcon { Icon = Icon.ExtractAssociatedIcon(Exe), Text = "MechaNet", Visible = true }; icon.MouseClick += (s, e) => { if (e.Button == MouseButtons.Left) Open(); }; var t = new System.Windows.Forms.Timer { Interval = 300 };
            t.Tick += (s, e) => { for (;;) { string l; lock (door) { if (lines.Count == 0) break; l = lines.Dequeue(); } var p = l.Split('\t'); if (p[0] == "READY" && p.Length > 4) { url = p[1]; falls = 0; was = true; icon.Text = p[2].Length > 60 ? p[2].Substring(0, 60) : p[2]; var m = new ContextMenuStrip(); m.Items.Add(p[3], null, (x, y) => Open()); m.Items.Add(p[4], null, (x, y) => { quit = true; Say("quit"); }); icon.ContextMenuStrip = m; } else if (p[0] == "AWAKE" && p.Length > 1) SetThreadExecutionState(p[1] == "1" ? 0x80000001 : 0x80000000); else if (p[0] == "BOOT" && p.Length > 1) Boot(p[1] == "1"); else if (p[0] == "TWIN") { twin = true; if (p.Length > 1 && !Page.Show()) { url = p[1]; Say("show"); } } }
                if (!node.HasExited) { Beat(); return; } bool end = twin || quit || node.ExitCode == 0; if (!end && next == default(DateTime)) { end = ++falls > 5 && !was; next = DateTime.UtcNow.AddMinutes(falls > 5 ? 10 : 0); } if (end) { t.Stop(); icon.Visible = false; Application.Exit(); return; } if (DateTime.UtcNow < next) return; next = default(DateTime); url = null; Start(false); };      // closed from its window: exit code 0. After a crash it is started again; a program that has never answered is given up after five times, one that used to work is tried every ten minutes (§200): a full disk or a newer version may put it right
            t.Start(); Application.ApplicationExit += (s, e) => icon.Dispose(); bool first; using (var one = new Mutex(false, "MechaNetTray", out first)) { if (first) Page.Watch(); Application.Run(); if (first) Page.CloseHidden(); } return falls > 5 ? 1 : 0;
        }
    }
}
