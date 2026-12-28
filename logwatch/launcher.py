"""Starts the newest installed version of the application and returns to the previous one if an update does not start.

This file is part of the image and only changes with a Build. Contract with the application:
- it touches /tmp/alive every few seconds and creates /tmp/ready once it works (MQTT connected, if used),
- it exits with code RESTART after app/updater.py has written a new version to DATA/update/state.json.

The image of the Home Assistant app has no application built in: the first start installs the latest release.
"""
import hashlib, io, json, os, re, shutil, signal, sqlite3, subprocess, sys, time, urllib.error, urllib.request, zipfile

IMAGE = 1               # raise when the Dockerfile or this file changes in a way the application depends on
RESTART = 75
BUILTIN = os.environ.get('LOGWATCH_BUILTIN', '/app'); DATA = os.environ.get('LOGWATCH_DATA', '/data'); TMP = os.environ.get('LOGWATCH_TMP', '/tmp')
TRIAL_S = int(os.environ.get('LOGWATCH_TRIAL_S', 60))
UPDATE = DATA + '/update'; STATE = UPDATE + '/state.json'
REPO = os.environ.get('UPDATE_REPO', 'autopower/HomeLogWatch'); API = os.environ.get('UPDATE_API', 'https://api.github.com')
DB = DATA + '/logwatch.db'; SNAPSHOT = DATA + '/logwatch.snapshot.db'

def log(*a): print(time.strftime('%d.%m. %H:%M:%S'), *a, flush=True)
def number(v): return tuple(int(x) for x in v.split('.'))
def version(folder):
    try:
        with open(folder + '/VERSION') as f: v = f.read().strip()
        number(v); return v if os.path.exists(folder + '/main.py') else None
    except (OSError, ValueError): return None
def load():
    try:
        with open(STATE) as f: s = json.load(f)
        return s if isinstance(s, dict) else {}
    except (OSError, ValueError): return {}
def save(s):
    os.makedirs(UPDATE, exist_ok=True)
    with open(STATE + '.tmp', 'w') as f: json.dump(s, f); f.flush(); os.fsync(f.fileno())
    os.replace(STATE + '.tmp', STATE)

def token():
    """From mqtt.env, or from the configuration of the Home Assistant app."""
    try:
        with open(DATA + '/options.json') as f: return os.environ.get('GITHUB_TOKEN') or str(json.load(f).get('github_token') or '').strip()
    except (OSError, ValueError, AttributeError): return os.environ.get('GITHUB_TOKEN', '')

def first(token):
    """Installs the latest release, the way app/updater.py installs the next ones. -> its version"""
    def get(url, accept):
        q = urllib.request.Request(url, headers={'Accept': accept, 'User-Agent': 'logwatch', 'X-GitHub-Api-Version': '2022-11-28'})
        q.add_unredirected_header('Authorization', 'Bearer ' + token)      # downloads redirect to another server, which must not get the token
        with urllib.request.urlopen(q, timeout=30) as a: return a.read(20 << 20)
    try: d = json.loads(get('%s/repos/%s/releases/latest' % (API, REPO), 'application/vnd.github+json'))
    except urllib.error.HTTPError as x: raise ValueError('GitHub answered %d, the token is wrong, expired or has no access to the repository' % x.code)
    a, m = next(((a, m) for a in d['assets'] if (m := re.fullmatch(r'logwatch-(\d+\.\d+\.\d+)-image(\d+)\.zip', a['name']))), (None, None))
    if not a: raise ValueError('release %s has no package' % d['tag_name'])
    if int(m[2]) > IMAGE: raise ValueError('version %s needs a newer image, update the app in Home Assistant or build the container again' % m[1])
    b = get(a['url'], 'application/octet-stream')
    if a.get('digest') != 'sha256:' + hashlib.sha256(b).hexdigest(): raise ValueError('the downloaded package is damaged')
    tmp, target = UPDATE + '/new', UPDATE + '/' + m[1]
    shutil.rmtree(tmp, ignore_errors=True); shutil.rmtree(target, ignore_errors=True); os.makedirs(tmp)
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        for i in z.infolist():
            if not re.fullmatch(r'\w[\w.-]*', i.filename): raise ValueError('unexpected file in the package: %r' % i.filename)
            with open(tmp + '/' + i.filename, 'wb') as f: f.write(z.read(i))
    os.rename(tmp, target)
    if version(target) != m[1]: raise ValueError('the package holds another version')
    save({'current': m[1]}); return m[1]

