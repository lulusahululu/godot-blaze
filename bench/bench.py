"""Phase 0 benchmark for Godot MCP servers (standard library only).

  bench.py SERVER PROJECT_TEMPLATE WORKDIR OUT.json [--smoke | --correct]

Every run uses a fresh copy of the template and HOME=$BENCH_HOME, so no real
project, editor setting or client configuration is touched.
"""
import json,os,random,re,shutil,subprocess,sys,threading,time
GODOT=os.environ.get("GODOT_PATH","/Applications/Godot.app/Contents/MacOS/Godot")
RIV=os.environ["BENCH_RIVALS"]; HOME=os.environ["BENCH_HOME"]; GAI=os.environ["BENCH_GODOT_AI"]
UNFOCUS=os.environ.get("BENCH_UNFOCUS_BUNDLE","com.anthropic.claudefordesktop")
ENV=dict(os.environ,HOME=HOME,GODOT_PATH=GODOT,GODOT_AI_DISABLE_TELEMETRY="true",GODOT_PORT="16550")
SUN=RIV+"/sunerpy/x/godot-mcp-0.8.0-aarch64-apple-darwin/bin/godot-mcp"
SAT=RIV+"/sat/node_modules/@satelliteoflove/godot-mcp"
SOLO=RIV+"/solo/node_modules/@coding-solo/godot-mcp/build/index.js"
_id=[0]
def idem(): _id[0]+=1; return "bench-%d-%d"%(os.getpid(),_id[0])

class Mcp:
    def __init__(s,cmd,cwd):
        env=dict(ENV)
        if "/zeeg/" in cmd[0]: env["GODOT_MCP_FEEDBACK"]="off"   # sunerpy refuses unknown GODOT_MCP_* names
        s.err=open(cwd+"/server.err","w")
        s.p=subprocess.Popen(cmd,cwd=cwd,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=s.err); s.i=0
        s.rpc("initialize",{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"bench","version":"0"}})
        s.send({"jsonrpc":"2.0","method":"notifications/initialized"})
    def send(s,m): s.p.stdin.write((json.dumps(m)+"\n").encode()); s.p.stdin.flush()
    def rpc(s,m,pa=None,timeout=30):
        s.i+=1; t=threading.Timer(timeout,s.p.kill); t.start()
        try:
            s.send({"jsonrpc":"2.0","id":s.i,"method":m,"params":pa or {}})
            while True:
                l=s.p.stdout.readline()
                if not l: raise RuntimeError("server died or timed out in "+m)
                d=json.loads(l)
                if d.get("id")==s.i and ("result" in d or "error" in d): s.size=len(l); return d
        finally: t.cancel()
    def call(s,name,args): return s.rpc("tools/call",{"name":name,"arguments":args})
    def many(s,calls):
        """Sends every call at once and returns the milliseconds until the last answer, and the failures."""
        t=threading.Timer(60,s.p.kill); t.start(); t0=time.perf_counter(); want=set(); bad=0
        try:
            for name,args in calls:
                s.i+=1; want.add(s.i); s.send({"jsonrpc":"2.0","id":s.i,"method":"tools/call","params":{"name":name,"arguments":args}})
            while want:
                l=s.p.stdout.readline()
                if not l: raise RuntimeError("server died or timed out in a batch")
                d=json.loads(l)
                if d.get("id") in want: want.discard(d["id"]); bad+=failed(d)
            return round((time.perf_counter()-t0)*1e3,1),bad
        finally: t.cancel()
    def close(s):
        try: s.p.stdin.close(); s.p.wait(4)
        except Exception: s.p.kill(); s.p.wait()

def failed(d):
    if "error" in d: return True
    r=d["result"]
    if r.get("isError"): return True
    sc=r.get("structuredContent") or {}
    return isinstance(sc,dict) and (sc.get("ok") is False or sc.get("success") is False or sc.get("status") in("error","refused","failed"))
def text(d): return json.dumps(d.get("error") or d["result"].get("structuredContent") or d["result"].get("content"))

class A:
    addon=None; plugin=None; editor=True
    def install(s,proj):
        if s.addon: shutil.copytree(s.addon,proj+"/addons/"+s.plugin)
        if s.plugin:
            open(proj+"/project.godot","a").write('\n[editor_plugins]\n\nenabled=PackedStringArray("res://addons/%s/plugin.cfg")\n'%s.plugin)
