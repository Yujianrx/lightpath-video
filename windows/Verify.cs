#if VERIFY
using System;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.Web.WebView2.Core;
partial class Director {
    string report;
    void PrepareTest(string[] args) {
        if((args.Length!=2 && args.Length!=3) || !File.Exists(args[0]) || Path.GetExtension(args[0])!=".lightpath" || Directory.Exists(args[1]))
            throw new ArgumentException("verify requires an existing .lightpath file and a new test directory");
        report=Path.GetFullPath(args[1]);
        Directory.CreateDirectory(report);
        state=Path.Combine(report,"cache");library=Path.Combine(report,"工程");
        Directory.CreateDirectory(state);
        if(args.Length==3)File.WriteAllText(WorkspacesFile,json.Serialize(new[]{Path.GetFullPath(args[2])}));
        Opacity=0;ShowInTaskbar=false;
    }
    void Log(string msg){File.AppendAllText(Path.Combine(report,"report.txt"),msg+Environment.NewLine);}
    void TestFailed(Exception e){
        if(report!=null)Log(e.ToString());
        Environment.ExitCode=2;
    }
    async Task WaitFor(string condition) {
        for(int i=0;i<150;i++){
            if(await view.ExecuteScriptAsync("!!("+condition+")")=="true")return;
            await Task.Delay(125);
        }
        throw new IOException("Timeout "+condition+" "+homeError+" "+await view.ExecuteScriptAsync("document.body.innerText.slice(0,700)"));
    }
    async Task Snap(string name) {
        await Task.Delay(400);
        using(var stream=File.Create(Path.Combine(report,name+".png")))
            await view.CoreWebView2.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png,stream);
    }
    async Task Verify(string[] args) {
        await WaitFor("document.querySelector('[data-action=open]')");
        for(int i=0;i<180 && scanning;i++)await Task.Delay(100);
        if(scanning || homeError.Length>0)throw new IOException(homeError);
        Log("READY "+json.Serialize(config));await Snap("home");
        string ready="document.querySelector('#frame')?.naturalWidth>0";
        if(args.Length==3){
            string hash;
            using(var stream=File.OpenRead(args[0]))
            using(var hasher=System.Security.Cryptography.SHA256.Create())
                hash=BitConverter.ToString(hasher.ComputeHash(stream)).Replace("-","").ToLowerInvariant();
            int i=films.FindIndex(p=>p.project_sha256==hash);
            if(i<0)throw new IOException("Unmatched "+films.Count);
            if(films[i].custom)ready="document.querySelector('#film')?.videoWidth>0";
            Log("MATCH "+films.Count+" "+films[i].title);
            await WaitFor("document.querySelectorAll('button.film').length>"+i);
            await view.ExecuteScriptAsync("document.querySelectorAll('button.film')["+i+"].click()");
            for(int k=0;k<180&&current==null&&homeError.Length==0;k++)await Task.Delay(100);
        }else await Open(Path.GetFullPath(args[0]),null);
        if(current==null)throw new IOException("Open failed "+homeError);
        await WaitFor(ready);
        Log("OPEN "+current.title);await Snap("desk");
        await view.ExecuteScriptAsync("const f=document.querySelector('input[aria-label=章节]'); f.focus();f.value='重开验证';f.dispatchEvent(new Event('change'));");
        await WaitFor("window.desktopState()==='dirty'");
        await view.ExecuteScriptAsync("document.getElementById('ask').click();document.getElementById('request').value='保留双女声';");
        await Snap("request");
        if(args.Length==3) {
            await WaitFor("!document.getElementById('jump').hidden");
            await view.ExecuteScriptAsync("document.getElementById('jump').click()");
            for(int k=0;k<120&&!ValidThread()&&phase!="error";k++)await Task.Delay(100);
            if(!ValidThread())throw new IOException("Locate "+note);
            await WaitFor("!document.getElementById('submit').disabled");
            if(Directory.Exists(Path.Combine(state,"isolated","work")))throw new IOException("Unsaved work copied by locate");
            Log("LOCATED without submitting");
        }
        await view.ExecuteScriptAsync("document.getElementById('submit').click()");
        for(int k=0;k<150&&phase!="done"&&phase!="error";k++)await Task.Delay(100);
        if(phase!="done")throw new IOException(phase+" "+note+" "+await view.ExecuteScriptAsync("document.getElementById('codexMessage').innerText"));
        await WaitFor("!document.getElementById('jump').hidden");
        await view.ExecuteScriptAsync("document.getElementById('dismiss').click()");
        await WaitFor("window.desktopState()==='clean'");
        Log("SAVED");
        await view.ExecuteScriptAsync("document.querySelector('header button').click()");
        await WaitFor("document.querySelector('button.project')");
        await view.ExecuteScriptAsync("document.getElementById('recent-tab').click();document.querySelector('button.project').click()");
        await WaitFor("document.querySelector('input[aria-label=章节]')?.value==='重开验证' && "+ready);
        Log("REOPENED");
        await view.ExecuteScriptAsync("document.querySelector('header button').click()");
        await WaitFor("document.querySelector('[data-sample=launch]')");
        await view.ExecuteScriptAsync("document.getElementById('examples-tab').click();document.querySelector('[data-sample=launch]').click()");
        await WaitFor("document.querySelector('#frame')?.naturalWidth>0");
        Log("SAMPLE "+current.title);
        Log("PASS");quitting=true;Close();
    }
}
#endif
