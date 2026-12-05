import logging
import numpy as np
from math import exp, ceil, sqrt
from scipy.optimize import fsolve
from scipy.optimize import newton
from scipy.optimize import least_squares
from scipy.linalg import eig
from math import log10
import sys



class Model802_11():
    def __init__(self, Pif, Tif, n, omega, W, sigma, 
                 infty, m, P_B, H, SIFS, DIFS,
                 N_DBPS_DATA, N_DBPS_CON, delta, Ql, lambda_,
                 arrival_dist='constant', precision=1000,
                 p="brute", tau="brute", verbose="",
                 T_preamble=16, T_signal=4, N_SYM=4,
                 RTS_CTS=True):
        """
        A model for 802.11 with non-IEEE 802.11 interfering
        https://www.sciencedirect.com/science/article/pii/S138912861931148X
        "An analytical model for IEEE 802.11 with non-IEEE 802.11 interfering
        source"

        Pif: the probability that at the start of a slot the interfering
              source becomes active
        Tif: the average duration in multiples of 𝜎that the interfering source
             is active above the threshold (and hence detected by the stations)
        n: the number of STAs in the scenario
        omega: the probability that during an ongoing packet transmission, the
               interfering source becomes active, but this does not lead to
               the loss of a packet, as the FEC mecha- nism of the Physical
               Layer (PHY) is able to correct the corrupted bits due to the
               collision.
        W: Minimal backoff window size
        sigma: Channel idle slot (system slot)
        infty: large integer to treat as infinity
        m: limit for i in the states (i, j), with i = 0, ... , m + 1
        P_B: packet length in bytes
        H: header length
        SIFS: Short Interframe Space in μs
        DIFS: DCF Interframe Space in μs
        N_DBPS_DATA: the transmitted bytes per symbol for data
        N_DBPS_CON: the transmitted bytes per symbol with the control rate
        delta: propagation latency
        Ql: Queue length
        lambda_: average packet arrival rate
        arrival_dist: name of the arrival distribution 'constant' | 'Poisson'
        precision: precision for numerically solving p and tau
        verbose: level of verbosity for debugging ""|"v"
        p: the probability that the transmission of a packet is not successful
           if ("brute"), it is derived by brute force
           if ("numerically"), it is derived using fsolve()
        tau: probability that a station starts sending a packet in a randomly
             chosen time slot
             if ("brute"), it is derived by brute force
             if ("numerically"), it is derived using fsolve()
        T_preamble:  the transmission time for the preamble, 16μs by default
        T_signal: transmission time for the signal, 4μs by default
        N_SYM:  the transmission time for a symbol, 4μs by default
        RTS_CTS: if True, consider RTS/CTS schem, if not, basic scheme

        """
        self.Pif = Pif
        self.Tif = Tif
        self.Pa = Tif / ( Tif + 1/Pif ) if Pif>0 else 0
        self.n = n
        self.omega = omega
        self.W = W
        self.sigma = sigma
        self.infty = infty
        self.SIFS = SIFS
        self.DIFS = DIFS
        self.N_DBPS_DATA = N_DBPS_DATA
        self.N_DBPS_CON = N_DBPS_CON
        self.m = m
        self.P_B = P_B
        self.H = H
        self.T_preamble = T_preamble
        self.T_signal = T_signal
        self.N_SYM = N_SYM
        self.delta = delta
        self.Ql = Ql
        self.lambda_ = lambda_
        self.F = None # CDF of the arrival distribution
        self.q = None # probability of the queue being empty

        # Setup the logger DEBUG<INFO<WARNING<ERROR<CRITICAL
        FORMAT = '%(levelname)s:%(fn)s:%(message)s'
        log_extra = {'fn': 'init()'}
        if verbose == "":
            level = logging.WARNING # only WARNINGs or worse
        elif verbose == "v":
            level = logging.INFO # only INFOs or worse
        elif verbose == "vv":
            level = logging.DEBUG # log everything
        logging.basicConfig(format=FORMAT, level=level)
        self.logger = logging.getLogger('802.11-model')
        logger = self.logger
        
        # Set the arrival distribution CDF
        if arrival_dist == 'constant':
            self.F = lambda X: 1 if 1/lambda_ <= X else X / 1/lambda_
        elif arrival_dist == 'Poisson':
            self.F = lambda X: 1 - exp(-lambda_*X)

        # Scheme variables
        # eq.(14)
        self.P_L = self.T_preamble + self.T_signal + self.N_SYM *\
                   ceil( (16+8*(self.P_B+self.H)+6) / self.N_DBPS_DATA )
        # eq.(15)
        self.ACK = self.T_preamble + self.T_signal + self.N_SYM *\
                   ceil( (16+8*14+6) / self.N_DBPS_CON )

        # Basic scheme
        if not RTS_CTS:
            # eq.(12)
            self.Ts = self.P_L + self.SIFS + self.delta + self.ACK +\
                    self.DIFS + self.delta
            # eq.(13)
            self.Tc = self.P_L + self.DIFS + self.delta
        # RTS/CTS scheme
        else:
            # eq.(18)
            self.RTS = self.T_preamble + self.T_signal + self.N_SYM *\
                    ceil( (16+8*20+6) / self.N_DBPS_CON )
            # eq.(19)
            self.CTS = self.T_preamble + self.T_signal + self.N_SYM *\
                    ceil( (16+8*14+6) / self.N_DBPS_CON )
            # eq.(16)
            self.Ts = self.RTS + self.SIFS + self.delta + self.CTS +\
                    self.SIFS + self.delta + self.P_L + self.delta +\
                    self.ACK + self.DIFS + self.delta
            # eq.(17)
            self.Tc = self.RTS + self.DIFS + self.delta
            # eq.(13)
            self.Tc = self.P_L + self.DIFS + self.delta


        # #slots for success trasmnit
        # eq.(20)
        self.k = ceil(self.Ts / self.sigma)

        # #slots occupied under collision
        # eq.(21)
        self.l = ceil(self.Tc / self.sigma)
        


        # Derive p and tau via brute force
        if p == "brute" or tau == "brute":
            logger.info(f'Deriving p and τ using brute force')
            p_min, tau_min, min_err = 0, 0, 10000000000000000
            for p, tau in [[p/precision, tau/precision] for p in range(1,precision)
                    for tau in range(1,precision)]:
                logger.debug(f'trying p={p}, τ={tau}', extra=log_extra)
                err = sqrt(sum(map(lambda e: e**2, self.p_tau_system([p, tau]) )))
                v = self.stationary_dist(p=p, tau=tau)
                q = v[0,0]
                positives = sum(map(lambda v_: v_>0, v[0,:]))
                logger.debug(f'found p={p} τ={tau} q={q}' +\
                        f'sum(v>0)={positives} err={err}', extra=log_extra)
                if err < min_err and 0<=q<=1:
                    p_min, tau_min, min_err = p, tau, err
                    logger.debug(f'found p_min={p} τ_min={tau} q={q} err={err}',
                            extra=log_extra)
            logger.info(f'best solution:: found p={p_min} and τ={tau_min}')
            self.p = p_min
            self.tau = tau_min

        # Derive p and tau numerically
        elif p == "numerically" or tau == "numerically":
            p_min, tau_min, min_err = 0, 0, 1000000000000
            # Find the minimum error solution with different starting points
            logger.info(f'Deriving p and τ numerically', extra=log_extra)
            for p0, tau0 in [(p/precision,t/precision)\
                    for p in range(1,precision) for t in range(1,precision)]:
                logger.info(f'p0={p0} and τ0={tau0}', extra=log_extra)
                p, tau = self.__p_tau(p0, tau0)
                q = self.q_(p,tau) # compute q according to these values
                err = sqrt(sum(map(lambda e: e**2, self.p_tau_system([p, tau]) )))
                logger.info(f'p={p:.10e} τ={tau:.10e} q={q:.2e} ' +\
                        f'err={err:.2e}', extra=log_extra)
                # Log which are the associated μ and λ
                logger.debug(f'λ={self.lambda_:.4e}', extra=log_extra)
                for i in range(self.m+2):
                    logger.debug(f'μ_{i}={self.mu(i,tau):.4e}',
                            extra=log_extra)
                if err < min_err and (0<=p<=1) and (0<=tau<=1) and (0<=q<=1):
                    # print('  ok')
                    p_min, tau_min, min_err = p, tau, err
            logger.info(f'best solution:: found p={p_min} and τ={tau_min}',
                    extra=log_extra)
            self.p = p_min
            self.tau = tau_min

        # Derive p and tau numerically2
        elif p == "numerically2" or tau == "numerically2":
            logger.info(f'Deriving p using least squares', extra=log_extra)
            #opt_result = least_squares(self.lsq_p, x0=0.5, bounds=[0,1]) 
            # opt_result = least_squares(self.lsq_p, x0=0.533193738011190,
            #         bounds=[0,1], ftol=1e-1*log10(precision)) 
            opt_result = least_squares(self.lsq_p, x0=self.init_p(),
                    bounds=[0,1], ftol=1e-1*log10(precision)) 
            # opt_result = least_squares(self.lsq_p, x0=0.655, bounds=[0,1]) 
            logger.info(opt_result, extra=log_extra)
            self.p = opt_result.x[0]
            logger.info(f'found p={self.p} and τ={self.tau}', extra=log_extra)

        # p and tau given
        else:
            self.p = p
            self.tau = tau




        # q: Probability of empty queue
        self.q = self.q_(self.p, self.tau) 

        # Log which are the variables in the model
        logger.info(f'###### Model802_11 variables ######', extra=log_extra)
        logger.info(f'p={self.p}', extra=log_extra)
        logger.info(f'τ={self.tau}', extra=log_extra)
        logger.info(f'ω={self.omega}', extra=log_extra)
        logger.info(f'q={self.q}', extra=log_extra)
        logger.info(f'b(0,0)={self.b(0,0)}', extra=log_extra)
        # for i in range(self.m+2):
        #     for j in range(self.W_(i)):
        #         logger.info(f'b({i},{j})={self.b(i,j)}', extra=log_extra)
        logger.info(f'P_0\',0={self.P0p_0()}', extra=log_extra)
        logger.info(f'Pidle_0={self.Pidle_0()}', extra=log_extra)
        logger.info(f'Pidle_b={self.Pidle_b()}', extra=log_extra)
        logger.info(f'P0p_idle={self.P0p_idle()}', extra=log_extra)
        for n_ in range(1, self.n+1):
            logger.info(f'Ptr({n_})={self.Ptr(n_)}', extra=log_extra)
            logger.info(f'Ps({n_})={self.Ps(n_)}', extra=log_extra)
        logger.info(f'W={self.W}', extra=log_extra)
        for i in range(self.m+2):
            logger.info(f'W({i})={self.W_(i)}', extra=log_extra)
        logger.info(f'm={self.m}', extra=log_extra)
        logger.info(f'σ={self.sigma}', extra=log_extra)
        logger.info(f'σ~={self.sigmaTil()}', extra=log_extra)
        logger.info(f'P_L={self.P_L}', extra=log_extra)
        logger.info(f'SIFS={self.SIFS}', extra=log_extra)
        logger.info(f'ACK={self.ACK}', extra=log_extra)
        logger.info(f'DIFS={self.DIFS}', extra=log_extra)
        logger.info(f'δ={self.delta}', extra=log_extra)
        logger.info(f'Ts={self.Ts}', extra=log_extra)
        logger.info(f'Tc={self.Tc}', extra=log_extra)
        logger.info(f'k={self.k}', extra=log_extra)
        logger.info(f'l={self.l}', extra=log_extra)
        logger.info(f'λ={self.lambda_}', extra=log_extra)
        for i in range(self.m+3):
            logger.info(f'μ_{i}= {self.mu(i)}', extra=log_extra)
            logger.info(f'E[A]_{i}= {1/self.mu(i)}', extra=log_extra)
            logger.info(f'a({i})= {self.a(i)}', extra=log_extra)
        logger.info(f'Ql={self.Ql}', extra=log_extra)





    def init_p(self):
        """
        Computes the initial value of "p" to be used in the least_squares
        method to derive G.
        """

        Pif = self.Pif
        Tif = self.Tif
        omega = self.omega
        k = self.k
        log_extra={'fn': f'init_p()'}

        if (Pif == 0.0 and Tif == 0) or (Pif != 0.0 and Tif != 0):
            init_high = 0.0
            init_low = 99999999.0
            br = 0

            # for p_tmp = 0.001:0.001:0.999
            for p_tmp in [i/1000 for i in range(1, 1000)]:
                br = 0
                c = self.n
                x = (p_tmp-1)/(omega*(1-Pif)**k-(1-Pif)**k-omega);
                #                         x = -(1-Pif)^(-k)*(p_tmp-1);

                if x < 0.0:
                    br = 1
                else:
                    # ta = 1 - nthroot(x,c-1);
                    ta = 1 - x**(1/(c-1))
                    if x < 0.0 or ta < 0.0:
                        br = 1
                if br == 0:
                    if init_high <= p_tmp:
                        init_high = p_tmp
                    if init_low >= p_tmp:
                        init_low = p_tmp

            p0 = (init_high + init_low)/2.0
            self.logger.debug(f'p0={p0}', extra=log_extra)

            return p0

        return 533193738011190 # default value for 0.01 Pif


    def Ptr(self, n, tau=None):
        """
        Probabilitie that at least one out of n  stations transmits
        eq. (2)

        n: number of stations (in [0,self.n])

        Note: for numerical derivation of "tau", it is given

        returns: [0,1]
        """
        if tau == None:
            tau = self.tau

        if n > self.n or n < 0:
            return 0

        return 1 - (1 - tau)**n


    def Ps(self, n, tau=None):
        """
        being the probabilities that there is a successful transmission out of
        n stations respectively. 
        eq. (2)

        n: number of stations (in [0,self.n])

        Note: for numerical derivation of "tau", it is given

        returns: [0,1]
        """
        if tau == None:
            tau = self.tau

        if n > self.n or n < 0:
            return 0

        return n * tau * (1 - tau)**(n-1)



    def P0p_0(self, tau=None):
        """
        Probability to send immediately after post-back-off P0',0
        eq. (3)

        Note: for numerical derivation of "tau", it is given

        returns: [0,1]
        """
        if tau == None:
            tau = self.tau

        return self.F( self.W_(0) * self.sigmaTil(tau=tau) / 2 )


    def P0p_idle(self, tau=None):
        """
        Probability to go into idle state after post-back-off
        eq. (4)

        Note: for numerical derivation of "tau", it is given

        returns: [0,1]
        """
        if tau == None:
            tau = self.tau

        return 1 - self.F( self.W_(0) * self.sigmaTil(tau) / 2 )


    def Pidle_0(self, tau=None):
        """
        Probability to send immediately after idle state
        eq. (7)

        Note: for numerical derivation of "tau", it is given

        returns: [0,1]
        """
        if tau == None:
            tau = self.tau

        # There is an arrival before the first DIFS period ends and during that
        # DIFS period there are no other stations that start to transmit and
        # the interfering source is not active
        # eq.(5)
        P5 = self.F( self.DIFS ) *\
             ((1-self.Pif)*(1-tau)**(self.n-1))**(self.DIFS/self.sigma)


        # The first arrival at the tagged station occurs after the first DIFS
        # period ends, and during the time-interval the station was idle.
        # The medium has been sensed idle. In that case, the packet is sent
        # immedi-ately, i.e., a transition to state S(0, 0) occurs
        # eq.(6)
        P6 = (1- self.F( self.DIFS ))*\
             ((1-self.Pif)*(1-tau)**(self.n-1))**(self.DIFS/self.sigma) *\
             self.F( self.sigma )*\
              sum([ (1-self.F( self.sigma*t )) *\
                     ((1-self.Pif)*(1-tau)**(self.n-1))**t\
                     for t in range(self.infty)])

        return P5 + P6



    def Pidle_b(self, tau=None):
        """
        Probability to send after back-off after idle state
        eq. (8)

        Note: for numerical derivation of "tau", it is given

        returns: [0,1]
        """
        if tau == None:
            tau = self.tau

        return 1 - self.Pidle_0(tau=tau)


    def b(self, i, j, p=None, tau=None):
        """
        Probability of node in backoff state S_i,j
        eq. (11)

        Note: this function is used to derive p numerically, thus
        it has the chance of forcing those values by argument to evaluate
        b(i,j) for different combinations of those values.

        Note: for numerical derivation of "p", it is given
        Note: for numerical derivation of "tau", it is given

        returns: float
        """
        log_extra={'fn': f'b({i},{j},p={p},tau={tau})'}
        logger = self.logger

        # Compute q if needed
        if p != None or tau != None:
            compute_q = True
        else:
            compute_q = False

        # Check if p/tau are given
        if p == None:
            p = self.p
        if tau == None:
            tau = self.tau
        if compute_q:
            q = self.q_(p=p, tau=tau)
        else:
            q = self.q
        

        if i==j==0:
            logger.debug(f'Computing D1', extra=log_extra)
            logger.debug(f'tau={tau}  type(tau)={type(tau)}', extra=log_extra)
            logger.debug(f'p={p}  type(p)={type(p)}', extra=log_extra)
            logger.debug(f'self.P0p_0 = {self.P0p_0(tau)}', extra=log_extra)
            D1aA = sum([(2*p)**i for i in range(1,self.m+1)]) + p*(2*p)**self.m
            D1aB = (p*(1-p**(self.m+1))) / (1-p)
            D1a = 1/2*(self.W * D1aA + D1aB)
            D1b =  q*( (2*self.P0p_0(tau)+self.W+1)/2 )
            D1 = D1a + D1b
            logger.debug(f'finished computing D1', extra=log_extra)

            logger.debug(f'Computing D2', extra=log_extra)
            D2 = (q*self.P0p_idle(tau)*(self.Pidle_0(tau)+1))\
                    / (self.Pidle_0(tau)+self.Pidle_b(tau))\
                 + (self.W+1)*( (q*self.P0p_idle(tau)*self.Pidle_b(tau))\
                                /(self.Pidle_0(tau)+self.Pidle_b(tau))+(1-q)) /2
            logger.debug(f'finished computing D2', extra=log_extra)
            logger.debug(f'D1={D1}, D2={D2}', extra=log_extra)

            return 1 / (D1 + D2)

        else:
            pass # TODO



    def G(self, p=None, tau=None):
        """
        Computes the rate matrix of the associated QBD process.

        Note: for numerical derivation of "p", it is given
        Note: for numerical derivation of "tau", it is given

        return: G
        """

        if p == None:
            p = self.p
        if tau == None:
            tau = self.tau

        # Eq. (38)
        B0 = np.array([self.lambda_*self.a(m_, p=p)\
                       for m_ in range(self.m+3)], ndmin=2)

        # Eq. (39)
        B1 = np.array([-self.lambda_], ndmin=2)

        # Eq. (40)
        B2 = np.array([self.mu(m_, tau) for m_ in range(self.m+3)], ndmin=2).T

        # Eq. (42)
        A0 = np.diag(np.diag(np.ones([self.m+3, self.m+3]) * self.lambda_))

        # Eq. (43)
        A1 = np.diag(np.array([-self.lambda_-self.mu(m_, tau)\
                               for m_ in range(self.m+3)]))

        # Eq. (44)
        A2 = np.array([
            [self.a(j, p) * self.mu(i, tau) for j in range(self.m+3)]
            for i in range(self.m+3)
        ])

        # Eq. (45)
        # - First row
        G = np.hstack([B1, B0])
        for _ in range(self.Ql-1):
            G = np.hstack([G, np.zeros(shape=B0.shape)])
        # - Second row
        second = np.hstack([B2, A1, A0])
        for _ in range(self.Ql-2):
            second = np.hstack([second, np.zeros(shape=A0.shape)])
        G = np.vstack([G, second])
        # - ith row
        for row in range(2, self.Ql):
            prepends = row-2
            appends = self.Ql - 3 - prepends

            ith = np.zeros(shape=B2.shape)
            for _ in range(prepends):
                ith = np.hstack([ith, np.zeros(shape=A0.shape)])
            ith = np.hstack([ith, A2, A1, A0])
            for _ in range(appends):
                ith = np.hstack([ith, np.zeros(shape=A0.shape)])

            G = np.vstack([G, ith])
        # - Last row
        last = np.zeros(shape=B2.shape)
        for _ in range(prepends+1):
            last = np.hstack([last, np.zeros(shape=A0.shape)])
        last = np.hstack([last, A2, A1+A0])
        G = np.vstack([G, last])

        return G


    def stationary_dist(self, p=None, tau=None):
        """
        Stationary distribution of the number of packets in a station.

        Note: for numerical derivation of "p", it is given
        Note: for numerical derivation of "tau", it is given

        returns: \hat{v} Eq.(46)
        """
        log_extra = {'fn': f'stationary_dist(p={p}, tau={tau})'}
        logger = self.logger

        if p == None:
            p = self.p
        if tau == None:
            tau = self.tau

        # Solve the system (_v is \hat{v})
        #   _v*G = _0  (47)
        #   _v*_e = 1  (48)
        #
        # STRATEGY: G is full-rank -- see (45) -- so we can use an ax=b
        # approach. In particular we do
        #
        #   _v*G - _v*_e *_eT = (-1, ..., -1)       (1.A)
        #   _v * (G - _e*_eT) = (-1, ..., -1)       (2.A)
        #   _v * (G - ONEs) = (-1, ..., -1)
        #
        #   * with ONES being a matrix filled with ones
        #   * G-I is also full rank, so we can invert it
        #

        logger.debug('Creating G', extra=log_extra)
        G_ = self.G(p=p, tau=tau)
        logger.debug(f'  finished, G_.shape={G_.shape}', extra=log_extra)


        #
        ## NOTE: deprecated way of computing v
        #
        # print(f'Lets iterate an initial vector [1, 0, 0 ... 0]')
        # v = np.zeros(shape=(1,G_.shape[1]))
        # v[0,0] = 1
        # print(f'  v={v[0,:20]} -> norm={np.linalg.norm(v)}')
        # for _ in range(100):
        #     v = np.matmul(v, G_)
        #     print(f'  v={v[0,:20]} -> norm={np.linalg.norm(v)}')

        logger.debug(f'Computing (G-1)^-1', extra=log_extra)
        minus_ones = -1 * np.ones(shape=(1,G_.shape[1]))
        v = np.matmul(minus_ones, np.linalg.inv(G_ - 1))
        logger.debug(f'   minus_ones.shape={minus_ones.shape}', extra=log_extra)
        logger.debug(f'  finished v.shape={v.shape}', extra=log_extra)
        logger.debug(f'  v*G={np.matmul(v,G_)}', extra=log_extra)
        logger.debug(f'  v*e={sum(v[0])}', extra=log_extra)
        i, counter = 1, 1
        logger.debug(f'   v_0={v[0,0]}',
                    extra=log_extra)
        while i < v.shape[1]:
            logger.debug(f'   v_{counter}={sum(v[0,i:i+self.m+3])}',
                    extra=log_extra)
            counter += 1
            i += self.m+3
        logger.debug(f'  finished v.shape={v.shape}', extra=log_extra)

        return v




    def stationary_dist2(self, p=None, tau=None):
        """
        Stationary distribution of the number of packets in a station.

        Note: for numerical derivation of "p", it is given
        Note: for numerical derivation of "tau", it is given

        returns: \hat{v} Eq.(46)
        """
        log_extra = {'fn': f'stationary_dist(p={p}, tau={tau})'}
        logger = self.logger

        if p == None:
            p = self.p
        if tau == None:
            tau = self.tau

        # Solve the system (_v is \hat{v})
        #   _v*G = _0  (47)
        #   _v*_e = 1  (48)
        #
        # STRATEGY:
        #   _v*I - _v*G = _v - _0 = _v
        #
        #   use the eigenvector with eigenvalue near 1 to derive _v
        #   using the matrix P=I-G

        logger.debug('Creating G', extra=log_extra)
        G_ = self.G(p=p, tau=tau)
        logger.debug(f'  finished, G_.shape={G_.shape}', extra=log_extra)


        logger.debug(f'Computing left eig. P=I_G', extra=log_extra)
        P = np.identity(G_.shape[1]) - G_
        evals, levects = eig(P, left=True, right=False)
        valsdiff = list( map( lambda el: abs(el-1), evals ) )
        # Find nearest eigenval to 1
        i = valsdiff.index(min(valsdiff))
        v = levects[:,i]
        v = np.real(v / sum(v)) # normalize

        logger.debug(f'  finished v.shape={v.shape}', extra=log_extra)
        logger.debug(f'  v*G={np.matmul(v,G_)}', extra=log_extra)
        #logger.debug(f'  v*e={sum(v[0])}', extra=log_extra)
        i, counter = 1, 1
        logger.debug(f'   v_0={v[0]}', extra=log_extra)
        while i < len(v):
            logger.debug(f'   v_{counter}={sum(v[i:i+self.m+3])}',
                    extra=log_extra)
            counter += 1
            i += self.m+3
        logger.debug(f'  finished v.shape={v.shape}', extra=log_extra)

        return v


    def q_(self, p=None, tau=None):
        """
        Probability that the queue is empty.

        Note: for numerical derivation of "p", it is given
        Note: for numerical derivation of "tau", it is given

        return: [0,1]
        """
        log_extra = {'fn': f'q_(p={p}, tau={tau})'}
        logger = self.logger

        if p == None:
            p = self.p
        if tau == None:
            tau = self.tau

        logger.debug(f'Computing stationary distribution', extra=log_extra)
        stat = self.stationary_dist(p=p, tau=tau)
        logger.debug(f'shape={stat.shape} stat_distrib[0,0]={stat[0,0]}',
                extra=log_extra)
        return stat[0,0]


    def sigmaTil(self, tau=None):
        """
        Average channel slot time

        Note: for numerical derivation of "tau", it is given

        return: float
        """
        log_extra = {'fn': f'sigmaTil(tau={tau})'}
        logger = self.logger

        if tau == None: # tau not given
            tau = self.tau
        Ptr_n_1 = self.Ptr(self.n-1, tau=tau)
        Ps_n_1 = self.Ps(self.n-1, tau=tau)

        # eq.(22)
        P22 = (1 - Ptr_n_1) * (1 - self.Pif) * self.sigma
        logger.debug(f'P22={P22}', extra=log_extra)

        # eq.(23)
        P23 = self.Pif * (self.Tif + self.sigma)
        logger.debug(f'P23={P23}', extra=log_extra)

        # eq.(24)
        P24 = Ps_n_1 * ( (1-self.Pif)**(self.k+1)\
                                    *(self.Ts+self.sigma)\
                    + sum([(1-self.Pif)**j * self.Pif * self.omega\
                            *(self.Ts - j*self.sigma + self.Tif + self.sigma)\
                            for j in range(self.k)]) )
        logger.debug(f'P24={P24}', extra=log_extra)

        # eq.(26)
        P26 = Ps_n_1 * (1-self.Pif)**self.k * self.Pif\
                * (self.Ts + self.Tif + self.sigma)
        logger.debug(f'P26={P26}', extra=log_extra)

        # eq.(27)
        P27 = Ptr_n_1 * (1 - Ps_n_1/Ptr_n_1)\
                * (1-self.Pif)**(self.l+1) * (self.Tc + self.sigma)
        logger.debug(f'P27={P27}', extra=log_extra)

        # eq.(28)
        P28 = Ptr_n_1 * (1 - Ps_n_1/Ptr_n_1)\
                * (1-self.Pif)**self.l * self.Pif\
                * (self.Tc + self.Tif + self.sigma)
        logger.debug(f'P28={P28}', extra=log_extra)

        # eq.(29)
        P29 = Ps_n_1 * sum([(1-self.Pif)**j * self.Pif\
                * (1-self.omega) * (j*self.sigma + self.Tif + self.sigma)\
                for j in range(1, self.k)])
        logger.debug(f'P29={P29}', extra=log_extra)

        # eq.(30)
        P30 = Ptr_n_1 * (1 - Ps_n_1/Ptr_n_1)\
                * sum([(1-self.Pif)**n_ * self.Pif\
                       * (n_*self.sigma + self.Tif + self.sigma)\
                       for n_ in range(1, self.l)])
        logger.debug(f'P30={P30}', extra=log_extra)

        # sigmaTilde is the sum of above probabilities
        return P22 + P23 + P24 + P26 + P27 + P28 + P29 + P30


    def lsq_p(self, p):
        """
        Least square function to derive p and tau numerically.
        If lsq_p is minimized based on p, that is the solution of p.

        This function has to be invoked by scipy.optimize.least_squares
        to find the solution of the problem:
           min_p ||f(p)||^2
             0 <= p <= 1
        It uses eq (31) and (33) to define f(p).
        That is lst_p(p) = f(p)

        NOTE: this function updates the value self.tau each time it is invoked

        return: f(p)
        """
        p = p[0]
        self.tau = 1 - ((p-1)/(self.omega*(1-self.Pif)**self.k - \
                (1-self.Pif)**self.k - self.omega))**(1/(self.n-1))

        tau1 = self.b(0,0, p=p, tau=self.tau) * (1-p**(self.m+2))/(1-p)

        return np.array([tau1 - self.tau])


    def p_tau_system(self, pt):
        """
        Returns the evaluation of p=pt[0] and tau=pt[1] in the
        system of 2x equations with those two incognitas.

        f1(p,tau)=0
        f2(p,tau)=0

        return: [f1(p,tau), f2(p,tau)]
        """
        log_extra = {'fn': f'p_tau_system(pt=[{pt[0]:.2f}, {pt[1]:.2f}])'}
        logger = self.logger

        b00 = self.b(0,0,p=pt[0],tau=pt[1])
        logger.debug(f'p={pt[0]}   type={type(pt[0])}', extra=log_extra)
        logger.debug(f'tau={pt[1]}   type={type(pt[1])}', extra=log_extra)
        logger.debug(f'omega={self.omega}   type={type(self.omega)}',
                extra=log_extra)
        logger.debug(f'Pif={self.Pif}    type={type(self.Pif)}', extra=log_extra)
        logger.debug(f'k={self.k}   type={type(self.k)}', extra=log_extra)
        logger.debug(f'n={self.n}   type={type(self.n)}', extra=log_extra)
        logger.debug(f'b00={b00}', extra=log_extra)
        scnd=(pt[0]-1)/(self.omega*(1-self.Pif)**self.k -(1-self.Pif)**self.k - self.omega)
        logger.debug(f'scnd={scnd}   type(scnd)={type(scnd)}', extra=log_extra)
        scnd_pow=scnd**(1/(self.n-1))
        logger.debug(f'scnd^1/n-1={scnd_pow}   type(scnd)={type(scnd_pow)}',
                extra=log_extra)
        frst=pt[1] - 1
        logger.debug(f'frst={frst}   type(frst)={type(frst)}', extra=log_extra)
        logger.debug(f'frst+scnd={frst+scnd}', extra=log_extra)
        deb = pt[1] - 1 + ((pt[0]-1)/(self.omega*(1-self.Pif)**self.k -\
                 (1-self.Pif)**self.k - self.omega))**(1/(self.n-1)) #(33)
        deb2 = pt[1]-(b00*(1-pt[0]**(self.m+2)))\
                / (1-pt[0]) #(31)
        logger.debug(f'deb=~{deb}', extra=log_extra)
        logger.debug(f'deb2=~{deb2}', extra=log_extra)
        sol = [deb, deb2]
        logger.debug(f'sol={sol}', extra=log_extra)

        logger.debug(f'Computing b(0,0)', extra=log_extra)
        b00 = self.b(0,0,p=pt[0],tau=pt[1])
        logger.debug(f'  finished computing b(0,0)', extra=log_extra)

        logger.debug(f'Solving the system p_tau', extra=log_extra)
        ptau = [
            pt[1] - 1 + ((pt[0]-1)/(self.omega*(1-self.Pif)**self.k -\
                 (1-self.Pif)**self.k - self.omega))**(1/(self.n-1)), #(33)
            pt[1]-(self.b(0,0,p=pt[0],tau=pt[1])*(1-pt[0]**(self.m+2)))\
                    / (1-pt[0]) #(31)
        ]
        logger.debug(f'  ptau={ptau}', extra=log_extra)
        logger.debug(f'  solution -> p={ptau[0]} tau={ptau[1]}', extra=log_extra)


        return ptau



    def __p_tau(self, p0, tau0):
        """
        Numerically derive p and tau
        p- the probability that the transmission of a packet is not successful
        tau- probability that a station starts sending a packet in a randomly
             chosen time slot 
        
        p0: initial point of solver for p
        tau0: initial point of solver fot tau

        returns [p,tau]
        """

        # See
        # https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.fsolve.html#scipy.optimize.fsolve
        return fsolve(self.p_tau_system, x0=[p0, tau0])


    def W_(self, i):
        """
        Back-off window size at stage s(t)=i

        Computation of the window size Wm is specified
        below (8). In particular it says:
        "The CW of the last two stages Wm and
        Wm+1 both equal the maximum window size of 2^m*W"

        Note:
        Using https://arxiv.org/pdf/1604.08625.pdf
        Table III values for CWmin CWmax in 802.11ac

        return float
        """
        CWmin, CWmax = self.W, 1023 # 802.11ac values W should be 15

        # max RTX reached
        if i >= self.m:
            return 2**self.m*CWmin

        return min(CWmax, 2**i*CWmin) # 2^i*W_0



    def a(self, i, p=None):
        """
        Probability of a packet being transmitted after i unsuccessful
        transmissions.

        Note: for numerical derivation of "p", it is given
        
        return float
        """

        if p == None:
            p = self.p


        if i == self.m+2:
            return p**i

        return p**i * (1 - p)


    def mu(self, i, tau=None):
        """
        Service rate of a packet of class i

        Note: for numerical derivation of "tau", it is given

        returns float
        """
        if tau == None: # tau not given
            tau = self.tau
            sigmaTilde = self.sigmaTil()
        else: # tau given
            sigmaTilde = self.sigmaTil(tau)


        # Eq. (36)
        Tcol = (1-self.Pif)**self.l * self.Tc
        Tcol += sum([(1-self.Pif)**(b-1) * self.Pif *
            (self.sigma*(b-1) + self.Tif) for b in range(1, self.l+1)])
            
        if i < self.m + 2:
            # Eq. (35)
            EAi = self.Ts + i*Tcol
            EAi += sigmaTilde * sum([(self.W_(j)-1)/2 for j in range(i+1)])
        else: # i=m+2
            EAi = (self.m+2)*Tcol
            EAi += sigmaTilde * sum([(self.W_(j)-1)/2\
                    for j in range(self.m+2)])

        return 1 / EAi