class Zeeg(A):
    addon=RIV+"/zeeg/addon/addons/godot_mcp"; plugin="godot_mcp"
    def cmd(s,p): return [RIV+"/zeeg/bin/godot-mcp"]
    def tree(s,m): return m.call("godot_get_scene_tree",{})
    def read(s,m,n="G0/N5",prop="position"): return m.call("godot_get_node_properties",{"node_path":n,"properties":[prop]})
    def set(s,m,n,prop,v): return m.call("godot_set_node_properties",{"node_path":n,"properties":{prop:v}})
    def save(s,m): return m.call("godot_save_scene",{})
class Ours(Zeeg):
    root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    addon=root+"/addons/godot_mcp"
    def cmd(s,p): return [s.root+"/target/release/godot-blaze"]
class Sat(A):
    addon=SAT+"/addon"; plugin="godot_mcp"
    def install(s,proj):
        super().install(proj)
        open(proj+"/project.godot","a").write('\n[godot_mcp]\n\nport_override_enabled=true\nport_override=16550\n')
    def cmd(s,p): return ["node",SAT+"/dist/cli.js"]
    def tree(s,m): return m.call("godot_node_read",{"action":"get_scene_tree"})
    def read(s,m,n="G0/N5",prop="position"): return m.call("godot_node_read",{"action":"get_properties","node_path":"/root/Main/"+n})
    def set(s,m,n,prop,v):
        if isinstance(v,list): v={"x":v[0],"y":v[1]}
        return m.call("godot_node_edit",{"action":"update","node_path":"/root/Main/"+n,"properties":{prop:v}})
    def save(s,m): return m.call("godot_scene",{"action":"save"})
class Gai(A):
    addon=RIV+"/godotai/addon"; plugin="godot_ai"
    def cmd(s,p): return [GAI,"attach","--port","18642","--ws-port","19500","--disable-telemetry"]
    def tree(s,m): return m.call("scene_get_hierarchy",{"limit":5000})   # a full 10,000-node page exceeds its 1 MiB reply limit
    def read(s,m,n="G0/N5",prop="position"): return m.call("node_get_properties",{"path":"/Main/"+n,"fields":[prop]})
    def set(s,m,n,prop,v):
        if isinstance(v,list): v={"x":v[0],"y":v[1]}
        return m.call("node_set_property",{"path":"/Main/"+n,"property":prop,"value":v})
    def save(s,m): return m.call("scene_save",{})
class Sun(A):
    digest=None
    def cmd(s,p): return [SUN,"serve","--config",os.environ["BENCH_SUNERPY_CONFIG"],"--project",p,"--profile","full"]
    def install(s,proj):
        m=Mcp(s.cmd(proj),proj); d=m.call("editor.addon.install",{"enable":True,"idempotencyId":idem()}); m.close()
        if failed(d): raise RuntimeError(text(d)[:600])
    def tree(s,m): return m.call("editor.scene.tree.get",{})
    def read(s,m,n="G0/N5",prop="position"): return m.call("editor.node.get",{"node":n,"properties":[prop]})
    def set(s,m,n,prop,v):
        if s.digest is None:
            g=re.search(r'"(?:semanticDigest|digest)": *"([^"]+)"',text(s.tree(m))); s.digest=g and g.group(1)
        val={"type":"vector2","value":{"x":v[0],"y":v[1]}} if isinstance(v,list) else {"type":"integer","value":v} if isinstance(v,int) else {"type":"string","value":v}
        d=m.call("editor.scene.edit",{"label":"bench","expectedDigest":s.digest,"idempotencyId":idem(),"operations":[{"op":"set_property","node":n,"property":prop,"value":val}]})
        g=re.findall(r'"(?:semanticDigest|digest|afterDigest|newDigest)": *"([^"]+)"',text(d)); s.digest=g[-1] if g and not failed(d) else None
        return d
    def save(s,m): return m.call("editor.scene.save",{"idempotencyId":idem()})
class Solo(A):
    editor=False
    def cmd(s,p): return ["node",SOLO]
SERVERS={"ours":Ours,"zeegzoog":Zeeg,"satelliteoflove":Sat,"godot-ai":Gai,"sunerpy":Sun,"coding-solo":Solo}

