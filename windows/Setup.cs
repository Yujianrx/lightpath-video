using System;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;
using System.Windows.Forms;
using System.Diagnostics;
using Microsoft.Win32;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Collections.Generic;
[assembly: AssemblyVersion("1.1.0.0")]
[assembly: AssemblyTitle("光迹导演台安装程序")]

class Setup {
    const string Name="光迹导演台";
    const string Key=@"Software\Microsoft\Windows\CurrentVersion\Uninstall\LightpathDirector";
    const string Ext=@"Software\Classes\.lightpath";
    const string Prog="LightpathDirector.Project";
    const string Classes=@"Software\Classes\"+Prog;
    const string Marker=".lightpath-files";
    const string Id="LightpathDirector-04AE552F-1";
    static readonly string Parent=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs");
    static readonly string Dir=Path.Combine(Parent,"LightpathDirector");
    static readonly string App=Path.Combine(Dir,"LightpathDirector.exe");
    static readonly string Uninstaller=Path.Combine(Dir,"Uninstall.exe");
    static readonly RegistryKey User=Registry.CurrentUser;
    [DllImport("shell32.dll")] static extern void SHChangeNotify(uint a,uint b,IntPtr p,IntPtr q);
    static string Quote(string s){return "\""+s+"\"";}
    static bool Same(string a,string b){return String.Equals(a,b,StringComparison.OrdinalIgnoreCase);}
    static void Guard(string dir){
        if((File.GetAttributes(dir)&FileAttributes.ReparsePoint)!=0)throw new IOException("检测到链接，未改动该安装目录。");
    }
    static string Safe(string root,string rel) {
        string file=Path.GetFullPath(Path.Combine(root,rel));
        if(!file.StartsWith(root+"\\",StringComparison.OrdinalIgnoreCase) || rel.Contains(":") || rel.Contains("..") || Path.IsPathRooted(rel))throw new IOException("无效的安装路径。");
        return file;
    }
    static string[] ReadOwned(string root) {
        Guard(root);
        string marker=Path.Combine(root,Marker);
        if(!File.Exists(marker))throw new IOException("目标目录已有其他内容，安装已停止。");
        Guard(marker);
        var list=File.ReadAllLines(marker);
        if(list.Length<2 || list[0]!=Id)throw new IOException("无法确认原有安装目录。");
        return list.Skip(1).ToArray();
    }
    static void RemoveOwned(string root){
        var files=ReadOwned(root);
        var dirs=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach(string rel in files){
            string file=Safe(root,rel);
            for(string d=Path.GetDirectoryName(file);!Same(d,root);d=Path.GetDirectoryName(d)){
                if(Directory.Exists(d)){Guard(d);dirs.Add(d);}
            }
        }
        foreach(string rel in files)File.Delete(Safe(root,rel));
        File.Delete(Path.Combine(root,Marker));
        foreach(string d in dirs.OrderByDescending(x=>x.Length))
            if(!Directory.EnumerateFileSystemEntries(d).Any())Directory.Delete(d);
        if(!Directory.EnumerateFileSystemEntries(root).Any())Directory.Delete(root);
    }
    static void Shortcut(Environment.SpecialFolder where,bool create){
        string file=Path.Combine(Environment.GetFolderPath(where),Name+".lnk");
        dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic link=shell.CreateShortcut(file);
        if(File.Exists(file) && !Same((string)link.TargetPath,App))return;
        if(create){
            link.TargetPath=App;link.WorkingDirectory=Dir;link.Description=Name;link.IconLocation=App+",0";link.Save();
        }else if(File.Exists(file))File.Delete(file);
    }
    static void Register(long size) {
        using(var k=User.CreateSubKey(Key)) {
            k.SetValue("DisplayName",Name); k.SetValue("DisplayVersion","1.1.0");
            k.SetValue("InstallLocation",Dir); k.SetValue("DisplayIcon",App+",0");
            k.SetValue("UninstallString",Quote(Uninstaller));k.SetValue("QuietUninstallString",Quote(Uninstaller)+" /quiet");
            k.SetValue("NoModify",1);k.SetValue("NoRepair",1);k.SetValue("EstimatedSize",(int)(size/1024));
        }
        using(var k=User.CreateSubKey(Classes)){
            k.SetValue("","光迹视频工程");
            using(var ico=k.CreateSubKey("DefaultIcon"))ico.SetValue("",Quote(App)+",0");
            using(var cmd=k.CreateSubKey(@"shell\open\command"))cmd.SetValue("",Quote(App)+" \"%1\"");
        }
        using(var k=User.CreateSubKey(Ext)){
            if(String.IsNullOrEmpty(k.GetValue("") as string))k.SetValue("",Prog);
            using(var opt=k.CreateSubKey("OpenWithProgids"))opt.SetValue(Prog,new byte[0],RegistryValueKind.None);
        }
        Shortcut(Environment.SpecialFolder.Programs,true);
        Shortcut(Environment.SpecialFolder.DesktopDirectory,true);
        SHChangeNotify(0x08000000,0,IntPtr.Zero,IntPtr.Zero);
    }
    static void Unregister() {
        Shortcut(Environment.SpecialFolder.Programs,false);
        Shortcut(Environment.SpecialFolder.DesktopDirectory,false);
        using(var k=User.OpenSubKey(Ext,true)){
            if(k!=null){
                if(Same(k.GetValue("") as string,Prog))k.DeleteValue("",false);
                using(var opt=k.OpenSubKey("OpenWithProgids",true)){
                    if(opt!=null)opt.DeleteValue(Prog,false);
                }
                using(var opt=k.OpenSubKey("OpenWithProgids")){
                    if(opt!=null && opt.ValueCount==0 && opt.SubKeyCount==0)k.DeleteSubKey("OpenWithProgids",false);
                }
            }
        }
        using(var k=User.OpenSubKey(Ext)){
            if(k!=null && k.ValueCount==0 && k.SubKeyCount==0)User.DeleteSubKey(Ext,false);
        }
        User.DeleteSubKeyTree(Classes,false);
        User.DeleteSubKeyTree(Key,false);
        SHChangeNotify(0x08000000,0,IntPtr.Zero,IntPtr.Zero);
    }
#if !UNINSTALL
    static void Install(){
        bool previous=Directory.Exists(Dir);
        if(previous)ReadOwned(Dir);
        Directory.CreateDirectory(Parent);
        string temp=Dir+".setup-"+Guid.NewGuid().ToString("N"),backup=Dir+".previous-"+Guid.NewGuid().ToString("N");
        Directory.CreateDirectory(temp);
        long size=0;var files=new List<string>{Id};
        try {
            using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("payload"))
            using(var zip=new ZipArchive(stream,ZipArchiveMode.Read)){
                foreach(var entry in zip.Entries) {
                    string file=Safe(temp,entry.FullName);
                    Directory.CreateDirectory(Path.GetDirectoryName(file));
                    files.Add(entry.FullName);size+=entry.Length;
                    using(var src=entry.Open())
                    using(var trg=new FileStream(file,FileMode.CreateNew,FileAccess.Write))src.CopyTo(trg);
                }
            }
        } finally {File.WriteAllLines(Path.Combine(temp,Marker),files,Encoding.UTF8);}
        if(!File.Exists(Path.Combine(temp,"LightpathDirector.exe")))throw new IOException("安装包不完整。");
        if(previous)Directory.Move(Dir,backup);
        try {
            Directory.Move(temp,Dir);
            Register(size);
        }catch{
            if(!Directory.Exists(temp) && Directory.Exists(Dir))Directory.Move(Dir,temp);
            if(previous){Directory.Move(backup,Dir);Register(size);}
            else Unregister();
            throw;
        }
        if(previous)RemoveOwned(backup);
    }
