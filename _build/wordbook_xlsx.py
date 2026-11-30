#!/usr/bin/env python3
"""예문이 붙은 단어장 엑셀(예비고1 수능대비 단어장) → build.py import용 엑셀

  python3 _build/wordbook_xlsx.py <단어장.xlsx> <out.xlsx>

단어장 형식: 「단어장」 시트에 `번호 · 영어 · 단어 뜻 · 뜻 풀이` 줄, 그 바로 아래 A~D 병합 칸에
`예문 · …` / `해석 · …` 두 줄. 이 모양은 build.py가 그대로 못 읽어서(예문 줄이 끼어 있음) 먼저 이걸로 바꾼다.

바꾸는 것 (페이지용 — 단어장 엑셀·PDF는 그대로 둠):
- 참고 칸 = 뜻 풀이 + `예문: …` + `해석: …` (영→한에서 뜻을 열었을 때 한 줄씩 작게 나옴. 한→영에는 안 나옴)
- 뜻 칸의 `[emerge] 나타나다`처럼 영어가 든 대괄호는 소괄호로 바꿈 → 한→영 문제 화면에서 숨겨짐(답을 흘리지 않게).
  한글만 든 대괄호(`운반[이동] 장치`)는 그대로.
- 뜻 칸의 괄호 속 괄호 `(… think outside (of) the box …)`는 안쪽을 대괄호로 바꿈 → 바깥 괄호가 통째로 숨겨짐.
- 표제어의 `형용사/부사`·`(a/an)`의 `/`는 전각 `／`로 바꿈 → build가 `/`를 '둘 다 정답'으로 갈라 읽지 않게
  (안 바꾸면 `so 형용사/부사 that 주어 동사`에 so만 써도 정답이 됨).
"""
import re
import sys

import openpyxl

ASCII = re.compile(r'[A-Za-z]')
HANGUL = re.compile(r'[가-힣]')
# template.html의 kePrompt와 같은 규칙: 한→영 문제 화면에서는 영어가 든 괄호를 숨김 (품사 표시는 남김)
POS = r'\((?:n|v|a|ad|adj|adv|prep|conj|pron)\.\)'
KE_HIDE = re.compile(r'\s*\((?!(?:n|v|a|ad|adj|adv|prep|conj|pron)\.\))[^)]*[A-Za-z][^)]*\)')


def ke_left(ko):
    """한→영 문제 화면에 남는 영어 단어 (품사 표시와 A·B·V 같은 자리표시 한 글자는 뺌)"""
    shown = re.sub(POS, '', KE_HIDE.sub('', ko))
    return re.findall(r"[A-Za-z][A-Za-z'-]+", shown)


def fix_meaning(s):
    """영어가 든 대괄호 → 소괄호, 괄호 속 괄호 → 대괄호"""
    s = re.sub(r'\[([^\[\]]*)\]', lambda m: '(%s)' % m.group(1) if ASCII.search(m.group(1)) else m.group(0), s)
    out, depth = [], 0
    for ch in s:
        if ch == '(':
            depth += 1
            out.append('(' if depth == 1 else '[')
        elif ch == ')':
            out.append(')' if depth <= 1 else ']')
            depth = max(0, depth - 1)
        else:
            out.append(ch)
    return ''.join(out)


def fix_head(s):
    """한글 자리표시나 괄호에 든 '/'만 전각으로 (그 밖의 a/b는 build 규칙대로 '둘 다 정답')"""
    def tok(t):
        return t.replace('/', '／') if '/' in t and (HANGUL.search(t) or t.startswith('(')) else t
    return ' '.join(tok(t) for t in s.split(' '))


def convert(src, dst):
    wb = openpyxl.load_workbook(src, data_only=True)
    ws = wb['단어장'] if '단어장' in wb.sheetnames else wb.worksheets[0]
    rows = [[('' if c is None else str(c).strip()) for c in r] for r in ws.iter_rows(values_only=True)]
    hi = next(i for i, r in enumerate(rows) if '영어' in r)
    col = {name: rows[hi].index(name) for name in ('번호', '영어', '단어 뜻', '뜻 풀이')}
    pre = [c for r in rows[:hi] for c in r if c]
    items, cur = [], None
    for r in rows[hi + 1:]:
        first = r[0]
        if first.startswith('예문 · '):
            if cur is None or cur.get('ex'):
                sys.exit(f'예문 줄의 짝이 안 맞아: {first[:40]}')
            lines = first.split('\n')
            if len(lines) != 2 or not lines[1].startswith('해석 · '):
                sys.exit(f'예문·해석 두 줄이 아니야: {first[:60]}')
            cur['ex'], cur['tr'] = lines[0][5:].strip(), lines[1][5:].strip()
            continue
        if not any(r):
            continue
        if not re.fullmatch(r'\d+', r[col['번호']]) or not r[col['영어']] or not r[col['단어 뜻']]:
            sys.exit(f'읽을 수 없는 줄: {r}')
        cur = {'n': int(r[col['번호']]), 'en': r[col['영어']], 'ko': r[col['단어 뜻']], 'gl': r[col['뜻 풀이']]}
        items.append(cur)
    missing = [it['n'] for it in items if not it.get('ex')]
    if missing:
        sys.exit(f'예문이 없는 번호: {missing[:10]}')

    out = openpyxl.Workbook()
    o = out.active
    o.title = '단어장'
    for line in pre[:2]:
        o.append([line])
    o.append(['번호', '영어', '단어 뜻', '참고'])
    changed = {'head': [], 'meaning': 0}
    shown = []
    for it in items:
        en, ko = fix_head(it['en']), fix_meaning(it['ko'])
        if ke_left(ko):
            shown.append(f"{it['n']} {it['en']}: {ke_left(ko)}")
        if en != it['en']:
            changed['head'].append(f"{it['n']} {it['en']}")
        if ko != it['ko']:
            changed['meaning'] += 1
        for part in (it['ex'], it['tr']):  # 참고 칸은 ' / '·' — '에서 줄이 갈리므로 예문 안에 있으면 안 됨
            if re.search(r'\s[/—–]\s', part):
                sys.exit(f"{it['n']}번 예문·해석에 ' / '나 ' — '가 있어 (참고 칸에서 줄이 갈림): {part}")
        note = ' / '.join(x for x in (it['gl'], '예문: ' + it['ex'], '해석: ' + it['tr']) if x)
        o.append([it['n'], en, ko, note])
    out.save(dst)
    print(f'{dst}: {len(items)}개 (번호 {items[0]["n"]}~{items[-1]["n"]}) · 뜻 풀이 {sum(1 for it in items if it["gl"])}개')
    print(f"  표제어 '/' → '／' {len(changed['head'])}개: {changed['head']}")
    print(f"  뜻 칸 괄호 바꾼 것 {changed['meaning']}개")
    if shown:  # 괄호 밖에 영어가 적힌 뜻 — 표제어가 보이면 답을 흘리니 단어장 쪽에서 괄호 안으로 옮김
        print(f'  ! 한→영 문제 화면에 영어가 남는 뜻 {len(shown)}개: {shown[:10]}' + (' …' if len(shown) > 10 else ''))
    else:
        print('  한→영 문제 화면에 영어가 남는 뜻 0개')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    convert(sys.argv[1], sys.argv[2])
