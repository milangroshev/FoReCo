#!/bin/bash


arrivals_DIR="gen-arrivals"

for sce in `ls $arrivals_DIR`; do
    delay=0;
    sims=0;

    for arrivals in `ls "$arrivals_DIR/$sce"`; do
        file="$arrivals_DIR/$sce/$arrivals"
        f_delay=`awk -F, 'BEGIN {del=0;packs=0;} NR>1{del+=($8-$4)*1000; packs+=1} END{ print del/packs}' $file`
        delay=`echo "scale=2;$delay+$f_delay" | bc`
        sims=$(( sims + 1 ))
    done

    # Print the scenario avg. delay
    if [[ $sims -ne 0 ]]; then
        sce_avg_delay=`echo "scale=2; $delay / $sims" | bc`
        echo "$sce avg. delay ->" $sce_avg_delay
    else
        echo $sce has no arrivals
    fi
done

