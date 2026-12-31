"""Repeat every hospital run that the laptop disturbed, whether its result was good or bad.

A run is disturbed if the control loop was late, or if Windows was in standby during it.
Start in the WSL terminal, NOT in the container:  python3 experiments/repeat_disturbed.py [--list]
Saved after every run. If it is interrupted, start it again and it continues.
"""
import csv
import fcntl
import glob
import os
import re
import subprocess
import sys

os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
RES = 'experiments/results/'
FIRST, MORE, AGAIN = (RES + n for n in ('hospital_2026-12-30_10-59-42', 'hospital_more', 'hospital_repeats'))
TRIES = 3


def standby():
    """Windows standby periods as (start, end), in seconds since 1970."""
    cmd = ('Get-WinEvent -FilterHashtable @{LogName="System"; ProviderName="Microsoft-Windows-Kernel-Power"; '
           'Id=506,507; StartTime=(Get-Date).AddHours(-12)} | sort RecordId | % { "$($_.Id) '
           '$(([DateTimeOffset]$_.TimeCreated).ToUnixTimeMilliseconds())" }')
    text = subprocess.run(['powershell.exe', '-NoProfile', '-Command', cmd],
                          capture_output=True, text=True).stdout
    periods, start = [], None
    for event, ms in re.findall(r'(506|507) (\d+)', text):
        if event == '506':
            start = int(ms) / 1000
        elif start is not None:
            periods.append((start, int(ms) / 1000))
            start = None
    return periods


def why_disturbed(folder, run, periods):
    log = open(f'{folder}/nav2_{run}.log', errors='replace').read()
    late = log.count('Control loop missed')
    begin = float(re.search(r'\[(\d{10}\.\d+)\]', log)[1])
    end = os.path.getmtime(f'{folder}/track_hospital_{run}.csv')
    asleep = any(a <= end and b >= begin for a, b in periods)
    return ', '.join(([f'{late} late'] if late else []) + (['standby'] if asleep else []))


def rows(folder):
    path = f'{folder}/results.csv'
    return list(csv.DictReader(open(path))) if os.path.exists(path) else []


def run_again(run, head_start, out):
    mode = run.split('_')[0]
    os.makedirs(out, exist_ok=True)
    script = f'''
source /opt/ros/jazzy/setup.bash; source /ws/install/setup.bash
sed -E 's/comfort_mode: "[a-z]*"/comfort_mode: "{mode}"/; s/^      robot_base_frame: base_link/&\\n      initial_transform_timeout: 60.0/' /ws/{FIRST}/nav2_params.yaml > /tmp/params.yaml
ros2 launch nav2_bringup tb3_loopback_simulation.launch.py use_rviz:=False map:=/ws/maps/hospital.yaml params_file:=/tmp/params.yaml > /ws/{out}/nav2_{run}.log 2>&1 &
python3 /ws/experiments/run_once.py {run} {head_start} /ws/{out} hospital 26.3 7.95'''
    subprocess.run(['timeout', '240', 'docker', 'run', '--rm', '--user', f'{os.getuid()}:{os.getgid()}',
                    '-e', 'HOME=/ws/.home', '-e', 'ROS_DOMAIN_ID=66', '-v', f'{os.getcwd()}:/ws',
                    'people-nav', 'bash', '-c', script])
    os.sync()


def main():
    listing = '--list' in sys.argv
    if not listing:
        lock = open(f'{MORE}/running.log')
        fcntl.flock(lock, fcntl.LOCK_EX)        # wait until the 75 runs are finished
        if len(rows(MORE)) != 75:
            sys.exit(f'Only {len(rows(MORE))} of 75 runs are saved: run run_hospital_more.sh again first')
    periods = standby()
    print(len(periods), 'standby periods')
    todo = []
    for folder in (FIRST, MORE):
        for r in rows(folder):
            reason = why_disturbed(folder, r['run'], periods)
            if reason:
                todo.append((r['run'], r['people_head_start_s'], reason))
                print(f"{r['run']}: {reason}")
    print(len(todo), 'runs to repeat', flush=True)
    if listing:
        return
    os.makedirs(AGAIN, exist_ok=True)
    with open(f'{AGAIN}/reasons.csv', 'w', newline='') as f:
        csv.writer(f).writerows([('run', 'people_head_start_s', 'why_repeated'), *todo])
    for run, head_start, _ in todo:
        for k in range(1, TRIES + 1):
            out = f'{AGAIN}/try_{k}'
            if not any(r['run'] == run for r in rows(out)):
                run_again(run, head_start, out)
            if any(r['run'] == run for r in rows(out)):
                reason = why_disturbed(out, run, standby())
                print(f'{run} try {k}: {reason or "undisturbed"}', flush=True)
                if not reason:
                    break
            else:
                print(f'{run} try {k}: no result', flush=True)
        else:
            print(f'{run}: STILL DISTURBED after {TRIES} tries', flush=True)
    print('Repeats finished')


main()
