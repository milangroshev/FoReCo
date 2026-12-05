#!/bin/bash

# This script generates the FORECO error heatmap data files

here=`pwd`


# Number of STAs transmiting in the scenario
STAS=(5 15 25)

# Interference values considered in the heatmap
Pifs=("0.01" "0.025" "0.05")
Tifs=(10 50 100)
TifsSig=("9e-05" "0.00045" "0.0009")

# Whether to compute RMSE on forecasts, or over all the trace
onlyForecast=1

# FORECO method
var=0 # 1 if VAR, 0 if MA

# Select which commands to grep for RMSE computation
if [[ $onlyForecast -eq 1 ]]; then
    expr="forecast"
else
    expr="forecast\|real"
fi


for n in ${STAS[@]}; do
    # Create the heatmap for n STAs
    if [[ $onlyForecast -eq 1 ]]; then
        if [[ $var -eq 0 ]]; then
            heatmap="heatmap-data/foreco-forecasts-ma-rmse-heatmap-data-$n-stas.txt"
        else
            heatmap="heatmap-data/foreco-forecasts-rmse-heatmap-data-$n-stas.txt"
        fi
        soa_heatmap="heatmap-data/soa-forecasts-rmse-heatmap-data-$n-stas.txt"
    else
        if [[ $var -eq 0 ]]; then
            heatmap="heatmap-data/foreco-all-ma-rmse-heatmap-data-$n-stas.txt"
        else
            heatmap="heatmap-data/foreco-all-rmse-heatmap-data-$n-stas.txt"
        fi
        soa_heatmap="heatmap-data/soa-all-rmse-heatmap-data-$n-stas.txt"
    fi
    touch $heatmap
    

    for pif in ${Pifs[@]}; do
        for tifidx in `seq 0 $(( ${#Tifs[@]} - 1 ))`; do
            sce="conf-"$n"stas-"$pif"pif-"${TifsSig[tifidx]}"tif-constantdist"

            # Use the MA simulations (VAR=0) or the VAR simulations (VAR=1)
            if [[ $var -eq 0 ]]; then
                foreco_csvs="foreco-over-arrivals-ma/$sce/*[0-9]\.csv"
            else
                foreco_csvs="foreco-over-arrivals/$sce/*[0-9]\.csv"
            fi

            cum_rmse=0
            soa_cum_rmse=0
            N=0
            for foreco_out in `ls $foreco_csvs`; do
                file="$foreco_out"

                # FORECO RMSE
                rmse=`grep $expr $file | awk -F, '
                  BEGIN { N=0; dist=0; }
                  NR>=1 { dist=dist + ($4-$7)^2 + ($5-$8)^2 + ($6-$9)^2; N=N+1 }
                  END { printf("%f\n", sqrt(dist/N)) }
                '`

                # SoA RMSE - command repetition
                soa_rmse=`awk -F, '
                  BEGIN {
                      lx=0; ly=0; lz=0; # last real x,y,z
                      all_dist=0; forc_dist=0;
                      N_all=0; N_forc=0;
                  }
                  NR>=1 {
                      dist=0;
                      if ($3=="real") {
                          lx=$4;
                          ly=$5;
                          lz=$6;
                      }

                      if ($3 == "forecast") {
                          dist=(lx-$7)^2 + (ly-$8)^2 + (lz-$9)^2;
                          forc_dist=forc_dist+dist;
                          N_forc=N_forc+1;
                      }

                      all_dist=all_dist+dist;
                      N_all=N_all+1
                  }
                  END { printf("%f %f\n", sqrt(forc_dist/N_forc), sqrt(all_dist/N_all)) }
                ' $file`
                
                # Get the all/forecast RMSE for SoA solution
                if [[ $onlyForecast -eq 1 ]]; then
                    soa_rmse=`echo $soa_rmse | cut -d' ' -f1`
                else
                    soa_rmse=`echo $soa_rmse | cut -d' ' -f2`
                fi


                echo RMSE=$rmse SoA_RMSE=$soa_rmse for $file
                cum_rmse=`echo "scale=8; $cum_rmse + $rmse" | bc`
                soa_cum_rmse=`echo "scale=8; $soa_cum_rmse + $soa_rmse" | bc`
                N=$(( N + 1 ))
            done


            # Add line to heatmap (Tif,Pif,mean-RMSE)
            mean_rmse=`echo "scale=8; $cum_rmse / $N" | bc`
            soa_mean_rmse=`echo "scale=8; $soa_cum_rmse / $N" | bc`
            pif_per=`echo $pif*100 | bc`
            echo Tif=${Tifs[tifidx]}, Pif=$pif_per%, RMSE=$mean_rmse, SoA_RMSE=$soa_mean_rmse
            echo "${Tifs[tifidx]},$pif_per,$mean_rmse" >> $heatmap
            echo "${Tifs[tifidx]},$pif_per,$soa_mean_rmse" >> $soa_heatmap
        done
    done
done


