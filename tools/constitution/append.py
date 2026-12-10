"""Adds to constitutie/1991/ the original text of the Constitution of Romania of 1991 as a dated version, and the
status/notes file.

Run from the repository root with standard-library Python 3.9 or later:

    python tools/constitution/append.py --src DIR --part history            # write the 1991 text, check it
    python tools/constitution/append.py --src DIR --part history --commit   # ... then two commits (see 4)
    python tools/constitution/append.py --src DIR --part notes [--commit]   # write constitutie/1991/notes.json

What it does:

1. Source. The Chamber of Deputies' pages of the Constitution: the 1991 text, one page per title
   (SRC1991, saved in DIR as c1991-N.html if absent), and the page of the Constitution (NOTES_URL) for the
   republication note.
2. 1991 text. Each article on the pages is a table row: the marginal heading (an <A NAME="t...sba..."> anchor),
   then "<B>Articolul N</B>" and its paragraphs separated by <BR>. Written as art-NNN.md in the repository's form:
   "# Articolul N", the heading, then one line per paragraph. The Chamber's pages spell s and t with a cedilla
   (ş, ţ); they are written with the comma below (ș, ț) as in the rest of the folder. Nothing else is changed.
   The build stops unless Articles 1 to 152 are each found once, in order, and checks every line against the page
   text (same letter normalisation) and prints "N/N match".
3. History. The folder holds the text as republished in 2003 (Articles 1-156). --commit makes two commits on HEAD:
   (a) the 1991 text (art-001.md to art-152.md; art-153.md to art-156.md removed), author the Constitution of
   1991, dated noon (+02:00) on 8 December 1991, the day of the referendum that approved it and on which it came
   into force; (b) the text at HEAD restored unchanged, author Law no. 429/2003, dated noon (+02:00) on
   29 October 2003, the day the revision came into force. So the folder at the tip is identical to the one before.
4. Notes. constitutie/1991/notes.json holds the Chamber of Deputies' note on the 2003 revision and republication
   (renumbering) and, for Article 20 ("the covenants and the other treaties Romania is a party to"), the United
   Nations human rights treaties Romania is a party to, from the ratification status page of the Office of the
   United Nations High Commissioner for Human Rights (RATIFIED, checked against its sha256): each row whose
   ratification column holds a date. One line about the file is added to constitutie/1991/README.md.
   --commit dates it noon (+02:00) on 2026-12-10, the day both pages were read.
Committer Lexifina, dated now (never before HEAD's committer date).
"""
import argparse
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

OUT = Path('constitutie/1991')
SRC1991 = 'https://www.cdep.ro/ords/pls/dic/site.page?id=255&idl=1&par1=%d'
PAGES = 7
NOTES_URL = 'https://www.cdep.ro/ords/pls/dic/site.page?id=339'
FIX = str.maketrans('şţŞŢ', 'șțȘȚ')
NOTE_RE = (r'Constituţia României aşa cum a fost modificată şi completată prin Legea de revizuire a Constituţiei '
           r'României nr\. 429/2003, republicată de Consiliul Legislativ, cu reactualizarea denumirilor şi dându-se '
           r'textelor o nouă numerotare')
NOTE2_RE = r'a fost aprobată prin referendumul naţional din 18-19 octombrie 2003 .*? privind Legea de revizuire a Constituţiei României\.'
RATIFIED = dict(url='https://tbinternet.ohchr.org/_layouts/15/TreatyBodyExternal/Treaty.aspx?CountryID=143&Lang=EN',
                file='ohchr143.html', sha256='d798e225eb2165e5e21d773ad33b00a635944fcaa8ab638f4ab1dcecd50abea3', retrieved='2026-12-10')
MONTHS = dict(Jan=1, Feb=2, Mar=3, Apr=4, May=5, Jun=6, Jul=7, Aug=8, Sep=9, Oct=10, Nov=11, Dec=12)
README_LINE = ('- `notes.json`: the Chamber of Deputies\' note on the 2003 revision and republication of the Constitution '
               '(renumbering), from <%s>, and the United Nations human rights treaties Romania is a party to (Article 20), '
               'from the ratification status page of the Office of the United Nations High Commissioner for Human '
               'Rights, retrieved 2026-12-10.' % NOTES_URL)


