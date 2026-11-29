#!/usr/bin/env python3
"""THE CERTIFICATE AS A FILE (RULED 2026-11-22 and 2026-11-27, J1–J6).

  J1  «تنزيل PDF» (A4): one A4 landscape page holding the captured sheet as a JPEG, written by our own writer;
      «تنزيل صورة» (9:16): a 1080 × 1920 PNG. Each is the sheet as the browser lays it out — compared, pixel by pixel,
      with a screenshot of the same sheet under print media at the file's own density (and, reported, with Chromium's
      own print render, whose page.pdf path lays text out for print and may fit a long name differently).
  J2  the capture is loaded only when asked for (its own chunk) and is precached: both downloads work offline.
  J3  the file's name: «<ring>-<name>.<ext>», safe on Windows, Android and iOS — read back from the file Chromium wrote.
  J4  nothing is captured before the fonts and the photos are in.
  J5  «مشاركة» where the browser can share a file — the same file, the same name; hidden where it cannot.
  J6  a failure says what did not complete, and why.

Synthetic birds; names are invented words. A check that names a mutant is the one that mutant fails at.

    python3 tests/e2e/screens/cert_export.py
"""
import os as _o, sys as _s; _h = _o.path.dirname(_o.path.abspath(__file__)); _s.path.insert(0, next(d for d in (_h, _o.path.join(_h, '..'), _o.path.join(_h, '..', 'e2e')) if _o.path.isfile(_o.path.join(d, '_pageerr.py')))); from _pageerr import perr
import io, os, re, subprocess, sys, tempfile, time
import numpy as np
from PIL import Image
from pypdf import PdfReader
from playwright.sync_api import sync_playwright
from _call import call                       # noqa: E402  TF-15
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'sync'))
from _serve import serve, OUT                 # noqa: E402
import http.server, threading                 # noqa: E402

class _Slow(http.server.SimpleHTTPRequestHandler):
    """J4: the same build, served with every font file held back 2.5 s while SLOW['on'] — a phone on a slow line."""
    def __init__(self, *a, **k): super().__init__(*a, directory=OUT, **k)
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path.split('?')[0].endswith('.woff2'):
            if SLOW['fail']: self.send_error(404); return
            if SLOW['on']: time.sleep(2.5)
        super().do_GET()
SLOW = {'on': False, 'fail': False}
PAGES = []; TMP = tempfile.mkdtemp(prefix='cert-export-')
passed = failed = 0
def check(n, ok, d=''):
    global passed, failed
    passed += bool(ok); failed += (not ok); print(f"  {'✓' if ok else '✗'} {n}{('  ' + str(d)[:600]) if not ok and d != '' else ''}")
def run(pg, js, *a): return call(pg, f"async (a) => {{ const db = await window.__zajilDb; return ({js})(db, ...a); }}", list(a))   # TF-15: started, waited for on the page, read — see _call.py
MM = 96 / 25.4
_src = open(os.path.join(HERE, 'cert_print.py'), encoding='utf-8').read()
LONGEST = eval(re.search(r'^LONGEST = (""".*?""")', _src, re.S | re.M).group(1))
SEED = eval(re.search(r'^SEED = (""".*?""")', _src, re.S | re.M).group(1))
NAMES = """async (db) => { const R = window.__zajilEngine.rings.parseRing; const mk = async (f) => (await db.saveBird(db.newBird({ sex: 'hen', ...f }), { allowWarnings: true })).id;
  const ph = (await db.saveBird(db.newBird({ name: 'أب غير معروف', sex: 'cock', placeholder: true }), { allowWarnings: true })).id;
  return { named: await mk({ name: 'ابتسام', rings: [R('JOR-2027-898')] }), noname: await mk({ name: '', rings: [R('JOR-2027-899')] }),
           spaced: await mk({ name: 'نجمة الصحراء: الأولى?', rings: [R('JOR-2027-900')] }), noring: await mk({ name: 'وردة' }), neither: await mk({ name: '' }), ph }; }"""
FAILED = 'لم يكتمل'

