"""Public regression test for isolation of nominal fits from external-window scaling.

Run beside audit.py and supplementary.py:
    python -m unittest test_nominal_scaler_isolation.py

Only generated data are used. No third-party archives or private results are required.
"""
from pathlib import Path
from types import SimpleNamespace
import unittest
import numpy as np
import pandas as pd
import audit

def replay_nominal_sections(external_lo, external_span):
    # This is an isolation test, not a parameter-identification or accuracy test.
    t = np.arange(201) * 0.25
    u = 50 - 20 * np.cos(2 * np.pi * t / 50)
    x = audit.generate(u)[0]
    raw = np.column_stack([u, x])
    env = dict(np=np, pd=pd, audit=audit, raw=raw, x0=np.linspace(0, 1, 201),
               best=SimpleNamespace(S_mid=3.0, S_low=2.8, S_high=3.1, D=1.0),
               lo=np.asarray(external_lo, float), span=np.asarray(external_span, float),
               nominal_lo=raw.min(axis=0), nominal_span=np.ptp(raw, axis=0))
    source = (Path(__file__).resolve().parent / 'supplementary.py').read_text()
    state = source[source.index('state_results=[]'):source.index('stres=pd.DataFrame(state_results)')]
    static = source[source.index('# Table 9 recomputation'):source.index('print(static)')]
    exec(compile(state, '<nominal state-reference section>', 'exec'), env)
    exec(compile(static, '<nominal static section>', 'exec'), env)
    return pd.DataFrame(env['state_results']), pd.DataFrame(env['static'])

class NominalScalerIsolation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = replay_nominal_sections([0, 0], [100, 100])
        cls.second = replay_nominal_sections([11, 20], [35, 70])

    def test_frozen_nominal_fits_ignore_previous_external_scaling(self):
        pd.testing.assert_frame_equal(self.first[0], self.second[0], check_exact=True)

    def test_static_nominal_fits_ignore_previous_external_scaling(self):
        pd.testing.assert_frame_equal(self.first[1], self.second[1], check_exact=True)

if __name__ == '__main__':
    unittest.main()
