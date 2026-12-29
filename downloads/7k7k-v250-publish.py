"""Single action for a provisioned V2.5.0 installation. No install, enrollment or wallet writes."""
import fcntl, hashlib, http.client, json, os, pwd, re, resource, runpy, socket, ssl, stat
import subprocess, sys, zipfile
from pathlib import Path

APP=Path('/opt/7k7k-funds')
F=Path('/etc/7k7k-funds')
V=Path('/opt/7k7k-verify')
P=Path('/etc/7k7k-verify')
UNITS=Path('/etc/systemd/system')
DB=Path('/var/lib/k7-ledger/restricted-ledger/club.sqlite')
SOCK=Path('/run/k7-signer/wallet.sock')
VERIFIER='70878fb89900f251991b2c648b3ec196e719303c6e4e9ec37533a1113800739d'
SWITCH='647ca122ac3477c9f9d51d3c2c13362c83bbc555b9836e24240100a11b030988'
ENV={'PATH':'/usr/sbin:/usr/bin:/sbin:/bin','LANG':'C.UTF-8'}

class Stop(Exception):pass

def need(ok,message):
    if not ok:raise Stop(message)

def read(path,private=False):
    for p in (path,*path.parents):
        st=p.lstat()
        need(st.st_uid==0 and not stat.S_ISLNK(st.st_mode) and not st.st_mode&(0o077 if p==path and private else 0o022),
             '请核对本机文件权限和属主。')
    st=path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and 0<st.st_size<=8000000,'文件校验失败。')
    return path.read_bytes()

def installed():
    missing=[]
    for desc,files in [
        ('站点授权与公钥',[P/'grant.json',P/'issuer.spki']),
        ('已核验的接入配置',[F/'enrollment.json']),
        ('账本与签名服务的私有配置',[F/n for n in ('ledger.env','signer.env','outgoing-seed')])]:
        if not all(p.is_file() for p in files):missing.append(desc)
    need(not missing,'尚缺'+ '、'.join(missing)+'。没有切换首页或索取密钥。')
    archive=V/'manage.zip'
    need(hashlib.sha256(read(archive,True)).hexdigest()==VERIFIER,'核验器版本不匹配。')
    need(hashlib.sha256(read(APP/'baota/switch-home.py')).hexdigest()==SWITCH,'发布工具与原版不符。')
    with zipfile.ZipFile(archive) as z:
        need(read(V/'server.cjs')==z.read('server.cjs') and read(UNITS/'k7-verify.service')==z.read('k7-verify.service'),
             '核验器组件不匹配。')
    v=runpy.run_path(str(archive),run_name='v250_check')
    w=v['framework']()
    for name in ['k7-ledger.service','k7-signer.service']:
        need(read(UNITS/name)==read(APP/'baota'/name),'服务单元与原版不符。')
    need(read(v['DROP'])==b'[Service]\nEnvironment=NODE_EXTRA_CA_CERTS=/opt/7k7k-verify/loopback.pem\n',
         '本机核验连接尚未配置。')
    need(w['existing'](),'未配置收付款服务。')
    return v,w

def policy(v,w):
    check=w['helper']()
    d,_=w['read_profile'](check)
    ev={'issuer':read(P/'issuer.spki',True).decode('ascii').strip(),'grant':v['decode'](read(P/'grant.json',True))}
    need(v['encode'](ev)==read(P/'evidence.json',True),'授权与服务载入的资料不一致。')
    need(v['decode'](v['node']('validate',obj=ev))==d,'接入配置与有效授权不符。')
    # Check the two files against the verified profile without executing shell assignments.
    ld=read(F/'ledger.env',True)
    key=re.findall(rb'^K7_PI_KEY="([!-~]{8,8192})"$',ld,re.M)
    auth=re.findall(rb'^K7_AUTH_KEY="([0-9a-f]{64})"$',ld,re.M)
    need(len(key)==len(auth)==1,'缺少有效的账本服务凭据。')
    api=re.sub(rb'\\(["\\])',rb'\1',key[0]).decode('ascii')
    bearer=auth[0].decode('ascii')
    need(re.fullmatch(r'[!-~]{8,4096}',api) and api!=bearer and not re.fullmatch('[GS][A-Z2-7]{55}',api),
         '应用接口凭据类型不正确。')
    common=dict(d)
    fee=common.pop('K7_MAX_FEE_UNITS')
    for n in ['K7_STAKES','K7_APPROVED_REGIONS']:common[n]=v['encode'](common[n]).decode()
    common.update(K7_PI_KEY=api,K7_SIGNER_SOCKET=str(SOCK))
    need(ld==check['pack']({**common,'K7_AUTH_KEY':bearer}) and
         read(F/'signer.env',True)==check['pack']({**common,'K7_MAX_FEE_UNITS':fee,'K7_LEDGER_VIEW':str(DB)}),
         '钱包、档位、费用、服务凭据或收付配置与已核准配置不一致。')
    need(v['local']('/v1/check',bearer)=={'profile':d},'核验端未确认本次授权。')
    return d,api

