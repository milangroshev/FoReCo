from statsmodels.tsa.vector_ar.var_model import VARResults
from statsmodels.iolib.smpickle import load_pickle
import numpy as np

__metaclass__ = type

class Forecaster:
    """
    Base class for Forecasters
    """
    def __init__(self):
        pass
    def forecast(self, lag, ahead, buff):
        """
        Note: buff[0] is a more recent command than buff[1]
        Note: the forecast method should retunr a list
        """
        pass



class VarForecaster(Forecaster):
    """
    Class implementing the VAR forecasting
    """

    def __init__(self, model):
        """
        model: path to the stored VAR model .pkl file
        #model_fit.save('model.pkl')
        """
        super(VarForecaster, self).__init__()
        self.model = load_pickle(model)


    def forecast(self, lag, ahead, buff):
        # Note: it must return a list

        # buff=[joints@t_N, joints@t_N-1, ...]
        # rev_buff = [..., joints@t_N-1, joints@t_N]

        #print(f'Gonna forecast lag={lag} ahead={ahead}')
        #print(f'    len(buff)={len(buff)}')
        #print(f'  buff={buff}')

        rev_buff = buff[::-1]
        #print(f'  rev_buff={rev_buff}')
        pred = self.model.forecast(y=rev_buff[-lag:], steps=ahead)

        return list( pred[::-1] )




class MaForecaster(Forecaster):
    """
    Class implementing the MA forecasting
    """

    def __init__(self):
        """
        """
        super().__init__()

    def forecast(self, lag, ahead, buff):
        # forecasts ahead stamps using the last lag stamps of buff
    
        # Compute a MA with a sliding window of size lag
        ma_buff = list(buff[:lag])
        for _ in range(ahead):
            ma_buff = [np.mean(ma_buff, axis=0)] + ma_buff[:-1]
        
        return ma_buff[:ahead]




class ReplicateForecaster(Forecaster):
    """
    Class implementing a forecaster that replicates the last element in buffer
    """

    def __init__(self):
        super().__init__()


    def forecast(lag, ahead, buff):
        # the forecasted command is the most recent one inside buff
    
        return [buff[0]] * ahead
