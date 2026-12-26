"""Exercise the pre-calibration check without opening a serial port."""

from contextlib import nullcontext
import unittest
from unittest.mock import patch

import agent


class TestBus(agent.Bus):
    __test__ = False

    def __init__(self):
        self.mode = {i: 0 for i in range(1, 16)}
        self.mode[7] = self.mode[10] = 4
        self.lock = dict.fromkeys(self.mode, 1)
        self.model = {7: agent.HD1910_MODEL, 10: agent.HL2915_MODEL}
        self.powered = set()
        self.writes = []
        self.no_ack = set()

    def r8(self, sid, addr):
        if addr == agent.TORQUE:
            return int(sid in self.powered)
        return {agent.MODE: self.mode, agent.LOCK: self.lock}[addr][sid]

    def r16(self, sid, addr):
        assert addr == 3
        return self.model[sid]

    def w8(self, sid, addr, value):
        self.writes.append((sid, addr, value))
        if addr == agent.LOCK:
            self.lock[sid] = value
        else:
            assert addr == agent.MODE and value == 0 and self.lock[sid] == 0
            if sid in self.no_ack:
                return None
            self.mode[sid] = value
        return 0


class CalibrationModesTests(unittest.TestCase):
    def setUp(self):
        self.bus = TestBus()
        self.ids = list(self.bus.mode)
        self.enterContext(patch.object(agent.Ctx, "usb", False))
        self.enterContext(patch.object(agent.Ctx, "cfg_path", "test.toml"))
        self.pids = self.enterContext(patch.object(agent, "robotd_pids", return_value=[]))
        self.open = self.enterContext(patch.object(agent, "bus_session", return_value=nullcontext(self.bus)))
        self.enterContext(patch.object(agent, "load_config", return_value=({"bus": {"joint_ids": self.ids}}, "")))
        self.enterContext(patch.object(agent.time, "sleep"))

    def test_inspection_is_read_only_and_distinguishes_unreadable_modes(self):
        self.bus.mode[6] = None
        self.bus.mode[13] = 2
        result = agent.op_calibration_modes({})
        self.assertEqual([s["mode"] for s in result["servos"]], list(self.bus.mode.values()))
        self.assertFalse(self.bus.writes)

    def test_only_converts_mode_four_and_relocks_both_models(self):
        self.bus.mode[2] = 1
        result = agent.op_calibration_modes({"repair": True})
        self.assertEqual([s["id"] for s in result["servos"] if s["changed"]], [7, 10])
        self.assertEqual(self.bus.writes, [(i, addr, val) for i in (7, 10)
                                          for addr, val in ((agent.LOCK, 0), (agent.MODE, 0), (agent.LOCK, 1))])
        self.assertEqual(self.bus.mode[2], 1)

    def test_leaves_powered_and_unrecognized_units_alone(self):
        self.bus.powered.add(7)
        self.bus.model[10] = None
        result = agent.op_calibration_modes({"repair": True})
        self.assertEqual([s["id"] for s in result["servos"] if s.get("problem")], [7, 10])
        self.assertFalse(self.bus.writes)

    def test_relocks_after_write_error(self):
        self.bus.no_ack.add(7)
        result = agent.op_calibration_modes({"repair": True})
        self.assertIn("problem", result["servos"][6])
        self.assertEqual(self.bus.lock[7], 1)

    def test_never_takes_bus_from_robotd_or_includes_imu(self):
        self.pids.return_value = [321]
        self.assertTrue(agent.op_calibration_modes({})["robotd_running"])
        with self.assertRaises(agent.BusError):
            agent.op_calibration_modes({"repair": True})
        self.pids.return_value = []
        for bad in (agent.IMU_ID, 2):
            self.ids[0] = bad
            with self.assertRaises(agent.BusError):
                agent.op_calibration_modes({"repair": True})
        self.open.assert_not_called()


if __name__ == "__main__":
    unittest.main()
