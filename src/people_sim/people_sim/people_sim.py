import math

from people_nav_msgs.msg import Person, PersonArray
import rclpy
from rclpy.node import Node
from visualization_msgs.msg import Marker, MarkerArray


class Walker:
    """One person who walks through a list of points, then back again."""

    def __init__(self, name, person_type, speed, points, loop=True):
        self.name = name
        self.person_type = person_type
        self.speed = speed      # m/s
        self.points = points    # [(x, y), ...] in metres
        self.loop = loop        # False: walk the route once and stop
        self.x, self.y = points[0]
        self.vx = self.vy = 0.0
        self.next = 1           # index of the point they are walking to
        self.step = 1           # +1 = forwards through the list, -1 = backwards

    def move(self, dt):
        # Vector from the person to the point they are walking to
        dx = self.points[self.next][0] - self.x
        dy = self.points[self.next][1] - self.y
        distance = math.hypot(dx, dy)

        # Arrived: choose the next point
        if distance < self.speed * dt:
            last = self.next + self.step not in range(len(self.points))
            if last and not self.loop:
                self.vx = self.vy = 0.0
                return
            if last:
                self.step = -self.step  # end of the route: turn around
            self.next += self.step
            return

        # Velocity = direction (length 1) * speed
        self.vx = dx / distance * self.speed
        self.vy = dy / distance * self.speed
        self.x += self.vx * dt
        self.y += self.vy * dt


def corridor_people():
    """Two adults in the 15 x 3 m corridor (x from -1 to 14, y from -1.5 to 1.5)."""
    return [
        # Walks the whole corridor along the centre line, starting at the far end
        Walker('person_1', 'adult', 0.8, [(13.5, 0.0), (-0.5, 0.0)]),
        # 3 m along one wall, diagonally across, 3 m along the other wall, and back
        Walker('person_2', 'adult', 0.7, [(3.0, -1.1), (6.0, -1.1), (8.0, 1.1), (11.0, 1.1)]),
    ]


def hospital_people():
    """Six people of different types in the # shaped map (see maps/make_hospital.py)."""
    return [
        # Bottom corridor, along the centre line, towards the robot
        Walker('person_1', 'adult', 0.8, [(24.0, 0.0), (3.0, 0.0)]),
        # Left corridor, up and down
        Walker('person_2', 'wheelchair', 0.6, [(8.0, 13.5), (8.0, -4.5)]),
        # Right corridor, up and down
        Walker('person_3', 'adult', 0.8, [(18.0, -4.5), (18.0, 13.5)]),
        # Top corridor: along one wall, diagonally across, along the other wall
        Walker('person_4', 'child', 0.9, [(9.5, 7.9), (12.5, 7.9), (14.5, 10.1), (17.5, 10.1)]),
        # Top corridor, along the centre line
        Walker('person_5', 'adult', 0.7, [(1.0, 9.0), (24.0, 9.0)]),
        # Turns two corners: top corridor, right corridor, bottom corridor
        Walker('person_6', 'adult', 0.8, [(23.0, 9.5), (18.5, 9.5), (18.5, 0.5), (23.0, 0.5)]),
    ]


class PeopleSim(Node):
    def __init__(self):
        super().__init__('people_sim')
        scenario = self.declare_parameter('scenario', 'crossing').value
        # These five are only used by the crossing scenario
        person_type = self.declare_parameter('person_type', 'adult').value
        speed = self.declare_parameter('speed', 0.8).value        # m/s
        start = self.declare_parameter('start', [4.0, -3.0]).value  # x, y in metres
        end = self.declare_parameter('end', [4.0, 3.0]).value
        loop = self.declare_parameter('loop', True).value  # False: cross once and stop

        if scenario == 'corridor':
            self.walkers = corridor_people()
        elif scenario == 'hospital':
            self.walkers = hospital_people()
        elif scenario == 'crossing':
            self.walkers = [Walker('person_1', person_type, speed, [start, end], loop)]
        else:
            raise ValueError(f'unknown scenario: {scenario}')

        self.people_pub = self.create_publisher(PersonArray, '/people', 10)
        self.marker_pub = self.create_publisher(MarkerArray, '/people_markers', 10)
        self.dt = 0.1  # seconds between updates (10 Hz)
        self.timer = self.create_timer(self.dt, self.update)

    # Position of the first person (used by experiments/run_one.py)
    @property
    def x(self):
        return self.walkers[0].x

    @property
    def y(self):
        return self.walkers[0].y

    def update(self):
        msg = PersonArray()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'map'
        markers = MarkerArray()  # all dots in one message, so none gets lost
        for number, walker in enumerate(self.walkers, start=1):
            walker.move(self.dt)

            person = Person()
            person.id = walker.name
            person.type = walker.person_type
            person.type_confidence = 1.0
            person.position.x = walker.x
            person.position.y = walker.y
            person.velocity.x = walker.vx
            person.velocity.y = walker.vy
            msg.people.append(person)
            markers.markers.append(self.make_marker(msg.header, number, walker))
        self.people_pub.publish(msg)
        self.marker_pub.publish(markers)

    def make_marker(self, header, number, walker):
        # A cylinder so we can see the person in RViz
        marker = Marker()
        marker.header = header
        marker.id = number
        marker.type = Marker.CYLINDER
        marker.pose.position.x = walker.x
        marker.pose.position.y = walker.y
        marker.pose.position.z = 0.85
        marker.pose.orientation.w = 1.0
        marker.scale.x = 0.5
        marker.scale.y = 0.5
        marker.scale.z = 1.7
        marker.color.r = 1.0
        marker.color.g = 0.5
        marker.color.a = 1.0
        return marker


def main():
    rclpy.init()
    node = PeopleSim()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