def open_cert(pg, bid, fmt, depth=None, lang=None):
    pg.goto(f'{ROOT}cert/?id={bid}', wait_until='load'); pg.wait_for_selector('[data-testid=sheet]', timeout=15000)
    for sel in [f'format-{fmt}'] + ([f'depth-{depth}'] if depth else []) + ([f'lang-{lang}'] if lang else []):
        try: pg.click(f'[data-testid={sel}]', timeout=5000); pg.wait_for_timeout(100)
        except Exception: pass
    pg.evaluate('document.fonts.ready'); pg.wait_for_timeout(400)

def to_disk(pg, folder, timeout=60):
    """Press «تنزيل…» and let CHROMIUM write the file into `folder` under the name it chooses; return (path or None, notices)."""
    os.makedirs(folder, exist_ok=True); before = set(os.listdir(folder))
    pg.context.new_cdp_session(pg).send('Page.setDownloadBehavior', {'behavior': 'allow', 'downloadPath': folder})
    try: pg.click('[data-testid=download]', timeout=5000)
    except Exception: return None, ['no download button']
    t0 = time.time()
    while time.time() - t0 < timeout:
        new = [f for f in set(os.listdir(folder)) - before if not f.endswith('.crdownload')]
        if new: time.sleep(0.3); return os.path.join(folder, new[0]), []
        notes = pg.evaluate("() => [...document.querySelectorAll('[data-testid=toast]')].map(x => x.innerText.replace(/\\s+/g, ' ').trim())")
        if any(FAILED in n or 'did not complete' in n for n in notes): return None, notes
        time.sleep(0.25)
    return None, ['TIMEOUT']

def image_of(path):
    if path.endswith('.png'): im = Image.open(path); return im.convert('RGB'), {'kind': 'png', 'px': list(im.size)}
    r = PdfReader(path); p0 = r.pages[0]; mb = p0.mediabox; xo = p0['/Resources']['/XObject']; img = xo[list(xo.keys())[0]].get_object()
    return Image.open(io.BytesIO(img.get_data())).convert('RGB'), {'kind': 'pdf', 'pages': len(r.pages), 'mm': [round(float(mb.width) / 72 * 25.4, 1), round(float(mb.height) / 72 * 25.4, 1)],
                                                                   'jpeg': [int(img['/Width']), int(img['/Height'])], 'filter': str(img['/Filter'])}

def print_render(pg, fmt, dpi):
    """Chromium's own print of the same sheet (page.pdf with the page's @page rule), rasterised at `dpi` and cut to the sheet."""
    PW, PH = (297 * MM, 210 * MM) if fmt == 'a4' else (108 * MM, 192 * MM); W = pg.viewport_size
    pg.set_viewport_size({'width': round(PW), 'height': round(PH)}); pg.emulate_media(media='print'); pg.evaluate('window.scrollTo(0, 0)'); pg.wait_for_timeout(200)
    x, y, w, h = pg.evaluate("() => { const s = document.querySelector('[data-testid=sheet]').getBoundingClientRect(); return [s.left + scrollX, s.top + scrollY, s.width, s.height]; }")
    pg.emulate_media(media='null'); pg.set_viewport_size(W); pg.wait_for_timeout(150)
    f = os.path.join(TMP, f'print-{time.time()}.pdf'); open(f, 'wb').write(pg.pdf(prefer_css_page_size=True))
    subprocess.run(['pdftoppm', '-r', str(dpi), '-png', '-singlefile', f, f[:-4]], check=True, capture_output=True)
    k = dpi / 96; return Image.open(f[:-4] + '.png').convert('RGB').crop((round(x * k), round(y * k), round((x + w) * k), round((y + h) * k)))

