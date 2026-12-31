#include <algorithm>
#include <cmath>
#include <map>
#include <mutex>
#include <string>
#include <vector>

#include "geometry_msgs/msg/point_stamped.hpp"
#include "geometry_msgs/msg/vector3_stamped.hpp"
#include "nav2_costmap_2d/cost_values.hpp"
#include "nav2_costmap_2d/layer.hpp"
#include "nav2_costmap_2d/layered_costmap.hpp"
#include "people_layer/comfort_zone.hpp"
#include "people_nav_msgs/msg/person_array.hpp"
#include "pluginlib/class_list_macros.hpp"
#include "rclcpp/rclcpp.hpp"
#include "tf2_geometry_msgs/tf2_geometry_msgs.hpp"

namespace people_layer
{

// A person in this costmap's frame, with the comfort zone size chosen for them
struct TrackedPerson
{
  double x, y, vx, vy;
  double size;
};

class PeopleLayer : public nav2_costmap_2d::Layer
{
public:
  // Called once at start-up: read parameters, subscribe to /people
  void onInitialize() override
  {
    declareParameter("enabled", rclcpp::ParameterValue(true));
    declareParameter("person_radius", rclcpp::ParameterValue(0.30));
    declareParameter("safety_margin", rclcpp::ParameterValue(0.20));
    declareParameter("comfort_mode", rclcpp::ParameterValue(std::string("adaptive")));
    declareParameter("comfort_cost", rclcpp::ParameterValue(200.0));
    declareParameter("hard_front_time", rclcpp::ParameterValue(0.5));
    declareParameter("comfort_front_time", rclcpp::ParameterValue(1.5));

    auto node = node_.lock();
    node->get_parameter(name_ + ".enabled", enabled_);
    node->get_parameter(name_ + ".person_radius", person_radius_);
    node->get_parameter(name_ + ".safety_margin", safety_margin_);
    node->get_parameter(name_ + ".comfort_mode", comfort_mode_);
    node->get_parameter(name_ + ".comfort_cost", comfort_cost_);
    node->get_parameter(name_ + ".hard_front_time", hard_front_time_);
    node->get_parameter(name_ + ".comfort_front_time", comfort_front_time_);
    // Keep comfort costs below "certain collision" (253)
    comfort_cost_ = std::clamp(comfort_cost_, 0.0, 252.0);

    const std::map<std::string, double> defaults{
      {"adult", 0.20}, {"child", 0.35}, {"wheelchair", 0.50}};
    for (const auto & [type, default_size] : defaults) {
      declareParameter("comfort_size." + type, rclcpp::ParameterValue(default_size));
      node->get_parameter(name_ + ".comfort_size." + type, sizes_[type]);
      largest_size_ = std::max(largest_size_, sizes_[type]);
    }
    RCLCPP_INFO(logger_, "people_layer: comfort_mode = %s", comfort_mode_.c_str());

    rclcpp::SubscriptionOptions options;
    options.callback_group = callback_group_;
    sub_ = node->create_subscription<people_nav_msgs::msg::PersonArray>(
      "/people", rclcpp::QoS(10),
      [this](people_nav_msgs::msg::PersonArray::ConstSharedPtr msg) {
        std::lock_guard<std::mutex> lock(mutex_);
        latest_ = msg;
      },
      options);

    current_ = true;
  }

  // Step 1 of each update: tell Nav2 which rectangle of the map we will change
  void updateBounds(
    double robot_x, double robot_y, double,
    double * min_x, double * min_y, double * max_x, double * max_y) override
  {
    if (!enabled_) {return;}
    robot_x_ = robot_x;
    robot_y_ = robot_y;

    // Include where the zones were last time, so the old ones get erased
    growBounds(min_x, min_y, max_x, max_y);
    readPeople();
    // Include where the zones are now
    growBounds(min_x, min_y, max_x, max_y);
  }

