#!/bin/sh

# Note: this generation of packets work
#       for the simulator802_11.py in commit
#       6706f4bd45e021f4e9f32e419e2606d1cc2ac0d0

here=`pwd`

for sce in `ls gen-confs`; do
    sce=`echo $sce | cut -d'j' -f1`
    sce=${sce::-1}
    echo $sce
    if [ ! -d "gen-arrivals/$sce" ]; then
        mkdir "gen-arrivals/$sce"
    fi

    # Move to simulator DIR
    #  & create arrivals
    cd ../../src
    for i in `seq 40`; do
        arrivals="$here/gen-arrivals/$sce/arrivals-$i.csv"

        # Check if the arrivals are already generated
        if ! [[ -f $arrivals ]]; then
            echo "Generating $arrivals"
 
            python3 simulator802_11.py\
                "$here/gen-confs/$sce.json"\
                --out $arrivals
        else
            echo "$arrivals already exists"
        fi

    done
    cd $here
done


