"""엑셀 견적서를 다시 읽어 수식을 직접 계산하고 CSV · 견적 엔진과 견준다. 사용: check_xlsx.py [모델.json] [견적 폴더] [엑셀 파일]"""
import csv
import sys
import zipfile
from pathlib import Path
import estimate_engine as EE
import make_xlsx as MX
import model_lib as L
import xlsx_calc

GROSS = '총 공사비 (부가세 별도)'
INPUT = 'FF0000FF'


def rows(p):
    return list(csv.DictReader(open(p, encoding='utf-8-sig', newline='')))


def col(b, sheet, c='A'):
    return {int(r[1:]): v for (s, r), v in b.cells.items() if s == sheet and r[0] == c and r[1:].isdigit()}


def table(b):
    lab = col(b, MX.SUM)
    out = {}
    for r, k in lab.items():
        out.setdefault(k, {c: b.get(MX.SUM, f'{c}{r}') for c in 'BCDEF'} | {'row': r})
    return out


def pays(b):
    r = [r for r, v in col(b, MX.PAY).items() if v == '계약금' or str(v).startswith('=$A')]
    top, low = min(r), [x for x in sorted(r) if x > min(r)]
    n = len(EE.STAGES)
    g = lambda r0, cs: [[b.get(MX.PAY, f'{c}{r0 + i}') for c in cs] for i in range(n + 1)]
    return g(top, 'FGH'), {k: g(low[0], cs) for k, cs in (('cool', 'FGH'), ('warm', 'IJK'), ('ve', 'LMN'))}, top


