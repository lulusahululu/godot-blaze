"""Burst-mode test in the real Godot editor. Usage: burst_bench.py GODOT PROJECT HOME OUT.json"""
import json,os,random,socket,subprocess,sys,time
godot,proj,home,out=sys.argv[1:5]
p=subprocess.Popen([godot,"--editor","--path",proj],env=dict(os.environ,HOME=home),stdout=open(proj+"/editor.log","w"),stderr=subprocess.STDOUT)
def cpu():
    t=subprocess.run(["ps","-o","cputime=","-p",str(p.pid)],capture_output=True,text=True).stdout.strip()
    v=0.0
    for x in t.replace("-",":").split(":"): v=v*60+float(x)
    return v
res=[]
try:
    for _ in range(200):
        try: s=socket.create_connection(("127.0.0.1",19750),1); break
        except OSError: time.sleep(.1)
    else: raise SystemExit("editor plugin never answered; see editor.log")
    s.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1); s.settimeout(5); f=s.makefile("rb")
    def ask(m):
        t=time.perf_counter(); s.sendall(m.encode()+b"\n"); l=f.readline().decode().strip().split("|")
        return (time.perf_counter()-t)*1e3,l[1]=="true",int(l[2]),int(l[3])
    def run(label,idle,burst,focus,n_b2b,n_sp,cpu_s):
        ask(f"MODE {idle} {burst}"); time.sleep(.5)
        foc=[]
        def many(n,gap):
            a=[]
            for _ in range(n):
                if gap: time.sleep(.3+.15*random.random())
                ms,fo,_,_=ask("x"*180); a.append(ms); foc.append(fo)
            a.sort(); return {"n":n,"p50":round(a[n//2],2),"p95":round(a[int(n*.95)],2),"max":round(a[-1],2)}
        b=many(n_b2b,0); sp=many(n_sp,1); time.sleep(.5)
        _,_,_,f0=ask("f"); c0=cpu(); t0=time.time(); time.sleep(cpu_s); c1=cpu(); dt=time.time()-t0; _,_,sl,f1=ask("f")
        r={"label":label,"want_focus":focus,"focus_ok":sum(x==focus for x in foc)/len(foc),"back_to_back":b,"after_pause":sp,"idle_cpu_pct":round((c1-c0)/dt*100,1),"idle_fps":round((f1-f0)/dt,1)}
        res.append(r); print(json.dumps(r),flush=True)
    time.sleep(4)
    run("focused default",0,0,True,150,12,3)
    subprocess.run(["open","-b","com.anthropic.claudefordesktop"]); time.sleep(1.5)
    run("unfocused default",0,0,False,60,30,6)
    run("unfocused + burst 0.5ms",0,500,False,300,30,6)
    run("unfocused, 10ms idle + burst 0.5ms",10000,500,False,300,30,6)
    run("unfocused, 20ms idle + burst 0.5ms",20000,500,False,300,30,6)
finally:
    json.dump(res,open(out,"w"),indent=1); p.terminate()
    try: p.wait(10)
    except subprocess.TimeoutExpired: p.kill()
