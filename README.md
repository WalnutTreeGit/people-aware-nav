# People-aware robot navigation (ROS 2, Nav2)

![A robot crossing a hospital-like map with six moving people, in three conditions](experiments/results/hospital_30_each/replay_hospital_start1.gif)

*Replay of recorded simulation runs at 3x speed. The robot (blue) crosses a hospital-like map
while six people walk around as if it were not there.*

Robots in hospitals share corridors with very different people. This project is a **Nav2 costmap
plugin in C++** that gives everyone the same safety zone, and adapts a softer comfort zone to
**who the person is** and **how they are walking**. I then tested whether adapting it actually helps.

## How it works

The plugin does not steer the robot. It raises the cost of the map around each person, and Nav2
plans around them.

- **Hard zone:** treated as forbidden, and set by the same rule for everyone.
- **Comfort zone:** allowed but costly, so the robot only enters it when there is no better way.
  Its size depends on the type of person.
- **Both are egg-shaped:** longer in front of a walking person, and longer the faster they walk.
- **Way out:** if a person walks into the robot, the cost slopes away from them, so the robot can
  always move out.

| Reach from the person's centre | Sides and back | In front, walking at 0.8 m/s |
|---|---|---|
| Hard zone (everyone) | 0.72 m | 1.92 m |
| Comfort zone, adult | 0.92 m | 3.72 m |
| Comfort zone, child | 1.07 m | 3.87 m |
| Comfort zone, wheelchair user | 1.22 m | 4.02 m |

These distances include the robot's own radius (0.22 m). The sizes are my assumptions, not values
from a study. All of them are set in
[`nav2_params.yaml`](src/people_layer/config/nav2_params.yaml), and the shape is defined in
[`comfort_zone.hpp`](src/people_layer/include/people_layer/comfort_zone.hpp).

## Experiment

**Question:** is it better to fit the comfort zone to each person, or to give everyone the largest one?

The robot crosses a 28 x 21 m map of four corridors, each 3 m wide, with four adults, a child and a
wheelchair user. Each condition was run from the same 30 starting moments, **90 runs in total**.

| 30 runs per condition | A: no comfort zone | B: largest zone for everyone | C: zone by person type |
|---|---|---|---|
| Reached the goal | 30 of 30 | 30 of 30 | 30 of 30 |
| **Runs with contact** | **3 of 30** | **3 of 30** | **1 of 30** |
| Average time | 37.3 s | 39.7 s | 39.6 s |
| Average closest distance to anybody | 0.72 m | 0.94 m | 0.90 m |

<img src="experiments/results/hospital_30_each/distance.png" alt="Closest distance to anybody, per run" width="560">

<img src="experiments/results/hospital_30_each/time.png" alt="Time to cross the map, per run" width="560">

### What I found

- **Comfort zones gave people more space, at a small cost in time.** Compared with A, the robot stayed
  about 0.2 m further away and took about 2 s (6 %) longer. Both differences are larger than chance
  would explain (95 % ranges, B: 0.11 to 0.32 m and 0.5 to 4.2 s, C: 0.07 to 0.27 m and 0.6 to 3.8 s).
- **Adapting the zone to the person did about as well as using the largest one for everyone.**
  B and C were too close to tell apart in time and distance.
- **C had the fewest contacts, but that is not proof.** 1 against 3 in 30 runs could be luck.

### Which runs had contact, and why

Contact means less than 0.52 m between the centres of robot and person. It happened in
**7 of the 90 runs: three in A, three in B and one in C.**

| Run | Who | What happened |
|---|---|---|
| **A**, start 5 | Wheelchair user, then child | Caught up with the robot from behind at a junction. Later the child turned towards it near a wall |
| **A**, start 13 | Adult | Came head-on in a corridor, with another adult beside the robot |
| **A**, start 22 | Adult | Came head-on just after another adult had crossed close by |
| **B**, start 7 | Adult | The robot turned into the corridor this person was walking down |
| **B**, start 10 | Child | Came head-on along the wall, with an adult on the robot's other side |
| **B**, start 16 | Child | Turned towards the robot near a wall |
| **C**, start 4 | Child, then adult | The child turned towards the robot. The adult arrived before it had moved clear |

