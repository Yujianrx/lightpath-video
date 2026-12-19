using System;
using System.IO;
using System.Diagnostics;
using System.Drawing;
using System.Linq;
using System.Text;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Windows.Forms;
using System.Web.Script.Serialization;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

[assembly: System.Reflection.AssemblyTitle("光迹导演台")]
[assembly: System.Reflection.AssemblyProduct("光迹导演台")]
[assembly: System.Reflection.AssemblyVersion("1.1.0.0")]

public class Project {
    public string path {get;set;}
    public string title {get;set;}
    public string date {get;set;}
    public string poster {get;set;}
    public string sha256 {get;set;}
    public string project_sha256 {get;set;}
    public bool custom {get;set;}
}
public class Reply : Project {
    public bool linked {get;set;}
    public List<Project> films {get;set;}
    public string thread {get;set;}
    public string text {get;set;}
    public string @event {get;set;}
    public string[] choices {get;set;}
    public bool more {get;set;}
    public string url {get;set;}
    public string error {get;set;}
    public string notice {get;set;}
    public bool ffmpeg {get;set;}
    public bool voice {get;set;}
}
public class MessageData {
    public string action {get;set;}
    public string sample {get;set;}
    public string title {get;set;}
    public int index {get;set;}
    public string request {get;set;}
    public string rev {get;set;}
}

