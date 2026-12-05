# FoReCo: a forecast-based recovery mechanism for real-time remote control of robotic manipulators
Movement Prediction for an Edge-based Digital Twin.

## Demos
 - FoReCo first proof-of-concept: https://www.youtube.com/watch?v=lnhM_to81uk
 - FoReCo demonstration on EU 5G-DIVE project final review: https://www.youtube.com/watch?v=eYzXfx6uBJE

## Simulation
FoReCo's performance was assessed via simulated 802.11 environments with
interference (see below). The reader will find all the code used to derive
the simulation validation under `sandbox/ieee-experiments`. The directory
contains:
 * `config-foreco*json`: FoReCo configuration files for the VAR and MA setups used in experiments;
 * `gen-arrivals.sh`: script to generate 802.11 packet arrivals in different scenarios varying STAs, and interference probability;
 * `foreco-over-arrivals-*-stas.sh`: scripts to run FoReCo over 802.11 packets carrying robot remote control commands

## FoReCo srcipt
FoReCo is implemented as a **script** at `src/foreco.py`. The script receives
a CSV with 802.11 packet arrivals with remote control commands, and performs
the forecasts of the out-of-time packets. It is useful for simulation. Below
we detail how to use it:
```txt
usage: foreco.py [-h] [--urdf URDF] [--xyzOut XYZOUT]
                 commands_802_11 config out

Executes FORECO over packetarrivals

positional arguments:
  commands_802_11  path to CSV with 802.11 packets with commands
  config           path to JSON config
  out              CSV path to store FORECO & real commands

optional arguments:
  -h, --help       show this help message and exit
  --urdf URDF      Path to robot URDF file
  --xyzOut XYZOUT  out translated to xyz coordinates
```

## ROS FoReCo daemon
FoReCo **daemon** is in `src/foreco_daemon.py`, and it executes FoReCo using
ROS:
```txt
usage: foreco_daemon.py [-h] [--urdf URDF] [--foo FOO] [--log_real]
                        [--log_mix] [--log_forc] [--out_issued OUT_ISSUED]
                        config ctrl_loop

Executes FORECO in ROS

positional arguments:
  config                path to JSON config
  ctrl_loop             ctrl loop interval sec

optional arguments:
  -h, --help            show this help message and exit
  --urdf URDF           Path to robot URDF file
  --foo FOO
  --log_real            flag to print real buffer
  --log_mix             flag to print mixed buffer
  --log_forc            flag to print forecast buffer
  --out_issued OUT_ISSUED
                        path to CSV with issued commands

```

The daemon:
 1. initializes a 'FoReCo' node in ROS;
 2. subscribes to `/niryo_one_follow_joint_trajectory_controller/command` ROS topic to receive the robot commands; and
 3. publishes the forecasted commands to `/niryo_one_follow_joint_trajectory_controller/command`.

*Note*: FoReCo is currently implemented for the Niryo one robotic arm.

## Experimental results
Under `results/experimental` we can find some experimental results of FoReCo's
performance:
 * `robot-simulator/{ideal,5,10...}`: has CSVs with FoReCo's forecasts in a real-world 802.11 scenario without losses, and with forced 5,10,etc. consecutive losses;
 * `jammer`: has CSVs with FoReCo's forecasts with an 802.11 real-world scenario next to a jammer causing channel interferences; and
 * `training-and-inference`: has CSVs with FoReCo's training and inference run-times in different devices: edge server, NVIDIA jetson, laptop, and RPi3.

## 802.11 analytical model with non-IEEE interference
`src/Model802_11.py` and `src/simulator802_11.py` contain both the
system model of [1], and a CIW simulator to derive the 802.11 packet
arrivals. For the latter, the simulator takes as input a configuration
file `src/config802_11.json` where the user can specify the following
parameters:

parameter | description
----------:|:------------
Pif | the probability that at the start of a slot the interfering  source becomes active |
Tif | the average duration that the interfering source is active above the threshold (and hence detected by the stations)*1*
n | the number of STAs in the scenario
omega | the probability that during an ongoing packet transmission, the interfering source becomes active, but this does not lead to the loss of a packet, as the FEC mecha- nism of the Physical Layer (PHY) is able to correct the corrupted bits due to the collision.
W | Minimal backoff window size
sigma | Channel idle slot (system slot)
DIFS | DCF Interframe Space time
infty | large integer to treat as infinity
m | limit for i in the states (i, j), with i = 0, ... , m + 1
P_B | packet length in bytes
H | header length
SIFS | Short Interframe Space in μs
DIFS | DCF Interframe Space in μs
N_DBPS_DATA | the transmitted bytes per symbol for data
N_DBPS_CON | the transmitted bytes per symbol with the control rate
delta | propagation latency
T_premeable |  the transmission time for the preamble, 16μs by default
T_signal | transmission time for the signal, 4μs by default
N_SYM |  the transmission time for a symbol, 4μs by default
RTS_CTS | if True, consider RTS/CTS schem, if not, basic scheme


## Notes
*1*: `Tif` is derived in [1] as 10x, 50x, and 100x times 𝜎, i.e., the channel idle slot time. Therefore, `Tif` is expressed in the same units as 𝜎.

-------------------
# References
[1] Patrick Bosch, Steven Latré, & Chris Blondia (2020). An analytical model for IEEE 802.11 with non-IEEE 802.11 interfering source. Computer Networks, 172, 107154.


