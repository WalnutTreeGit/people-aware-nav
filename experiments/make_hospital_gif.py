"""Replay one start of experiment 2, all three modes side by side.

  python3 experiments/make_hospital_gif.py <results folder> [<more folders>] [start number]

If a run is in several folders, the last one counts, as in analyse_hospital.py.
"""
import csv
import math
import os
import re
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Polygon
import numpy as np

ROBOT, INK, MUTED = '#257de0', '#191919', '#666666'
COLORS = {'adult': '#f47230', 'child': '#6a4ce2', 'wheelchair': '#00b894'}
TYPES = ['adult', 'wheelchair', 'adult', 'child', 'adult', 'adult']  # person 1 to 6
STEP, FPS = 0.3, 10    # 0.3 s per frame at 10 frames/s = 3x speed

args = sys.argv[1:]
start = args.pop() if args[-1].isdigit() else '1'
folders = [f.rstrip('/') for f in args]
folder = folders[0]          # where the GIF goes
if len(folders) > 1:
    folder = os.path.join(os.path.dirname(folders[0]), 'hospital_30_each')
    os.makedirs(folder, exist_ok=True)
params = open(os.path.join(folders[0], 'nav2_params.yaml')).read()


def setting(name):
    return float(re.search(rf'^\s*{name}: *([\d.]+)', params, re.M).group(1))


HARD = setting('person_radius') + 0.22 + setting('safety_margin')
HARD_T, COMFORT_T = setting('hard_front_time'), setting('comfort_front_time')
SIZE = {t: setting(t) for t in COLORS}
MODES = [('none', 'A: no comfort zone', lambda t: 0.0),
         ('uniform', 'B: largest zone for everyone', lambda t: max(SIZE.values())),
         ('adaptive', 'C: zone by person type', lambda t: SIZE[t])]


def egg(x, y, vx, vy, radius, front_time):
    """Zone outline, same shape as zoneReach() in comfort_zone.hpp."""
    a = np.linspace(0, 2 * np.pi, 80)
    front = radius + math.hypot(vx, vy) * front_time
    along = np.where(np.cos(a) > 0, front, radius) * np.cos(a)
    side, h = radius * np.sin(a), math.atan2(vy, vx)
    return np.column_stack([x + along * math.cos(h) - side * math.sin(h),
                            y + along * math.sin(h) + side * math.cos(h)])


tracks = {}
for mode, _, _ in MODES:
    name = f'track_hospital_{mode}_{start}.csv'
    place = [p for p in folders if os.path.exists(os.path.join(p, name))][-1]
    with open(os.path.join(place, name)) as f:
        next(f)
        tracks[mode] = np.array([[float(v) for v in r] for r in csv.reader(f)])

# Outline of the # shaped floor (see maps/make_hospital.py)
xs, ys = [-1, 6.5, 9.5, 16.5, 19.5, 27], [-6, -1.5, 1.5, 7.5, 10.5, 15]
FLOOR = [(xs[0], ys[1]), (xs[1], ys[1]), (xs[1], ys[0]), (xs[2], ys[0]), (xs[2], ys[1]),
         (xs[3], ys[1]), (xs[3], ys[0]), (xs[4], ys[0]), (xs[4], ys[1]), (xs[5], ys[1]),
         (xs[5], ys[2]), (xs[4], ys[2]), (xs[4], ys[3]), (xs[5], ys[3]), (xs[5], ys[4]),
         (xs[4], ys[4]), (xs[4], ys[5]), (xs[3], ys[5]), (xs[3], ys[4]), (xs[2], ys[4]),
         (xs[2], ys[5]), (xs[1], ys[5]), (xs[1], ys[4]), (xs[0], ys[4]), (xs[0], ys[3]),
         (xs[1], ys[3]), (xs[1], ys[2]), (xs[0], ys[2])]
HOLE = [(xs[2], ys[2]), (xs[3], ys[2]), (xs[3], ys[3]), (xs[2], ys[3])]

fig, axes = plt.subplots(1, 3, figsize=(13, 4.2), dpi=85)
art = {}
for ax, (mode, title, size) in zip(axes, MODES):
    ax.set_xlim(-1.4, 27.4)
    ax.set_ylim(-6.4, 15.4)
    ax.set_aspect('equal')
    ax.axis('off')
    ax.set_facecolor('white')
    floor = ax.add_patch(Polygon(FLOOR, fc='white', ec=INK, lw=1.8))
    ax.set_title(title, loc='left', fontsize=11, color=INK)
    ax.plot(26.3, 7.95, marker='x', color=INK, ms=7, mew=2, zorder=6)
    zones, bodies = [], []
    for kind in TYPES:
        for alpha in (0.20, 0.42):
            z = ax.add_patch(Polygon([[0, 0]], fc=COLORS[kind], alpha=alpha, lw=0))
            z.set_clip_path(floor)
            zones.append(z)
        bodies.append(ax.add_patch(Circle((0, 0), 0.38, color=COLORS[kind], zorder=4)))
    ax.add_patch(Polygon(HOLE, fc='white', ec=INK, lw=1.8, zorder=3))
    trail, = ax.plot([], [], color=ROBOT, lw=1.8, zorder=4)
    robot = ax.add_patch(Circle((0, 0), 0.38, color=ROBOT, zorder=5))
    clock = ax.text(-1, 14.9, '', fontsize=10, color=INK, va='top')
    art[mode] = zones, bodies, trail, robot, clock
fig.legend(handles=[Line2D([], [], marker='o', ls='', color=c, ms=8, label=n) for n, c in
                    [('robot', ROBOT)] + [(t if t != 'wheelchair' else 'wheelchair user', c)
                                          for t, c in COLORS.items()]],
           loc='lower left', ncol=4, frameon=False, fontsize=9.5, bbox_to_anchor=(0.01, 0.0))
fig.text(0.99, 0.03, f'Replay of recorded simulation runs (start {start}), 3x speed. '
         'Dark: hard zone. Light: comfort zone. Dots drawn larger than real size.',
         fontsize=9, color=MUTED, ha='right')
fig.tight_layout(rect=(0, 0.07, 1, 0.97))


def draw(frame):
    t = frame * STEP
    for mode, _, size in MODES:
        track = tracks[mode]
        zones, bodies, trail, robot, clock = art[mode]
        i = min(np.searchsorted(track[:, 0], t), len(track) - 1)
        row = track[i]
        trail.set_data(track[:i + 1, 1], track[:i + 1, 2])
        robot.center = row[1:3]
        for p, kind in enumerate(TYPES):
            x, y, vx, vy = row[3 + 4 * p:7 + 4 * p]
            zones[2 * p].set_visible(size(kind) > 0)
            zones[2 * p].set_xy(egg(x, y, vx, vy, HARD + size(kind), COMFORT_T))
            zones[2 * p + 1].set_xy(egg(x, y, vx, vy, HARD, HARD_T))
            bodies[p].center = (x, y)
        end = track[-1, 0]
        clock.set_text(f'finished: {end:.1f} s' if t >= end else f'{t:.1f} s')


frames = int(max(t[-1, 0] for t in tracks.values()) / STEP) + 12
out = os.path.join(folder, f'replay_hospital_start{start}.gif')
FuncAnimation(fig, draw, frames=frames).save(out, writer=PillowWriter(fps=FPS))
if os.environ.get('CHECK'):    # still frames, to check the drawing
    for t in os.environ['TIMES'].split():
        draw(int(float(t) / STEP))
        fig.savefig(os.path.join(os.environ['CHECK'], f'hospital_{t}.png'))
print(out)
