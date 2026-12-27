#!/usr/bin/env python3
"""7k7k.app direct V2.4.0 home, preserving PHP files and user data."""
from pathlib import Path as P
import os, base64, fcntl, hashlib, http.client, signal, socket, ssl, subprocess, sys, tempfile, time
HOST='7k7k.app'
ORIGIN='https://7k7k.app'
PANEL=P('/www/server/panel/vhost')
CONF=PANEL/'nginx/extension/7k7k.app/7k7k-root-review.conf'
CERT=PANEL/'cert/7k7k.app/fullchain.pem'
NGINX=P('/www/server/nginx/sbin/nginx')
BACK=P('/opt/7k7k-home-v240')
LOCK=P('/run/7k7k-root-review.lock')
TLS_PORT=443
OLD='289be1c0fc3d93250e4a60af0cd8a196d7d25c188840e9c8b321f5ad165e6410'
INDEX='cdd7a925b1097a5525cacbcbe01e914a3252237281308b501e35b3b76f5f3c21'
EXPECTED='da68b294c1700f7be2f46a384a5d68eb09552ff1b8afacc4b146da3fe1db12df'
CONFIG='# 7K7K root lobby 2.4.0. Only the bare root and the retired review prefix.\nlocation = / {\n    default_type text/html;\n    charset utf-8;\n    add_header Cache-Control "no-store, max-age=0" always;\n    add_header X-Content-Type-Options nosniff always;\n    add_header Referrer-Policy no-referrer always;\n    add_header Strict-Transport-Security "max-age=31536000" always;\n    add_header Content-Security-Policy "default-src \'none\'; script-src \'self\' https://static.cloudflareinsights.com/beacon.min.js https://static.cloudflareinsights.com/beacon.min.js/ https://sdk.minepi.com; style-src \'self\' \'unsafe-inline\'; img-src \'self\' data:; font-src \'self\'; frame-src \'self\' https://*.minepi.com; connect-src \'self\' https://cloudflareinsights.com/cdn-cgi/rum https://cloudflareinsights.com/cdn-cgi/rum/ https://*.minepi.com wss://*.minepi.com https://socialchain.app/v2/me https://socialchain.app/v2/payments/incomplete https://socialchain.app/v2/payments/user_to_app wss://7k7k.app; frame-ancestors \'self\' https://app-cdn.minepi.com https://sandbox.minepi.com; object-src \'none\'; base-uri \'self\'; form-action \'none\'" always;\n    if ($arg_k7 = review) { return 302 https://7k7k.app/; }\n    if ($request_method !~ ^(GET|HEAD)$) { return 405; }\n    return 200 "<!doctype html>\\n<html lang=\\"zh-CN\\">\\n<head>\\n<meta charset=\\"utf-8\\">\\n<meta name=\\"viewport\\" content=\\"width=device-width, initial-scale=1, viewport-fit=cover\\">\\n<meta name=\\"club-version\\" content=\\"2.4.0\\">\\n<meta name=\\"color-scheme\\" content=\\"dark\\">\\n<meta name=\\"theme-color\\" content=\\"#071513\\">\\n<meta name=\\"referrer\\" content=\\"no-referrer\\">\\n<meta http-equiv=\\"Content-Security-Policy\\" content=\\"default-src \'none\'; script-src \'self\' https://static.cloudflareinsights.com/beacon.min.js https://static.cloudflareinsights.com/beacon.min.js/ https://sdk.minepi.com; style-src \'self\' \'unsafe-inline\'; img-src \'self\' data:; font-src \'self\'; frame-src \'self\' https://*.minepi.com; connect-src \'self\' https://cloudflareinsights.com/cdn-cgi/rum https://cloudflareinsights.com/cdn-cgi/rum/ https://*.minepi.com wss://*.minepi.com https://socialchain.app/v2/me https://socialchain.app/v2/payments/incomplete https://socialchain.app/v2/payments/user_to_app; object-src \'none\'; base-uri \'self\'; form-action \'none\'\\">\\n<base href=\\"/club-ws/\\">\\n<title>7K7K · 全球先锋棋牌大厅</title>\\n<link rel=\\"icon\\" href=\\"mark.svg\\">\\n<link rel=\\"stylesheet\\" href=\\"design.css?v=240\\">\\n</head>\\n<body>\\n<div id=\\"shell\\">\\n<header id=\\"top\\"></header>\\n<main id=\\"lobby\\"></main>\\n<footer id=\\"foot\\"></footer>\\n<nav id=\\"bottom\\"></nav>\\n</div>\\n<dialog id=\\"box\\" aria-labelledby=\\"heading\\"></dialog>\\n<div id=\\"play\\" hidden></div>\\n<div id=\\"toast\\" role=\\"status\\" hidden></div>\\n<noscript>请在支持 JavaScript 的浏览器中打开游戏。 Open this game in a browser with JavaScript enabled.</noscript>\\n<script defer src=\\"lobby.js?v=240\\"></script>\\n<!--credits-->\\n</body>\\n</html>\\n";\n}\nlocation ^~ /_7k/ {\n    return 404;\n}\n'.encode()
ASSETS={'lobby.js?v=240':'786b086685104922ee602c5d2c0dae737644ccb1128c31f9b97a778d02be6ed7',
        'design.css?v=240':'a8f3e4e55f0f4361aa21d1bc808e6b02674f200a8e2ac542eb6a514a86ae9bde'}