def snapshot():
    """A copy of the database that is whole even while the application writes. Home Assistant asks for it before a backup and leaves the live file out."""
    if not os.path.exists(DB): return
    a = sqlite3.connect('file:%s?mode=ro' % DB, uri=True); b = sqlite3.connect(SNAPSHOT + '.tmp')
    try: a.backup(b)
    finally: a.close(); b.close()
    os.replace(SNAPSHOT + '.tmp', SNAPSHOT)

def choose(s):
    """-> (folder, version, is it on trial). A newer version in the image wins over an installed update."""
    base = version(BUILTIN); v = s.get('current')
    if v and version(UPDATE + '/' + v) == v and (not base or number(v) > number(base)): return UPDATE + '/' + v, v, bool(s.get('trial'))
    return BUILTIN, base, False

def back(s, v, reason):
    log('Version %s did not start (%s), returning to the previous one' % (v, reason))
    b = s.get('backup')
    if b and os.path.exists(b):
        for x in ('-journal', '-wal', '-shm'):
            if os.path.exists(DATA + '/logwatch.db' + x): os.remove(DATA + '/logwatch.db' + x)
        shutil.copyfile(b, DATA + '/logwatch.db.tmp'); os.replace(DATA + '/logwatch.db.tmp', DATA + '/logwatch.db')
    save({'current': s.get('previous'), 'failed': {'version': v, 'reason': reason}})

child = None; stopping = False
def stop(sig, frame):
    global stopping
    stopping = True
    if child and child.poll() is None: child.terminate()

def healthy(started):
    try: return os.path.exists(TMP + '/ready') and os.path.getmtime(TMP + '/alive') >= started and time.time() - os.path.getmtime(TMP + '/alive') < 20
    except OSError: return False

def run(folder, trial):
    """-> (exit code, None) or (None, reason) if the trial failed"""
    global child
    for f in ('ready', 'alive'):
        if os.path.exists(TMP + '/' + f): os.remove(TMP + '/' + f)
    started = time.time()
    child = subprocess.Popen([sys.executable, folder + '/main.py'], env=dict(os.environ, LOGWATCH_IMAGE=str(IMAGE)))
    if stopping: child.terminate()
    if trial:
        while time.time() < started + TRIAL_S and child.poll() is None and not stopping: time.sleep(.2)
        if stopping: return child.wait(), None
        if child.poll() is not None: return None, 'stopped with code %s' % child.returncode
        if not healthy(started):
            child.terminate()
            try: child.wait(10)
            except subprocess.TimeoutExpired: child.kill(); child.wait()
            return None, 'not working after %d s' % TRIAL_S
        s = load(); s.pop('trial', None); s.pop('failed', None); save(s); log('Update confirmed')
    return child.wait(), None

def main():
    signal.signal(signal.SIGTERM, stop); signal.signal(signal.SIGINT, stop)
    if not os.path.exists(DB) and os.path.exists(SNAPSHOT): shutil.copyfile(SNAPSHOT, DB); log('Database taken from the backup')
    if t := token(): os.environ['GITHUB_TOKEN'] = t
    while True:
        s = load(); folder, v, trial = choose(s)
        if not v:
            try:
                if not t: raise ValueError('the GitHub token is missing, add it in the configuration of the app and restart it')
                log('Installing the program'); first(t); continue
            except Exception as x: log('Cannot install the program:', str(x) or repr(x))
            for i in range(600):                               # tries again in a minute
                if stopping: return 0
                if i % 100 == 0:
                    with open(TMP + '/alive', 'w') as f: f.write(str(time.time()))      # for the HEALTHCHECK, this wait is no failure
                time.sleep(.1)
            continue
        log('Starting version', v, '(trial)' if trial else '')
        code, reason = run(folder, trial)
        if stopping: return 0
        if reason: back(s, v, reason)
        elif code != RESTART: return code

if __name__ == '__main__':
    if sys.argv[1:] == ['snapshot']:
        try: snapshot()
        except Exception as x: print('Snapshot failed:', repr(x))      # the backup of everything else must go on
        sys.exit(0)
    sys.exit(main())
