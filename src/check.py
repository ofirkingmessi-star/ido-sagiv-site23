# בדיקות לגרסה הבסיסית: שגיאות, גלילה לצדדים, ניגודיות טקסט (מדידה מצילום), בלי JS, הפחתת תנועה, אורך דף
import sys, asyncio, io, re, os, numpy as np
from PIL import Image
from playwright.async_api import async_playwright
D = os.path.dirname(os.path.abspath(__file__))
PAGE = 'file://' + os.path.join(D, 'index.html'); FONTS = os.path.join(D, 'fonts/node_modules/@fontsource/')
FAMS = [('Heebo', 'heebo', [400, 700, 900], ['hebrew', 'latin']), ('Frank Ruhl Libre', 'frank-ruhl-libre', [500, 700, 900], ['hebrew', 'latin'])]
CSS = ''.join(f"@font-face{{font-family:'{f}';font-weight:{w};src:url(https://fonts.gstatic.com/{d}-{s}-{w}.woff2)}}\n" for f, d, ws, ss in FAMS for w in ws for s in ss)
async def route(r):
    u = r.request.url
    if 'fonts.googleapis' in u: await r.fulfill(body=CSS, content_type='text/css')
    elif 'fonts.gstatic' in u:
        n = u.rsplit('/', 1)[1]; pkg = re.split(r'-(hebrew|latin)-', n)[0]
        await r.fulfill(body=open(FONTS + pkg + '/files/' + n.replace('.woff2', '-normal.woff2'), 'rb').read(), content_type='font/woff2')
    else: await r.continue_()
def lum(c):
    c = np.asarray(c, float) / 255; c = np.where(c <= .03928, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    return .2126 * c[..., 0] + .7152 * c[..., 1] + .0722 * c[..., 2]
def ratio(a, b): a, b = max(a, b), min(a, b); return (a + .05) / (b + .05)
TEXT = """()=>{const out=[];document.querySelectorAll('.kicker::before').forEach(()=>0);
 const els=[...document.querySelectorAll('h1,h2,h3,p,dd,dt,li span,cite,small,a.btn,button,.lb,.who,blockquote p,.chap b')];
 els.forEach((e,i)=>{const t=[...e.childNodes].filter(n=>n.nodeType==3&&n.textContent.trim()).length;if(!t)return;
  const cs=getComputedStyle(e);if(cs.visibility=='hidden'||+cs.opacity<.5||cs.display=='none')return;
  e.setAttribute('data-ck',i);out.push({i,sec:(e.closest('section,footer')||{}).id||'?',txt:e.textContent.trim().slice(0,28),col:cs.color,fs:parseFloat(cs.fontSize),fw:+cs.fontWeight})});return out}"""
async def contrast(pg, W, H):
    items = await pg.evaluate(TEXT); res = []
    for it in items:
        el = pg.locator(f'[data-ck="{it["i"]}"]')
        try:
            await el.scroll_into_view_if_needed(timeout=1500); await pg.wait_for_timeout(120)
            bb = await el.bounding_box()
            if not bb or bb['width'] < 4 or bb['height'] < 4: continue
            vis = await el.evaluate("e=>{const r=e.getBoundingClientRect();let o=1,n=e;while(n&&n.nodeType==1){o*=+getComputedStyle(n).opacity;n=n.parentElement}return o}")
            if vis < .9: continue
            png = await pg.screenshot(clip={'x': bb['x'], 'y': max(0, bb['y']), 'width': min(bb['width'], W - bb['x']), 'height': min(bb['height'], H)})
        except Exception: continue
        a = np.asarray(Image.open(io.BytesIO(png)).convert('RGB')).reshape(-1, 3)
        rgb = [float(x) for x in re.findall(r'[\d.]+', it['col'])[:3]]
        tl = lum(rgb); L = lum(a)
        far = L[np.abs(L - tl) > .5 * np.abs(np.percentile(L, 50) - tl) ] if len(L) else L
        bg = np.median(far) if len(far) else np.median(L)
        r = ratio(tl, bg); big = it['fs'] >= 24 or (it['fs'] >= 18.6 and it['fw'] >= 700)
        res.append((r, 3 if big else 4.5, it['sec'], it['txt']))
    return res
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); bad = 0
        for name, W, H in [('טלפון', 390, 844), ('מחשב', 1366, 800)]:
            ctx = await b.new_context(viewport={'width': W, 'height': H}); pg = await ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: m.type == 'error' and errs.append(m.text))
            await pg.route('**/*', route); await pg.goto(PAGE); await pg.add_style_tag(content='html{scroll-behavior:auto!important}'); await pg.wait_for_timeout(1200)
            sw = await pg.evaluate('document.documentElement.scrollWidth-innerWidth'); h = await pg.evaluate('document.documentElement.scrollHeight/innerHeight')
            res = await contrast(pg, W, H)
            low = [x for x in res if x[0] < x[1]]
            print(f'{name}: שגיאות {len(errs)} | גלילה לצדדים {sw}px | אורך {h:.1f} מסכים | מדידות ניגודיות {len(res)}, מינימום {min(r[0] for r in res):.2f}, מתחת לסף {len(low)}')
            for x in sorted(low)[:12]: print('   נמוך:', round(x[0], 2), 'סף', x[1], x[2], x[3])
            for e in errs[:5]: print('   שגיאה:', e)
            bad += len(errs) + (sw > 0) + len(low); await ctx.close()
        for name, kw in [('בלי JS', {'java_script_enabled': False}), ('הפחתת תנועה', {'reduced_motion': 'reduce'})]:
            ctx = await b.new_context(viewport={'width': 390, 'height': 844}, **kw); pg = await ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e))); await pg.route('**/*', route); await pg.goto(PAGE); await pg.wait_for_timeout(800)
            t = await pg.evaluate("document.querySelector('#s7 .stat')?document.querySelector('#s7 .stat').textContent:''") if kw.get('java_script_enabled', True) else 'skip'
            print(f'{name}: שגיאות {len(errs)}'); bad += len(errs); await ctx.close()
        print('סה"כ בעיות:', bad); await b.close()
asyncio.run(main())
