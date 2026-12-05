# Get fw kinematics
the plotting scripts under `/src/` use the fw kinematic
conversion of the results under `/results/`. Such
files are obtained by running:


```
bash
#...

python3 forward-kinematics.py ../results/experimental/robot-simulator/5/issued_5consecutive.csv ../src/niryo.urdf 3 8 /tmp/robot-simulator/5/issued_5consecutive-xyz.csv
python3 forward-kinematics.py ../results/experimental/robot-simulator/25/issued_25consecutive.csv ../src/niryo.urdf 3 8 /tmp/robot-simulator/25/issued_25consecutive-xyz.csv
python3 forward-kinematics.py ../results/experimental/robot-simulator/25/joints_25consecutive.csv ../src/niryo.urdf 3 8 /tmp/robot-simulator/25/joints_25consecutive-xyz.csv
python3 forward-kinematics.py ../results/experimental/robot-simulator/5/joints_5consecutive.csv ../src/niryo.urdf 3 8 /tmp/robot-simulator/5/joints_5consecutive-xyz.csv 
python3 forward-kinematics.py ../results/experimental/robot-simulator/5/joints_foreco_5consecutive.csv ../src/niryo.urdf 3 8 /tmp/robot-simulator/5/joints_foreco_5consecutive-xyz.csv
python3 forward-kinematics.py ../results/experimental/robot-simulator/25/joints_foreco_25consecutive.csv ../src/niryo.urdf 3 8 /tmp/robot-simulator/25/joints_foreco_25consecutive-xyz.csv

```






