#!/usr/bin/python3
"""Offline, reversible setup update for the installed V2.5.0 Baota package."""
import base64, fcntl, hashlib, json, os, re, resource, runpy, stat, subprocess, sys, tempfile, time
from pathlib import Path
from urllib.parse import urlsplit

APP=Path('/opt/7k7k-funds')
ETC=Path('/etc/7k7k-funds')
WIZARD=APP/'baota/first-run.py'
ORIGINAL=APP/'baota/first-run.v250.py'
PROFILE=ETC/'enrollment.json'
LOCK=Path('/run/k7-funds-install.lock')
OLD='80d8d35d205df7b07823477dbc5c690b9d44b70db7bde0a8d845ce629696326b'
MANIFEST='5f9df76eee6513cd4d309210b6ec7dc63048938f6e624811f795230a8b9577f4'
NODE='33a44002e9325102d5c6b62ded489d780fa5de598991538bc3c83187718ce48f'
FILES=('ledger.env','signer.env','outgoing-seed')
FIELDS={'K7_'+n for n in ('APP OPERATOR AUTHORITY DECISION_KEY APPROVED_REGIONS MERCHANT OUTGOING '
        'STAKES STAKE DEPOSIT MAX_WITHDRAWAL FEE_BPS MAX_FEE_UNITS').split()}
COMMAND='/usr/bin/python3 -I /opt/7k7k-funds/baota/first-run.py'

class Stop(Exception):
    pass

def check(ok,reason):
    if not ok:
        raise Stop(reason)

def safe(path,private=False):
    for item in (path,*path.parents):
        s=item.lstat()
        mask=0o077 if private and item==path else 0o022
        check(s.st_uid==0 and not stat.S_ISLNK(s.st_mode) and not s.st_mode & mask,
              '请检查文件属主、权限及软链接 '+str(item))

def regular(path,private=False):
    safe(path,private)
    st=path.lstat()
    check(stat.S_ISREG(st.st_mode) and st.st_nlink==1,'请检查文件类型 '+str(path))
    return st

def digest(path):
    regular(path)
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):
            h.update(block)
    return h.hexdigest()

def package():
    check(WIZARD.is_file() and ETC.is_dir(),'没有找到 V2.5.0 安装目录。')
    safe(ETC,True)
    regular(WIZARD,True)
    mf=APP/'SHA256SUMS'
    check(digest(mf)==MANIFEST and digest(APP/'node')==NODE,'安装版本不匹配，未覆盖。')
    for line in mf.read_text().splitlines():
        h,n=line.split('  ',1)
        check(digest(APP/n)==h,'安装包内容不符 '+n)

def write_new(path,data):
    with path.open('xb') as f:
        os.fchmod(f.fileno(),0o600)
        f.write(data)
        f.flush()
        os.fsync(f.fileno())

def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def change(restore=False):
    current=digest(WIZARD)
    data=Path(__file__).read_bytes()
    if restore:
        check(Path(__file__).resolve()==WIZARD and digest(ORIGINAL)==OLD,'请从已安装的向导执行还原。')
        data=ORIGINAL.read_bytes()
    else:
        check(current in (OLD,hashlib.sha256(data).hexdigest()),'已有不同版本的向导，未覆盖。')
        if not os.path.lexists(ORIGINAL):
            check(current==OLD,'原版备份缺失，请核对安装。')
            with tempfile.TemporaryDirectory(dir=WIZARD.parent) as temp:
                backup=Path(temp)/'backup'
                write_new(backup,WIZARD.read_bytes())
                os.link(backup,ORIGINAL)
            sync(WIZARD.parent)
        regular(ORIGINAL,True)
        check(digest(ORIGINAL)==OLD,'原版备份校验失败，未覆盖。')
    if current!=hashlib.sha256(data).hexdigest():
        with tempfile.TemporaryDirectory(dir=WIZARD.parent) as temp:
            new=Path(temp)/'first-run.py'
            write_new(new,data)
            check(digest(WIZARD)==current,'向导已被其他进程更改，未覆盖。')
            os.replace(new,WIZARD)
            sync(WIZARD.parent)
    print('原版向导已还原。' if restore else 'V2.5.0 简化向导已就绪。未修改网站、账本、服务或密钥。')

def helper():
    regular(ORIGINAL,True)
    check(digest(ORIGINAL)==OLD,'原版备份校验失败。')
    return runpy.run_path(str(ORIGINAL),run_name='v250_offline')

