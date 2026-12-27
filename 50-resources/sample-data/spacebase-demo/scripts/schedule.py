"""공정표(input/schedule.csv)를 읽고 앞뒤 관계 · 휴일 · 대금 조건을 확인한다. 사용: schedule.py [모델.json]"""
import csv, re, sys
from datetime import date, timedelta
import estimate_engine as EE
import model_lib as L

CSV = L.ROOT / 'input/schedule.csv'
SPAN = EE.STAGES[-1][3]


def qty_text(t, qty):
    def one(m):
        v = sum(qty.get(c, 0) for c in m[1].split('+'))
        return f'{v:,.{int(m[2])}f}'
    return re.sub(r'\{([^:}]+):(\d)\}', one, t)


def load(lines):
    qty = {}
    for l in lines:
        qty[l['code']] = qty.get(l['code'], 0) + l['qty']
    tasks, off = [], []
    with open(CSV, encoding='utf-8-sig', newline='') as f:
        for r in csv.DictReader(f):
            n = int(r['기간(일)'])
            if r['구분'] == '휴일':
                a = date.fromisoformat(r['시작'])
                off.append({'name': r['공정'], 'a': a, 'b': a + timedelta(days=n - 1)})
                continue
            a = EE.START + timedelta(days=int(r['시작']) - 1)
            tasks.append({'id': r['번호'], 'group': r['구분'], 'name': r['공정'], 'a': a, 'b': a + timedelta(days=n - 1), 'pred': [x for x in r['선행'].split(';') if x], 'qty': qty_text(r['수량'], qty), 'who': r['맡는 곳'], 'stage': int(r['대금 조건'])})
    return tasks, off


def rest(d, off):
    return d.weekday() == 6 or any(o['a'] <= d <= o['b'] for o in off)


def workdays(a, b, off):
    return sum(not rest(a + timedelta(days=i), off) for i in range((b - a).days + 1))


def check(tasks, off):
    by, bad = {t['id']: t for t in tasks}, []
    end = EE.START + timedelta(days=SPAN)
    for t in tasks:
        if rest(t['a'], off):
            bad.append(f"{t['id']} {t['name']}: 쉬는 날({t['a']})에 시작")
        if t['b'] >= end:
            bad.append(f"{t['id']} {t['name']}: 인도일({end})을 넘김")
        for p in t['pred']:
            if p not in by:
                bad.append(f"{t['id']}: 없는 선행 공정 {p}")
            elif by[p]['b'] >= t['a']:
                bad.append(f"{t['id']} {t['name']}: 앞 공정 {p}이 {by[p]['b']}에 끝나는데 {t['a']}에 시작")
        due = EE.START + timedelta(days=EE.STAGES[t['stage']][3])
        if t['b'] >= due:
            bad.append(f"{t['id']} {t['name']}: {EE.STAGES[t['stage']][0]} 지급일({due})까지 끝나지 않음")
    return bad


def slack(tasks, off):
    """공정마다 인도일을 미루지 않고 늦출 수 있는 작업일 수."""
    end = EE.START + timedelta(days=SPAN)
    left = {}
    for t in sorted(tasks, key=lambda t: t['a'], reverse=True):
        nxt = [s for s in tasks if t['id'] in s['pred']]
        gap = lambda d: workdays(t['b'] + timedelta(days=1), d - timedelta(days=1), off)
        left[t['id']] = min([gap(s['a']) + left[s['id']] for s in nxt] or [gap(end)])
    return left


if __name__ == '__main__':
    m = L.load(sys.argv[1] if len(sys.argv) > 1 else L.MODEL)
    T, H = load(EE.build(m, L.prices())[0])
    bad, S = check(T, H), slack(T, H)
    for t in T:
        print(t['id'], f"{t['a']:%m/%d}~{t['b']:%m/%d}", f"작업일 {workdays(t['a'], t['b'], H):2d} 여유 {S[t['id']]:2d}", t['name'], '|', t['qty'], '|', t['who'])
    print('\n'.join('FAIL ' + b for b in bad) or f'PASS 공정 {len(T)}개')
    sys.exit(bool(bad))
