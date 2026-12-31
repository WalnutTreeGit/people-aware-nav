#pragma once

#include <cmath>

namespace people_layer
{

// How far a zone reaches from the person, in the direction of the point (dx, dy).
// To the sides and behind it is a circle. In front of a walking person it is
// stretched into an egg shape, longer by (speed * front_time) metres.
inline double zoneReach(
  double dx, double dy, double vx, double vy,
  double radius, double front_time)
{
  const double distance = std::hypot(dx, dy);
  const double speed = std::hypot(vx, vy);
  if (distance < 1e-6 || speed < 0.01) {
    return radius;  // standing still: a plain circle
  }

  // Direction of the point, split into "ahead" and "side" (each from -1 to 1)
  const double ahead = (dx * vx + dy * vy) / (distance * speed);
  const double side = (dy * vx - dx * vy) / (distance * speed);
  if (ahead <= 0.0) {
    return radius;  // beside or behind the person
  }

  const double front = radius + speed * front_time;
  return 1.0 / std::hypot(ahead / front, side / radius);  // edge of an ellipse
}

// Comfort cost: highest at the edge of the hard zone, falling to 0 at the edge
// of the comfort zone.
inline double comfortCost(
  double distance, double hard_reach, double comfort_reach, double max_cost)
{
  if (distance >= comfort_reach || comfort_reach <= hard_reach) {
    return 0.0;
  }
  if (distance <= hard_reach) {
    return max_cost;
  }
  return max_cost * (comfort_reach - distance) / (comfort_reach - hard_reach);
}

// Cost for the part of the hard zone that is opened up when the robot is inside it.
// It rises towards the person, so the cheapest way is always straight out.
inline double escapeCost(
  double distance, double inner_reach, double hard_reach, double max_cost)
{
  const double highest = 252.0;  // 253 and above count as a collision
  if (distance >= hard_reach || hard_reach <= inner_reach) {
    return max_cost;
  }
  const double depth = (hard_reach - distance) / (hard_reach - inner_reach);  // 0 to 1
  return max_cost + (highest - max_cost) * std::fmin(depth, 1.0);
}

}  // namespace people_layer