def get(src, name, url):
    p = Path(src) / name
    if not p.exists():
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        p.write_bytes(urllib.request.urlopen(req, timeout=60).read())
    return p.read_bytes().decode('utf-8')


def flat(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()


def build1991(src):
    files, expected, pagetext = {}, 1, ''
    for n in range(1, PAGES + 1):
        page = get(src, 'c1991-%d.html' % n, SRC1991 % n)
        pagetext += ' ' + flat(page)
        for m in re.finditer(r'<A NAME="t[^"]*sba\d+">(.*?)</A>.*?<B>Articolul (\d+)</B>(.*?)</TD>', page, re.S):
            head, num, body = flat(m.group(1)), int(m.group(2)), m.group(3)
            if num != expected:
                sys.exit('article %d found where %d expected' % (num, expected))
            expected += 1
            paras = [flat(p) for p in re.split(r'<BR>', body, flags=re.I)]
            lines = ['# Articolul %d' % num, head] + [p for p in paras if p]
            files['art-%03d.md' % num] = '\n'.join(lines).translate(FIX) + '\n'
    if expected != 153:
        sys.exit('expected 152 articles, found %d' % (expected - 1))
    norm = ' '.join(pagetext.translate(FIX).split())
    lines = [l for t in files.values() for l in t.splitlines()[1:]]
    ok = sum(' '.join(l.split()) in norm for l in lines)
    print('%d/%d lines match the pages' % (ok, len(lines)))
    if ok != len(lines):
        sys.exit('mismatch')
    return files


def git(*a, **k):
    return subprocess.run(['git'] + list(a), check=True, capture_output=True, **k).stdout


def commit(author, email, date, msg):
    head = int(git('log', '-1', '--format=%ct', text=True))
    env = dict(os.environ, GIT_AUTHOR_NAME=author, GIT_AUTHOR_EMAIL=email, GIT_AUTHOR_DATE=date,
               GIT_COMMITTER_DATE='@%d +0000' % max(int(time.time()), head + 1))
    subprocess.run(['git', '-c', 'user.name=Lexifina', '-c', 'user.email=romania-law@lexifina.com',
                    'commit', '-q', '-m', msg], check=True, env=env)


def history(args):
    files = build1991(args.src)
    current = {n: git('show', 'HEAD:%s/%s' % (OUT.as_posix(), n)) for n in
               git('ls-tree', '--name-only', 'HEAD', OUT.as_posix() + '/', text=True).split()
               for n in [n.split('/')[-1]] if re.fullmatch(r'art-\d{3}\.md', n)}
    if not args.commit:
        for n, t in files.items():
            (OUT / n).write_bytes(t.encode('utf-8'))
        return
    for n in current:
        if n not in files:
            (OUT / n).unlink()
    for n, t in files.items():
        (OUT / n).write_bytes(t.encode('utf-8'))
    subprocess.run(['git', 'add', '--sparse', '-A', '--', OUT.as_posix(), 'tools/constitution/append.py'], check=True)
    commit('Constituția României din 1991', 'constitutia-1991@cdep.ro.invalid', '1991-12-08T12:00:00+02:00',
           'Constituția României, 1991: original text\n\nText adopted by the Constituent Assembly on 21 November 1991 '
           'and approved by the national referendum of 8 December 1991, from the Chamber of Deputies\' pages '
           '(letters s and t written with the comma below). The 2003 text follows in the next commit.\n\n'
           'In-force: 1991-12-08\nSource: %s\nKind: constitution\n' % (SRC1991 % 1))
    for n, b in current.items():
        (OUT / n).write_bytes(b)
    subprocess.run(['git', 'add', '--sparse', '-A', '--', OUT.as_posix()], check=True)
    commit('Legea nr. 429/2003 de revizuire a Constituției României', 'lege-429-2003@cdep.ro.invalid',
           '2003-10-29T12:00:00+02:00',
           'Constituția României, 2003: text as revised by Law no. 429/2003 and republished\n\nThe text held before '
           'the 1991 version was added, restored unchanged.\n\nIn-force: 2003-10-29\nSource: %s\nKind: amendment\n'
           % 'https://legislatie.just.ro/Public/DetaliiDocument/47355')


def iso(d):
    m = re.fullmatch(r'(\d{2}) (\w{3}) (\d{4})', d)
    return '%s-%02d-%s' % (m.group(3), MONTHS[m.group(2)], m.group(1)) if m else None


def ratified(src):
    raw = get(src, RATIFIED['file'], RATIFIED['url']).encode('utf-8')
    if hashlib.sha256(raw).hexdigest() != RATIFIED['sha256']:
        sys.exit('unexpected source file: sha256 ' + hashlib.sha256(raw).hexdigest())
    out, kinds = [], {'a': 'accession', 'd': 'succession'}
    for row in re.findall(r'<tr[^>]*>(.*?)</tr>', raw.decode('utf-8'), re.S):
        c = [flat(x) for x in re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)]
        if len(c) < 10 or c[0] != 'Romania':
            continue
        m = re.fullmatch(r'(\d{2} \w{3} \d{4})(?: \((\w)\))?', c[6])
        if m:
            out.append(dict(treaty=c[3], abbreviation=c[4], signature=iso(c[5]), date=iso(m.group(1)),
                            action=kinds.get(m.group(2), 'ratification'), entry_into_force=iso(c[9])))
    if not out:
        sys.exit('no ratified treaty found')
    return dict(provision='Articolul 20', publisher='Office of the United Nations High Commissioner for Human Rights',
                source=RATIFIED['url'], retrieved=RATIFIED['retrieved'], sha256=RATIFIED['sha256'], treaties=out)


