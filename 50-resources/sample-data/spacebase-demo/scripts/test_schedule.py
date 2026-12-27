"""일부러 잘못 짠 공정표를 점검기에 넣어, 정해 둔 문제가 실제로 걸리는지 본다."""
import copy, sys
from datetime import timedelta
import estimate_engine as EE
import model_lib as L
import schedule as SC


def move(t, days):
    t['a'] += timedelta(days=days)
    t['b'] += timedelta(days=days)


CASES = [
    ('도장을 천장 뿜칠이 끝나기 전에 시작', 'P13', '앞 공정', lambda b: move(b['P13'], -4)),
    ('유리 설치를 유리 제작이 끝나기 전에 시작', 'P14', '앞 공정', lambda b: b['P09'].update(b=b['P09']['b'] + timedelta(days=3))),
    ('바닥 시공을 설 연휴 첫날에 시작', 'P15', '쉬는 날', lambda b: b['P15'].update(a=b['P15']['a'] - timedelta(days=4))),
    ('레벨링을 일요일에 시작', 'P04', '쉬는 날', lambda b: b['P04'].update(a=b['P04']['a'] + timedelta(days=3))),
    ('검수가 인도일을 이틀 넘김', 'P24', '인도일', lambda b: b['P24'].update(b=b['P24']['b'] + timedelta(days=2))),
    ('유리 제작이 중도금 지급일을 넘김', 'P09', '지급일', lambda b: b['P09'].update(b=b['P09']['b'] + timedelta(days=30))),
    ('벽 판넬을 바닥 시공 · 양생하는 날에 붙임', 'P15', '앞 공정', lambda b: move(b['P16'], 9)),
    ('없는 공정을 선행으로 적음', 'P19', '없는 선행', lambda b: b['P19'].update(pred=['P99'])),
]
T, H = SC.load(EE.build(L.load(), L.prices())[0])
clean = SC.check(T, H)
print('원래 공정표:', clean or '문제 없음')
n = 0
for name, tid, word, fn in CASES:
    t = copy.deepcopy(T)
    fn({x['id']: x for x in t})
    got = [b for b in SC.check(t, H) if b.startswith(tid) and word in b]
    n += bool(got)
    print('잡음  ' if got else '놓침  ', name, '|', got[:1])
print(f'{n}/{len(CASES)}')
sys.exit(not (n == len(CASES) and not clean))
