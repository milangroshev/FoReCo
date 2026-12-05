#######################################################################
# This script just finds a way of assigning the number of collisions
# inside the service time distribution.
#######################################################################


import numpy as np
import ciw
import random



arrival_classes = {
    #ind.id_number: m-collisions
}


class TimeDependentDist(ciw.dists.Distribution):
    def __init__(self, lambda_):
        # lambda_(t) returns the [veh/hour] at time t [sec.]
        super().__init__()
        self.__lambda = lambda_ 
    
    def sample(self, t, ind=None):
        λ = self.__lambda
        arrival_classes[ind.id_number] = random.randint(1,4)
        return np.random.exponential(scale=1/λ, size=None)


N = ciw.create_network(
    arrival_distributions={'Class 0': [ciw.dists.Exponential(0.2)] },
    service_distributions=[TimeDependentDist(5)],
    number_of_servers=[1]
)

Q = ciw.Simulation(N)
Q.simulate_until_max_time(1440)

recs = Q.get_all_records()
print([f't={r.arrival_date} collisions={arrival_classes[r.id_number]}'\
        for r in recs][:3])


