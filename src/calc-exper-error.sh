#!/bin/bash - 
#===============================================================================
#
#          FILE: calc-exper-error.sh
# 
#         USAGE: ./calc-exper-error.sh 
# 
#   DESCRIPTION: 
# 
#       OPTIONS: ---
#  REQUIREMENTS: ---
#          BUGS: ---
#         NOTES: ---
#        AUTHOR: YOUR NAME (), 
#  ORGANIZATION: 
#       CREATED: 14/09/21 17:10
#      REVISION:  ---
#===============================================================================

set -o nounset                              # Treat unset variables as an error

ideal_joints_csv="../results/experimental/robot-simulator/ideal/joints_ideal-xyz.csv"
lossy_joints_csv="../results/experimental/jammer/joint_states_jammer_no_foreco-xyz.csv"
joints_csv="../results/experimental/jammer/joint_states_jammer_foreco_0-xyz.csv"

ideal_tmp="/tmp/ideal-tmp.csv"
lossy_tmp="/tmp/lossy-tmp.csv"
joints_tmp="/tmp/joints-tmp.csv"
ideal_tmp2="/tmp/ideal-tmp2.csv"
lossy_tmp2="/tmp/lossy-tmp2.csv"
joints_tmp2="/tmp/joints-tmp2.csv"

ideal_off=".19"
lossy_off="-.3"
joints_off="-2.45"


# Ideal shift
offset=`head -n2 $ideal_joints_csv | tail -n1 | cut -d, -f1`
awk -F, "NR>1{ printf(\"%.9f,%f,%f,%f\n\", (\$1-$offset)/10^9+$ideal_off, \$4,\$5,\$6) }" $ideal_joints_csv > $ideal_tmp

# Lossy shift
offset=`head -n2 $lossy_joints_csv | tail -n1 | cut -d, -f1`
awk -F, "NR>1{ printf(\"%.9f,%f,%f,%f\n\", (\$1-$offset)/10^9+$lossy_off, \$4,\$5,\$6) }" $lossy_joints_csv > $lossy_tmp

# Joints shift
offset=`head -n2 $joints_csv | tail -n1 | cut -d, -f1`
awk -F, "NR>1{ printf(\"%.9f,%f,%f,%f\n\", (\$1-$offset)/10^9+$joints_off, \$4,\$5,\$6) }" $joints_csv > $joints_tmp


# Filter by start and end
start=1
end=30
end=20 # we measure until sec 20, because no shift in time
       # to align with the simulations
echo "== Data from sec $start to second $end =="
awk -F, "(\$1>=$start && \$1<=$end) { print \$0 }" $ideal_tmp > $ideal_tmp2
awk -F, "(\$1>=$start && \$1<=$end) { print \$0 }" $lossy_tmp > $lossy_tmp2
awk -F, "(\$1>=$start && \$1<=$end) { print \$0 }" $joints_tmp > $joints_tmp2

# Merge files ideal_vs_lossy, ideal_vs_joints
echo "real RMSE [mm]:"
paste -d, $ideal_tmp2 $lossy_tmp2 |\
    awk -F, 'BEGIN {err=0; cum=0}
                   {err=err+($2-$6)^2+($3-$7)^2+($4-$8)^2; cum=cum+1}
             END   { print 1000*sqrt(err/cum) }'
echo "FORECO RMSE [mm]:"
paste -d, $ideal_tmp2 $joints_tmp2 |\
    awk -F, 'BEGIN {err=0; cum=0}
                   {err=err+($2-$6)^2+($3-$7)^2+($4-$8)^2; cum=cum+1}
             END   { print 1000*sqrt(err/cum) }'


# Remove the tmp files
# rm $ideal_tmp
# rm $lossy_tmp
# rm $joints_tmp
# rm $ideal_tmp2
# rm $lossy_tmp2
# rm $joints_tmp2

