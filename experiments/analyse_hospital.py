"""Summarise experiment 2 (hospital map) and draw its charts. Run in the WSL terminal:

  python3 experiments/analyse_hospital.py <results folder> [<more folders>]

With several folders the runs are combined. If a run appears twice, the later folder counts,
so give the folders with repeated runs last. The charts then go to results/hospital_30_each.
"""
import csv
import math
import os
import random
import re
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

TYPES = ['adult', 'wheelchair', 'adult', 'child', 'adult', 'adult']  # person 1 to 6
MODES = [('none', 'A: no comfort zone', '#257de0'),
         ('uniform', 'B: largest zone for everyone', '#f47230'),
         ('adaptive', 'C: zone by person type', '#00b894')]
CONTACT = 0.52   # person radius 0.30 + robot radius 0.22
INK, MUTED = '#191919', '#666666'

folders = [f.rstrip('/') for f in sys.argv[1:]]
folder = folders[0]          # where the charts go
if len(folders) > 1:
    folder = os.path.join(os.path.dirname(folders[0]), 'hospital_30_each')
    os.makedirs(folder, exist_ok=True)
params = open(os.path.join(folders[0], 'nav2_params.yaml')).read()


def setting(name):
    return float(re.search(rf'^\s*{name}: *([\d.]+)', params, re.M).group(1))


HARD = setting('person_radius') + 0.22 + setting('safety_margin')
FRONT = setting('comfort_front_time')
SIZE = {t: setting(t) for t in ('adult', 'child', 'wheelchair')}


def reach(dx, dy, vx, vy, radius, front_time):
    """Same egg shape as zoneReach() in comfort_zone.hpp."""
    d, speed = math.hypot(dx, dy), math.hypot(vx, vy)
    if d < 1e-6 or speed < 0.01:
        return radius
    ahead = (dx * vx + dy * vy) / (d * speed)
    side = (dy * vx - dx * vy) / (d * speed)
    if ahead <= 0:
        return radius
    return 1 / math.hypot(ahead / (radius + speed * front_time), side / radius)


source = {}     # run name -> (its row in results.csv, its folder)
for place in folders:
    with open(os.path.join(place, 'results.csv')) as f:
        for r in csv.DictReader(f):
            source[r['run']] = (r, place)

runs = []
for r, place in source.values():
    mode, number = r['run'].rsplit('_', 1)
    with open(os.path.join(place, f"track_hospital_{r['run']}.csv")) as g:
        next(g)
        track = [[float(v) for v in row] for row in csv.reader(g)]
    closest = {t: 99.0 for t in SIZE}
    inside = {t: 0.0 for t in SIZE}   # seconds in the comfort zone that FITS the person
    touched = set()
    for a, b in zip(track, track[1:]):
        for p, kind in enumerate(TYPES):
            x, y, vx, vy = b[3 + 4 * p:7 + 4 * p]
            dx, dy = b[1] - x, b[2] - y
            d = math.hypot(dx, dy)
            closest[kind] = min(closest[kind], d)
            if d < CONTACT:
                touched.add(p + 1)
            if d < reach(dx, dy, vx, vy, HARD + SIZE[kind], FRONT):
                inside[kind] += b[0] - a[0]
    runs.append({'mode': mode, 'n': int(number), 'success': int(r['success']),
                 'time': float(r['time_s']), 'still': float(r['time_still_s']),
                 'contact': float(r['contact_time_s']), 'touched': sorted(touched),
                 'nearest': min(closest.values()), 'closest': closest, 'inside': inside})


def average(values):
    return sum(values) / len(values)


print('mode      n ok time  still contact touched  nearest  adult child wheelchair | in own zone (s)')
for r in runs:
    print(f"{r['mode']:9} {r['n']} {r['success']} {r['time']:6.1f} {r['still']:5.1f} {r['contact']:5.2f}"
          f"  {str(r['touched']):8} {r['nearest']:5.2f}  "
          + ' '.join(f"{r['closest'][t]:5.2f}" for t in ('adult', 'child', 'wheelchair')) + ' | '
          + ' '.join(f"{r['inside'][t]:5.1f}" for t in ('adult', 'child', 'wheelchair')))
print()
for mode, _, _ in MODES:
    m = [r for r in runs if r['mode'] == mode]
    print(f"{mode:9} reached {sum(r['success'] for r in m)}/{len(m)}  "
          f"runs with contact {sum(bool(r['touched']) for r in m)}  "
          f"time {average([r['time'] for r in m if r['success']]):.1f}  still {average([r['still'] for r in m]):.1f}  "
          f"nearest {average([r['nearest'] for r in m]):.2f}  in own zone "
          + ' '.join(f"{t} {average([r['inside'][t] for r in m]):.1f}" for t in SIZE))


