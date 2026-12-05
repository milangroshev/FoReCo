import argparse
import kinpy as kp
import numpy as np
import pandas as pd



if __name__ == '__main__':
    # Parse args
    parser = argparse.ArgumentParser(description='Does forward kinematics')
    parser.add_argument('csv', type=str, help='path to CSV with joints')
    parser.add_argument('urdf', type=str, help='Path to robot URDF file')
    parser.add_argument('first_idx', type=int, help='first joint index in CSV')
    parser.add_argument('last_idx', type=int, help='last joint index in CSV')
    parser.add_argument('out', type=str, help='CSV path to store xyz')
    args = parser.parse_args()

    df = pd.read_csv(args.csv)
    cols = df.columns[args.first_idx:args.last_idx+1]

    chain = kp.build_chain_from_urdf(open(args.urdf).read())
    xyz = []
    for index, row in df.iterrows():
        joints = [row[col] for col in cols]
        xyz.append( list(chain.forward_kinematics(joints)['tool_link'].pos) )
    xyz = np.array(xyz)

    # Create xyz columns
    df['x'] = xyz[:,0]
    df['y'] = xyz[:,1]
    df['z'] = xyz[:,2]

    # Drop joint columns
    df.drop(columns=cols, inplace=True)

    df.to_csv(args.out, index=False)