def unique(pairs):
    obj={}
    for k,v in pairs:
        check(k not in obj,'接入文件存在重复字段。')
        obj[k]=v
    return obj

def validate(d,h):
    check(type(d)==dict and not (set(d)-FIELDS),'接入文件仅接受约定的非密字段。禁止放入密钥或其他字段。')
    missing=FIELDS-set(d)
    check(not missing,'请对接方一次补齐 '+', '.join(sorted(missing)))
    valid=h['identifier']
    check(valid(d['K7_APP']) and valid(d['K7_OPERATOR']),'应用或运营主体标识无效。')
    origin=d['K7_AUTHORITY']
    check(re.fullmatch(r'https://[A-Za-z0-9.-]+(?::[0-9]{1,5})?/?',origin),'需要核验服务 HTTPS 源站。')
    url=urlsplit(origin)
    check(url.hostname and url.port!=0 and '..' not in url.hostname and not url.hostname.startswith('.'),
          '核验服务源站或端口无效。')
    pub=base64.b64decode(d['K7_DECISION_KEY'],validate=True)
    check(len(pub)==44 and pub[:12]==bytes.fromhex('302a300506032b6570032100'),'核验公钥格式不正确。')
    regions=d['K7_APPROVED_REGIONS']
    check(type(regions)==dict and regions,'缺少实际许可地区。')
    for code,item in regions.items():
        check(re.fullmatch(r'[A-Z]{2}(-[0-9A-Z]{1,4})?',code) and type(item)==dict and
              set(item)=={'license','minAge','expires'} and valid(item['license']) and
              type(item['minAge'])==int and 18<=item['minAge']<=100 and
              type(item['expires'])==int and 0<item['expires']<=9007199254740991,
              '许可编号、最低年龄或 Unix 毫秒时间戳有误。')
    check(any(item['expires']>time.time()*1000 for item in regions.values()),'没有有效期内的许可。')
    for k in ('K7_MERCHANT','K7_OUTGOING'):
        h['wallet'](d[k],'G')
    check(d['K7_MERCHANT']!=d['K7_OUTGOING'],'应用收款和出款地址不能相同。')
    positive=lambda n:type(n)==int and 1<=n<=1000000
    tiers=d['K7_STAKES']
    fee=d['K7_FEE_BPS']
    cap=d['K7_MAX_FEE_UNITS']
    check(type(tiers)==list and 1<=len(tiers)<=8 and all(map(positive,tiers)) and len(tiers)==len(set(tiers)) and
          all(positive(d[k]) for k in ('K7_STAKE','K7_MAX_WITHDRAWAL','K7_DEPOSIT')) and
          d['K7_STAKE'] in tiers and d['K7_DEPOSIT']>=d['K7_STAKE'] and
          type(fee)==int and 0<=fee<=3333 and all(n*fee%2==0 for n in tiers) and
          type(cap)==int and 0<cap<=9007199254740991,'入场档位、费率或限额不符合账本规则。')
    return d

def read_profile(h):
    check(0<regular(PROFILE,True).st_size<=65536,'接入文件为空或过大。')
    raw=PROFILE.read_bytes()
    try:
        obj=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=unique)
        check(not re.search(r'(?<![A-Z2-7])S[A-Z2-7]{55}(?![A-Z2-7])',json.dumps(obj)),
              '接入文件疑似包含钱包私钥，拒绝导入。')
        return validate(obj,h),hashlib.sha256(raw).hexdigest()
    except (TypeError,ValueError,RecursionError,OverflowError):
        raise Stop('请对接方检查 JSON 类型、地址和验签公钥。') from None

def prepare(d,h):
    hidden=h['hidden']
    api=hidden('Pi 应用 API Key')
    auth=hidden('核验服务访问密钥')
    check(api!=auth and all(not re.fullmatch(r'[GS][A-Z2-7]{55}',s) for s in (api,auth)),
          '请核对服务凭据类型，未保存。')
    seed=h['wallet'](hidden('本机出款 S 密钥'),'S')
    h['matches_wallet'](seed,d['K7_OUTGOING'])
    common=dict(d)
    cap=common.pop('K7_MAX_FEE_UNITS')
    common['K7_PI_KEY']=api
    common['K7_SIGNER_SOCKET']='/run/k7-signer/wallet.sock'
    for k in ('K7_STAKES','K7_APPROVED_REGIONS'):
        common[k]=json.dumps(common[k],separators=(',',':'))
    pack=h['pack']
    return (pack({**common,'K7_AUTH_KEY':auth}),pack({**common,'K7_MAX_FEE_UNITS':cap,
            'K7_LEDGER_VIEW':'/var/lib/k7-ledger/restricted-ledger/club.sqlite'}),seed.encode('ascii'))

