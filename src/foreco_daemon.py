import csv
import json
import argparse
import numpy as np
import pandas as pd
from forecasters import *
from security import *
import time
from trajectory_msgs.msg import JointTrajectory
from trajectory_msgs.msg import JointTrajectoryPoint
import rospy
from threading import Timer




def push(buff, el, lim=30):
    # pushes el in the buff with max size lim
    buff.insert(0, el)
    while len(buff) > lim:
        del buff[-1]

def fill(buff, el, t_diff, lim=30):
    # Fills the buff record t=el[0] with el=[[t],[joint1,...]]
    #
    # buff: buffer to fill
    # el: element to fill in the buffer el=[[t,[joint1,...]]]
    # t_diff: maximum time difference to replace empty entry with el
    # lim: buffer size

    i, t, inserted = len(buff)-1, el[0], False

    # Check if there's an empty command to replace
    empties = {
        i: abs(buff[i][0] - el[0])
        for i in range(len(buff))
        if abs(buff[i][0] - el[0]) <= t_diff
    }
    # Replace the empty entry in buffer with minimum time difference with el
    if len(empties) > 0:
        buff[min(empties)] = el
        inserted = True

    if not inserted:
        i = 0
        while i<len(buff) and buff[i][0] < el[0]: i += 1
        buff.insert(i+1, el)
        buff = buff[:lim]


def security_pass(security, aheads_buff, used_buff):
    """
    It checks if the aheads buffer contains in the head (position [-1])
    an incorrect command.
    If that is the case, it uses security.correct() to correct aheads_buff[-1]
    """

    if not security.check_ok(past_comms=[c[-1] for c in used_buff],
                             curr_comm=aheads_buff[-1]):
        aheads_buff[-1] = security.correct(
            past_comms=[c[-1] for c in used_buff],
            curr_comm=aheads_buff[-1])



def timer_callback():
    foreco_fsm('loop',None)

def cmd_callback(joint_trajectory):
    # If FoReCo triggered the command, exit
    if joint_trajectory._connection_header['callerid'] == '/FoReCo':
        print('FoReCo sent packet')
        return

    foreco_fsm('packet',joint_trajectory)


