import pandas as pd
import numpy as np
from matplotlib import pyplot as plt


#####################
# xyz COMMANDS CSVs #
#####################
xyz_ideal_csv = '/tmp/robot-simulator/ideal/joints_ideal-xyz.csv'
xyz_joints_csv = {
    5:  '/tmp/robot-simulator/5/joints_foreco_5consecutive-xyz.csv',
    10: '/tmp/robot-simulator/10/joints_foreco_10consecutive-xyz.csv',
    25: '/tmp/robot-simulator/25/joints_foreco_25consecutive-xyz.csv',
}
xyz_lossy_csv =  {
    5:  '/tmp/robot-simulator/5/joints_5consecutive-xyz.csv',
    10: '/tmp/robot-simulator/10/joints_10consecutive-xyz.csv',
    25: '/tmp/robot-simulator/25/joints_25consecutive-xyz.csv'
}


#####################
# plain joints CSVs #
#####################
ideal_csv =  '../results/experimental/robot-simulator/ideal/joints_ideal.csv'
joints_csv = {
    5:  '../results/experimental/robot-simulator/5/joints_foreco_5consecutive.csv',
    10: '../results/experimental/robot-simulator/10/joints_foreco_10consecutive.csv',
    25: '../results/experimental/robot-simulator/25/joints_foreco_25consecutive.csv',
}
lossy_csv =  {
    5:  '../results/experimental/robot-simulator/5/joints_5consecutive.csv',
    10: '../results/experimental/robot-simulator/10/joints_10consecutive.csv',
    25: '../results/experimental/robot-simulator/25/joints_25consecutive.csv',
}


##########
# OFFSETS
##########
# shift 10 packet loss
joints_off = {
    5:  .38,
    10: .31,
    25: .24,
}
lossy_off = {
    5: .38,
    10: .37,
    25: .16
}
ideal_off = {
    5:  .19,
    10: .19,
    25: .19,
}


    
# [min,max] time window to consider
time_min = {
    5: 23,
    10: 22.7,
    25: 22.6
}
time_max = {
    5: 23.3,
    10: 23.1,
    25: 23.4
}



