import argparse
from Model802_11 import Model802_11
import ciw
import random
import numpy as np
import pandas as pd
import json


MODEL=None
arrivals_class = {
    # id_number: m-class
}


class HyperExponentialDistribution(ciw.dists.Distribution):
    def sample(self, t=None, ind=None):
        if MODEL == None:
            return 0

        # Choose the class i
        rtx = [] # [ 0:a(0)times, 1:a(1)times, ..., m+2:a(m+2)times]
        for i in range(MODEL.m+3):
            rtx += [i]*int(MODEL.a(i)*1000) # TODO - if a(i)<0.01, no sample
        i = random.choice(rtx)

        # Store the class of the arrival
        arrivals_class[ind.id_number] = i

        # Return the exponenitally dist. service time
        scale = 1 / MODEL.mu(i) # 1 / mu
        # print(f'i={i} a(i)={MODEL.a(i)}')
        # print(f'1/mu={scale}')
        return np.random.exponential(scale)



def gen_arrivals(lambda_, Ql, model, arrival_dist, max_time):
    """
    Generates arrivals of 802.11 packets, so as the time it takes them to
    reach the router.

    :lambda_: arrival rate
    :Ql: queue length
    :model: 802.11 analytical model
    :arrival_dist: name of the arrival distribution 'constant' | 'Poisson'
    :max_time: until when to perform the simulation

    return all the simulation records
    """
    if arrival_dist == 'Poisson':
        arrivals = ciw.dists.Exponential(lambda_)
    elif arrival_dist == 'constant':
        arrivals = ciw.dists.Deterministic(1/lambda_)

    N = ciw.create_network(
        arrival_distributions=[arrivals],
        service_distributions=[HyperExponentialDistribution()],
        number_of_servers=[1],
        queue_capacities=[Ql]
    )
    Q = ciw.Simulation(N)
    Q.simulate_until_max_time(max_time)

    # Obtain all records and sort them by the arrival date
    recs = Q.get_all_records()
    recs.sort(key=lambda r: r.arrival_date)

    return recs





if __name__ == '__main__':
    # Parse args
    parser = argparse.ArgumentParser(description='Generate 802.11 arrivals' + \
                                                 'with non-IEEE interference')
    parser.add_argument('configFile', type=str,
                        help='path to resources config file')
    parser.add_argument('--out', type=str, default=None,
                        help='CSV path where arrivals are stored')
    args = parser.parse_args()


    #config file for Administrative domain capacity
    config = None
    with open(args.configFile) as f:
        config = json.load(f)
    model_conf = dict(config)
    del model_conf['max_time']

    # Initialize the 802.11 model
    model = Model802_11(**model_conf)
    MODEL = model

    # Generate the arricals
    recs = gen_arrivals(config['lambda_'], config['Ql'], model,
            config['arrival_dist'], config['max_time'])

    # Append the m-class of each arrival
    recs_dict = {k: [] for k in recs[0]._fields}
    recs_dict['m'] = []
    for rec in recs:
        recs_dict['m'].append( arrivals_class[rec.id_number] )
        for fld in rec._fields:
            recs_dict[fld].append( getattr(rec, fld) )
    df = pd.DataFrame(recs_dict)
    print(f'storing CSV of arrivals at {args.out}')
    df.to_csv(args.out, index=False)

    # Compute the avg. packet delay discarding m+2 collissions
    success = df[(df['m'] < config['m']+2)]
    avg_delay = np.mean(success["service_end_date"] - success["arrival_date"])
    print(f'AVG. packet delay = {avg_delay}')

    
