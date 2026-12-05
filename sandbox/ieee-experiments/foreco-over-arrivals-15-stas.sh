#!/bin/sh

# This script uses the 802.11 arrivals under gen-arrivals/
# and executes FORECO on top
#
# the model uses var-model-20ms-10lag-100per.plk or a MA
#  which is a VAR trained model with 
#   $ python3 train-var.py ../../datasets/milan-dataset-50moves.csv 1 10 20 var-model-20ms-10lag-100per.plk
#  that is, the 100% of the dataset, 10 lags, and 20ms of commands freq.
# Or a MA with 10 lags
#


here=`pwd`
forecaster='ma'
# forecaster='var'


for sce in `ls gen-confs`; do
    sce=`echo $sce | cut -d'j' -f1`
    sce=${sce::-1}

    # TODO - remove below lines, they are there to filter 15 STA cases
    # Exit if the scenario is not 15 STAs
    if ! echo $sce | grep "\-15stas" &> /dev/null; then
        continue
    fi
    # Exit if the scenario does not have constant distribution of arrivals
    if ! echo $sce | grep "const" &> /dev/null; then
        continue
    fi


    # Create scenario directory if it doesn't exist
    echo $sce
    if [ $forecaster == 'ma' ]; then
        if [ ! -d "foreco-over-arrivals-ma/$sce" ]; then
            mkdir "foreco-over-arrivals-ma/$sce"
        fi
    else
        if [ ! -d "foreco-over-arrivals/$sce" ]; then
            mkdir "foreco-over-arrivals/$sce"
        fi
    fi


    # Move to simulator DIR
    #  & create arrivals
    cd ../../src
    for i in `seq 40`; do
        # Generate the input parameters for FORECO
        if [ $forecaster == 'ma' ]; then
            foreco_out="$here/foreco-over-arrivals-ma/$sce/foreco-over-arrivals-$i.csv"
            foreco_out_joints="$here/foreco-over-arrivals-ma/$sce/foreco-over-arrivals-$i-joints.csv"
            foreco_conf="$here/config-foreco-ieee-tnsm-ma.json"
        else
            foreco_out="$here/foreco-over-arrivals/$sce/foreco-over-arrivals-$i.csv"
            foreco_out_joints="$here/foreco-over-arrivals/$sce/foreco-over-arrivals-$i-joints.csv"
            foreco_conf="$here/config-foreco-ieee-tii.json"
        fi
        matched_comms="$here/match-command-arrivals/$sce/match-comm-arrivals-$i.csv"
        niryo_conf="$here/../../src/niryo.urdf"

        # Check if FORECO already run over arrivals
        if ! [[ -f $foreco_out ]]; then
            echo "Generating $foreco_out"
            python3.7 foreco.py\
                $matched_comms\
                $foreco_conf\
                $foreco_out_joints\
                --urdf $niryo_conf\
                --xyzOut $foreco_out
        else
            echo "$foreco_out already exists"
        fi

    done
    cd $here
done


