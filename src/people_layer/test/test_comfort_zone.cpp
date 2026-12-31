#include <gtest/gtest.h>

#include "people_layer/comfort_zone.hpp"

using people_layer::comfortCost;
using people_layer::escapeCost;
using people_layer::zoneReach;

TEST(ZoneReach, StandingPersonHasRoundZone)
{
  EXPECT_DOUBLE_EQ(zoneReach(1, 0, 0, 0, 0.7, 0.5), 0.7);
  EXPECT_DOUBLE_EQ(zoneReach(0, -1, 0, 0, 0.7, 0.5), 0.7);
}

TEST(ZoneReach, WalkingPersonHasLongerFront)
{
  // Walking up (+y) at 0.8 m/s with front_time 0.5 s: 0.4 m longer in front
  EXPECT_NEAR(zoneReach(0, 1, 0, 0.8, 0.7, 0.5), 1.1, 1e-9);
  EXPECT_NEAR(zoneReach(0, -1, 0, 0.8, 0.7, 0.5), 0.7, 1e-9);  // behind
  EXPECT_NEAR(zoneReach(1, 0, 0, 0.8, 0.7, 0.5), 0.7, 1e-9);   // side
}

TEST(ComfortCost, FadesToZeroAtTheEdge)
{
  EXPECT_DOUBLE_EQ(comfortCost(0.7, 0.7, 1.2, 200), 200);
  EXPECT_NEAR(comfortCost(0.95, 0.7, 1.2, 200), 100, 1e-9);
  EXPECT_DOUBLE_EQ(comfortCost(1.2, 0.7, 1.2, 200), 0);
}

TEST(ComfortCost, NoZoneMeansNoCost)
{
  EXPECT_DOUBLE_EQ(comfortCost(0.8, 0.7, 0.7, 200), 0);
}

TEST(EscapeCost, RisesTowardsThePerson)
{
  EXPECT_NEAR(escapeCost(0.7, 0.3, 0.7, 200), 200, 1e-9);  // at the edge
  EXPECT_NEAR(escapeCost(0.5, 0.3, 0.7, 200), 226, 1e-9);  // half way in
  EXPECT_NEAR(escapeCost(0.3, 0.3, 0.7, 200), 252, 1e-9);  // deepest, still not a collision
}
