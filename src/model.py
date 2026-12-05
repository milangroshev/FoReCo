## Description: Math Formulation for an Edge-based Robotic Digital Twin
## Copyright (C) 2021  Carlos Guimarães
##
## This program is free software: you can redistribute it and/or modify
## it under the terms of the GNU General Public License as published by
## the Free Software Foundation, either version 3 of the License, or
## (at your option) any later version.
##
## This program is distributed in the hope that it will be useful,
## but WITHOUT ANY WARRANTY; without even the implied warranty of
## MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
## GNU General Public License for more details.
##
## You should have received a copy of the GNU General Public License
## along with this program.  If not, see <https://www.gnu.org/licenses/>.

from abc import ABC, abstractmethod
import argparse
import random

class ComputeNode(ABC):
  @abstractmethod
  def __init__(self, tasks, time, dev):
    self._tasks = tasks
    self._time = time
    self._dev = dev
  
  def compute(self):
    time = 0
    for i in range(0, self._tasks, 1):
      time += self._time + (self._time * random.uniform(0, self._dev))
    return time 

class FogComputeNode(ComputeNode):
  def __init__(self, tasks=1, time=1, dev=0.30):
    super().__init__(tasks, time, dev)

class EdgeComputeNode(ComputeNode):
  def __init__(self, tasks=1, time=0.5, dev=0.15):
    super().__init__(tasks, time, dev)

class CloudComputeNode(ComputeNode):
  def __init__(self, tasks=1, time=0.25, dev=0.05):
    super().__init__(tasks, time, dev)

class RatNode(ABC):
  @abstractmethod
  def __init__(self, time, dev, loss):
    self._time = time
    self._dev = dev
    self._loss = loss
  
  def transmit(self):
    time = 0
    while True:
      time += self._time + (self._time * random.uniform(0, self._dev))
      if random.uniform(0, 100) > self._loss:
        break
    return time 

class Rat4gNode(RatNode):
  def __init__(self, time=15, dev=0.30, loss=0.1):
    super().__init__(time, dev, loss)

class Rat5gNode(RatNode):
  def __init__(self, time=5, dev=0.30, loss=0.00001):
    super().__init__(time, dev, loss)

class RatWifiNode(RatNode):
  def __init__(self, time=2, dev=1, loss=3.0):
    super().__init__(time, dev, loss)

class TransportNetwork():
  def __init__(self, duser = 100, dcloud = 0):
    self._duser = duser
    self._dcloud = dcloud

  def forward(self):
    return ((self._duser / 100) * 0.5) + (((self._dcloud * 2) / 100) * 0.5)


if __name__ == "__main__":
  parser = argparse.ArgumentParser(description='Usage')
  parser.add_argument('--out', type=str, dest='out', default='log.txt',
                      help='Output File')
  parser.add_argument('--sim', type=int, dest='sim', default='100000',
                      help='# of simulation steps')
  parser.add_argument('--ftasks', type=int, dest='ftasks', default='1',
                      help='# of tasks to be executed in a Fog Node (i.e., robot)')
  parser.add_argument('--etasks', type=int, dest='etasks', default='4',
                      help='# of tasks to be executed in an Edge Server')
  parser.add_argument('--ctasks', type=int, dest='ctasks', default='0',
                      help='# of tasks to be executed in the Cloud')
  parser.add_argument('--cdistance', type=float, dest='cdistance', default='100',
                      help='Distance of the Cloud from the core (Km)')
  parser.add_argument('--wdistance', type=float, dest='wdistance', default='1500',
                      help='Distance of the Digital Twin user from the core (Km)')
  # TODO: computing time and deviation configurable values to be added
  parser.add_argument('--rat', type=int, dest='rat', default='3',
                      help='RAT technology: WiFi (1), 4G (2), 5G (3)')
  # TODO: propagation time, deviation and jitter configurable values to be added
  args = parser.parse_args()

  r = ''
  if args.rat == 1:
    r = RatWifiNode()
  elif args.rat == 2:
    r = Rat4gNode()
  elif args.rat == 3:
    r = Rat5gNode()
  else:
    print("Error...")

  f = FogComputeNode(args.ftasks)
  e = EdgeComputeNode(args.etasks)
  c = CloudComputeNode(args.ctasks)

  if args.ctasks == 0:
    args.cdistance = 0
  t = TransportNetwork(duser=args.wdistance, dcloud=args.cdistance)

  out = open(args.out, 'w')
  for i in range(0, args.sim, 1):
    time = f.compute() + e.compute() + c.compute() + r.transmit() + t.forward()
    out.write(str(time) + '\n')

