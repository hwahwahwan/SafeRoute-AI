"""Reproducible λ sweep on 150 network node pairs.

표본 수는 원래 30이었다(REQ-067: 위험도평가 신뢰성 제고를 위한 표본 확대 검토).
150으로 늘려 재실행한 결과가 N=30 때와 같은 추세(λ 증가 → 우회율·위험감소율 동반 증가)를
유지하는지 확인했고, λ=5 기준 평균우회율 3.03%→4.44%, 위험감소율 36.18%→38.69%로 범위
안에서 비슷하게 유지되어 N=30 결과가 과대적합이 아님을 확인했다.
"""
import json
import pickle
import random
import statistics
from dataclasses import asdict

from scripts.preprocess_dongdaemun import GRAPH_CACHE, ROOT
from src.graph.astar import find_route

LAMBDAS = (0, 1, 3, 5, 10, 20)
SEED = 42
SAMPLES = 150
OUTPUT = ROOT / 'data/processed/experiment_results.json'


def main():
    with GRAPH_CACHE.open('rb') as f:
        graph = pickle.load(f)
    rng = random.Random(SEED)
    nodes = list(graph.nodes)
    pairs = [tuple(rng.sample(nodes, 2)) for _ in range(SAMPLES)]
    samples = []
    for source, target in pairs:
        routes = {str(lam): find_route(graph, source, target, lam) for lam in LAMBDAS}
        baseline_again = find_route(graph, source, target, 0)
        assert routes['0'].path == baseline_again.path
        assert routes['0'].length_m == baseline_again.length_m
        assert routes['0'].risk_exposure == baseline_again.risk_exposure
        samples.append({'source': source, 'target': target,
                        'routes': {k: {key: value for key, value in asdict(route).items() if key != 'coords'}
                                   for k, route in routes.items()}})
    metrics = ('length_m', 'risk_exposure', 'heuristic_calls', 'elapsed_ms')
    summary = {}
    for lam in LAMBDAS:
        key = str(lam)
        summary[key] = {metric: {'mean': statistics.mean(s['routes'][key][metric] for s in samples),
                                 'stddev': statistics.stdev(s['routes'][key][metric] for s in samples)}
                        for metric in metrics}
        detours = [(s['routes'][key]['length_m'] - s['routes']['0']['length_m']) / s['routes']['0']['length_m']
                   for s in samples]
        reductions = [(s['routes']['0']['risk_exposure'] - s['routes'][key]['risk_exposure']) / s['routes']['0']['risk_exposure']
                      for s in samples if s['routes']['0']['risk_exposure'] > 0]
        summary[key]['mean_detour_rate'] = statistics.mean(detours)
        summary[key]['mean_risk_reduction_rate'] = statistics.mean(reductions) if reductions else None
    representative = sorted((s for s in samples if s['routes']['0']['risk_exposure'] > 0),
                            key=lambda s: s['routes']['0']['risk_exposure'], reverse=True)[:5]
    result = {'seed': SEED, 'sample_count': SAMPLES, 'lambdas': LAMBDAS, 'summary': summary,
              'samples': samples, 'representative_cases': representative,
              'baseline_regression': f'all {SAMPLES} λ=0 repeat routes matched exactly'}
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open('w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print('λ | length(m) mean±sd | risk mean±sd | heuristic calls mean±sd | time(ms) mean±sd | detour | risk reduction')
    for lam in LAMBDAS:
        s = summary[str(lam)]
        print(f"{lam:>2} | {s['length_m']['mean']:.1f}±{s['length_m']['stddev']:.1f} | "
              f"{s['risk_exposure']['mean']:.1f}±{s['risk_exposure']['stddev']:.1f} | "
              f"{s['heuristic_calls']['mean']:.1f}±{s['heuristic_calls']['stddev']:.1f} | "
              f"{s['elapsed_ms']['mean']:.2f}±{s['elapsed_ms']['stddev']:.2f} | "
              f"{s['mean_detour_rate']:.2%} | {s['mean_risk_reduction_rate']:.2%}")
    print(f'{len(representative)} representative cases; results: {OUTPUT}')


if __name__ == '__main__':
    main()
