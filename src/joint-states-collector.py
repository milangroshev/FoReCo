import signal
import sys
import time
import csv

import rospy
from sensor_msgs.msg import JointState

def signal_handler(sig, frame):
  sys.exit(0)

f = open(sys.argv[1]+'.csv', 'w')
log = csv.writer(f)
log.writerow(["timestamp", "event", "hw_timestamp", "joint_1", "joint_2", "joint_3", "joint_4", "joint_5", "joint_6"])

def logging(event, hw_timestamp, position):
  log.writerow([int(round(time.time() * 1000000000)),
               event,
               hw_timestamp,
               "{:.3f}".format(position[0]),
               "{:.3f}".format(position[1]),
               "{:.3f}".format(position[2]),
               "{:.3f}".format(position[3]),
               "{:.3f}".format(position[4]),
               "{:.3f}".format(position[5])])

def callback_joint_states(joint_states):
  logging("pose_received",
          joint_states.header.stamp.secs * 1000000000 + joint_states.header.stamp.nsecs,
          joint_states.position)

if __name__=="__main__":
  signal.signal(signal.SIGINT, signal_handler)

  # Subscribe current pose
  rospy.init_node('niryo_one_data_loger')
  sub = rospy.Subscriber('/joint_states', JointState, callback_joint_states)
  sys.stdin.read(1)
