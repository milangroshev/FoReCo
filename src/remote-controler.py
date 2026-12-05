#!/usr/bin/env python

#  This program is free software: you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation, either version 3 of the License, or
#  (at your option) any later version.
#
#  This program is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#  
#  You should have received a copy of the GNU General Public License
#  along with this program.  If not, see <https://www.gnu.org/licenses/>.

import csv
import sys
import time
from threading import Timer
from collections import deque 
import signal
from random import randrange
import random
import rospy
from trajectory_msgs.msg import JointTrajectory
from trajectory_msgs.msg import JointTrajectoryPoint

def move_to_position(pos, cmd_speed = 0.020):
  global freq_decrease
  rtime = rospy.Time.now()
  msg = JointTrajectory()
  msg.header.stamp = rtime
  msg.joint_names = ['joint_1', 'joint_2', 'joint_3',
                     'joint_4', 'joint_5', 'joint_6']

  point = JointTrajectoryPoint()
  point.positions = pos
  point.time_from_start = rospy.Duration(cmd_speed*freq_decrease)
  msg.points = [point]
  pub.publish(msg)

def signal_handler(sig, frame):
  sys.exit(0)


signal.signal(signal.SIGINT, signal_handler)

rospy.init_node('niryo_one_keystick')
#pub = rospy.Publisher('/foreco/controller/command', JointTrajectory, queue_size=1, tcp_nodelay=True)

pub = rospy.Publisher('/niryo_one_follow_joint_trajectory_controller/command', JointTrajectory, queue_size=1, tcp_nodelay=True)

consecutive = 25
loss = 1

random.seed(0)


# If freq_decrease==1 -> 20ms control loop
#    freq_decrease==2 -> 40ms control loop
#    freq_decrease==3 -> 60ms control loop
freq_decrease=1

with open(sys.argv[1]) as f:
  f.readline() # skip header line
  valid=0
  while True:
    line = f.readline().split(',')
    #print(line)
    pos =  [float(line[3]),
           float(line[4]),
           float(line[5]),
           float(line[6]),
           float(line[7]),
           float(line[8])]

    if randrange(100) > loss:
      if valid%freq_decrease==0:
        move_to_position(pos)
      time.sleep(0.02)
    else:
      for i in range(0, consecutive*freq_decrease):
        line = f.readline().split(',')
        rand_delay=0.02+(randrange(1600))/10000
        time.sleep(rand_delay)
        pos =  [float(line[3]),
                float(line[4]),
                float(line[5]),
                float(line[6]),
                float(line[7]),
                float(line[8])]
        move_to_position(pos)
        #print("Discard: " + str(i))
        print("Delay: " + str(rand_delay))
    #time.sleep(0.02)

    valid+=1

f.closed