partial class Director : Form {
    static readonly string Base = AppDomain.CurrentDomain.BaseDirectory;
    const string NameOfApp = "光迹导演台";
    readonly WebView2 view = new WebView2();
    readonly JavaScriptSerializer json = new JavaScriptSerializer{MaxJsonLength=16777216};
    readonly string home = new Uri(Path.Combine(Base,"ui","home.html")).AbsoluteUri;
    string state = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"LightpathDirector");
    string library = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),"光迹工程");
    List<Project> recent = new List<Project>();
    Reply config, current;
    Process server;
    bool busy, quitting, checking;
    string homeError="";
    string RecentFile { get {return Path.Combine(state,"recent.json");} }
    [System.Runtime.InteropServices.DllImport("user32.dll")]
    static extern bool SetProcessDPIAware();
    [STAThread] static int Main(string[] args) {
        SetProcessDPIAware();
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new Director(args));
        return Environment.ExitCode;
    }
    public Director(string[] args) {
        Text=NameOfApp;
        StartPosition=FormStartPosition.CenterScreen;
        MinimumSize=new Size(860,600);
        Rectangle b=Screen.PrimaryScreen.WorkingArea;
        Size=new Size(Math.Min(1490,b.Width),Math.Min(955,b.Height));
        if (b.Width<1370 || b.Height<815) WindowState=FormWindowState.Maximized;
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        BackColor=Color.FromArgb(20,20,27);
        view.DefaultBackgroundColor=BackColor;
        view.Dock=DockStyle.Fill;
        Controls.Add(view);
        Shown+=async (s,e)=>{
            try {
#if VERIFY
                PrepareTest(args);
#endif
                Directory.CreateDirectory(state);
                LoadRecent();
                Task<Reply> check=Probe();
                var env=await CoreWebView2Environment.CreateAsync(null,Path.Combine(state,"WebView"));
                await view.EnsureCoreWebView2Async(env);
                var web=view.CoreWebView2;
                web.Settings.AreDevToolsEnabled=false;
                web.Settings.AreDefaultContextMenusEnabled=false;
                web.Settings.AreBrowserAcceleratorKeysEnabled=false;
                web.Settings.IsStatusBarEnabled=false;
                web.Settings.IsZoomControlEnabled=true;
                web.Settings.IsSwipeNavigationEnabled=false;
                web.Settings.AreHostObjectsAllowed=false;
                web.NewWindowRequested+=(obj,a)=>{a.Handled=true;};
                web.NavigationStarting+=(obj,a)=>{
                    a.Cancel=!(Same(a.Uri,home) && current==null || current!=null && Same(a.Uri,current.url));
                };
                web.PermissionRequested+=(obj,a)=>{a.State=CoreWebView2PermissionState.Deny;};
                web.WebMessageReceived+=Receive;
                config=await check;
                await Navigate(home);
                RefreshFilms();
#if VERIFY
                await Verify(args);
#else
                if (args.Length>0) await Open(Path.GetFullPath(args[0]),null);
#endif
            } catch (Exception ex) {
#if VERIFY
                TestFailed(ex);
#else
                MessageBox.Show(this,ex.Message+"\n\n请检查 Microsoft Edge WebView2 运行时，或重新安装光迹导演台。",NameOfApp);
#endif
                quitting=true; Close();
            }
        };
        FormClosing+=Leaving;
        FormClosed+=(s,e)=>Stop(server);
    }
    bool Same(string a,string b) {
        Uri x,y;
        return Uri.TryCreate(a,UriKind.Absolute,out x)&&Uri.TryCreate(b,UriKind.Absolute,out y)&&x==y;
    }
    void LoadRecent() {
        try {recent=json.Deserialize<List<Project>>(File.ReadAllText(RecentFile))??new List<Project>();}
        catch {recent=new List<Project>();}
        recent=recent.Where(p=>p!=null&&p.path!=null&&File.Exists(Path.Combine(p.path,"episode.json"))).Take(16).ToList();
    }
    void Remember(Reply r) {
        LoadRecent();
        recent.RemoveAll(p=>String.Equals(p.path,r.path,StringComparison.OrdinalIgnoreCase));
        recent.Insert(0,new Project{path=r.path,title=r.title,date=DateTime.Now.ToString("MM/dd HH:mm")});
        string tmp=RecentFile+"."+Guid.NewGuid().ToString("N");
        try{
            File.WriteAllText(tmp,json.Serialize(recent.Take(16).ToList()));
            if(File.Exists(RecentFile)) File.Replace(tmp,RecentFile,null);
            else File.Move(tmp,RecentFile);
        } catch(IOException){} catch(UnauthorizedAccessException){}
    }
    void Status() {
        if(current!=null || view.CoreWebView2==null || config==null || !Same(view.CoreWebView2.Source,home))return;
        view.CoreWebView2.PostWebMessageAsJson(json.Serialize(new{recent=recent,busy=busy,error=homeError,ffmpeg=config.ffmpeg,voice=config.voice,films=films,scanning=scanning}));
        NotifyCodex();
    }
    string Quote(string arg) {
        if(arg.IndexOf('"')>=0)throw new ArgumentException("文件名不能包含引号。");
        return "\""+arg+new string('\\',arg.Length-arg.TrimEnd('\\').Length)+"\"";
    }
    Process Start(string argument) {
        string script=Path.Combine(Base,"engine","scripts","desktop.py");
#if VERIFY
        if(argument.StartsWith("--codex "))script=Path.GetFullPath(Path.Combine(Base,"..","verify_sender.py"));
#endif
        var info=new ProcessStartInfo(Path.Combine(Base,"runtime","python.exe"),
            "-B -X utf8 -u "+Quote(script)+" "+argument);
        info.UseShellExecute=false;info.CreateNoWindow=true;info.WorkingDirectory=Base;
        info.RedirectStandardInput=info.RedirectStandardOutput=info.RedirectStandardError=true;
        info.StandardOutputEncoding=info.StandardErrorEncoding=Encoding.UTF8;
        info.EnvironmentVariables["LIGHTPATH_DESKTOP"]="1";
        info.EnvironmentVariables["PYTHONDONTWRITEBYTECODE"]="1";
        info.EnvironmentVariables["PYTHONUTF8"]="1";
        var p=Process.Start(info);
        p.BeginErrorReadLine();
        return p;
    }
    async Task<Reply> Read(Process p) {
        var task=p.StandardOutput.ReadLineAsync();
        if(await Task.WhenAny(task,Task.Delay(90000))!=task)throw new IOException("启动超时，请检查工程包是否在本地可用。");
        string line=await task;
        if(String.IsNullOrEmpty(line))throw new IOException("本地引擎启动失败，请检查应用是否完整。");
        var r=json.Deserialize<Reply>(line);
        if(!String.IsNullOrEmpty(r.error))throw new IOException(r.error);
        return r;
    }
    async Task<Reply> Probe() {
        var p=Start("--check");
        try{return await Read(p);}finally{Stop(p);}
    }
    static void Stop(Process p) {
        if(p==null)return;
        try {p.StandardInput.Close();}catch{}
        try {if(!p.WaitForExit(1600))p.Kill();}catch{}
        p.Dispose();
    }
    async Task<bool> CanLeave() {
        if(sending){MessageBox.Show(this,"Codex 正在处理本次任务，请等它结束后再关闭导演台或切换工程。",NameOfApp);return false;}
        if(busy || checking)return false;
        if(current==null || view.CoreWebView2==null)return true;
        checking=true;
        try {
            string result=await view.ExecuteScriptAsync("window.desktopState?.()");
            if(result=="\"busy\"") {
                MessageBox.Show(this,"工程还在制作中，请完成后再离开。",NameOfApp);
                return false;
            }
            if(result=="\"dirty\"")
                return MessageBox.Show(this,"分镜还没保存。放弃这次修改并离开？",NameOfApp,
                    MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)==DialogResult.Yes;
            if(result!="\"clean\"")throw new IOException();
            return true;
        }catch{return MessageBox.Show(this,"无法读取编辑状态。要离开这个工程吗？",NameOfApp,MessageBoxButtons.YesNo)==DialogResult.Yes;}
        finally{checking=false;}
    }
    async void Leaving(object s,FormClosingEventArgs e) {
        if(quitting || (!busy && current==null && !sending) || e.CloseReason==CloseReason.WindowsShutDown)return;
        e.Cancel=true;
        if(await CanLeave()){quitting=true;BeginInvoke((Action)Close);}
    }
    async Task Navigate(string url) {
        var done=new TaskCompletionSource<bool>();
        EventHandler<CoreWebView2NavigationCompletedEventArgs> handler=(sender,e)=>{
            if(Same(view.CoreWebView2.Source,url))done.TrySetResult(e.IsSuccess);
        };
        view.CoreWebView2.NavigationCompleted+=handler;
        try{
            view.CoreWebView2.Navigate(url);
            if(await Task.WhenAny(done.Task,Task.Delay(15000))!=done.Task || !await done.Task)
                throw new IOException("无法打开编辑器，请重新打开工程。");
        }finally{view.CoreWebView2.NavigationCompleted-=handler;}
    }
    async Task Open(string path,string sample,string expected=null) {
        if(!await CanLeave())return;
        homeError="";busy=true;Status();view.Enabled=false;
        Process child=null;
        try {
            string arg=sample==null?"--open "+Quote(path):"--sample "+Quote(sample);
            child=Start(arg+CommonArgs()+(String.IsNullOrEmpty(expected)?"":" --expected "+Quote(expected)));
            var r=await Read(child);
            Uri local=new Uri(r.url);
            if(local.Host!="127.0.0.1"||local.Scheme!="http"||local.AbsolutePath!="/")throw new IOException("本地引擎未就绪。");
            Process old=server;
            Reply previous=current;
            current=r;
            try{await Navigate(r.url);}
            catch{
                current=previous;
                view.CoreWebView2.Navigate(current==null?home:current.url);
                throw;
            }
            server=child;child=null;
            threadId=r.thread;phase="idle";note="";NotifyCodex();
            Text=r.title+"   ·   "+NameOfApp;
            Stop(old);Remember(r);
            if(!String.IsNullOrEmpty(r.notice))MessageBox.Show(this,r.notice,NameOfApp);
        }catch(Exception ex){
            Stop(child);
            if(current==null)homeError=ex.Message;
            else MessageBox.Show(this,ex.Message,NameOfApp);
        }finally{busy=false;view.Enabled=true;Status();view.Focus();}
    }
    void ShowHelp() {
        MessageBox.Show(this,
          "在 Codex 成片中打开作品，或者选择 MP4。找不到作品时请选择原 Codex 工作区。保留工程文件才能恢复分镜。\n\n"
          +"Ctrl + O 打开工程　　Ctrl + S 保存分镜\n空格  播放镜头　　Ctrl + Z 撤销\n\n"
          +"导入的工程保存在 "+library+" 。直接打开 episode.json 会修改原工程。打开“工程目录”可以查看保存和导出的文件。\n\n"
          +"点“让 Codex 修改”可以发送已保存的分镜和修改要求。只有点发送后才会使用本机 Codex 账号。多个对话时请选制作这条视频的对话。\n\n"
          +"导出需要 FFmpeg 和 ffprobe 加入 PATH。改配音文稿后需本地语音模型或自备录音。",NameOfApp);
    }
    async void Receive(object sender,CoreWebView2WebMessageReceivedEventArgs e) {
        try {
            bool atHome=current==null;
            if(!Same(e.Source,atHome?home:current.url))return;
            var m=json.Deserialize<MessageData>(e.TryGetWebMessageAsString());
            if(m.action=="ready" && atHome){Status();return;}
            if(m.action=="codexStatus"){NotifyCodex();return;}
            if(m.action=="jump"){
                if(ValidThread())Jump();
                else if(!atHome && current.linked && !checking)await SendCodex(m,true);
                return;
            }
            if(busy||checking)return;
            if(sending){NotifyCodex();return;}
            switch(m.action) {
                case "home":
                    if(!atHome && await CanLeave()) {
                        busy=true;
                        Stop(server); server=null; current=null; Text=NameOfApp;
                        threadId=homeThread;note="";phase="idle";
                        homeError="";LoadRecent();busy=false;
                        view.CoreWebView2.Navigate(home);
                        RefreshFilms();
                    }
                    break;
                case "folder":
                    string folder=atHome?library:current.path;
                    if(atHome)Directory.CreateDirectory(folder);
                    if(Directory.Exists(folder))Process.Start(new ProcessStartInfo(folder){UseShellExecute=true});
                    break;
                case "new":if(atHome && !String.IsNullOrEmpty(m.sample))await Open(null,m.sample);break;
                case "recent":if(atHome && m.index>=0 && m.index<recent.Count)await Open(recent[m.index].path,null);break;
                case "film":
                    if(atHome && m.index>=0 && m.index<films.Count){
                        var item=films[m.index];
                        await Open(item.path,null,item.sha256);
                    }
                    break;
                case "workspace":if(atHome && !scanning)SelectWorkspace();break;
                case "refresh":if(atHome)RefreshFilms();break;
                case "open":
                    using(var dialog=new OpenFileDialog{Title="打开光迹工程",Filter="光迹工程|*.lightpath;*.zip;episode.json;*.mp4|工程包|*.lightpath;*.zip|分镜|episode.json|配套视频|*.mp4",RestoreDirectory=true})
                        if(dialog.ShowDialog(this)==DialogResult.OK)await Open(dialog.FileName,null);
                    break;
                case "saved":
                    if(!atHome && !String.IsNullOrWhiteSpace(m.title)){
                        current.title=m.title.Substring(0,Math.Min(m.title.Length,150));
                        Text=current.title+"   ·   "+NameOfApp;
                        Remember(current);
                    }
                    break;
                case "codex":
                    await SendCodex(m);
                    break;
                case "help":ShowHelp();break;
            }
        }catch(Exception ex){MessageBox.Show(this,ex.Message,NameOfApp);}
    }
}
