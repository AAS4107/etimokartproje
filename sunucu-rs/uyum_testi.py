import json,os,subprocess,time,urllib.request,urllib.error,sqlite3,sys
import tempfile
S=tempfile.mkdtemp(); db=S+'/uyum.db'
for f in (db,db+'-wal',db+'-shm'):
    if os.path.exists(f): os.remove(f)
env=dict(os.environ,ETIMOKART_DB=db,ETIMOKART_QUIET='1',ETIMOKART_AI='0')
def call(port,path,body=None,tok=None):
    h={'Content-Type':'application/json'}
    if tok: h['Authorization']='Bearer '+tok
    r=urllib.request.Request(f'http://127.0.0.1:{port}{path}',None if body is None else json.dumps(body).encode(),h)
    try: x=urllib.request.urlopen(r); return x.status,json.load(x)
    except urllib.error.HTTPError as e: return e.code,json.load(e)
def start(cmd,port,cwd):
    p=subprocess.Popen(cmd,cwd=cwd,env=dict(env,ETIMOKART_PORT=str(port)),stdout=subprocess.DEVNULL)
    for _ in range(100):
        try: call(port,'/api/health'); return p
        except OSError: time.sleep(.1)
    sys.exit('acilmadi')
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
py=start(['python3','-B','etimokart_server.py'],8083,root+'/server')
c,r=call(8083,'/api/register',{'username':'Ayşe Iğdır','password':'gizli-sifre-9'}); print('py kayit',c)
lb_py=call(8083,'/api/leaderboard')[1]
rs=start([root+'/sunucu-rs/target/release/etimokart-sunucu'],8084,S)
c,r=call(8084,'/api/login',{'username':'AYŞE IĞDIR','password':'gizli-sifre-9'}); print('rust giris (py hesabi)',c,r.get('error',''))
tok=r['token']
c,r=call(8084,'/api/register',{'username':'Mehmet','password':'baska-sifre-4'}); print('rust kayit',c,r.get('error',''))
print('py giris (rust hesabi)',call(8083,'/api/login',{'username':'mehmet','password':'baska-sifre-4'})[0])
print('py me, rust oturumu',call(8083,'/api/me',tok=tok)[0])
c,r=call(8084,'/api/game/start',{'level':'kolay'},tok); print('start',c,r['lives'],r['word'])
gid=r['game_id']; q=sqlite3.connect(db)
def hedef():
    cur=q.execute('select cur from games where id=?',(gid,)).fetchone()[0]; return cur
words=json.load(open(root+'/server/kelime_sonuc.json'))['kelimeler']
def bul(sh):
    for k in words:
        if k['c'][:len(sh)]==sh and k.get('dogrulandi'): return k['c'][-1]
time.sleep(1.3); w=r['word']
c,x=call(8084,'/api/game/guess',{'game_id':gid,'guess':'yanlışkelime'},tok); print('yanlis',c,x)
time.sleep(.5)
c,x=call(8084,'/api/game/guess',{'game_id':gid,'guess':bul(w['shown'])},tok); print('dogru',c,x['result'],x['score'],x['info'])
time.sleep(1.3)
c,x=call(8084,'/api/game/hint',{'game_id':gid},tok); print('ipucu',c,x)
time.sleep(.5)
c,x=call(8084,'/api/game/reveal',{'game_id':gid},tok); print('cevap',c,x['result'],x['score'],x['lives'])
c,x=call(8084,'/api/game/finish',{'game_id':gid},tok); print('bitir',c,x['summary'])
c,x=call(8083,'/api/me',tok=tok); print('py gorur',c,x['user']['total_score'],x['user']['gold'])
a=call(8083,'/api/leaderboard')[1]; b=call(8084,'/api/leaderboard')[1]
print('PY',str(a)[:400]); print('RS',str(b)[:400])
print('me py',sorted(call(8083,'/api/me',tok=tok)[1]['user'])); print('me rs',sorted(call(8084,'/api/me',tok=tok)[1]['user']))
py.terminate(); rs.terminate(); py.wait(); rs.wait()
os.remove(db)
rs=start([root+'/sunucu-rs/target/release/etimokart-sunucu'],8085,S)
c,r=call(8085,'/api/register',{'username':'Yeni','password':'sifre-deneme-1'}); assert c==200,r
c,x=call(8085,'/api/game/start',{'level':'zor'},r['token']); assert c==200,x
c,x=call(8085,'/api/game/finish',{'game_id':x['game_id']},r['token']); assert c==200,x
print('bos veritabani tamam'); rs.terminate()