  // Step 2: write the costs inside that rectangle
  void updateCosts(
    nav2_costmap_2d::Costmap2D & grid,
    int min_i, int min_j, int max_i, int max_j) override
  {
    if (!enabled_) {return;}

    const double hard_radius = discRadius();
    for (const auto & person : people_) {
      const double comfort_radius = hard_radius + person.size;

      // If the person walked into the robot, shrink the hard zone so it ends just
      // before the robot. The robot can then move away, but still not any closer.
      double scale = 1.0;
      const double robot_dx = robot_x_ - person.x;
      const double robot_dy = robot_y_ - person.y;
      const double robot_distance = std::hypot(robot_dx, robot_dy);
      const double reach_at_robot = zoneReach(
        robot_dx, robot_dy, person.vx, person.vy, hard_radius, hard_front_time_);
      if (robot_distance < reach_at_robot) {
        scale = std::max(0.0, (robot_distance - 0.10) / reach_at_robot);
      }

      // Only visit the cells this person can affect: much faster on a large map
      const double r = furthestReach(person);
      int first_i, first_j, last_i, last_j;
      grid.worldToMapNoBounds(person.x - r, person.y - r, first_i, first_j);
      grid.worldToMapNoBounds(person.x + r, person.y + r, last_i, last_j);
      first_i = std::max(first_i, min_i);
      first_j = std::max(first_j, min_j);
      last_i = std::min(last_i + 1, max_i);
      last_j = std::min(last_j + 1, max_j);

      for (int j = first_j; j < last_j; ++j) {
        for (int i = first_i; i < last_i; ++i) {
          double x, y;
          grid.mapToWorld(i, j, x, y);
          const double dx = x - person.x;
          const double dy = y - person.y;
          const double distance = std::hypot(dx, dy);

          // Hard zone: the same for every type of person
          const double hard_reach = zoneReach(
            dx, dy, person.vx, person.vy, hard_radius, hard_front_time_);
          if (distance <= scale * hard_reach) {
            grid.setCost(i, j, nav2_costmap_2d::LETHAL_OBSTACLE);
            continue;
          }

          // The robot is inside the hard zone: slope the cost so it is pushed out
          if (distance < hard_reach) {
            const auto cost = static_cast<unsigned char>(
              escapeCost(distance, scale * hard_reach, hard_reach, comfort_cost_));
            if (cost > grid.getCost(i, j)) {
              grid.setCost(i, j, cost);
            }
            continue;
          }

          // Comfort zone: only ever raises the cost, never lowers it.
          // (Unknown cells are 255, so they stay unknown.)
          if (person.size > 0.0) {
            const double comfort_reach = zoneReach(
              dx, dy, person.vx, person.vy, comfort_radius, comfort_front_time_);
            const auto cost = static_cast<unsigned char>(
              comfortCost(distance, hard_reach, comfort_reach, comfort_cost_));
            if (cost > grid.getCost(i, j)) {
              grid.setCost(i, j, cost);
            }
          }
        }
      }
    }
  }

  void reset() override
  {
    std::lock_guard<std::mutex> lock(mutex_);
    latest_.reset();
  }

  bool isClearable() override {return false;}

private:
  // The costmap tracks the robot's CENTRE, so the robot's radius is included
  double discRadius() const
  {
    return person_radius_ + layered_costmap_->getInscribedRadius() + safety_margin_;
  }

  // Extra metres of comfort zone around the hard zone, for the three conditions
  double comfortSize(const std::string & type) const
  {
    if (comfort_mode_ == "none") {return 0.0;}               // A: safety distance only
    if (comfort_mode_ == "uniform") {return largest_size_;}  // B: largest zone for everyone
    const auto it = sizes_.find(type);                       // C: zone by type
    return it != sizes_.end() ? it->second : largest_size_;  // unknown type: be cautious
  }

  // The furthest either zone can reach (in front of the person)
  double furthestReach(const TrackedPerson & person) const
  {
    const double speed = std::hypot(person.vx, person.vy);
    return discRadius() + person.size +
           speed * std::max(hard_front_time_, comfort_front_time_);
  }

  void growBounds(double * min_x, double * min_y, double * max_x, double * max_y) const
  {
    for (const auto & person : people_) {
      const double r = furthestReach(person);
      *min_x = std::min(*min_x, person.x - r);
      *min_y = std::min(*min_y, person.y - r);
      *max_x = std::max(*max_x, person.x + r);
      *max_y = std::max(*max_y, person.y + r);
    }
  }

  // Convert the latest message into this costmap's frame (map or odom)
  void readPeople()
  {
    people_.clear();
    people_nav_msgs::msg::PersonArray::ConstSharedPtr msg;
    {
      std::lock_guard<std::mutex> lock(mutex_);
      msg = latest_;
    }
    if (!msg) {return;}

    // Ignore people we have not heard about for more than 1 second
    if ((clock_->now() - rclcpp::Time(msg->header.stamp, clock_->get_clock_type())).seconds() > 1.0) {
      return;
    }

    try {
      const auto transform = tf_->lookupTransform(
        layered_costmap_->getGlobalFrameID(), msg->header.frame_id, tf2::TimePointZero);
      for (const auto & person : msg->people) {
        geometry_msgs::msg::PointStamped position_in, position;
        geometry_msgs::msg::Vector3Stamped velocity_in, velocity;
        position_in.point = person.position;
        velocity_in.vector = person.velocity;
        tf2::doTransform(position_in, position, transform);
        tf2::doTransform(velocity_in, velocity, transform);
        people_.push_back(
          {position.point.x, position.point.y, velocity.vector.x, velocity.vector.y,
            comfortSize(person.type)});
      }
    } catch (const tf2::TransformException & e) {
      RCLCPP_WARN_THROTTLE(logger_, *clock_, 2000, "people_layer: %s", e.what());
    }
  }

  double person_radius_{0.30};
  double safety_margin_{0.20};
  std::string comfort_mode_{"adaptive"};
  double comfort_cost_{200.0};
  double hard_front_time_{0.5};
  double comfort_front_time_{1.5};
  std::map<std::string, double> sizes_;
  double largest_size_{0.0};
  double robot_x_{0.0};
  double robot_y_{0.0};
  std::vector<TrackedPerson> people_;

  std::mutex mutex_;  // latest_ is written by the subscriber and read by the costmap
  people_nav_msgs::msg::PersonArray::ConstSharedPtr latest_;
  rclcpp::Subscription<people_nav_msgs::msg::PersonArray>::SharedPtr sub_;
};

}  // namespace people_layer

PLUGINLIB_EXPORT_CLASS(people_layer::PeopleLayer, nav2_costmap_2d::Layer)
