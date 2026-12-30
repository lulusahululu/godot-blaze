"""CPU use while commands arrive, while the editor stays warm, and after it got its own timing back.
Usage: warm_check.py TEMPLATE WORKDIR OUT.json   (same environment as bench.py)"""
import json,os,shutil,subprocess,sys,time
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import bench as b
tpl,work,out=sys.argv[1:4]; a=b.Ours(); proj=os.path.realpath(work)+"/warm"
if os.path.exists(proj): shutil.rmtree(proj)
shutil.copytree(tpl,proj); a.install(proj); b.add_focus_probe(proj)
subprocess.run([b.GODOT,"--headless","--path",proj,"--import"],env=b.ENV,capture_output=True)
ed=subprocess.Popen([b.GODOT,"--editor","--path",proj,"res://main.tscn"],env=b.ENV,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); m=b.Mcp(a.cmd(proj),proj); R={}
def cpu():
    v=0.0
    for x in subprocess.run(["ps","-o","cputime=","-p",str(ed.pid)],capture_output=True,text=True).stdout.strip().split(":"): v=v*60+float(x)
    return v
def use(f):
    t,c=time.time(),cpu(); f(); return round((cpu()-c)/(time.time()-t)*100,1)
def state(): return b.focus_log(proj)[-1]
try:
    while b.failed(a.tree(m)): time.sleep(.5)
    time.sleep(2)
    for _ in range(8):
        if not state()[1]: break
        subprocess.run(["open","-b",b.UNFOCUS]); time.sleep(1)
    def reads():
        end=time.time()+4
        while time.time()<end: a.read(m)
    R["cpu_pct_reads_back_to_back"]=use(reads); last=time.time(); time.sleep(1)
    R["sleep_usec_warm"]=state()[2]; R["cpu_pct_warm"]=use(lambda:time.sleep(8))
    time.sleep(max(0,last+31-time.time()))
    R["sleep_usec_after_31s"]=state()[2]; R["cpu_pct_after"]=use(lambda:time.sleep(8)); R["unfocused_all_along"]=b.focus_held(proj,False,last,time.time())
    t=time.perf_counter(); a.read(m); R["first_read_when_cold_ms"]=round((time.perf_counter()-t)*1e3,1)
finally:
    m.close(); ed.terminate(); ed.wait(10)
json.dump(R,open(out,"w"),indent=1); print(json.dumps(R))