def add_focus_probe(proj):
    shutil.copytree(os.path.join(os.path.dirname(os.path.abspath(__file__)),"focus_probe"),proj+"/addons/focus_probe")
    f=proj+"/project.godot"; s=open(f).read(); one='"res://addons/focus_probe/plugin.cfg"'
    s2=re.sub(r'(enabled=PackedStringArray\()(.*?)\)',lambda g:g.group(1)+g.group(2)+", "+one+")",s,count=1)
    if s2==s: raise RuntimeError("no plugin list to extend")
    open(f,"w").write(s2)
def focus_log(proj):
    try: return [(float(a),b=="true",int(c)) for a,b,c in (l.split() for l in open(proj+"/.focus"))]
    except OSError: return []
def focus_held(proj,want,t0,t1):
    """True when Godot itself reported the wanted focus for the whole interval."""
    log=focus_log(proj); before=[x for x in log if x[0]<=t0]
    return bool(before) and before[-1][1]==want and all(x[1]==want for x in log if t0<x[0]<=t1)
def summ(a):
    a=sorted(a); n=len(a); return {"n":n,"p50":round(a[n//2],2),"p95":round(a[min(n-1,int(n*.95))],2),"p99":round(a[min(n-1,int(n*.99))],2),"max":round(a[-1],2)}
def backend_pids(name):
    """godot-ai keeps a detached backend that is not a child of its bridge."""
    if name!="godot-ai": return []
    return [int(x) for x in subprocess.run(["lsof","-tnP","-iTCP:18642","-sTCP:LISTEN"],capture_output=True,text=True).stdout.split()]
def rss(pid):
    rows=[list(map(int,l.split())) for l in subprocess.run(["ps","-axo","pid=,ppid=,rss="],capture_output=True,text=True).stdout.splitlines()]
    want={pid}; ch=True
    while ch:
        ch=False
        for p,pp,_ in rows:
            if pp in want and p not in want: want.add(p); ch=True
    return round(sum(r for p,_,r in rows if p in want)/1024,1)

def main():
    name,tpl,work,out=sys.argv[1:5]; mode=sys.argv[5] if len(sys.argv)>5 else ""
    a=SERVERS[name](); proj=os.path.realpath(work)+"/"+name+"-"+os.path.basename(tpl)+mode.replace("--","-")
    if os.path.exists(proj): shutil.rmtree(proj)
    shutil.copytree(tpl,proj); a.install(proj)
    if a.editor: add_focus_probe(proj)
    subprocess.run([GODOT,"--headless","--path",proj,"--import"],env=ENV,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=90)
    R={"server":name,"project":os.path.basename(tpl)}; ed=None; m=None
    try:
        if not mode:
            st=[]
            for _ in range(5):
                t=time.perf_counter(); x=Mcp(a.cmd(proj),proj); x.rpc("tools/list"); st.append((time.perf_counter()-t)*1e3); x.close()
            R["start_to_tools_ms"]=[round(x) for x in st]
        m=Mcp(a.cmd(proj),proj); d=m.rpc("tools/list"); R["tools"]=len(d["result"]["tools"]); R["tools_bytes"]=m.size
        def bench(f,n):
            t0=[]; bad=0; b=0
            for i in range(n):
                
                while True:
                    t=time.perf_counter(); d=f(i); dt=(time.perf_counter()-t)*1e3
                    if not (failed(d) and "request_rate" in text(d)): break
                    R["rate_limit_waits"]=R.get("rate_limit_waits",0)+1; time.sleep(3)   # sunerpy caps requests; wait, do not count
                t0.append(dt); b=m.size; 
                if failed(d):
                    bad+=1; R.setdefault("first_error",text(d)[:400])
            r=summ(t0); r["bytes"]=b; r["errors"]=bad; return r
        if not mode: R["ping"]=bench(lambda i:m.rpc("ping"),200)
        if a.editor:
            ed=subprocess.Popen([GODOT,"--editor","--path",proj,"res://main.tscn"],env=ENV,stdout=open(proj+"/editor.log","w"),stderr=subprocess.STDOUT)
            t=time.time()
            while True:
                d=a.tree(m)
                if not failed(d) and "G0" in text(d): break
                if time.time()-t>45: raise RuntimeError("editor never became ready: "+text(d)[:700])
                time.sleep(.5)
            R["editor_ready_s"]=round(time.time()-t,1); time.sleep(2)
        if mode=="--smoke":
            for k,f in (("tree",lambda:a.tree(m)),("read",lambda:a.read(m)),("set",lambda:a.set(m,"G0/N5","position",[7,7])),("set2",lambda:a.set(m,"G0/N5","position",[8,7])),("read",lambda:a.read(m)),("save",lambda:a.save(m))):
                d=f(); print(name,k,"FAILED" if failed(d) else "ok",m.size,text(d)[:420])
            print(name,"on disk:",re.search(r'name="N5" .*\n(.*)',open(proj+"/main.tscn").read()).group(1))
        elif mode=="--correct": R["correctness"]=correct(a,m,proj)
        elif a.editor:
            nt,nr=(10,30) if "big" in tpl else (40,100)
            for foc in ("focused","unfocused"):
                want=foc=="focused"
                for _ in range(8):
                    if focus_held(proj,want,time.time(),time.time()): break
                    if not want: subprocess.run(["open","-b",UNFOCUS])
                    time.sleep(1)
                if not want: nr=min(nr,60); nt=min(nt,25)
                time.sleep(.5)
                ok=[]; q={}
                for k,f,n in (("read_node",lambda i:a.read(m),nr),("set_node",lambda i:a.set(m,"G0/N5","position",[i+1,3]),nr),("scene_tree",lambda i:a.tree(m),nt)):
                    t0=time.time(); q[k]=bench(f,n); time.sleep(.15); ok.append(focus_held(proj,want,t0,time.time()))
                if isinstance(a,Zeeg):
                    t0=time.time(); ms=[]
                    for i in range(20):
                        time.sleep(.3+.15*random.random()); t=time.perf_counter(); a.read(m); ms.append((time.perf_counter()-t)*1e3)
                    q["read_after_pause"]=summ(ms)
                    q["edits_100_at_once_ms"]=[m.many([("godot_set_node_properties",{"node_path":"G0/N%d"%k,"properties":{"position":[k,20+j]}}) for k in range(99)]+[("godot_set_node_properties",{"node_path":"G0","properties":{"position":[j,j]}})]) for j in range(5)]
                    time.sleep(.15); ok.append(focus_held(proj,want,t0,time.time()))
                q["focus_ok"]=ok; R[foc]=q
        else:
            pp={"projectPath":proj}
            R["one_shot"]={"project_info":bench(lambda i:m.call("get_project_info",pp),10),
              "add_node":bench(lambda i:m.call("add_node",dict(pp,scenePath="main.tscn",parentNodePath="root",nodeType="Node2D",nodeName="A%d"%i)),10)}
        R["server_rss_mb"]=round(rss(m.p.pid)+sum(rss(p) for p in backend_pids(name)),1)
    except Exception as e: R["error"]=repr(e)
    finally:
        if m: m.close()
        if ed:
            ed.terminate()
            try: ed.wait(8)
            except subprocess.TimeoutExpired: ed.kill()
        if mode!="--smoke": json.dump(R,open(out,"w"),indent=1)
        print(json.dumps(R))

def correct(a,m,proj):
    f=proj+"/main.tscn"; res={}
    def block(n):
        g=re.search(r'\[node name="%s"[^\]]*\]\n((?:(?!\[).*\n?)*)'%n,open(f).read()); return g.group(1) if g else ""
    def case(k,n,prop,v,check):
        d=a.set(m,n,prop,v); claimed=not failed(d); s=a.save(m); saved=not failed(s); time.sleep(.3); real=check()
        res[k]={"claimed_ok":claimed,"save_ok":saved,"on_disk":real,"verdict":"correct" if claimed and real else "FALSE SUCCESS" if claimed else "honest error","reply":text(d)[:260]}
    case("set and save","G0/N7","position",[41,42],lambda:"Vector2(41, 42)" in block("N7"))
    case("wrong type","G0/N8","position","banana",lambda:"banana" in block("N8"))
    case("unknown property","G0/N9","no_such_property",5,lambda:"no_such_property" in block("N9"))
    case("unknown node","G0/Nope","position",[1,1],lambda:False)
    case("sub-resource property","Pic","texture:width",77,lambda:"width = 77" in open(f).read())
    return res
if __name__=="__main__": main()
