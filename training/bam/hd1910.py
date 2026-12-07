# -*- coding: utf-8 -*-
"""BAM actuator model for the Feetech HD-1910 on 2S, as HD-1910 drives it.

Same HLS memory map, firmware loop and robot settings as the HL-2915 (register 44 current
cap, register 51 Kd = 8, live Kp in register 50), so the model is ``hl2915``'s with other
starting values: a different motor and gearbox on 2S (6.4–8.4 V). The supply each log ran at
comes from the log (``vin``), as for the HL-2915.

Starting values from XGO-Duck's HD-1910 fit (kt 0.59–0.62 N·m/A, R 3.9–4.9 Ω, stall
0.9–1.1 N·m); the ranges are wide enough not to pin the fit to them.

Register it before loading models or fitting::

    import hd1910  # noqa: F401  (adds "hd1910" to bam.actuators.actuators)
"""
from __future__ import annotations

from bam.actuators import actuators
from bam.parameter import Parameter
from bam.testbench import Pendulum

try:  # run from training/bam, next to hl2915.py
    from hl2915 import HL2915Actuator
except ImportError:  # installed into microduck_rl as `actuator/hd1910.py`
    from mjlab_microduck.actuator.hl2915 import HL2915Actuator


class HD1910Actuator(HL2915Actuator):
    def __init__(self, testbench_class=Pendulum):
        super().__init__(testbench_class)
        self.vin = 7.6

    def initialize(self):
        self.model.kt = Parameter(0.6, 0.2, 2.0)
        self.model.R = Parameter(4.5, 1.5, 15.0)
        self.model.armature = Parameter(0.005, 0.0001, 0.05)
        self.model.error_gain_ratio = Parameter(1.0, 0.1, 10.0)


actuators["hd1910"] = lambda: HD1910Actuator(Pendulum)