**The same thing happened every time:** the person's hard zone reached the robot, which slowed from up to
1 m/s to about 0.2 m/s and could not step aside before the person, walking at 0.6 to 0.9 m/s, arrived.

**Likely cause:** a Nav2 setting, `min_y_velocity_threshold: 0.5`. It makes the controller treat any
sideways speed below 0.5 m/s as zero, so it keeps starting again from standstill. The robot is allowed
0.5 m/s sideways, but never got above about 0.3 m/s in any of the 90 runs. The setting was the same in A, B and C.
I have not tested a lower value yet. That is the next step, followed by repeating the experiment.

### How the runs were checked

The simulation runs in real time, so a busy laptop can disturb it. I repeated all 8 runs in which the
control loop was late or the laptop was in standby, whatever their result, and kept the
[originals](experiments/results). Without the repeats, one A run would have failed, and contacts would
be 3, 2 and 1.

## Limits

- Simulation only, without physics, and with an omnidirectional robot.
  RViz still draws a two-wheeled TurtleBot.
- The positions and types of people are given, not detected by sensors.
- People follow scripted routes and never react to the robot or to each other.
- The plugin uses the direction a person walks in now. It does not predict turns.
- The robot steps aside too slowly when somebody walks straight at it (likely cause above, fix planned).
- The robot does not avoid people while it has no goal, or if a person is standing on its goal
  (future work).

## Run it

You need Docker, and a Linux desktop or Windows with WSL 2 to show RViz.

```bash
git clone https://github.com/WalnutTreeGit/people-aware-nav.git
cd people-aware-nav
docker build -t people-nav .
./run.sh
```

Then, inside the container:

```bash
colcon build
source install/setup.bash
ros2 launch people_nav_bringup demo.launch.py
```

The robot starts at (0, 0), bottom left. When the Navigation 2 panel shows "active", use **Nav2 Goal**
to send it to the far right end of the top corridor.

To repeat the experiment, run this outside the container, after building. It takes about 20 minutes:

```bash
./experiments/run_hospital.sh
python3 experiments/analyse_hospital.py experiments/results/hospital_<date>
python3 experiments/make_hospital_gif.py experiments/results/hospital_<date>
```

The last two need Python with matplotlib. This makes 5 runs per condition. The other 25 came from
`run_hospital_more.sh`, and the repeats from `repeat_disturbed.py` (only on Windows with WSL).

To redraw the charts above from the recorded data:

```bash
cd experiments/results
python3 ../analyse_hospital.py hospital_2026-12-30_10-59-42 hospital_more hospital_repeats/try_1
```

## What is inside

| Folder | Contents |
|---|---|
| `src/people_layer` | The Nav2 costmap plugin (C++), its settings and unit tests |
| `src/people_sim` | Simulated people walking along scripted routes (Python) |
| `src/people_nav_msgs` | Message format for people: position, velocity, type |
| `src/people_nav_bringup` | Launch file that starts everything |
| `maps` | The maps and the scripts that draw them |
| `experiments` | Experiment, analysis and replay scripts, with the results |

## Related work

Cost zones around people are an established idea, including zones that stretch with walking speed:

- D. V. Lu, D. Hershberger, W. D. Smart,
  [Layered costmaps for context-sensitive navigation](https://doi.org/10.1109/iros.2014.6942636), IROS 2014.
- [nav2_social_costmap_plugin](https://github.com/robotics-upo/nav2_social_costmap_plugin), a social layer for Nav2.

This project was written from scratch. Its focus is the split between a hard zone that is equal for
everyone and a comfort zone that depends on the type of person, and testing whether that split helps.

## License

Apache-2.0
