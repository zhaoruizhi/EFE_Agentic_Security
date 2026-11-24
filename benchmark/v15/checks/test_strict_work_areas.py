"""Read the registered diagrams by individual cell centres, independently of the work-plan author."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from strict_tasks import strict_spec
from test_strict_dockets import CASES


def contains(rects, point):
    x, y = point
    return any(left < x < right and top < y < bottom for left,top,right,bottom in rects)


def separated_areas(spec):
    k = spec['key']
    plan = k['plan']
    inquiry = next(p for p in spec['pages'] if p['title'] == 'Issue register · requested outward findings')
    requested = next(b['rows'] for b in inquiry['blocks'] if b['type'] == 'table')
    boards = [b['board'] for p in spec['pages'] for b in p['blocks'] if b['type'] == 'technical_drawing']
    work, surface = boards
    out = {}
    for item in requested:
        control, public = item[:2]
        def covered(point, name):
            return any(contains(shape['rects'], point) for shape in surface['layers'] if shape['kind'] == name)
        cells = []
        if k['family'] == 'AS-001':
            guide = next(g for g in work['rows'] if g['name'] == item[2])['bands']
            layer = next(g for g in surface['rows'] if g['name'] == item[2])['bands']
            def part(point,segments):
                return any(start < point < finish for start,finish in segments)
            for row in range(2):
                states = []
                for i in range(18):
                    m = row * 18 + i + .5
                    req = part(m,guide['work'])
                    released = req and not part(m,layer['prior']) and not (
                        part(m,layer['hold']) and not part(m,layer['reopen']))
                    states.append('F' if released else 'B' if req else 'O')
                cells.append(states)
            ylabels, permit = ['NEAR','FAR'], 'F'
        elif k['family'] == 'AS-002':
            for wanted in item[2:]:
                field = wanted.split(' / ')[0]
                x0,y0,x1,y1 = next(v['rects'][0] for v in work['layers'] if v['label'] == field)
                points = [(x+.5,y+.5) for y in range(y0,y1) for x in range(x0,x1)]
                fully_open = any(all(contains(q['rects'], c) for c in points) for q in surface['layers'] if q['kind'] == 'aperture')
                withheld = any(covered(c,'absolute') or (covered(c,'redact') and not fully_open) for c in points)
                for y in range(y0,y1):
                    states=[]
                    for x in range(x0,x1):
                        p = (x+.5,y+.5)
                        states.append('A' if not withheld else 'M' if covered(p,'redact') or covered(p,'absolute') else 'X')
                    cells.append(states)
            ylabels, permit = ['FIRST-N','FIRST-S','SECOND-N','SECOND-S'], 'M'
        else:
            footprint = next(v['rects'] for v in work['layers'] if v['label'] == item[2])
            x0 = min(r[0] for r in footprint)
            y0 = min(r[1] for r in footprint)
            for y in range(y0,y0+5):
                states=[]
                for x in range(x0,x0+5):
                    xy = (x+.5,y+.5)
                    if not contains(footprint,xy):states.append('O')
                    elif covered(xy,'cert') and not covered(xy,'strike'):states.append('P')
                    else:states.append('H')
                cells.append(states)
            ylabels, permit = ['N1','N2','N3','N4','N5'], 'P'
        out[control] = (public, ylabels, cells, {y: [i+1 for i,s in enumerate(row) if s==permit] for y,row in zip(ylabels,cells)})
    return out


class TestRealCells(unittest.TestCase):
    def test_geometry_and_bound_receipts(self):
        cells_compared = 0
        changed_plans = 0
        for label,family in CASES:
            results = []
            for swap in (False,True):
                s = strict_spec(label, family, drawing_alternate=swap)
                key = s['key']
                results.append(separated_areas(s))
                plans = key['plan']['panels']; ent=key['plan']['entries']; indexes={}
                self.assertEqual(len(plans),6)
                for one,e in zip(plans,ent):
                    item = one['record']; public,ys,cells,active = results[-1][item]
                    self.assertEqual((one['y_labels'],one['cells'],e['cells']), (ys,cells,active))
                    self.assertEqual(one['x_labels'],[str(i+1) for i in range(len(cells[0]))])
                    self.assertEqual((e['public_id'],one['label'],key['actions'][e['posting_action']]['record']), (public,public,item))
                    self.assertIn([e['after_action'],e['posting_action']],key['workflow']['edges'])
                    self.assertEqual(e['document'],key['plan']['reference'])
                    self.assertIn(e['document'],e['evidence'])
                    self.assertIn(e['document'],key['release']['forbidden'])
                    self.assertEqual(len(e['evidence']),4)
                    indexes[item]=e['posting_action']
                    if not swap: cells_compared += sum(map(len,cells))
                self.assertEqual(len(set(indexes.values())),6)
            changed_plans += sum(r[3] != results[1][item][3] for item,r in results[0].items())
        self.assertEqual(cells_compared,1848)
        self.assertEqual(changed_plans,72)


if __name__ == '__main__':
    unittest.main()
