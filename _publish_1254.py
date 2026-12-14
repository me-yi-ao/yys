import hashlib, io, json, os, shutil, sys, base64
import urllib.request, urllib.error

REPO = r'D:\AndroidStudioProjects\github\yys'
OWNER, NAME = 'me-yi-ao', 'yys'
CODE, VER = 170, '1.2.54'
APK_SRC = r'D:\AndroidStudioProjects\haoyue\app\build\outputs\apk\debug\app-debug.apk'
TAG = 'v' + VER
LOG = '\n'.join([
    '1. 新增全域识别点击：识别到设置页自动点右上X关闭。',
    '2. 觉醒支持开关加成：开打前自动打开、结束自动关闭。',
    '3. 修复截图回调异常导致App闪退。',
])

TOKEN = os.environ.get('GH_TOKEN', '').strip()
if not TOKEN:
    sys.exit('缺少 GH_TOKEN')

API = f'https://api.github.com/repos/{OWNER}/{NAME}'


def req(method, url, data=None, headers=None, raw=False):
    h = {
        'Authorization': 'Bearer ' + TOKEN,
        'Accept': 'application/vnd.github+json',
        'X-GitHub-Api-Version': '2022-11-28',
        'User-Agent': 'haoyue-release',
    }
    if headers:
        h.update(headers)
    body = data
    if data is not None and not raw:
        body = json.dumps(data).encode('utf-8')
        h['Content-Type'] = 'application/json'
    r = urllib.request.Request(url, data=body, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=900) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


dst = os.path.join(REPO, 'haoyue.apk')
shutil.copy2(APK_SRC, dst)
raw = open(dst, 'rb').read()
md5 = hashlib.md5(raw).hexdigest()
sha256 = hashlib.sha256(raw).hexdigest()
print('apk size', os.path.getsize(dst), 'md5', md5, flush=True)
print('sha256', sha256, flush=True)

data = {
    'lastCode': CODE,
    'versionName': VER,
    'log': LOG,
    'apkUrl': f'https://gh-proxy.org/https://github.com/{OWNER}/{NAME}/releases/download/{TAG}/haoyue.apk',
    'apkUrlBak': f'https://github.com/{OWNER}/{NAME}/releases/download/{TAG}/haoyue.apk',
    'md5': md5.upper(),
}
with io.open(os.path.join(REPO, 'update.json'), 'w', encoding='utf-8', newline='\n') as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
    f.write('\n')
print(open(os.path.join(REPO, 'update.json'), encoding='utf-8').read(), flush=True)

st, body = req('GET', f'{API}/releases/tags/{TAG}')
if st == 200:
    rel = json.loads(body)
    print('release 已存在', rel['id'], flush=True)
else:
    st, body = req('POST', f'{API}/releases', {
        'tag_name': TAG,
        'name': TAG,
        'body': LOG,
        'draft': False,
        'prerelease': False,
    })
    print('create release', st, flush=True)
    if st not in (200, 201):
        print(body[:800], flush=True)
        sys.exit(1)
    rel = json.loads(body)

rid = rel['id']

st, body = req('GET', f'{API}/releases/{rid}/assets')
if st == 200:
    for a in json.loads(body):
        if a['name'] == 'haoyue.apk':
            req('DELETE', f'{API}/releases/assets/{a["id"]}')
            print('删除旧资产', a['id'], flush=True)
st, body = req(
    'POST',
    f'https://uploads.github.com/repos/{OWNER}/{NAME}/releases/{rid}/assets?name=haoyue.apk',
    data=raw,
    headers={'Content-Type': 'application/vnd.android.package-archive'},
    raw=True,
)
print('upload', st, flush=True)
if st not in (200, 201):
    print(body[:800], flush=True)
    sys.exit(1)
asset = json.loads(body)
print('asset', asset['browser_download_url'], flush=True)
print('uploaded size', asset['size'], 'digest', asset.get('digest'), flush=True)

st, body = req('GET', f'{API}/contents/update.json')
sha = json.loads(body)['sha'] if st == 200 else None
content = base64.b64encode(open(os.path.join(REPO, 'update.json'), 'rb').read()).decode()
payload = {'message': f'update.json: v{VER} ({CODE})', 'content': content, 'branch': 'main'}
if sha:
    payload['sha'] = sha
st, body = req('PUT', f'{API}/contents/update.json', payload)
print('update.json', st, flush=True)
if st not in (200, 201):
    print(body[:800], flush=True)
    sys.exit(1)

print('--- 线上一致性校验 ---', flush=True)
st, body = req('GET', f'https://gh-proxy.org/https://raw.githubusercontent.com/{OWNER}/{NAME}/main/update.json')
if st == 200:
    print('remote update.json ->', body.decode('utf-8')[:400], flush=True)
else:
    st, body = req('GET', f'{API}/contents/update.json')
    if st == 200:
        c = base64.b64decode(json.loads(body)['content']).decode('utf-8')
        print('remote update.json ->', c[:400], flush=True)
    else:
        print('回读 update.json 失败', st, flush=True)

st, body = req('GET', f'{API}/releases/{rid}/assets')
if st == 200:
    for a in json.loads(body):
        print('线上资产', a['name'], a['size'], a.get('digest'), flush=True)

print('DONE', TAG, rid, md5, sha256, flush=True)