def foreco_fsm(caller,data):
    global TOL, CONTROL_LOOP, timer
    global lag, ahead, forecaster
    global BS, real_buff, forc_buff, mix_buff, aheads_buff, used_buff
    global state, delayed, on_time, del_tol, recover, skip_loss
    global real_comms, issued_comms
    global log_real, log_mix, log_forc
    global issued_writer
    global security


    # TODO - @MILAN
    # Check if the invoker is the control loop or a received packet
    #caller = 'packet' if type(data)==Navigation else 'loop'
    #print("caller is: " + caller)
    t = rospy.Time.now().to_sec()

    # if caller == 'loop':
    #     print('t={}, caller={}, gen_time={}'.format(t, caller, None if caller=='loop' else data.header.stamp.to_sec()))


    ###################################
    # Derive if packet is out of time #
    ###################################
    outta_time = False

    # Control loop - last packet was out of time
    if caller == 'loop':
        type_ = issued_comms[0][2]
        gen = t
        arrival = t
        if timer != None:
            timer.cancel()
        timer = Timer(CONTROL_LOOP+TOL, timer_callback)
        timer.start()
        # If you arrive to the control loop, is because there's a loss
        outta_time = True


    # I think this will not work, this is only for case when the caller is packet otherwise the data does not have a timestamp 
    # Packet arrival - is the packet out of time? TODO: maybe we don't have to run this ? This needs to be run when the function is invoced by packet arrival
    
    if caller == 'packet':
        gen = data.header.stamp.to_sec() # TODO - @MILAN is this the generation time? UNIX timestamp format expected 
        arrival = t
        outta_time = arrival - gen > TOL
        #print('caller=packet, outta_time={} arrival={}, gen={}'.format(outta_time,arrival,gen))
        # Restart timer if on time
        if not outta_time:
            if timer != None:
                timer.cancel()
            timer = Timer(CONTROL_LOOP+TOL, timer_callback)
            timer.start()


    ###################
    # Get joints info #
    ###################
    # TODO - @MILAN how to retrieve the sent joints?
    joints = [data.points[0].positions[0],
                     data.points[0].positions[1],
                     data.points[0].positions[2],
                     data.points[0].positions[3],
                     data.points[0].positions[4],
                     data.points[0].positions[5]] if caller=='packet' else None # TODO - joints=data.data? Milan will write the code so in joints you have an array of the 6 joints



    #######################################
    # Insert out of time packet in buffer #
    #######################################
    if caller == 'packet' and outta_time:
        fill(real_buff, [t, joints], t_diff=CONTROL_LOOP+TOL, lim=BS)
        fill(mix_buff,  [t, joints], t_diff=CONTROL_LOOP+TOL, lim=BS)
        return # nothing more to do


    ###################################
    # Insert on time packet in buffer #
    ###################################
    if caller == 'packet' and not outta_time:
        for buff in [real_buff, mix_buff, forc_buff]:
            push(buff, [gen, joints], lim=BS)


    #######################################################
    # Ctrl. loop: replicate last command upon out of time #
    #######################################################
    # TODO - review this, we do nothing, as there's no command
    #        to introduce. Since no command arrive.
    # if caller == 'loop' and outta_time:
    #     push( real_buff, [gen, real_buff[0][1]], lim=BS )
    #     # TODO - review + remove deprecated code down
    #     # rep_comm = real_buff[0][1]
    #     # for buff in [real_buff, mix_buff, forc_buff]:
    #     #     push(buff, [gen, rep_comm], lim=BS)

    
    ##################################################
    # Only
    #  - packets arriving on time
    #  - control loop seeing an out of time packet
    # update the FSM, and issue commands
    ##################################################


    ################
    # FSM counters #
    ################
    if outta_time:
        delayed += 1
        on_time = 0
    else:
        on_time += 1
        delayed = 0
    
    
    prev_state = state
    
    ###################
    # FSM transitions #
    ###################
    #          ______________________
    #      _  |  _______________ __  |         _
    #     | v v /               v  | |        | v   
    #    no_loss <--> loss --> forecast --> recovery
    #     ^ ^__________|            ^_________|
    #     |____________________________________|
    #                  
    if state == 'no_loss':
        state = 'no_loss' if delayed == 0 else 'loss'
        if state == 'loss' and skip_loss:
            state = 'forecast'
    elif state == 'loss':
        if delayed > del_tol:
            state = 'forecast'
        if delayed == 0:
            state = 'no_loss'
    elif state == 'forecast':
        if on_time >= recover:
            state = 'no_loss'
        elif len(aheads_buff) == 0:
            state = 'forecast'
        else:
            state = 'recovery'
    elif state == 'recovery':
        #print('on_time={}, recover={}'.format(on_time,recover))
        if on_time >= recover:
            state = 'no_loss'
        elif len(aheads_buff) == 0:
            state = 'forecast'
    
    
    #################
    # no_loss STATE #
    #################
    if state == 'no_loss':
        issued_comms = [[gen,arrival,'real',joints]] + issued_comms
    
    
    #################
    # loss STATE    #
    #################
    if state == 'loss':
        issued_comms = [[gen,t,'repeat',real_buff[0][1]]]\
                       + issued_comms
    
    
    ##################
    # forecast STATE #
    ##################
    if state == 'forecast':
        aheads_buff = forecaster.forecast(lag, ahead,
                list(map(lambda tc: tc[1], used_buff[0:])))

        # Perform security pass for aheads_buff[-1]
        security_pass(security, aheads_buff, used_buff)

        # Push the aheads_buff[-1] forecast in buffer
        push( forc_buff, [gen, aheads_buff[-1]], lim=BS )
        push( mix_buff,  [gen, aheads_buff[-1]], lim=BS )
        issued_comms = [[gen,t,'forecast',aheads_buff[-1]]]\
                       + issued_comms
        del aheads_buff[-1]
    
    
    ##################
    # recovery STATE #
    ##################
    if state == 'recovery':
        # Perform security pass for aheads_buff[-1]
        security_pass(security, aheads_buff, used_buff)

        # Push the aheads_buff[-1] forecast in buffer
        push( forc_buff, [gen, aheads_buff[-1]], lim=BS )
        push( mix_buff,  [gen, aheads_buff[-1]], lim=BS )
        issued_comms = [[gen,t,'forecast',aheads_buff[-1]]]\
                       + issued_comms
        del aheads_buff[-1]
    
    print('t={}, caller={}, prev_state={}, state={}, on_time={}'.format(t, caller, prev_state,state,on_time))

    ############################
    # Send last issued command #
    ############################
    # TODO - @MILAN, in issued_comms[0][-1] is the command to
    #                be sent, is the code below ok?
    msg = JointTrajectory()
    msg.header.stamp = rospy.Time.now() if caller == 'loop' else data.header.stamp
    msg.joint_names = ['joint_1', 'joint_2', 'joint_3',
                       'joint_4', 'joint_5', 'joint_6'] #issued_comms[0][-1]

    point = JointTrajectoryPoint()
    point.positions = issued_comms[0][-1]
    point.time_from_start = rospy.Duration(0.02)
    msg.points = [point]

    # Only send commands upon packet loss (loop triggered)
    if caller == 'loop':
        pub.publish(msg)


    #######################
    # Log out the buffers #
    #######################
    if log_real:
        print("t={}, real_buff={}".format(t, real_buff))
    if log_mix:
        print("t={}, mix_buff={}".format(t, mix_buff))
    if log_forc:
        print("t={}, forc_buff={}".format(t, forc_buff))



    ############################
    # Store the issued command #
    ############################
    if issued_writer:
        issued_writer.writerow({
            'generation_time': issued_comms[0][0],
            'arrival_time':    issued_comms[0][1],
            'type':            issued_comms[0][2],
            'joint_1':         issued_comms[0][3][0],
            'joint_2':         issued_comms[0][3][1],
            'joint_3':         issued_comms[0][3][2],
            'joint_4':         issued_comms[0][3][3],
            'joint_5':         issued_comms[0][3][4],
            'joint_6':         issued_comms[0][3][5],
        })



