import argparse
import pandas as pd


if __name__ == '__main__':
    # Parse args
    parser = argparse.ArgumentParser(description='Create a CSV of' +\
            'command arrivals')
    parser.add_argument('arrivals802_11', type=str,
                        help='path to packet arrivals CSV gen. with simulator')
    parser.add_argument('commands', type=str,
                        help='path to commands CSV sent to the robot')
    parser.add_argument('--out', type=str, default=None,
                        help='CSV path where command arrivals are stored')
    args = parser.parse_args()


    # read 802.11 packet arrivals
    # Note: assume they are sorted by arrival_date
    arrivals = pd.read_csv(args.arrivals802_11)

    # read the commands CSV and prepend id_number column
    commands = pd.read_csv(args.commands)
    commands['id_number'] = list(range(1, len(commands)+1))


    # Join and store the dataframes
    joined_df = arrivals.set_index('id_number').join(
            commands.set_index('id_number'), how='inner')
    print(f'storing CSV of commands-arrivals at {args.out}')
    joined_df.to_csv(args.out, index=True)

    