#endif
    [STAThread] static int Main(string[] args){
        bool quiet=args.Contains("/quiet");
        try {
            Application.EnableVisualStyles();
            if(Process.GetProcessesByName("LightpathDirector").Length>0)throw new IOException("请先保存工程并关闭光迹导演台。");
#if UNINSTALL
            if(args.Length>0 && args[0]=="/finish"){
                try{Process.GetProcessById(Int32.Parse(args[1])).WaitForExit(8000);}catch(ArgumentException){}
                ReadOwned(Dir);
                RemoveOwned(Dir);
                Unregister();
                if(!quiet)MessageBox.Show("已卸载光迹导演台，您的工程已保留。",Name);
                return 0;
            }
            if(!quiet && MessageBox.Show("卸载光迹导演台？您的工程会保留。",Name,MessageBoxButtons.OKCancel)!=DialogResult.OK)return 0;
            ReadOwned(Dir);
            string copy=Path.Combine(Path.GetTempPath(),"Lightpath-Uninstall-"+Guid.NewGuid().ToString("N")+".exe");
            File.Copy(Uninstaller,copy);
            Process.Start(new ProcessStartInfo(copy,"/finish "+Process.GetCurrentProcess().Id+(quiet?" /quiet":"")){UseShellExecute=false,WorkingDirectory=Path.GetTempPath()});
#else
            if(!quiet && MessageBox.Show("为当前用户安装光迹导演台，创建桌面和开始菜单快捷方式，并关联 .lightpath 工程。\n\n"+Dir,Name,MessageBoxButtons.OKCancel)!=DialogResult.OK)return 0;
            Install();
            if(!quiet)Process.Start(new ProcessStartInfo(App){WorkingDirectory=Dir});
#endif
            return 0;
        }catch(Exception e){
            if(!quiet)MessageBox.Show(e.Message,Name,MessageBoxButtons.OK,MessageBoxIcon.Error);
            Console.Error.WriteLine(e.ToString());return 1;
        }
    }
}