def sha(b):return hashlib.sha256(b).hexdigest()
def check(ok,msg):
    if not ok: raise RuntimeError(msg)
def secure(path):
    for el in (path,)+tuple(path.parents):
        st=el.lstat()
        check(st.st_uid==0 and not (st.st_mode & 0o022) and not el.is_symlink(),'请检查属主、权限及软链接 '+str(el))
def nginx(*flags):
    p=subprocess.run([str(NGINX),*flags],env={'PATH':'/usr/sbin:/usr/bin:/sbin:/bin','LANG':'C'},
        stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=20)
    check(p.returncode==0,'Nginx '+str(flags)+' 失败 '+p.stderr.decode(errors='replace')[-420:])
def reload():
    nginx('-t')
    nginx('-s','reload')
def connection():
    ctx=ssl.create_default_context(cafile=str(CERT))
    ctx.verify_flags |= getattr(ssl,'VERIFY_X509_PARTIAL_CHAIN',0x80000)
    raw=socket.create_connection(('127.0.0.1',TLS_PORT),timeout=6)
    c=http.client.HTTPConnection(HOST,timeout=6)
    try:
        c.sock=ctx.wrap_socket(raw,server_hostname=HOST)
        leaf=CERT.read_text().split('-----END CERTIFICATE-----',1)[0]+'-----END CERTIFICATE-----'
        check(c.sock.getpeercert(binary_form=True)==ssl.PEM_cert_to_DER_cert(leaf.strip()),'本机 TLS 证书与站点配置不符')
        return c
    except BaseException:
        raw.close()
        c.close()
        raise
def request(path,extra=None):
    c=connection()
    try:
        h={'Host':HOST,'User-Agent':'7K7K-Origin-Check/1','Accept-Encoding':'identity','Connection':'close'}
        if extra:h.update(extra)
        c.request('GET',path,headers=h)
        r=c.getresponse()
        return r.status,r.headers,r.read(1048576) if r.status!=101 else b''
    finally:c.close()
def static(path,digest):
    status,headers,content=request(path)
    check(status==200 and sha(content)==digest,'版本或文件不符 '+path+' HTTP '+str(status))
    return headers