def existing():
    present=[n for n in FILES if os.path.lexists(ETC/n)]
    for name in present:
        check(regular(ETC/name,True).st_size>0,'已有配置为空，未写入。')
    check(len(present) in (0,3),'已有部分配置，已保留原文件，未启动。')
    return bool(present)

def save(content,fp):
    regular(PROFILE,True)
    check(not existing() and digest(PROFILE)==fp,'配置已变化，未写入。')
    with tempfile.TemporaryDirectory(dir=ETC,prefix='.import-') as temp:
        created=[]
        for name,data in zip(FILES,content):
            write_new(Path(temp)/name,data)
        try:
            for name in FILES:
                src,dst=Path(temp)/name,ETC/name
                os.link(src,dst)
                created.append((src,dst))
            sync(ETC)
        except BaseException:
            for src,dst in reversed(created):
                if dst.exists() and os.path.samestat(src.lstat(),dst.lstat()):
                    dst.unlink()
            raise
    sync(ETC)

def handle(action):
    if action=='restore':
        change(True)
        return
    if action=='apply':
        change()
    h=helper()
    if existing():
        if action=='start':
            h['start']()
        else:
            print('三份私有配置已存在，未读取内容，也未覆盖。')
            print('需要启动时执行',COMMAND,'start')
        return
    if not os.path.lexists(PROFILE):
        print('待接入。缺少核验与运营资料，未索取密钥、未启动收付、未切换首页。')
        print('请对接方通过可信私有渠道提供',PROFILE,'（root 所有，权限 0600）。')
        print('资料就位后执行',COMMAND,'configure')
        return
    d,fp=read_profile(h)
    print('仅通过格式检查。请独立确认以下接入资料和文件摘要。')
    print('核验源站',d['K7_AUTHORITY'],'应用',d['K7_APP'],'运营主体',d['K7_OPERATOR'])
    print('文件 SHA-256',fp)
    print('收款',d['K7_MERCHANT'],'出款',d['K7_OUTGOING'])
    print('档位',d['K7_STAKES'],'默认',d['K7_STAKE'],'充值',d['K7_DEPOSIT'],'提现上限',d['K7_MAX_WITHDRAWAL'],
          '费率基点',d['K7_FEE_BPS'],'网络费上限（最小单位）',d['K7_MAX_FEE_UNITS'])
    if action!='configure':
        print('确认来源无误后执行',COMMAND,'configure')
        return
    check(sys.stdin.isatty() and sys.stderr.isatty(),'请在受保护的交互式终端内配置。')
    print('必须使用 SSH 或证书有效的 HTTPS 终端。不要输入助记词。')
    check(input('已从可信渠道核对资料、摘要与实际授权，输入 YES 继续  ')=='YES','已取消，未保存。')
    content=prepare(d,h)
    check(input('确认在本机保存并启动检查，输入 SAVE 继续  ')=='SAVE','已取消，未保存。')
    validate(d,h)
    save(content,fp)
    print('已保存私有配置。')
    h['start']()

def main():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    check(os.geteuid()==0 and sys.version_info>=(3,9),'请使用 root 和 Python 3.9 或以上版本。')
    action=sys.argv[1] if len(sys.argv)==2 else 'status' if len(sys.argv)==1 else ''
    check(action in ('apply','status','restore','configure','start'),'支持 apply、status、restore、configure 或 start。')
    with os.fdopen(os.open(LOCK,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600),'r+b') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        package()
        handle(action)

if __name__=='__main__':
    try:
        main()
    except (Stop,RuntimeError) as exc:
        sys.exit(str(exc))
    except (EOFError,KeyboardInterrupt):
        sys.exit('已停止。')
    except subprocess.CalledProcessError:
        sys.exit('服务检查未通过。请核对本机配置，不要重复安装或清空账本。')
    except Exception:
        sys.exit('未完成。请检查安装版本、文件权限及安装锁。')