def platform(api):
    # The sole remote platform query is read-only. An empty result alone does not prove mainnet permissions.
    c=http.client.HTTPSConnection('api.minepi.com',context=ssl.create_default_context(),timeout=7)
    try:
        c.request('GET','/v2/payments/incomplete_server_payments',headers={'Authorization':'Key '+api,'Accept':'application/json','Cache-Control':'no-store'})
        r=c.getresponse()
        need(r.status==200 and r.headers.get_content_type()=='application/json','Pi 平台未确认应用查询权限。')
        data=r.read(65537)
        need(len(data)<=65536 and json.loads(data).get('incomplete_server_payments')==[],
             '主网出款有待核对订单。不会自动重发或取消。')
    finally:c.close()

def reserve(d):
    user=pwd.getpwnam('k7sign').pw_uid
    for p in [SOCK.parent,SOCK]:
        s=p.lstat()
        need(s.st_uid==user and (stat.S_ISSOCK(s.st_mode) and stat.S_IMODE(s.st_mode)==0o660 if p==SOCK
             else stat.S_ISDIR(s.st_mode) and not s.st_mode&0o027),'签名器套接字尚未就绪。')
    c=http.client.HTTPConnection('localhost',timeout=8)
    try:
        c.sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        c.sock.settimeout(8);c.sock.connect(str(SOCK))
        # No id, destination, account, permit or transfer. The signer can only preflight this request.
        c.request('POST','/v1/payout',json.dumps({'preflight':True,'units':d['K7_DEPOSIT']*10000}),
                  {'Content-Type':'application/json'})
        r=c.getresponse()
        need(r.status==200 and json.loads(r.read(2048))=={'ready':True,'source':d['K7_OUTGOING']},
             '出款地址、主网备付、网络费或未结订单检查未通过。')
    finally:c.close()

def report():
    proc=subprocess.run([APP/'node',APP/'report.mjs',DB],cwd='/',env=ENV,user='k7ledger',group='k7ledger',
                        extra_groups=[],input=b'',capture_output=True,timeout=35,check=True)
    stats=json.loads(proc.stdout)
    need(stats['ledger']=='balanced' and stats['review']['withdrawals']['held']['count']==0
         and stats['review']['deposits']['outstanding']['count']==0 and stats['entryHoldsK']==0,
         '账本未平或有待处理资金。请先核对原单。')
    return stats

def switch(mode):
    result=subprocess.run(['/usr/bin/python3','-I',APP/'baota/switch-home.py',mode],
                          env=ENV,cwd='/',input=b'',capture_output=True)
    need(result.returncode==0,'站点检查或切换未成功，请核查当前首页及 Nginx 状态。请勿重置交易记录。')

def run(publish):
    v,w=installed()
    d,api=policy(v,w)
    switch('check')
    platform(api)
    stats=report()
    reserve(d)
    need(policy(v,w)==(d,api),'检查时授权或商户配置已变更。')
    print('已通过站点授权、平台只读查询、账本对账、签名器备付和路由检查。')
    print('账本记载已确认入款',stats['deposits'],'笔，出款',stats['withdrawals'],'笔。此次未发起任何交易。')
    if publish:
        switch('publish')
        print('已通过源站验证 https://7k7k.app/ 。本次检查不构成主网实际收付测试。')
    else:print('只读检查完成。未切换首页。')

if __name__=='__main__':
    try:
        os.umask(0o077)
        os.environ.clear()
        os.environ.update(ENV)
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        need(sys.platform=='linux' and os.geteuid()==0 and sys.version_info>=(3,9),'需要宝塔主机 Linux root 与 Python 3.9 或更新版本。')
        need(len(sys.argv)==2 and sys.argv[1] in ('check','publish'),'只支持 check 或 publish。')
        with os.fdopen(os.open('/run/k7-funds-install.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600),'r+b') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            run(sys.argv[1]=='publish')
    except Stop as exc:sys.exit(str(exc))
    except (Exception,KeyboardInterrupt):
        sys.exit('未确认发布成功。请检查授权、服务、主网连接与实际首页。不要发送任何密钥。')