def upstream():
    static('/club-ws/',INDEX)
    for path,digest in ASSETS.items():static('/club-ws/'+path,digest)
    key=base64.b64encode(os.urandom(16)).decode()
    accept=base64.b64encode(hashlib.sha1((key+'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode()
    code,h,_=request('/club-ws/ws',{'Origin':ORIGIN,'Connection':'Upgrade','Upgrade':'websocket',
        'Sec-WebSocket-Version':'13','Sec-WebSocket-Key':key})
    check(code==101 and h.get('Sec-WebSocket-Accept')==accept,'大厅 WebSocket 握手未通过')
def is_home():
    h=static('/',EXPECTED)
    check('text/html' in h.get('Content-Type','') and 'no-store' in h.get('Cache-Control',''),'首页类型或缓存设置异常')
    check('https://app-cdn.minepi.com' in h.get('Content-Security-Policy',''),'Pi 嵌入设置异常')
    status,headers,_=request('/?k7=review')
    check(status==302 and headers.get('Location')==ORIGIN+'/','旧验收地址未回到根域名')
    check(request('/_7k/ui.js')[0]==404,'验收路由尚未撤下')
def is_original():
    code,h,b=request('/')
    check(code==200 and b'<title>' in b.lower() and b'portal-base' not in b and b'<base href="/club-ws/">' not in b,'没有识别到原来的首页')
    code,h,b=request('/?k7=review')
    check(code==200 and b'name="portal-base" content="/_7k/"' in b,'未识别到原验收页')
def wait_for(probe):
    for attempt in range(10):
        try:return probe()
        except (RuntimeError,http.client.HTTPException,OSError):
            if attempt==9:raise
            time.sleep(0.5)
def atomic(path,content,mode,previous=None):
    fd,tmp=tempfile.mkstemp(dir=str(path.parent),prefix='.7k7k-')
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(content)
            os.fchmod(f.fileno(),mode)
            f.flush()
            os.fsync(f.fileno())
        if previous is not None:
            check(not path.is_symlink() and path.read_bytes()==previous,'配置已变化，未覆盖')
            os.replace(tmp,str(path))
        else:os.link(tmp,str(path))
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def save(path,data):
    if path.exists() or path.is_symlink():
        secure(path)
        check(path.is_file() and path.read_bytes()==data,'备份存在差异，未覆盖 '+str(path))
    else:atomic(path,data,0o600)
def apply(action):
    secure(CONF)
    check(CONF.is_file() and CONF.stat().st_nlink==1,'站点扩展不是独立配置文件')
    before=CONF.read_bytes()
    check(sha(before)==OLD or before==CONFIG,'当前扩展不是预期的验收版，未覆盖')
    nginx('-t')
    if action=='rollback' and sha(before)==OLD:
        is_original()
        print('已经是原首页，无需恢复。')
        return
    if action!='rollback':
        upstream()
        if before==CONFIG:
            is_home()
            print('已是新首页，复核通过。https://7k7k.app/')
            return
        is_original()
        secure(BACK.parent)
        BACK.mkdir(mode=0o700,exist_ok=True)
        secure(BACK)
        check(not BACK.stat().st_mode&0o077,'备份目录权限必须为 0700')
        save(BACK/'previous.conf',before)
        save(BACK/'manage.py',P(__file__).read_bytes())
        after=CONFIG
        probe=is_home
    else:
        secure(BACK/'previous.conf')
        after=(BACK/'previous.conf').read_bytes()
        check(sha(after)==OLD,'备份校验失败，未覆盖')
        probe=is_original
    mode=CONF.stat().st_mode&0o777
    print('正在切换首页，旧程序、数据库和钱包设置保持原状。',flush=True)
    try:
        atomic(CONF,after,mode,before)
        reload()
        wait_for(probe)
        if action!='rollback':upstream()
    except BaseException:
        for sig in (signal.SIGHUP,signal.SIGTERM,signal.SIGINT):signal.signal(sig,signal.SIG_IGN)
        if not CONF.is_symlink() and CONF.read_bytes()==after:
            atomic(CONF,before,mode,after)
            reload()
            wait_for(is_home if before==CONFIG else is_original)
            print('检查未通过，已恢复切换前的配置。',file=sys.stderr)
        raise
    if action=='rollback':
        print('已还原原首页和验收入口。')
        return
    print('首页切换成功，访问 https://7k7k.app/ 直接显示五款游戏大厅。')
    print('首页、旧验收链接跳转、静态资源及 WebSocket 握手均已通过源站复核。')
    print('还原原首页  python3 -I /opt/7k7k-home-v240/manage.py rollback')
def interrupt(*args):raise RuntimeError('切换被中断')
def main():
    os.umask(0o077)
    check(sys.argv[1:] in ([],['rollback'],['verify']),'支持无参数安装、rollback、verify')
    if sys.argv[1:]==['verify']:
        check(sha(CONFIG)=='6937c8cbda596530b8a4afcdd5026b728ff7f9dd664d85f6929da6d5bd02e669','配置校验失败')
        print('安装程序校验通过，未修改系统。')
        return
    check(os.geteuid()==0 and sys.platform=='linux' and sys.version_info>=(3,7),'需要 Linux 宝塔 root 终端和 Python 3.7+')
    check(NGINX.is_file() and CONF.is_file() and CERT.is_file(),'未识别到上一版的宝塔站点配置')
    with open(str(LOCK),'a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for sig in (signal.SIGHUP,signal.SIGTERM,signal.SIGINT):signal.signal(sig,interrupt)
        apply('rollback' if len(sys.argv)>1 else 'install')
if __name__=='__main__':
    try:main()
    except Exception as error:
        print('未完成。'+str(error),file=sys.stderr)
        sys.exit(1)
