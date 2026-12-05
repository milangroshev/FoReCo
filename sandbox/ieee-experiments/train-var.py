from statsmodels.tsa.vector_ar.var_model import VAR
import argparse
import pandas as pd



if __name__ == '__main__':
    # Parse args
    parser = argparse.ArgumentParser(description='Trains a VAR forecaster')
    parser.add_argument('df', type=str, help='path to train CSV with joints')
    parser.add_argument('train_size', type=float, help='e.g. 80 percent of the data')
    parser.add_argument('diff', type=int, help='difference order')
    parser.add_argument('freq', type=int, default=20, help='comm freq [ms]')
    parser.add_argument('out', type=str, default=None,
                        help='path to store the .pkl model')
    args = parser.parse_args()



    # Load the DataFrame with the training data
    df = pd.read_csv(args.df)

    # Downsample
    row_freq = args.freq // 20
    drop_rows = [i for i in range(len(df)) if i%row_freq!=0]
    df.drop(drop_rows, inplace=True)

    # Get the train set
    df = df.head(int(args.train_size * len(df)))
    
    # Print how the difference order impacts the metrics
    model = VAR(df[['joint_1', 'joint_2', 'joint_3',
                    'joint_4', 'joint_5', 'joint_6']])
    metrics = {'order':[], 'aic':[], 'bic':[], 'fpe':[], 'hqic':[]}
    print(f'Checking VAR quality')
    for i in range(20):
        result = model.fit(i)
        # print(result.summary())
        print(f'difference order={i}')
        print(f'  AIC={result.aic:.2f}, BIC={result.bic:.2f},' +\
              f' FPE={result.fpe:.2f}, HQIC={result.hqic:.2f}')


    # Run the fitting using the specified difference order
    var_model_fit = model.fit(args.diff)
    var_model_fit.save(args.out)