############################################
# Compute RMSE + plot for different losses #
############################################
for losses in [10, 5, 25]:
    
    # read the dataframes
    print(xyz_ideal_csv)
    xyz_ideal_df = pd.read_csv(xyz_ideal_csv).iloc[:-1,:]
    xyz_joints_df = pd.read_csv(xyz_joints_csv[losses]).iloc[:-1,:]
    xyz_lossy_df = pd.read_csv(xyz_lossy_csv[losses]).iloc[:-1,:]
    
    # read joints dataframes
    ideal_df = pd.read_csv(ideal_csv).iloc[:-1,:]
    joints_df = pd.read_csv(joints_csv[losses]).iloc[:-1,:]
    lossy_df = pd.read_csv(lossy_csv[losses]).iloc[:-1,:]

    print('length ideal: ',
            (ideal_df['timestamp'].max()-ideal_df['timestamp'].min())/10**9)
    print('length joints: ',
            (joints_df['timestamp'].max()-joints_df['timestamp'].min())/10**9)
    print('length lossy: ',
            (lossy_df['timestamp'].max()-lossy_df['timestamp'].min())/10**9)
    
    # incorporate x,y,z coords
    ideal_df['x'] = xyz_ideal_df['x']
    ideal_df['y'] = xyz_ideal_df['y']
    ideal_df['z'] = xyz_ideal_df['z']
    joints_df['x'] = xyz_joints_df['x']
    joints_df['y'] = xyz_joints_df['y']
    joints_df['z'] = xyz_joints_df['z']
    lossy_df['x'] = xyz_lossy_df['x']
    lossy_df['y'] = xyz_lossy_df['y']
    lossy_df['z'] = xyz_lossy_df['z']
    


    
    ############################
    # shift data by the offsets
    ############################
    ideal_df['timestamp'] = (ideal_df['timestamp']\
                            - ideal_df['timestamp'].min())/10**9 + ideal_off[losses]
    joints_df['timestamp'] = (joints_df['timestamp']\
                            - joints_df['timestamp'].min())/10**9 + joints_off[losses]
    lossy_df['timestamp'] = (lossy_df['timestamp']\
                            - lossy_df['timestamp'].min())/10**9 + lossy_off[losses]


    print('MIN timestamps:')
    print('ideal', ideal_df['timestamp'].min())
    print('joints', joints_df['timestamp'].min())
    print('lossy', lossy_df['timestamp'].min())
    print('MAX timestamps:')
    print('ideal', ideal_df['timestamp'].max())
    print('joints', joints_df['timestamp'].max())
    print('lossy', lossy_df['timestamp'].max())
    
    

    
    #############################
    # Filter by the time window #
    #############################
    ideal_df = ideal_df[(ideal_df['timestamp'] >= time_min[losses]) &\
                          (ideal_df['timestamp'] <= time_max[losses])]
    joints_df = joints_df[(joints_df['timestamp'] >= time_min[losses]) &\
                          (joints_df['timestamp'] <= time_max[losses])]
    lossy_df = lossy_df[(lossy_df['timestamp'] >= time_min[losses]) &\
                          (lossy_df['timestamp'] <= time_max[losses])]
    
    print('MIN timestamps after filtering:')
    print('ideal', ideal_df['timestamp'].min())
    print('joints', joints_df['timestamp'].min())
    print('lossy', lossy_df['timestamp'].min())
    
    ######################
    # Euclidean distance #
    ######################
    euc = lambda x,y,z: (x**2+y**2+z**2)**.5
    ideal_df['distance'] = [euc(r['x'],r['y'],r['z']) for _,r in ideal_df.iterrows()]
    joints_df['distance'] = [euc(r['x'],r['y'],r['z']) for _,r in joints_df.iterrows()]
    lossy_df['distance'] =  [euc(r['x'],r['y'],r['z']) for _,r in lossy_df.iterrows()]
    
    
    
    print(ideal_df.columns)
    
    # Get the joints
    # ideal_js = ideal_df[[f'joint_{i}' for i in range(1,7)]].values
    # joints_js = joints_df[[f'joint_{i}' for i in range(1,7)]].values
    # lossy_js = lossy_df[[f'joint_{i}' for i in range(1,7)]].values
    ideal_js = ideal_df[['x','y','z']].values
    joints_js = joints_df[['x','y','z']].values
    lossy_js = lossy_df[['x','y','z']].values

    print(joints_df.head(3))
    
    # Measure RMSE
    l = min(len(ideal_js), len(joints_js))
    foreco_rmse = np.linalg.norm(ideal_js[:l]-joints_js[:l])/np.sqrt(len(joints_js))
    l = min(len(ideal_js), len(lossy_js))
    soa_rmse = np.linalg.norm(ideal_js[:l]-lossy_js[:l])/np.sqrt(len(lossy_js))
    print(losses, 'losses - FoReCo RMSE:', foreco_rmse, 'mm')
    print(losses, 'losses - SoA RMSE:', soa_rmse, 'mm')
    print(losses, f'losses- FoReCo decreases the RMSE a {(1-foreco_rmse/soa_rmse)*100:.2f}%')
    
    
    # Measure area
    ideal_area = np.trapz(x=ideal_df['timestamp'], y=ideal_df['distance'])
    joints_area = np.trapz(x=joints_df['timestamp'], y=joints_df['distance'])
    lossy_area = np.trapz(x=lossy_df['timestamp'], y=lossy_df['distance'])
    print(losses, 'losses - Area |ideal-FoReCo|=', abs(ideal_area-joints_area), 'mm^2')
    print(losses, 'losses - Area |ideal-soa|=', abs(ideal_area-lossy_area), 'mm^2')
    
    # plot
    plt.plot(ideal_df['timestamp'], ideal_df['distance'], label='ideal', marker='.')
    plt.plot(joints_df['timestamp'], joints_df['distance'], label='FoReCo',
            marker='x')
    plt.plot(lossy_df['timestamp'], lossy_df['distance'], label='SoA', marker='v')
    plt.legend()
    plt.show()
    
    