def notes(args):
    page = flat(get(args.src, 'cdep339.html', NOTES_URL))
    n1, n2 = re.search(NOTE_RE, page), re.search(NOTE2_RE, page)
    if not (n1 and n2):
        sys.exit('note not found')
    data = dict(status=[], notes=[
        dict(provision='Constituția (republicare)', note=n1.group(0).translate(FIX), source=NOTES_URL),
        dict(provision='Legea de revizuire nr. 429/2003',
             note=('Legea de revizuire a Constituției României ' + n2.group(0)).translate(FIX), source=NOTES_URL)],
        ratified_treaties=ratified(args.src))
    (OUT / 'notes.json').write_bytes((json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    readme = OUT / 'README.md'
    body = readme.read_bytes().decode('utf-8')
    if README_LINE not in body:
        readme.write_bytes((body.rstrip('\n') + '\n\n' + README_LINE + '\n').encode('utf-8'))
    print(len(data['notes']), 'notes')
    if args.commit:
        subprocess.run(['git', 'add', '--sparse', '--', (OUT / 'notes.json').as_posix(), readme.as_posix(),
                        'tools/constitution/append.py'], check=True)
        commit('Camera Deputaților', 'constitutia-note@cdep.ro.invalid', '2026-12-10T12:00:00+02:00',
               'Constituția României: note on the 2003 revision and republication\n\nThe Chamber of Deputies\' note '
               'that the revised Constitution was republished by the Legislative Council with updated names and '
               'new numbering, and the date the revision came into force; and the United Nations human rights treaties '
               'Romania is a party to (Article 20), from the Office of the United Nations High Commissioner for '
               'Human Rights, both as retrieved on 2026-12-10.\n\nIn-force: 2026-12-10\nSource: %s\n'
               'Kind: documentation\n' % NOTES_URL)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--part', choices=['history', 'notes'], required=True)
    ap.add_argument('--commit', action='store_true')
    args = ap.parse_args()
    (history if args.part == 'history' else notes)(args)


if __name__ == '__main__':
    main()