def dom_render(pg, fmt):
    """The same sheet as the browser lays it out under print media, screenshotted at the file's own density."""
    PW, PH = (297 * MM, 210 * MM) if fmt == 'a4' else (108 * MM, 192 * MM); W = pg.viewport_size
    pg.set_viewport_size({'width': round(PW), 'height': round(PH)}); pg.emulate_media(media='print'); pg.wait_for_timeout(300)
    f = os.path.join(TMP, f'dom-{time.time()}.png'); pg.locator('[data-testid=sheet]').first.screenshot(path=f)
    pg.emulate_media(media='null'); pg.set_viewport_size(W); pg.wait_for_timeout(150)
    return Image.open(f).convert('RGB')

def diff(a, b):
    """mean absolute grey-level difference (0–255) and the % of pixels off by more than 64, the print render brought to the file's size (Lanczos)"""
    A = np.asarray(a.convert('L'), dtype=np.int16); B = np.asarray(b.resize(a.size, Image.LANCZOS).convert('L'), dtype=np.int16)
    d = np.abs(A - B); return round(float(d.mean()), 2), round(float((d > 64).mean() * 100), 2)

srv, HARNESS = serve(); ROOT = HARNESS.replace('test-harness/', '')
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        def device(W, H, init=None, **kw):
            ctx = b.new_context(viewport={'width': W, 'height': H}, locale='ar-JO', timezone_id='Asia/Amman', has_touch=(W < 700), **kw)
            if init: ctx.add_init_script(init)
            pg = ctx.new_page(); pg.errs = []; pg.on('pageerror', lambda e, _p=pg: pg.errs.append(perr(e, _p))); PAGES.append(pg)
            pg.goto(HARNESS, wait_until='load', timeout=30000); pg.wait_for_function('window.__zajilReady', timeout=30000)
            return ctx, pg

        ctx, pg = device(1280, 800, service_workers='block', device_scale_factor=200 / 96)   # the PDF's own density, for its comparison
        dates = pg.evaluate(LONGEST); ids = run(pg, SEED, dates); nm = run(pg, NAMES)

        # ══ J2 (first, while nothing has been asked for) — the capture is not loaded with the certificate ══
        print('J2 — the capture is its own chunk, fetched on the first press')
        open_cert(pg, ids['long'], 'a4', 5, 'ar')
        JS = "() => performance.getEntriesByType('resource').map(e => e.name).filter(n => /\\.js(\\?|$)/.test(n))"
        before = set(pg.evaluate(JS))
        a4, notes = to_disk(pg, os.path.join(TMP, 'j1-a4'))
        fetched = [u.split('/')[-1] for u in set(pg.evaluate(JS)) - before]
        check('[J2 · M-j2-static fails here] the certificate opens without the capture\'s code: the first «تنزيل PDF» fetches a script of its own',
              len(fetched) >= 1 and a4 is not None, (fetched, notes))

        # ══ J1 — the files ══
        print('J1 — «تنزيل PDF» and «تنزيل صورة»: the sheet as laid out, against Chromium\'s print render of it')
        if a4:
            im, f = image_of(a4); dm, do = diff(im, dom_render(pg, 'a4')); mad, over = diff(im, print_render(pg, 'a4', 200))
            print(f"    A4 5 generations Arabic: «{os.path.basename(a4)}» · {f} · {os.path.getsize(a4) // 1024} KB · against the sheet as laid out: mean |Δ| {dm}, >64: {do} % · against the print render: mean |Δ| {mad}, >64: {over} %")
            check('[J1 · M-j1-pdf fails here] the PDF is ONE A4 landscape page (297 × 210 mm) holding one JPEG of 2339 × 1654 px (200 dpi), and it is the sheet as the browser lays it out: mean grey difference ≤ 5 of 255, pixels off by more than 64 ≤ 3 %',
                  f['kind'] == 'pdf' and f['pages'] == 1 and f['mm'] == [297.0, 210.0] and f['jpeg'] == [2339, 1654] and f['filter'] == '/DCTDecode' and dm <= 5 and do <= 3, (f, dm, do))
        else: check('[J1 · M-j1-pdf fails here] the PDF was written', False, notes)
        cs, ps = device(1280, 800, service_workers='block', device_scale_factor=1080 / 405); i1 = run(ps, SEED, dates)
        open_cert(ps, i1['long'], 'story', 5, 'en')
        png, notes = to_disk(ps, os.path.join(TMP, 'j1-png'))
        if png:
            im, f = image_of(png); dm, do = diff(im, dom_render(ps, 'story')); mad, over = diff(im, print_render(ps, 'story', 256))
            print(f"    9:16 5 generations English: «{os.path.basename(png)}» · {f} · {os.path.getsize(png) // 1024} KB · against the sheet as laid out: mean |Δ| {dm}, >64: {do} % · against the print render: mean |Δ| {mad}, >64: {over} %")
            check('[J1 · M-j1-png fails here] the image is a PNG of 1080 × 1920 px, and it is the sheet as the browser lays it out: mean grey difference ≤ 5 of 255, pixels off by more than 64 ≤ 3 %',
                  f == {'kind': 'png', 'px': [1080, 1920]} and dm <= 5 and do <= 3, (f, dm, do))
        else: check('[J1 · M-j1-png fails here] the image was written', False, notes)
        cs.close()

        # ══ J3 — the names, as Chromium wrote them to disk ══
        print('J3 — «<ring>-<name>.<ext>», read back from the files on disk')
        got = {}
        for k, fmt in (('named', 'a4'), ('named', 'story'), ('noname', 'story'), ('spaced', 'a4'), ('noring', 'a4'), ('neither', 'a4')):
            open_cert(pg, nm[k], fmt); path, notes = to_disk(pg, os.path.join(TMP, f'j3-{k}-{fmt}'))
            got[(k, fmt)] = os.path.basename(path) if path else f'NONE {notes}'
        for k, v in got.items(): print(f'    {k[0]:8s} {k[1]:5s} → «{v}» ({len(v.encode())} bytes)')
        want = {('named', 'a4'): 'JOR-2027-898-ابتسام.pdf', ('named', 'story'): 'JOR-2027-898-ابتسام.png', ('noname', 'story'): 'JOR-2027-899.png',
                ('spaced', 'a4'): 'JOR-2027-900-نجمة الصحراء_ الأولى_.pdf', ('noring', 'a4'): 'وردة.pdf', ('neither', 'a4'): nm['neither'][:8] + '.pdf'}
        check('[J3] the files on disk are named «JOR-2027-898-ابتسام.pdf», «JOR-2027-898-ابتسام.png», «JOR-2027-899.png», «JOR-2027-900-نجمة الصحراء_ الأولى_.pdf» (the space kept, «:» and «?» replaced), «وردة.pdf», and the id\'s first 8 characters with neither',
              got == want, {k: (got[k], want[k]) for k in want if got.get(k) != want[k]})

        # ══ K1, K2 (RULED 2026-11-29) — a placeholder and the certificate ══
        print('K1/K2 — a placeholder is never a certificate\'s subject, and is printed in the certificate\'s language')
        k = run(pg, """async (db) => { const R = window.__zajilEngine.rings.parseRing; const ph = (await db.saveBird(db.newBird({ name: 'أب غير معروف', sex: 'cock', placeholder: true }), { allowWarnings: true })).id;
            const kid = (await db.saveBird(db.newBird({ name: 'ابن', sex: 'cock', sireId: ph, rings: [R('JOR-2027-901')] }), { allowWarnings: true })).id; return { ph, kid }; }""")
        pg.goto(f"{ROOT}bird/?id={k['ph']}", wait_until='load'); pg.wait_for_selector('[data-testid=hero-edit]', timeout=15000); pg.wait_for_timeout(500)
        offered = pg.locator('[data-testid=hero-cert], [data-testid=cta-cert]').count()
        pg.goto(f"{ROOT}bird/?id={k['kid']}", wait_until='load'); pg.wait_for_selector('[data-testid=hero-edit]', timeout=15000); pg.wait_for_timeout(500)
        offered_kid = pg.locator('[data-testid=hero-cert], [data-testid=cta-cert]').count()
        pg.goto(f"{ROOT}cert/?id={k['ph']}", wait_until='load')
        try: pg.wait_for_selector('[data-testid=cert-none], [data-testid=sheet]', timeout=15000)
        except Exception: pass
        pg.wait_for_timeout(400)
        NONE = "() => ({ who: (document.querySelector('[data-testid=cert-none-who]') || {}).innerText || null, text: (document.querySelector('[data-testid=cert-none-text]') || {}).innerText || null, back: (document.querySelector('[data-testid=cert-none-back]') || { getAttribute() { return null; } }).getAttribute('href'), sheet: document.querySelectorAll('[data-testid=sheet]').length, download: document.querySelectorAll('[data-testid=download]').length })"
        none = pg.evaluate(NONE)
        print(f'    the placeholder\'s profile offers the certificate: {offered} control(s) (its child\'s: {offered_kid}) · /cert/?id=<placeholder>: {none}')
        check('[K2 · M-k2-offer fails here] a placeholder\'s profile does not offer the certificate (an ordinary bird\'s does), and /cert/?id=<placeholder> shows «لا توجد شهادة نسب لوالد غير معروف.» with a link back to its profile — no sheet, no download',
              offered == 0 and offered_kid >= 1 and none['text'] == 'لا توجد شهادة نسب لوالد غير معروف.' and ('id=' + k['ph']) in (none['back'] or '') and '/bird' in (none['back'] or '') and none['sheet'] == 0 and none['download'] == 0, (offered, offered_kid, none))
        # K1: boxTitle() titles the bird there. Its stored name is the Arabic the app wrote that day; the app is put in English.
        run(pg, "async (db) => { await db.setSetting('lang', 'en'); }"); pg.goto(f"{ROOT}cert/?id={k['ph']}", wait_until='load')
        try: pg.wait_for_selector('[data-testid=cert-none]', timeout=15000)
        except Exception: pass
        pg.wait_for_timeout(400); en = pg.evaluate(NONE)
        run(pg, "async (db) => { await db.setSetting('lang', 'ar'); }")
        print(f'    the same address with the app in English: {en}')
        check('[K1 · M-k1-stored fails here] the placeholder is titled by its role in the language of the screen — «أب غير معروف» in Arabic, "Unknown sire" in English — never by the name stored on it',
              none['who'] == 'أب غير معروف' and en['who'] == 'Unknown sire' and en['text'] == 'There is no certificate for an unknown parent.', (none, en))

        # ══ J6 — a failure says so ══
        print('J6 — a capture that cannot be made says what did not complete, and why')
        run(pg, "async (db, id) => { await db.addMedia(id, 'photo', 'body', 'broken.png', new Blob(['not an image'], { type: 'image/png' }), { main: true }); }", nm['named'])
        open_cert(pg, nm['named'], 'story')
        try: pg.click('[data-testid=sw-bird]', timeout=4000); pg.wait_for_timeout(600)
        except Exception: pass
        path, notes = to_disk(pg, os.path.join(TMP, 'j6'), timeout=40)
        check('[J6 · M-j6-silent fails here] with a photo on the sheet that cannot be read, «تنزيل صورة» writes no file and says «لم يكتمل «تنزيل صورة». السبب: تعذّر تحميل صورة على الشهادة»',
              path is None and any(n.startswith('لم يكتمل «تنزيل صورة». السبب: تعذّر تحميل صورة على الشهادة') for n in notes), (path, notes))
        ctx.close()

        # ══ J4 — fonts first ══
        print('J4 — pressed while the fonts are still loading, the capture waits for them')
        slowsrv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), _Slow); threading.Thread(target=slowsrv.serve_forever, daemon=True).start()
        SROOT = f'http://127.0.0.1:{slowsrv.server_address[1]}/'
        ctx = b.new_context(viewport={'width': 1280, 'height': 800}, locale='ar-JO', service_workers='block'); pg = ctx.new_page(); pg.errs = []; pg.on('pageerror', lambda e, _p=pg: pg.errs.append(perr(e, _p))); PAGES.append(pg)
        pg.goto(SROOT + 'test-harness/', wait_until='load'); pg.wait_for_function('window.__zajilReady', timeout=30000); ids4 = run(pg, SEED, dates)
        SLOW['on'] = True
        pg.goto(f"{SROOT}cert/?id={ids4['long']}", wait_until='domcontentloaded', timeout=30000); pg.wait_for_selector('[data-testid=download]', timeout=15000)
        loading = pg.evaluate("() => [...document.fonts].some(f => f.status !== 'loaded')")
        early, notes = to_disk(pg, os.path.join(TMP, 'j4-early'), timeout=60)
        SLOW['on'] = False; pg.wait_for_timeout(800)
        later, notes2 = to_disk(pg, os.path.join(TMP, 'j4-later'), timeout=60)
        same = (diff(image_of(early)[0], image_of(later)[0]) if early and later else None)
        print(f'    a font still loading when pressed: {loading} · the early file against one made after everything settled: {same}')
        check('[J4] a PDF asked for while the certificate\'s fonts were still loading is the same as one asked for after they loaded (mean grey difference ≤ 1 of 255)',
              loading and same is not None and same[0] <= 1, (loading, same, notes, notes2))
        ctx.close()
        # …and a font that never arrives is not drawn round with another one: the capture waits for the fonts, sees the
        # certificate's own face failed, and says so
        ctx = b.new_context(viewport={'width': 1280, 'height': 800}, locale='ar-JO', service_workers='block'); pg = ctx.new_page(); pg.errs = []; pg.on('pageerror', lambda e, _p=pg: pg.errs.append(perr(e, _p)))
        SLOW['fail'] = True   # from the first request: a font fetched once stays in this context's cache
        pg.goto(SROOT + 'test-harness/', wait_until='load'); pg.wait_for_function('window.__zajilReady', timeout=30000); ids4 = run(pg, SEED, dates)
        pg.goto(f"{SROOT}cert/?id={ids4['long']}", wait_until='load', timeout=30000); pg.wait_for_selector('[data-testid=download]', timeout=15000); pg.wait_for_timeout(800)
        failed_faces = pg.evaluate("() => [...document.fonts].filter(f => f.status === 'error').length")
        path, notes = to_disk(pg, os.path.join(TMP, 'j4-nofont'), timeout=40)
        SLOW['fail'] = False
        print(f'    the font files answered 404: faces in error {failed_faces} · file {path} · notices {notes}')
        check('[J4 · M-j4-ready fails here] when the certificate\'s font cannot load, «تنزيل PDF» writes no file and says «لم يكتمل «تنزيل PDF». السبب: لم يُحمَّل خط الشهادة» — it waited for the fonts and saw the failure',
              failed_faces > 0 and path is None and any(n.startswith('لم يكتمل «تنزيل PDF». السبب: لم يُحمَّل خط الشهادة') for n in notes), (failed_faces, path, notes))
        ctx.close(); slowsrv.shutdown()

        # ══ J5 — «مشاركة» ══
        print('J5 — «مشاركة» where the browser can share a file; hidden where it cannot')
        bars = {}
        for W, H in ((390, 844), (1280, 800)):
            c, d = device(W, H, service_workers='block'); i5 = run(d, NAMES)
            for fmt in ('a4', 'story'):
                open_cert(d, i5['named'], fmt)
                bars[(W, fmt)] = d.evaluate("() => [...document.querySelectorAll('[data-bottom-chrome=cert-cta] button')].map(b => b.dataset.testid)")
            c.close()
        print(f'    this Chromium (navigator.share absent): {bars}')
        check('[J5 · M-j5-always fails here] where the browser cannot share a file there is no «مشاركة» — «تنزيل…» and «طباعة» only, at 390 and 1280 px, in both formats',
              all(v == ['download', 'print'] for v in bars.values()), bars)
        STUB = """window.__shared = []; navigator.canShare = (d) => !!(d && d.files && d.files.length && d.files.every(f => f instanceof File));
            navigator.share = async (d) => { for (const f of d.files) window.__shared.push({ name: f.name, type: f.type, head: [...new Uint8Array(await f.slice(0, 8).arrayBuffer())] }); };"""
        c, d = device(390, 844, init=STUB, service_workers='block'); i5 = run(d, NAMES)
        open_cert(d, i5['named'], 'story')
        bar = d.evaluate("() => [...document.querySelectorAll('[data-bottom-chrome=cert-cta] button')].map(b => b.dataset.testid + ' «' + b.innerText.trim() + '»')")
        try: d.click('[data-testid=share]', timeout=4000); d.wait_for_function('window.__shared.length > 0', timeout=60000)
        except Exception: pass
        shared = d.evaluate('window.__shared')
        print(f'    a browser that shares files (stubbed), 390 px, 9:16: {bar} · shared {shared}')
        check('[J5] …and where it can, «مشاركة» is there and hands over ONE file: the PNG, named as J3 names it',
              bar[0] == 'share «مشاركة»' and len(shared) == 1 and shared[0]['name'] == 'JOR-2027-898-ابتسام.png' and shared[0]['type'] == 'image/png' and shared[0]['head'][:4] == [137, 80, 78, 71], (bar, shared))
        # J3, the name as the PAGE hands it over — Chromium on Linux replaces «:» and «?» in a download's name itself (measured),
        # so the file on disk cannot tell; the share sheet gets the File exactly as named, as a phone would
        open_cert(d, i5['spaced'], 'a4')
        try: d.click('[data-testid=share]', timeout=4000); d.wait_for_function('window.__shared.length > 0', timeout=60000)
        except Exception: pass
        handed = [x['name'] for x in d.evaluate('window.__shared')]   # a fresh page: the stub's list starts empty again
        print(f'    the name handed over for «نجمة الصحراء: الأولى?», ring JOR-2027-900: {handed}')
        check('[J3 · M-j3-unsafe fails here] the name the page itself hands over is already safe: «JOR-2027-900-نجمة الصحراء_ الأولى_.pdf» — the space kept, «:» and «?» replaced by «_»',
              handed == ['JOR-2027-900-نجمة الصحراء_ الأولى_.pdf'], handed)
        c.close()

        # ══ J2 — offline ══
        print('J2 — both downloads with the network off, after one online visit')
        ctx, pg = device(390, 844)
        i2 = run(pg, NAMES)
        pg.goto(f"{ROOT}cert/?id={i2['named']}", wait_until='load'); pg.wait_for_selector('[data-testid=sheet]')
        try:
            pg.evaluate("async () => { await navigator.serviceWorker.ready; }"); pg.reload(); pg.wait_for_selector('[data-testid=sheet]')
            pg.wait_for_function("async () => { for (const k of await caches.keys()) if ((await (await caches.open(k)).keys()).length > 100) return true; return false; }", timeout=30000)
        except Exception as e: print('    worker:', str(e)[:120])
        ctx.set_offline(True); pg.reload(); pg.wait_for_selector('[data-testid=sheet]', timeout=20000); pg.wait_for_timeout(600)
        off = {}
        for fmt in ('a4', 'story'):
            pg.click(f'[data-testid=format-{fmt}]'); pg.wait_for_timeout(400)
            path, notes = to_disk(pg, os.path.join(TMP, f'offline-{fmt}'))
            off[fmt] = (os.path.basename(path), image_of(path)[1]) if path else ('NONE', notes)
        print(f'    offline: {off}')
        check('[J2] with the network OFF after one visit, «تنزيل PDF» and «تنزيل صورة» both write their file — the capture\'s chunk comes from the worker\'s precache',
              off['a4'][0] == 'JOR-2027-898-ابتسام.pdf' and off['a4'][1].get('pages') == 1 and off['story'][0] == 'JOR-2027-898-ابتسام.png' and off['story'][1].get('px') == [1080, 1920], off)
        ctx.set_offline(False); ctx.close()

        check(f'zero page errors across {len(PAGES)} devices', len(PAGES) == 7 and not any(d.errs for d in PAGES), [e[:160] for d in PAGES for e in d.errs][:3])
        b.close()
finally:
    srv.terminate()
print(f'\n{passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