def check(path, mp, est, say=lambda *a: None):
    bad = []

    def ck(n, ok, d=''):
        say('OK  ' if ok else 'FAIL', n, d)
        if not ok:
            bad.append(n)
    try:
        b = xlsx_calc.Book(path)
        val, err = b.all()
    except xlsx_calc.XlError as e:
        return [f'수식을 읽지 못함: {e}']
    ck('수식 오류 0', not err, f'수식 {len(b.formulas)}개, 오류 {len(err)}개 {err[:2]}')
    if err:
        return bad
    raw = xlsx_calc.load_workbook(path, data_only=True)
    miss = [k for k, v in val.items() if not same(raw[k[0]][k[1]].value, v)]
    ck('파일에 저장된 값 = 다시 계산한 값', not miss, f'다른 칸 {len(miss)}개 {miss[:3]}')
    hard = [k for k, v in b.cells.items() if isinstance(v, (int, float)) and b.fonts[k] != INPUT]
    ck('입력 칸이 아닌데 숫자로 박힌 칸 0', not hard, hard[:4])
    m, p = L.load(mp), L.prices()
    ln, _, ov = EE.build(m, p)
    items, budget = EE.ve_items(ln), m['meta']['budget_krw']
    fit = EE.ve_plans(ln, ov, items, budget)[1]['ids']
    C = {k: rows(Path(est) / f) for k, f in (('cool', 'boq_cool_tech.csv'), ('warm', 'boq_warm_wood.csv'), ('ve', 'boq_warm_wood_ve.csv'))}
    amt = lambda r: int(r['금액(원)'])
    pick = lambda k, name: next(amt(r) for r in C[k] if r['품목'].startswith(name))
    T = table(b)
    for k, name in (('직접공사비', '직접공사비 합계'), ('현장 관리비', '현장 관리비'), ('산재 · 고용보험 · 안전관리비', '산재'), ('일반관리비 · 이윤', '일반관리비'), ('단수 정리', '단수 정리'), (GROSS, '총 공사비'), ('평당 단가', '평당 단가'), ('예산 대비 차액', '예산 2.5억 대비'), ('확인필요 합계', '이 가운데 확인필요')):
        a, z = [T[k][c] for c in 'CDE'], [pick(x, name) for x in C]
        ck(f'요약 {k} = CSV', a == z, f'{a}' if a == z else f'{a} ≠ {z}')
    for sh, k, c in ((MX.COOL, 'cool', 'G'), (MX.WARM, 'warm', 'J'), (MX.WARM, 've', 'K')):
        code = col(b, sh)
        start = min(r for r, v in code.items() if v == '코드')
        a = [(code[r], b.get(sh, f'{c}{r}')) for r in sorted(code) if r > start and '-' in str(code[r])]
        z = [(r['코드'], amt(r)) for r in C[k] if r['코드']]
        ck(f'{sh} 품목 줄마다 금액 = CSV ({k})', a == z, f'{len(a)}줄')
        nm = col(b, sh, 'B')
        a = [b.get(sh, f'{c}{r}') for r in sorted(nm) if str(nm[r]).startswith('소계')]
        ck(f'{sh} 공종 소계 = CSV ({k})', a == [amt(r) for r in C[k] if r['품목'] == '소계'], f'{len(a)}개')
    V = {}
    for r in rows(Path(est) / 've_proposal.csv'):
        if r['번호'].startswith('VE-'):
            V[r['번호']] = V.get(r['번호'], 0) + int(r['줄어드는 금액(원)'])
    vr = {v: r for r, v in col(b, MX.WARM).items() if str(v).startswith('VE-')}
    ck('VE 항목마다 줄어드는 금액 = CSV', {k: b.get(MX.WARM, f'J{r}') for k, r in vr.items()} == V, f'{len(vr)}개')
    P = rows(Path(est) / 'payment_schedule.csv')[:len(EE.STAGES) + 1]
    top, three, first = pays(b)
    for k, h in (('cool', 'Cool Tech'), ('warm', 'Warm Wood')):
        ck(f'대금 일정 = CSV ({k})', three[k] == [[int(r[f'{h} {x}(원)']) for x in ('공급가', '부가세', '합계')] for r in P], '')
    day = [b.get(MX.PAY, f'E{first + i}') for i in range(len(EE.STAGES))]
    ck('대금 예정일 = CSV', [(xlsx_calc.EPOCH + xlsx_calc.dt.timedelta(days=int(d))).date().isoformat() for d in day] == [r['예정일'] for r in P[:-1]], '')
    ck('계약할 안의 대금 = 세 안 비교의 같은 안', top == three['ve'], '')
    tests = [v for v in (b.get(MX.SUM, f'F{r}') for r in col(b, MX.SUM, 'F')) if v in ('맞음', '확인', '수량이 다름')]
    ck('요약 시트의 검산 5개', tests == ['맞음'] * 5, tests)

    total = lambda x, mood: EE.total(x, ov, mood)[3]
    plan = lambda ids: total(EE.ve_apply(ln, items, ids), 'warm')

    def live(edits, c, want):
        keep = [(s, r, b.cells.get((s, r))) for s, r, _ in edits]
        for e in edits:
            b.set(*e)
        try:
            t = table(b)
            q = pays(b)
            got, pay = t[GROSS][c], q[1][{'C': 'cool', 'D': 'warm', 'E': 've'}[c]]
            return got == want and [r[0] for r in pay[:-1]] == EE.split(want) and t['예산 대비 차액'][c] == want - budget
        except xlsx_calc.XlError:
            return False
        finally:
            for e in keep:
                b.set(*e)
    sw = lambda on: [(MX.WARM, f'D{vr[v["id"]]}', MX.ON if v['id'] in on else MX.OFF) for v in items]
    ids = [v['id'] for v in items]
    combos = [[], fit, ids] + [[i] for i in ids] + [[x for x in ids if x != i] for i in ids]
    no = [c for c in combos if not live(sw(c), 'E', plan(c))]
    ck('VE를 껐다 켠 조합마다 총액 · 예산 차액 · 대금 = 견적 엔진', not no, f'{len(combos)}가지')
    fail, n = [], 0
    code = {s: [r for r, v in sorted(col(b, s).items()) if '-' in str(v) and not str(v).startswith(('VE-', 'GC-')) and v != '코드'] for s in (MX.COOL, MX.WARM)}
    for i in range(0, len(ln), 7):
        for s, c, mood, pc in ((MX.COOL, 'C', 'cool', 'F'), (MX.WARM, 'D', 'warm', 'F')):
            r = code[s][i]
            for edit, new in (((s, f'{pc}{r}', ln[i][mood] + 7000), {mood: ln[i][mood] + 7000}), ((s, f'D{r}', ln[i]['qty'] + 3), {'qty': ln[i]['qty'] + 3})):
                n += 1
                if not live([edit], c, total([{**l, **new} if j == i else l for j, l in enumerate(ln)], mood)):
                    fail.append((s, r, edit[1]))
    ck('단가 · 수량 한 칸을 바꾸면 총액 · 대금까지 따라감', not fail, f'{n}번 {fail[:3]}')
    k = T['현장 관리비 비율']['row']
    o2 = [{**o, 'cool': 6.0} if o['code'] == 'GC-SM' else o for o in ov]
    ck('제경비 비율을 바꾸면 총액이 따라감', live([(MX.SUM, f'C{k}', .06)], 'C', EE.total(ln, o2, 'cool')[3]), '4.5% → 6%')
    with zipfile.ZipFile(path) as z:
        ws = [z.read(f'xl/worksheets/sheet{i}.xml').decode() for i in range(1, len(b.names) + 1)]
        areas = z.read('xl/workbook.xml').decode().count('_xlnm.Print_Area')
    ck('시트마다 A4 · 너비 맞춤 · 인쇄 영역', all('paperSize="9"' in w and 'fitToPage="1"' in w for w in ws) and areas == len(ws) == 5, f'{len(ws)}장')
    ck('틀 고정 · 고르기 목록', sum('state="frozen"' in w for w in ws) >= 4 and ws[2].count('<dataValidation ') == 1 and ws[3].count('<dataValidation ') == 2, '')
    return bad


def same(a, v):
    if isinstance(a, xlsx_calc.dt.datetime):
        a = (a - xlsx_calc.EPOCH).days
    if isinstance(v, (int, float)) and isinstance(a, (int, float)):
        return abs(a - v) < 1e-6
    return (a or '') == (v or '')


if __name__ == '__main__':
    a = sys.argv[1:]
    mp = a[0] if a else L.MODEL
    est = Path(a[1]) if len(a) > 1 else L.ROOT / 'outputs/estimate'
    bad = check(a[2] if len(a) > 2 else est / MX.NAME, mp, est, print)
    print('RESULT', 'OK' if not bad else f'{len(bad)} problems')
    sys.exit(bool(bad))