if __name__ == '__main__':
    # Parse args
    parser = argparse.ArgumentParser(description='Executes FORECO in ROS')
    parser.add_argument('config', type=str, help='path to JSON config')
    parser.add_argument('ctrl_loop', type=float, help='ctrl loop interval sec')
    parser.add_argument('--urdf', type=str, default=None,
                        help='Path to robot URDF file')
    parser.add_argument('--foo', )
    parser.add_argument('--log_real', default=False,
                        action='store_true',
                        help='flag to print real buffer')
    parser.add_argument('--log_mix', default=False,
                        action='store_true',
                        help='flag to print mixed buffer')
    parser.add_argument('--log_forc', default=False,
                        action='store_true',
                        help='flag to print forecast buffer')
    parser.add_argument('--out_issued', type=str, default=None,
                        help='path to CSV with issued commands')
    args = parser.parse_args()

    # Read config file
    with open(args.config) as f:
        config = json.load(f)


    #####################
    # Logging variables #
    #####################
    log_real = args.log_real
    log_mix = args.log_mix
    log_forc = args.log_forc


    #######################
    # Ctrl loop variables #
    #######################
    TOL          = config['tol']  # delay tolerance in control loop
    CONTROL_LOOP = args.ctrl_loop # e.g., 20ms+TOL


    #########################
    # Forecasting variables #
    #########################
    lag = config['lag']
    ahead = config['ahead']
    if config['forecast'] == 'ma':
        forecaster = MaForecaster()
    elif config['forecast'] == 'var':
        forecaster = VarForecaster(model=config['forecast_params']['model'])
    elif config['forecast'] == 'replicate':
        forecaster = ReplicateForecaster()


    ####################
    # BUFFER VARIABLES #
    ####################
    #   [0]       [1]          [2]
    # | sec.6 | sec.4 | ... | sec.1
    #
    # Note: buffers contain in its first entry the most recent command
    # Note: the buffers contain the commands and their assoc. timestamps (gen.time)
    BS= config['BS']               # buffer size
    real_buff    = [[0,[0]*6]]*(lag+1) # buffer with last real commands
                                       # [ [t0,[joint1,...,joint6]], ...]
    forc_buff    = [[0,[0]*6]]*(lag+1) # buffer filled with forecast commands
    mix_buff     = [[0,[0]*6]]*(lag+1) # as forc_buff, but filled with delayed real com
    delayed_buff = []                    # buffer storing delayed commands
    aheads_buff  = []                    # buffer with time-ahead forecasted commands
    # vvvv buffer used for forecasting vvvv
    used_buff = real_buff if config['buffer']=='real' else\
            (forc_buff if config['buffer']=='forecast' else mix_buff)


    ########################################
    # Finite State Machine (FSM) variables #
    ########################################
    state     = 'no_loss' # 'loss' or 'recovery' state of the FSM
    delayed   = 0         # number of consecutive delayed packets
    on_time   = 0         # number of packets arriving consecutive on time
    del_tol   = config['del_tol'] # tolerated delayed packets
    skip_loss = config['skip_loss'] # to skip loss state and go dirc to forecast
    recover   = config['recover'] # required consecutive on_time packets to
                                  # recover


    ######################
    # Security variables #
    ######################
    security = ArmWatchDog(tolerance=config['security_params']['tolerance'])\
               if config['security_params']['model'] == 'ArmWatchDog' else None

    
    
    #####################
    # Logging variables #
    #####################
    # real commands [[gen,[joint1,...]],...]
    real_comms   = [[0,[0]*6] for _ in range(lag)]
    # issued commands [[gen,arrival,type,[joint1,...]],...]
    #    type = 'real', 'forecasted', or 'repeat'
    issued_comms = [[-2*CONTROL_LOOP,0,'real',[0]*6] for _ in range(lag)] 


    ####################################################
    # Store issued commands - both real and forecasted #
    ####################################################
    issued_writer = None
    if args.out_issued:
        csv_file = open(args.out_issued, "w")
        headers = ['generation_time', 'arrival_time', 'type',
                   'joint_1', 'joint_2', 'joint_3',
                   'joint_4', 'joint_5', 'joint_6']
        issued_writer = csv.DictWriter(csv_file, delimiter=',',
                                       lineterminator='\n', fieldnames=headers)
        issued_writer.writeheader()





    # TODO, depending on args['foreco_deployment'] put it in parallel or in
    #       the middle. However, the publishing of commands should be updated
    #       accordingly in froeco_fsm(). In the 'middle' mode you should
    #       publish every command, not only the forecasted.


    #######################
    # Invoke ROS listener #
    #######################

    # In ROS, nodes are uniquely named. If two nodes with the same
    # name are launched, the previous one is kicked off. The
    # anonymous=True flag means that rospy will choose a unique
    # name for our 'listener' node so that multiple listeners can
    # run simultaneously

    # TODO - @MILAN is the code below the proper way to subscribe to the sent
    #               commands?
    #               On top, is the ctrl. loop set ok with .Timer() ?

    # Subscribe to topic with Navigation commands from the remote controller
    rospy.init_node('FoReCo')
    #sub = rospy.Subscriber("/foreco/controller/command", JointTrajectory, cmd_callback) 
    # Paralell aproach, just listen to the topic, don't put in the middle
    sub = rospy.Subscriber('/niryo_one_follow_joint_trajectory_controller/command', JointTrajectory, cmd_callback) 


    # Publisher to publish commands to the robot
    pub = rospy.Publisher('/niryo_one_follow_joint_trajectory_controller/command',
                               JointTrajectory, queue_size=1, tcp_nodelay=True)

    # Set a timer to check if a packet is lost
    timer = None

    # spin() simply keeps python from exiting until this node is stopped
    rospy.spin()

