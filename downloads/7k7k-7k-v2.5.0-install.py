"""7k7k.app V2.5.0 first installation. No network downloads or wallet operations in this helper."""
import base64, binascii, fcntl, getpass, hashlib, json, os, re, resource, shutil, stat, subprocess, sys, tempfile, time, warnings, zipfile
from pathlib import Path
from urllib.parse import urlsplit

APP = Path('/opt/7k7k-funds')
ETC = Path('/etc/7k7k-funds')
ZIP_SHA = 'e1304971f56696abc5a9378f7599c479fa84682408998a5b66a60321fbb1fa26'
NODE_SHA = '33a44002e9325102d5c6b62ded489d780fa5de598991538bc3c83187718ce48f'
NODE = Path('/opt/7k7k-club-ws/node')
SELF = APP/'baota/first-run.py'
FILES = ['ledger.env','signer.env','outgoing-seed']
ENV = {'PATH':'/usr/sbin:/usr/bin:/sbin:/bin','LANG':'C.UTF-8'}
PYTHON = '/usr/bin/python3'

def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):
            h.update(block)
    return h.hexdigest()

def run(*argv):
    subprocess.run(argv,env=ENV,check=True,timeout=120)

def secure(p,private=False):
    for item in [p,*p.parents]:
        st=item.lstat()
        require(not item.is_symlink() and st.st_uid==0 and not st.st_mode & (0o077 if private and item==p else 0o022),
                '请检查权限或软链接 '+str(item))

def preflight():
    require(sys.version_info>=(3,9),'需要 Python 3.9 或更高')
    require(Path('/run/systemd/system').is_dir(),'请在宝塔宿主机的系统终端执行')
    for tool in ('systemctl','systemd-sysusers','systemd-analyze','getent'):
        require(shutil.which(tool,path=ENV['PATH']), '缺少 '+tool)
    version=subprocess.check_output(['systemctl','--version'],env=ENV,text=True).split()[1].split('.')[0]
    require(int(version)>=247, '需要支持 LoadCredential 的 systemd 247 或更高版本')
    secure(NODE)
    require(digest(NODE)==NODE_SHA,'现网私有 Node 版本不符，已停止')
    require(shutil.disk_usage('/opt').free>200*1024*1024,'请腾出至少 200 MB 空间')
    require(not os.path.lexists(APP),'已有安装，请按说明使用现有 first-run.py，勿重复覆盖')

def create(path,data,mode=0o600):
    with path.open('xb') as stream:
        os.fchmod(stream.fileno(),mode)
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())

def unpack(archive,tmp):
    require(digest(archive)==ZIP_SHA,'部署包 SHA-256 不符，已停止')
    with zipfile.ZipFile(archive) as z:
        names=z.namelist()
        require(len(names)==len(set(names))==45 and all(n.startswith('7k7k-funds/') and '..' not in n for n in names),
                '安装清单不符')
        z.extractall(tmp)
    return Path(tmp)/'7k7k-funds'

def install(archive):
    preflight()
    with tempfile.TemporaryDirectory(dir='/opt',prefix='.k7-stage-') as tmp:
        app=unpack(archive,tmp)
        # Run a service-file syntax check before creating any permanent files.
        unitfiles=[]
        for unit in ('k7-ledger.service','k7-signer.service'):
            f=Path(tmp)/unit
            f.write_text((app/'baota'/unit).read_text().replace(str(APP/'node'),str(NODE)))
            unitfiles.append(f)
        run('systemd-analyze','verify',*unitfiles)
        run(PYTHON,'-I',app/'baota/stage.py','setup')
    secure(APP/'baota')
    create(SELF,Path(__file__).read_bytes(),0o600)
    print('已安装 V2.5.0。本机配置向导可用。现有网站未切换。')
    print('继续配置命令  /usr/bin/python3 -I '+str(SELF)+' configure')

def ask(label):
    text=input(label+'  ').strip()
    require(text and len(text)<=8192 and text.isprintable(),'内容为空、过长或含控制字符，未保存')
    return text

def hidden(label):
    with warnings.catch_warnings():
        warnings.simplefilter('error',getpass.GetPassWarning)
        v=getpass.getpass(label+'（不回显）  ')
    require(re.fullmatch(r'[!-~]{8,4096}',v),'凭据为空或含空格、控制字符，未保存')
    return v