def compare(first, second):
    """Second minus first, from the same starts, with a 95 % range (paired bootstrap)."""
    a = {r['n']: r for r in runs if r['mode'] == first}
    b = {r['n']: r for r in runs if r['mode'] == second}
    text = f'{second} minus {first}:'
    rng = random.Random(1)
    for key in ('time', 'nearest'):
        d = [b[n][key] - a[n][key] for n in a
             if n in b and (key != 'time' or a[n]['success'] and b[n]['success'])]
        means = sorted(average(rng.choices(d, k=len(d))) for _ in range(10000))
        text += (f'  {key} {average(d):+.2f} (95 % {means[250]:+.2f} to {means[9749]:+.2f},'
                 f' {sum(v > 0 for v in d)} of {len(d)} higher)')
    only_a = sum(bool(a[n]['touched']) and not b[n]['touched'] for n in a if n in b)
    only_b = sum(bool(b[n]['touched']) and not a[n]['touched'] for n in a if n in b)
    total = only_a + only_b     # exact McNemar test
    chance = min(1.0, 2 * sum(math.comb(total, k) for k in range(min(only_a, only_b) + 1)) / 2 ** total)
    print(text + f'  contact only in {first} {only_a}, only in {second} {only_b}, p = {chance:.3f}')


print()
for pair in (('none', 'uniform'), ('none', 'adaptive'), ('uniform', 'adaptive')):
    compare(*pair)


def spread(values, width):
    """Vertical offsets, so that dots with similar values sit beside each other."""
    placed = []
    for v in values:
        level = 0
        while any(o == level and abs(v - w) < width for w, o in placed):
            level = -level if level > 0 else 1 - level
        placed.append((v, level))
    return [level for _, level in placed]


def chart(key, title, axis_label, unit, digits, limits, filename, touching=False):
    plt.rcParams.update({'font.family': 'sans-serif', 'font.size': 11, 'text.color': INK})
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    for i, (mode, _, color) in enumerate(MODES):
        values = [r[key] for r in runs if r['mode'] == mode and (key != 'time' or r['success'])]
        mean = average(values)
        ax.plot([min(values), max(values)], [i, i], color=color, lw=8, alpha=0.2,
                solid_capstyle='round', zorder=1)
        offsets = spread(values, (limits[1] - limits[0]) * 0.017)
        step = min(0.09, 0.2 / max(1, max(map(abs, offsets))))
        ax.scatter(values, [i + step * o for o in offsets], s=85 if len(values) < 10 else 48, color=color, edgecolor='white',
                   linewidth=1.5 if len(values) < 10 else 0.8, zorder=3)
        ax.scatter([mean], [i - 0.27], s=60, marker='v', color=INK, zorder=4)
        ax.text(mean, i - 0.36, f'average {mean:.{digits}f} {unit}', ha='center',
                va='bottom', fontsize=10)
    if touching:
        ax.axvspan(limits[0], CONTACT, color='#eeeeee', lw=0, zorder=0)
        ax.text((limits[0] + CONTACT) / 2, 2.4, 'touching', ha='center', va='bottom',
                fontsize=10, color=MUTED)
    ax.set_title(title, loc='left', fontsize=13, fontweight='bold', pad=14)
    ax.set_xlabel(axis_label, color=MUTED)
    ax.set_xlim(*limits)
    ax.set_ylim(2.45, -0.7)
    ax.set_yticks(range(3))
    ax.set_yticklabels([label for _, label, _ in MODES])
    ax.tick_params(axis='y', length=0, labelcolor=INK)
    ax.tick_params(axis='x', color='#bbbbbb', labelcolor=MUTED)
    for side in ('top', 'left', 'right'):
        ax.spines[side].set_visible(False)
    ax.spines['bottom'].set_color('#bbbbbb')
    fig.text(0.02, 0.02, f'Each dot is one simulated run ({len(runs) // 3} per condition).',
             fontsize=9.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(os.path.join(folder, filename), dpi=150, facecolor='white')


times, near = [r['time'] for r in runs if r['success']], [r['nearest'] for r in runs]
chart('time', 'Time to cross the hospital map', 'seconds (further left is faster)', 's', 1,
      (min(times) - 3, max(times) + 3), 'time.png')
chart('nearest', 'Closest distance to anybody', 'metres, centre to centre (further right is more space)',
      'm', 2, (min(0.4, min(near) - 0.1), max(near) + 0.1), 'distance.png', touching=True)
