# Genera la versione inglese del sito (cartella en/) dalle pagine italiane in root.
#
#   python3 _en/make_en.py            -> scrive en/*.html; si ferma se resta testo italiano non tradotto
#   python3 _en/make_en.py --todo     -> elenca i testi senza traduzione (da aggiungere in testi.py)
#
# Le pagine italiane restano l'unica fonte del layout: dopo ogni modifica in italiano si rilancia
# questo script. Le traduzioni stanno in _en/testi.py (testo italiano esatto -> testo inglese).
# La cartella _en/ non viene pubblicata da GitHub Pages (Jekyll ignora le cartelle con "_").
import sys, re, html, glob, os
from html.parser import HTMLParser
sys.path.insert(0, os.path.dirname(__file__))
from testi import T, KEEP, JS

ROOT = os.path.join(os.path.dirname(__file__), '..')
PAGES = sorted(os.path.basename(p) for p in glob.glob(os.path.join(ROOT, '*.html')))
TR_ATTRS = ('alt', 'title', 'aria-label', 'content', 'placeholder', 'value')
URL_ATTRS = ('src', 'href', 'poster', 'srcset', 'data-src', 'action')
ws = lambda s: re.sub(r'\s+', ' ', s).strip()
has_words = lambda s: re.search(r'[A-Za-zÀ-ÿ]{2}', s) is not None
AUTO_KEEP = re.compile(r'^([A-Z]{3}( · [\d,½]+)?|https?://\S+|[\w.+-]+@[\w.-]+)$')   # sigle nazione, URL, mail

def fix_url(u):
    """Percorsi relativi: le pagine restano sorelle dentro en/, tutto il resto sale di un livello."""
    if not u or re.match(r'^(https?:|mailto:|tel:|#|/|data:|javascript:)', u):
        return u
    if re.match(r'^[\w-]+\.html(#.*)?$', u) and u.split('#')[0] in PAGES:
        return u
    if u.startswith('en/'):                       # link IT -> EN: dentro en/ diventa la pagina stessa
        return u[3:]
    return '../' + u

class Gen(HTMLParser):
    def __init__(s, page, missing):
        super().__init__(convert_charrefs=True)
        s.page, s.missing, s.out, s.raw = page, missing, [], 0
    def tr(s, text, where):
        core = ws(text)
        if not core or not has_words(core) or core in KEEP or AUTO_KEEP.match(core):
            return text
        if core in T:
            lead = text[:len(text) - len(text.lstrip())]; trail = text[len(text.rstrip()):]
            return lead + T[core] + trail
        s.missing.setdefault(core, set()).add(f'{s.page} {where}')
        return text
    def tag(s, t, attrs, close=''):
        parts = [t]
        for k, v in attrs:
            if v is None:
                parts.append(k); continue
            if k in URL_ATTRS:
                v = ', '.join(fix_url(x.strip()) for x in v.split(',')) if k == 'srcset' else fix_url(v)
            elif k in TR_ATTRS and not (t == 'meta' and dict(attrs).get('name') in ('viewport', 'theme-color')) \
                    and not (t == 'input' and dict(attrs).get('name') == '_template'):
                v = s.tr(v, f'@{k}')
            if t == 'html' and k == 'lang':
                v = 'en'
            parts.append(f'{k}="{html.escape(v, quote=True)}"')
        return '<' + ' '.join(parts) + close + '>'
    def handle_starttag(s, t, a):
        if t in ('script', 'style'): s.raw += 1
        s.out.append(s.tag(t, a))
    def handle_startendtag(s, t, a):
        s.out.append(s.tag(t, a, ' /'))
    def handle_endtag(s, t):
        if t in ('script', 'style'): s.raw -= 1
        s.out.append(f'</{t}>')
    def handle_data(s, d):
        if s.raw:                                  # script/style: testo invariato (convert_charrefs non tocca CDATA)
            s.out.append(d); return
        s.out.append(html.escape(s.tr(d, 'text'), quote=False))
    def handle_comment(s, d): s.out.append(f'<!--{d}-->')
    def handle_decl(s, d): s.out.append(f'<!{d}>')

def build(page, missing):
    src = open(os.path.join(ROOT, page), encoding='utf-8').read()
    g = Gen(page, missing); g.feed(src); g.close()
    out = ''.join(g.out)
    # switch lingua: nel menu desktop "EN" diventa "IT"; nell'overlay l'evidenza passa a EN
    out = out.replace(f'<li class="nav-lang"><a href="{page}" hreflang="en" lang="en">EN</a></li>',
                      f'<li class="nav-lang"><a href="../{page}" hreflang="it" lang="it">IT</a></li>')
    out = out.replace(f'<a href="{page}" lang="it" aria-current="true">IT</a><a href="{page}" hreflang="en" lang="en">EN</a>',
                      f'<a href="../{page}" hreflang="it" lang="it">IT</a><a href="{page}" lang="en" aria-current="true">EN</a>')
    assert f'<li class="nav-lang"><a href="../{page}"' in out and 'aria-current="true">EN</a>' in out, f'switch lingua non convertito in {page}'
    # script: percorsi e stringhe
    out = out.replace("dir = 'assets/", "dir = '../assets/")
    for it, en in JS:
        if it in out:
            out = out.replace(it, en); USED_JS.add(it)
    return out

USED_JS = set()

if __name__ == '__main__':
    missing = {}
    res = {p: build(p, missing) for p in PAGES}
    for it, _ in JS:
        if it not in USED_JS:
            missing.setdefault(f'[JS non trovato] {it}', set()).add('-')
    if missing:
        for k, v in sorted(missing.items(), key=lambda kv: sorted(kv[1])[0]):
            print(f'    {k!r}: \'\',   # {", ".join(sorted(v))[:80]}' if '--todo' in sys.argv else f'NON TRADOTTO: {k!r}  ({", ".join(sorted(v))[:80]})')
        if '--todo' not in sys.argv:
            sys.exit(f'\n{len(missing)} testi senza traduzione: aggiungili in _en/testi.py (o in KEEP se vanno bene così).')
        sys.exit(0)
    os.makedirs(os.path.join(ROOT, 'en'), exist_ok=True)
    for p, out in res.items():
        open(os.path.join(ROOT, 'en', p), 'w', encoding='utf-8').write(out)
    print(f'en/: {len(res)} pagine')
