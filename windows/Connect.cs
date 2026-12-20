using System;
using System.IO;
using System.Text;
using System.Drawing;
using System.Diagnostics;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Win32;

partial class Director {
    bool scanning, sending;
    List<Project> films=new List<Project>();
    string phase="idle",note="",threadId="",homeThread="";
    string WorkspacesFile { get {return Path.Combine(state,"workspaces.json");} }
    List<string> ChosenRoots(){
        try {return json.Deserialize<List<string>>(File.ReadAllText(WorkspacesFile))??new List<string>();}
        catch {return new List<string>();}
    }
    string CommonArgs() {
        var roots=ChosenRoots();
        roots.Add(Path.Combine(library,"Codex"));
#if !VERIFY
        roots.Add(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),"Codex"));
        foreach(var drive in DriveInfo.GetDrives()) {
            try{ if(drive.DriveType==DriveType.Fixed && drive.IsReady)
                    roots.Add(Path.Combine(drive.RootDirectory.FullName,"Codex")); }
            catch(IOException){} catch(UnauthorizedAccessException){}
        }
#endif
        var result=" --library "+Quote(library)+" --state "+Quote(state);
        foreach(var folder in roots.Where(f=>!String.IsNullOrWhiteSpace(f)&&Path.IsPathRooted(f)&&!f.StartsWith(@"\\")&&Directory.Exists(f)).Distinct(StringComparer.OrdinalIgnoreCase).Take(24))
            result+=" --root "+Quote(folder);
        return result;
    }
    void SelectWorkspace(){
        using(var dialog=new FolderBrowserDialog{Description="选择 Codex 工作区或存放对话的 Codex 文件夹",ShowNewFolderButton=false}) {
            if(dialog.ShowDialog(this)!=DialogResult.OK)return;
            var path=Path.GetFullPath(dialog.SelectedPath);
            if(path.StartsWith(@"\\") || path==Path.GetPathRoot(path)){
                MessageBox.Show(this,"请选择本机的 Codex 工程目录。",NameOfApp);return;
            }
            var rows=ChosenRoots();
            rows.Insert(0,path);
            File.WriteAllText(WorkspacesFile,json.Serialize(rows.Distinct(StringComparer.OrdinalIgnoreCase).Take(12).ToList()));
            RefreshFilms();
        }
    }
    async void RefreshFilms(){
        if(scanning||quitting)return;
        scanning=true;homeError="";Status();
        Process child=null;
        try{
            child=Start("--scan"+CommonArgs());
            Reply r=await Read(child);
            films=r.films??new List<Project>();
        }catch(Exception ex){homeError="未能读取成片。"+ex.Message;}
        finally{Stop(child);scanning=false;if(!IsDisposed && !quitting)Status();}
    }
    bool ValidThread(){
        Guid id;
        return !String.IsNullOrEmpty(threadId)&&Guid.TryParseExact(threadId,"D",out id);
    }
    void NotifyCodex(){
        if(IsDisposed || quitting || view.CoreWebView2==null)return;
        if(!Same(view.CoreWebView2.Source,current==null?home:current.url))return;
        bool jump=ValidThread()||(!sending&&current!=null&&current.linked);
        view.CoreWebView2.PostWebMessageAsJson(json.Serialize(new{codexState=phase,codexMessage=note,canJump=jump}));
    }
    void Jump(){
        if(!ValidThread())return;
#if VERIFY
        Log("JUMP codex://threads/"+threadId);
#else
        try{
            using(var k=Registry.ClassesRoot.OpenSubKey("codex")){
                if(k==null)throw new IOException("未注册 Codex 链接。");
            }
            Process.Start(new ProcessStartInfo("codex://threads/"+threadId){UseShellExecute=true});
        }catch(Exception){
            note="系统没有打开对话。可以在导演台查看任务状态，或在 Codex 的最近对话中打开。";
            NotifyCodex();
        }
#endif
    }
    int Pick(string[] choices,bool more,bool locate) {
        using(var form=new Form{Text="选择 Codex 对话",Width=660,Height=400,StartPosition=FormStartPosition.CenterParent,
                 MinimizeBox=false,MaximizeBox=false,FormBorderStyle=FormBorderStyle.FixedDialog,Font=new Font("Microsoft YaHei UI",10)}){
            var label=new Label{Left=22,Top=19,Width=606,Height=35,Text=choices.Length==0?
                "未找到原对话，可以在新对话中使用已保存的工程。":
                (more?"仅显示最近的匹配对话，请选择原对话。":"选中制作这条成片的对话。")};
            var list=new ListBox{Left=22,Top=58,Width=605,Height=223,HorizontalScrollbar=true};
            foreach(string item in choices)list.Items.Add(item);
            if(!locate)list.Items.Add("新建对话，带上本次修改");
            var ok=new Button{Text=locate?"打开":"发送",Left=516,Top=292,Width=110,Height=39,Enabled=false,DialogResult=DialogResult.OK};
            var cancel=new Button{Text="取消",Left=390,Top=292,Width=110,Height=39,DialogResult=DialogResult.Cancel};
            list.SelectedIndexChanged+=(s,e)=>ok.Enabled=list.SelectedIndex>=0;
            if(choices.Length==0)list.SelectedIndex=0;
            form.Controls.AddRange(new Control[]{label,list,ok,cancel});form.AcceptButton=ok;form.CancelButton=cancel;
            return form.ShowDialog(this)==DialogResult.OK?list.SelectedIndex:-1;
        }
    }
    void Pipe(Process p,object data){
        p.StandardInput.WriteLine(Convert.ToBase64String(Encoding.UTF8.GetBytes(json.Serialize(data))));
        p.StandardInput.Flush();
    }
    async Task SendCodex(MessageData data,bool locate=false){
        if(sending||busy)return;
        string request=(data.request??"").Trim();
        if(request.Length>5000 || (current==null && request.Length==0)){
            phase="error";note="请写下不超过 5000 字的要求。";NotifyCodex();return;
        }
        if(!locate && current!=null && String.IsNullOrEmpty(data.rev)){
            phase="error";note="请先保存最新稿。";NotifyCodex();return;
        }
        sending=true;phase="starting";note="正在匹配 Codex 对话…";NotifyCodex();
        Process child=null;
        try{
            child=Start("--codex"+CommonArgs()+(current==null?"":" --edit "+Quote(current.path)));
            Pipe(child,new{request=request,rev=data.rev,locate=locate});
            while(true){
                string line=await child.StandardOutput.ReadLineAsync();
                if(String.IsNullOrEmpty(line))throw new IOException("连接已结束，请先查看对话中的任务状态。");
                var msg=json.Deserialize<Reply>(line);
                if(!String.IsNullOrEmpty(msg.error))throw new IOException(msg.error);
                if(msg.@event=="select"){Pipe(child,new{choice=Pick(msg.choices??new string[0],msg.more,locate)});continue;}
                if(locate && msg.@event=="located"){
                    threadId=msg.thread;phase="idle";note=msg.text;Jump();break;
                }
                if(msg.@event=="approval"){
                    bool allow=MessageBox.Show(this,msg.text,NameOfApp+" · Codex 请求授权",MessageBoxButtons.YesNo,
                          MessageBoxIcon.Question,MessageBoxDefaultButton.Button2)==DialogResult.Yes;
                    Pipe(child,new{allow=allow});continue;
                }
                if(msg.@event=="accepted"){
                    threadId=msg.thread;
                    if(current==null)homeThread=threadId;
                    phase="running";note=msg.text;NotifyCodex();
                    Jump();continue;
                }
                if(msg.@event=="done"){
                    phase="done";note=msg.text;break;
                }
            }
        }catch(Exception ex){phase="error";note=ex.Message;}
        finally{Stop(child);sending=false;NotifyCodex();if(current==null && phase=="done")RefreshFilms();}
    }
}
