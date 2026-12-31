"""One run of the corridor or hospital scenario, starting at (0, 0).

Usage (inside the container, with Nav2 already launched on maps/corridor.yaml):
  python3 run_once.py <run number> <head start of the people, s> <output folder>
"""
import csv
import math
import os
import sys
import time

import rclpy
from geometry_msgs.msg import PoseWithCovarianceStamped
from nav2_msgs.action import NavigateToPose
from people_sim.people_sim import PeopleSim
from rclpy.action import ActionClient
from rclpy.executors import SingleThreadedExecutor
from tf2_ros import Buffer, TransformException, TransformListener

TIMEOUT = 120.0     # seconds before a run counts as failed
CONTACT = 0.52      # person radius 0.30 + robot radius 0.22

run, head_start, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]
# Optional: another scenario and goal, for example: hospital 26 9
scenario = sys.argv[4] if len(sys.argv) > 4 else 'corridor'
goal_x, goal_y = map(float, sys.argv[5:7]) if len(sys.argv) > 6 else (12.0, 0.0)
rclpy.init(args=['--ros-args', '-p', f'scenario:={scenario}'])
node = rclpy.create_node('experiment')
executor = SingleThreadedExecutor()
executor.add_node(node)
tf = Buffer()
TransformListener(tf, node)


def spin(seconds):
    end = time.time() + seconds
    while time.time() < end:
        executor.spin_once(timeout_sec=0.02)


# Place the robot at (0, 0): the "2D Pose Estimate" click
pose_pub = node.create_publisher(PoseWithCovarianceStamped, '/initialpose', 10)
pose = PoseWithCovarianceStamped()
pose.header.frame_id = 'map'
pose.pose.pose.orientation.w = 1.0
start = time.time()
while not tf.can_transform('map', 'base_link', rclpy.time.Time()):
    if time.time() - start > 40:
        sys.exit('robot could not be placed')
    pose_pub.publish(pose)
    spin(0.3)

# Wait until Nav2 accepts goals: a goal is rejected until everything is active
client = ActionClient(node, NavigateToPose, 'navigate_to_pose')
goal = NavigateToPose.Goal()
goal.pose.header.frame_id = 'map'
goal.pose.pose.position.x = goal_x
goal.pose.pose.position.y = goal_y
goal.pose.pose.orientation.w = 1.0
client.wait_for_server(timeout_sec=30)
spin(4.0)

people = PeopleSim()
executor.add_node(people)
spin(head_start)

start, handle = time.time(), None
while handle is None:
    if time.time() - start > 40:
        sys.exit('Nav2 never accepted the goal')
    future = client.send_goal_async(goal)
    while not future.done() and time.time() - start < 40:
        executor.spin_once(timeout_sec=0.02)
    if future.done() and future.result().accepted:
        handle = future.result()
    else:
        spin(0.5)

# Record at 20 Hz
result = handle.get_result_async()
t0, next_sample, rows = time.time(), 0.0, []
while not result.done() and time.time() - t0 < TIMEOUT:
    executor.spin_once(timeout_sec=0.01)
    t = time.time() - t0
    if t < next_sample:
        continue
    next_sample = t + 0.05
    try:
        transform = tf.lookup_transform('map', 'base_link', rclpy.time.Time()).transform
    except TransformException:
        continue
    p, q = transform.translation, transform.rotation
    row = [t, p.x, p.y]
    for w in people.walkers:
        row += [w.x, w.y, w.vx, w.vy]
    rows.append(row + [2 * math.atan2(q.z, q.w)])   # heading of the robot, last column
total = time.time() - t0
success = result.done() and result.result().status == 4  # 4 = SUCCEEDED

names = ['t', 'robot_x', 'robot_y']
for i in range(1, len(people.walkers) + 1):
    names += [f'p{i}_x', f'p{i}_y', f'p{i}_vx', f'p{i}_vy']
names.append('robot_yaw')
with open(os.path.join(out, f'track_{scenario}_{run}.csv'), 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(names)
    w.writerows([[f'{v:.3f}' for v in r] for r in rows])

closest = [min(math.hypot(r[1] - r[3 + 4 * i], r[2] - r[4 + 4 * i]) for r in rows)
           for i in range(len(people.walkers))]
contact = sum(b[0] - a[0] for a, b in zip(rows, rows[1:])
              if min(math.hypot(b[1] - b[3 + 4 * i], b[2] - b[4 + 4 * i])
                     for i in range(len(people.walkers))) < CONTACT)
still = sum(b[0] - a[0] for a, b in zip(rows, rows[1:])
            if math.hypot(b[1] - a[1], b[2] - a[2]) / (b[0] - a[0]) < 0.05)

# Longest time in one go closer than the hard zone (0.72 m, sides and back)
longest = current = 0.0
for a, b in zip(rows, rows[1:]):
    near = min(math.hypot(b[1] - b[3 + 4 * i], b[2] - b[4 + 4 * i])
               for i in range(len(people.walkers))) < 0.72
    current = current + b[0] - a[0] if near else 0.0
    longest = max(longest, current)
# Distance driven backwards
back = sum(max(0.0, -((b[1] - a[1]) * math.cos(a[-1]) + (b[2] - a[2]) * math.sin(a[-1])))
           for a, b in zip(rows, rows[1:]))
results = os.path.join(out, 'results.csv')
new = not os.path.exists(results)
with open(results, 'a', newline='') as f:
    w = csv.writer(f)
    if new:
        w.writerow(['run', 'people_head_start_s', 'success', 'time_s', 'closest_m', 'contact_time_s', 'time_still_s',
                    'longest_in_hard_zone_s', 'driven_backwards_m'])
    w.writerow([run, head_start, int(success), f'{total:.2f}', 
                    ' '.join(f'{c:.2f}' for c in closest), f'{contact:.2f}', f'{still:.2f}',
                f'{longest:.2f}', f'{back:.2f}'])
print(f'run {run}: success={success} time={total:.1f}s closest={[round(c, 2) for c in closest]} '
      f'contact={contact:.2f}s still={still:.1f}s '
      f'in hard zone={longest:.1f}s backwards={back:.1f}m')
