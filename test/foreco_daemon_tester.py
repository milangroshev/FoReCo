import rospy 
import pandas as pd
import time

#
# This code is to issue all the commands on time
# to the foreco_daemon.py
# If it works as expected, the daemon should bypass
# all commands.
#



if __name__ == '__main__':

    rospy.init_node('FoReCo', anonymous=True)

    #  you define the publisher:
    pub = rospy.Publisher('/test/command', JointTrajectory, queue_size=1,
            tcp_nodelay=True)

    # Read the dataset of commands
    df = pd.read_csv('../datasets/carlos-dataset-50moves.csv')


    for idx,row in df.iterrows():
        # Define the trayectory
        msg = JointTrajectory()
        msg.header.stamp = rospy.Time.now()
        msg.joint_names = ['joint_1', 'joint_2', 'joint_3',
                           'joint_4', 'joint_5', 'joint_6'] #issued_comms[0][-1]

        point = JointTrajectoryPoint()
        point.positions = row[['joint_1', 'joint_2', 'joint_3',
            'joint_4', 'joint_5', 'joint_6']]
        point.time_from_start = rospy.Duration(0.02)
        msg.points = [point]

        print(f't={msg.header.stamp} sending msg.points={msg.points}')

        # Publish the MSG
        pub.publish(msg)


        # Sleep for 20ms
        time.sleep(0.02)