def identifier(value):
    return isinstance(value,str) and re.fullmatch(r'[A-Za-z0-9_.:-]{1,150}',value)

def wallet(text,prefix):
    require(re.fullmatch(prefix+r'[A-Z2-7]{55}',text),'钱包字段格式错误，未保存')
    raw=base64.b32decode(text)
    require(raw[0]=={'G':48,'S':144}[prefix] and binascii.crc_hqx(raw[:-2],0).to_bytes(2,'little')==raw[-2:],
            '钱包字段校验失败，未保存')
    return text

def matches_wallet(value,source):
    # Only compare the public key locally with Node's standard Ed25519 support.
    # The ephemeral PKCS#8 encoding is fed over stdin, never argv or environment.
    key=bytes.fromhex('302e020100300506032b657004220420')+base64.b32decode(value)[1:33]
    js="""const c=require('node:crypto'),b=require('node:fs').readFileSync(0);
    const k=c.createPrivateKey({key:b,format:'der',type:'pkcs8'});b.fill(0);
    process.stdout.write(c.createPublicKey(k).export({format:'der',type:'spki'}).subarray(-32))"""
    binary=APP/'node'
    secure(binary)
    require(digest(binary)==NODE_SHA,'签名运行环境版本不符')
    result=subprocess.run([binary,'-e',js],input=key,env=ENV,timeout=10,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    require(result.returncode==0 and result.stdout==base64.b32decode(source)[1:33],
            '出款 G 地址与 S 密钥不匹配，未保存')

def number(label,low=1,high=1000000):
    s=ask(label)
    require(re.fullmatch('[0-9]{1,16}',s) and low<=int(s)<=high,'数值超出限定范围，未保存')
    return int(s)

def pack(values):
    lines=[]
    for k,v in values.items():
        literal=str(v)
        require(literal.isprintable() and literal,'配置值不合法')
        literal=literal.replace('\\','\\\\').replace('"','\\"')
        lines.append(k+'="'+literal+'"')
    return ('\n'.join(lines)+'\n').encode()

def config():
    print('按核验机构提供的真实资料填写。Ctrl+C 可在保存前退出。')
    app,op=ask('应用标识 K7_APP'),ask('运营主体标识 K7_OPERATOR')
    require(identifier(app) and identifier(op),'应用或运营标识不合法')
    origin=ask('独立核验服务源站 K7_AUTHORITY（https 开头）')
    url=urlsplit(origin)
    require(url.scheme=='https' and url.port!=0 and url.hostname and url.path in ('','/') and not (url.username or url.password or url.query or url.fragment),
            '核验服务须提供 HTTPS 源站地址')
    pub=ask('核验机构 Ed25519 签名公钥 K7_DECISION_KEY（SPKI DER 的 Base64）')
    der=base64.b64decode(pub,validate=True)
    require(len(der)==44 and der.startswith(bytes.fromhex('302a300506032b6570032100')),'核验公钥格式不符')
    regions=json.loads(ask('获准地区 JSON K7_APPROVED_REGIONS（原始 JSON，无外层引号）'))
    require(type(regions)==dict and regions,'需要获准地区资料')
    current=False
    for area,item in regions.items():
        require(re.fullmatch(r'[A-Z]{2}(-[0-9A-Z]{1,4})?',area) and type(item)==dict and
                identifier(item.get('license')) and type(item.get('minAge'))==int and 18<=item['minAge']<=100 and
                type(item.get('expires'))==int and 0<item['expires']<=9007199254740991,
                '请核对地区、license、minAge 及 expires 毫秒时间戳')
        current |= item['expires']>time.time()*1000
    require(current,'没有有效地区，未保存')
    merchant=wallet(ask('应用收款 G 地址 K7_MERCHANT'),'G')
    source=wallet(ask('应用出款 G 地址 K7_OUTGOING'),'G')
    require(source!=merchant,'此版本要求收款与出款地址不同')
    tiers=[int(x.strip()) for x in ask('入场档位，整数 7K，用英文逗号分隔').split(',')]
    require(len(set(tiers))==len(tiers) and 1<=len(tiers)<=8 and all(0<t<=1000000 for t in tiers),'档位无效')
    stake=number('默认入场档 7K')
    require(stake in tiers,'默认档不在列表')
    deposit=number('充值面额 7K，1000 个 7K 记作 1 Pi',stake)
    limit=number('单笔提现上限 7K')
    fee=number('结算费基点，100 表示 1%，0 表示零费率',0,3333)
    require(all(n*fee%2==0 for n in tiers),'当前费率无法精确平分，未保存')
    cap=number('每笔出款网络费上限，单位为 0.0000001 Pi',1,9007199254740991)
    print('请核实 收款',merchant,'出款',source,'档位',tiers,'费率',fee,'基点')
    print('此处只输入专用应用凭据。绝对不要输入钱包助记词。')
    api=hidden('Pi Platform API Key')
    auth=hidden('独立核验服务访问密钥 K7_AUTH_KEY')
    require(not any(re.fullmatch('[GS][A-Z2-7]{55}',v) for v in (api,auth)),'请勿在服务密钥栏输入钱包信息，未保存')
    require(api!=auth,'两种服务密钥应不同')
    seed=wallet(hidden('应用出款 G 地址对应的 S 密钥'),'S')
    require(seed not in (api,auth),'凭据类型不符')
    matches_wallet(seed,source)
    common=dict(K7_APP=app,K7_OPERATOR=op,K7_AUTHORITY=origin,K7_DECISION_KEY=pub,
        K7_APPROVED_REGIONS=json.dumps(regions,separators=(',',':')),K7_MERCHANT=merchant,K7_OUTGOING=source,
        K7_STAKE=stake,K7_STAKES=json.dumps(tiers),K7_DEPOSIT=deposit,K7_MAX_WITHDRAWAL=limit,
        K7_FEE_BPS=fee,K7_PI_KEY=api,K7_SIGNER_SOCKET='/run/k7-signer/wallet.sock')
    return [pack({**common,'K7_AUTH_KEY':auth}),pack({**common,'K7_MAX_FEE_UNITS':cap,
        'K7_LEDGER_VIEW':'/var/lib/k7-ledger/restricted-ledger/club.sqlite'}),seed.encode('ascii')]

def configure():
    require(sys.stdin.isatty() and sys.stderr.isatty(),'请在加密连接的交互式终端内配置')
    secure(ETC,True)
    require(not any(os.path.lexists(ETC/name) for name in FILES),'已有配置，未写入。核对原配置后可使用 start')
    values=config()
    require(ask('确认只在本机保存并启动检查，输入 SAVE')=='SAVE','未保存')
    with tempfile.TemporaryDirectory(dir=ETC,prefix='.local-') as tmp:
        for name,data in zip(FILES,values):
            create(Path(tmp)/name,data)
        for name in FILES:
            os.link(Path(tmp)/name,ETC/name)
    print('私有配置已写入。未发送支付。')

def start():
    run(PYTHON,'-I',APP/'baota/stage.py','start')
    for service in ('k7-ledger.service','k7-signer.service'):
        run('systemctl','is-active','--quiet',service)
    run(PYTHON,'-I',APP/'baota/switch-home.py','check')
    print('本机服务及路由检查通过，未切换首页，未验证主网收付。')
    print('核验服务与主网钱包联调通过后，可用 switch-home.py publish 切换。')
    if sys.stdin.isatty() and input('仅当准入、收款和出款已独立联调通过，输入 PUBLISH 切换根首页。否则回车保留现网  ')=='PUBLISH':
        run(PYTHON,'-I',APP/'baota/switch-home.py','publish')

def main():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    require(os.geteuid()==0,'需要在宝塔 root 终端运行')
    require(len(sys.argv)==2 and sys.argv[1] in ('install','configure','start'),'请选择 install、configure 或 start')
    with os.fdopen(os.open('/run/k7-funds-install.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600),'r+b') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if sys.argv[1]=='install':
            install(Path.cwd()/'club.zip')
            if not sys.stdin.isatty() or input('仅在加密终端且已备齐真实核验和收付配置时输入 YES 继续，否则回车结束  ')!='YES':
                return
        if sys.argv[1]!='start':
            configure()
        start()

if __name__=='__main__':
    try:
        main()
    except RuntimeError as exc:
        sys.exit(str(exc))
    except (EOFError,KeyboardInterrupt):
        sys.exit('已停止。未切换首页。')
    except subprocess.CalledProcessError:
        sys.exit('安装或本机检查未通过，未自动发布。请核对上方错误。')
    except Exception:
        sys.exit('检查输入格式、主机环境和文件权限。未切换首页。')
