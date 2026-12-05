#!/bin/sh

# This script matches the 802.11 packet arrivals under gen-arrivals/
# with the robotic arm commands in the COMMANDS variable below

here=`pwd`

# Unexperienced operator @CarlosGuimaraes
COMMANDS="/home/netcom/Digital-Twin-Math-Formulation/datasets/carlos-dataset-50moves.csv"

for sce in `ls gen-confs`; do
    sce=`echo $sce | cut -d'j' -f1`
    sce=${sce::-1}
    echo $sce

    
    # TODO - remove below lines, they are there to filter 0.025pif case
    # Exit if the scenario is not Pif=0.025
    if ! echo $sce | grep "0.025pif" &> /dev/null; then
        continue
    fi
    # Exit if the scenario does not have constant distribution of arrivals
    if ! echo $sce | grep "const" &> /dev/null; then
        continue
    fi


    if [ ! -d "match-command-arrivals/$sce" ]; then
        mkdir "match-command-arrivals/$sce"
    fi

    # Move to simulator DIR
    #  & create arrivals
    cd ../../src
    for i in `seq 40`; do
        arrivals="$here/gen-arrivals/$sce/arrivals-$i.csv"
        matched_comms="$here/match-command-arrivals/$sce/match-comm-arrivals-$i.csv"

        # Check if the arrivals are already generated
        if ! [[ -f $matched_comms ]]; then
            echo "Generating $matched_comms"
            python3 match_command_arrivals.py $arrivals $COMMANDS\
                --out $matched_comms
        else
            echo "$matched_comms already exists"
        fi

    done
    cd $here
done


