import json
import argparse
import numpy as np
import pandas as pd
from forecasters import *
from security import *


#BS # buffer size


def push(buff, el, lim=30):
    # pushes el in the buff with max size lim
    buff.insert(0, el)
    while len(buff) > lim:
        del buff[-1]

def fill(buff, el, lim=30):
    # Fills the buff record t=el[0] with el=[[t],[joint1,...]]
    i, t = len(buff)-1, el[0]
    while i >= 0 and buff[i][0] <= t:
        if buff[i][0] == t:
            buff[i] = el
        i -= 1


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







if __name__ == '__main__':
    # Parse args
    parser = argparse.ArgumentParser(description='Executes FORECO over packet'\
            + 'arrivals')
    parser.add_argument('commands_802_11', type=str,
                        help='path to CSV with 802.11 packets with commands')
    parser.add_argument('config', type=str, help='path to JSON config')
    parser.add_argument('out', type=str, default=None,
                        help='CSV path to store FORECO & real commands')
    parser.add_argument('--urdf', type=str, default=None,
                        help='Path to robot URDF file')
    parser.add_argument('--xyzOut', type=str, default=None,
                        help='out translated to xyz coordinates')
    args = parser.parse_args()

    # Read config file
    with open(args.config) as f:
        config = json.load(f)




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
    tol       = config['tol']     # ms the machine can wait for a packet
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
    real_comms   = [] # real commands [[gen,[joint1,...]],...]
    issued_comms = [] # issued commands [[gen,arrival,type,[joint1,...]],...]
                      # arrival = -1 if lost command
                      # type = 'real', 'forecasted', or 'repeat'




    # Read the dataframe
    df = pd.read_csv(args.commands_802_11)
    init_comm = df.iloc[0][['joint_1','joint_2','joint_3','joint_4','joint_5',
            'joint_6']]
    
    # Note: the simulation uses as reference the command generation time
    for index, row in df.iterrows():
        # Packet variables
        gen = row['arrival_date']
        arrival = row['service_end_date']
        joints = row[['joint_1','joint_2','joint_3','joint_4','joint_5',
            'joint_6']].values
    
        real_comms.append( [gen, joints] )
    
    
        # Move delayed packets to the real/mixed buffer
        delayed_packs = sum(map(lambda tC: int(tC[0] < gen + tol), delayed_buff))
        idx = delayed_packs - 1
        while idx >= 0:
            fill(real_buff, delayed_buff[idx], lim=BS)
            fill(mix_buff, delayed_buff[idx] , lim=BS)
            idx -= 1
        delayed_buff = delayed_buff[delayed_packs:]
    
    
        # FSM counters
        if arrival - gen > tol:
            delayed += 1
            on_time = 0
        else:
            on_time += 1
            delayed = 0
    
    
        ##################
        # Delayed packet #
        ##################
        if arrival - gen > tol:
            push(delayed_buff, [gen, joints], lim=BS)
            # NULL command upong no history [0,0,0,0,0,0]
            # print(real_buff)
            rep_comm = real_buff[0][1] if len(real_buff)>0 else np.array([0]*6)
            # replicate last command
            for buff in [real_buff, mix_buff, forc_buff]:
                push(buff, [gen, rep_comm], lim=BS)
        ##################
        # on time packet #
        ##################
        else:
            for buff in [real_buff, mix_buff, forc_buff]:
                push(buff, [gen, joints], lim=BS)
    
    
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
            issued_comms = [[gen,gen+tol,'repeat',real_buff[0][1]]]\
                           + issued_comms
    
    
        ##################
        # forecast STATE #
        ##################
        if state == 'forecast':
            aheads_buff = forecaster.forecast(lag, ahead,
                    list(map(lambda tc: tc[1], used_buff[1:])))
            # print(f'forecasted={aheads_buff}')
            # print(f'forecasted[-1]={aheads_buff[-1]}')
            # print(f'type(forecasted)={type(aheads_buff)}')

            # Perform security pass for aheads_buff[-1]
            security_pass(security, aheads_buff, used_buff)

            # Push the aheads_buff[-1] forecast in buffer
            fill( forc_buff, [gen, aheads_buff[-1]], lim=BS )
            fill( mix_buff,  [gen, aheads_buff[-1]], lim=BS )
            issued_comms = [[gen,gen+tol,'forecast',aheads_buff[-1]]]\
                           + issued_comms
            del aheads_buff[-1]
    
        
        ##################
        # recovery STATE #
        ##################
        if state == 'recovery':
            # Perform security pass for aheads_buff[-1]
            security_pass(security, aheads_buff, used_buff)

            # Push the aheads_buff[-1] forecast in buffer
            fill( forc_buff, [gen, aheads_buff[-1]], lim=BS )
            fill( mix_buff,  [gen, aheads_buff[-1]], lim=BS )
            issued_comms = [[gen,gen+tol,'forecast',aheads_buff[-1]]]\
                           + issued_comms
            del aheads_buff[-1]
    

        # print(f'gen_t={gen:.5f}, arrival_t={arrival:.5f}, state={state}')
        # print(f'            issued_comms={issued_comms[0]}, joints={joints}\n')
    


    
    # DataFrame of issued commands [gen, arrival, type, joints...]
    data=np.array(list(map(lambda c: np.append(c[:3],c[3]), issued_comms)))
    issued_df = pd.DataFrame(data={
        'gen_time':     data[:,0].astype(float),
        'issued_time': data[:,1].astype(float),
        'type':         data[:,2].astype(str),
        'joint_1':      data[:,3].astype(float),
        'joint_2':      data[:,4].astype(float),
        'joint_3':      data[:,5].astype(float),
        'joint_4':      data[:,6].astype(float),
        'joint_5':      data[:,7].astype(float),
        'joint_6':      data[:,8].astype(float),
    })
    issued_df.set_index(['gen_time'], inplace=True)
    issued_df.sort_values(by=['gen_time'], ascending=True, inplace=True)

    # DataFrame of real executed commands [gen, arrival, type, joints...]
    data=np.array(list(map(lambda c: np.append(c[0],c[1]), real_comms)))
    real_df = pd.DataFrame(data={
        'gen_time':  data[:,0].astype(float),
        'r_joint_1': data[:,1].astype(float),
        'r_joint_2': data[:,2].astype(float),
        'r_joint_3': data[:,3].astype(float),
        'r_joint_4': data[:,4].astype(float),
        'r_joint_5': data[:,5].astype(float),
        'r_joint_6': data[:,6].astype(float),
    })
    real_df.set_index('gen_time', inplace=True)
    real_df.sort_values(by=['gen_time'], ascending=True, inplace=True)

    # print(f'real df len={len(real_df)}')
    # print(f'issued df len={len(issued_df)}')

    # print(real_df.head())
    # print("===============")
    # print(issued_df.head())

    # Join them on the generation date
    joined_df = issued_df.join(real_df)
    # print("==joined=======")
    # print(joined_df.head())
    joined_df.to_csv(args.out, index=True)

    # print(real_comms[0])


    if args.urdf != None and args.xyzOut != None:
        import kinpy as kp

        chain = kp.build_chain_from_urdf(open(args.urdf).read())
        xyz_s = []
        for index, row in joined_df.iterrows():
            xyz_row = [index, row['issued_time'], row['type']]
            xyz_row += list(chain.forward_kinematics([
                row['joint_1'], row['joint_2'], row['joint_3'],
                row['joint_4'], row['joint_5'], row['joint_6']
            ])['tool_link'].pos )
            xyz_row += list( chain.forward_kinematics([
                row['r_joint_1'], row['r_joint_2'], row['r_joint_3'],
                row['r_joint_4'], row['r_joint_5'], row['r_joint_6']
            ])['tool_link'].pos )
            xyz_s.append( xyz_row )

        xyz_s = np.array( xyz_s )
        real_xyz_df = pd.DataFrame({
            'gen_time':     xyz_s[:,0].astype(float),
            'issued_time': xyz_s[:,1].astype(float),
            'type':         xyz_s[:,2].astype(str),
            'x':            xyz_s[:,3].astype(float),
            'y':            xyz_s[:,4].astype(float),
            'z':            xyz_s[:,5].astype(float),
            'r_x':          xyz_s[:,6].astype(float),
            'r_y':          xyz_s[:,7].astype(float),
            'r_z':          xyz_s[:,8].astype(float),
        })
        real_xyz_df.set_index('gen_time', inplace=True)
        real_xyz_df.to_csv(args.xyzOut, index=True)
            


