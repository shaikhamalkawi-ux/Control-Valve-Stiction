import unittest,sys,hashlib,json
from pathlib import Path
import numpy as np,pandas as pd
P=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(P/'code'))
import R3_audit_unmodified as r3
import run_g02 as g02
from source_condition_bound import bound_record
from g09_correct_source_gain_replay import pressure_prediction
class TestPublicReproduction(unittest.TestCase):
    def test_synthetic_input_hash_and_generator(self):
        p=P/'evidence/nominal_generator.csv'
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),'d508041201b0602f3d141ec8706b846d59cd1c0db595f83173b378493810cc3f')
        d=pd.read_csv(p);self.assertEqual(len(d),801)
        x,s,*_=r3.generate(d.u_controller_pct.to_numpy())
        np.testing.assert_allclose(x,d.x_valve_pct,atol=1e-10,rtol=0)
        self.assertTrue(np.array_equal(s,d.state.eq('STUCK')))
    def test_nine_models_same_synthetic_anchors(self):
        xi=np.linspace(0,1,401);u=50-20*np.cos(2*np.pi*xi);x=r3.generate(u,dt=.125)[0];y=np.c_[u,x];a=np.arange(0,401,2)
        self.assertEqual(len(g02.NAMES),9)
        for m in g02.NAMES:
            p=g02.fit_pred(y,a,m);self.assertEqual(p.shape,(401,2));self.assertTrue(np.isfinite(p).all(),m)
    def test_midpoint_identity_and_tight_floor(self):
        g=np.array([2.,4.,6.]);t=np.array([4.,2.,8.]);b=bound_record(g,t)
        self.assertAlmostEqual(b['tight_blind_shared_input_RMSE_floor_mm'],1.)
        self.assertAlmostEqual(b['rms_hardware_difference_mm'],2.)
    def test_finite_grid_SJ_and_equal_phase(self):
        d=pd.read_csv(P/'evidence/nominal_generator.csv').iloc[:201];u=d.u_controller_pct.to_numpy();x=d.x_valve_pct.to_numpy();q=json.loads((P/'evidence/archived_proof_summary.json').read_text())
        lo,hi=q['S_lower'],q['S_upper'];D=q['D'];self.assertAlmostEqual(D,1.)
        for s in np.linspace(lo+1e-10,hi-1e-10,101):
            xx,st,*_=r3.generate(u,s,s-2*D);np.testing.assert_allclose(xx,x,atol=1e-10,rtol=0);self.assertTrue(np.array_equal(st,d.state.eq('STUCK')))
        probe=np.array([30,32.99,40,30]);p=r3.generate(probe,3,1)[0];s=(lo+hi)/2;f=r3.generate(probe,s,s-2)[0];self.assertAlmostEqual(max(abs(p-f)),.99)
        t=np.arange(201)*.25;u=50-20*np.cos(2*np.pi*t/50);v=u+4*np.sin(np.pi*t/50)**2
        self.assertAlmostEqual(r3.generate(u)[0][100],69.);self.assertAlmostEqual(r3.generate(v)[0][100],73.)
    def test_archived_transfer_and_bounds(self):
        d=pd.read_csv(P/'evidence/transfer_scores_160.csv');s=pd.read_csv(P/'evidence/directed_triangle_144.csv');f=pd.read_csv(P/'evidence/shared_output_floors.csv')
        self.assertEqual(len(d),160);self.assertEqual(len(s),144);self.assertEqual(len(f),8);self.assertNotIn('x_start_target_mm',d);self.assertFalse(d.target_x_in_training.any())
        k=['protocol','train_valve','test_valve','anchor_protocol','model'];m=s.merge(d,on=k,validate='one_to_one',suffixes=('','_archive'));self.assertEqual(len(m),144)
        np.testing.assert_allclose(m.x_test_rmse_mm,m.x_test_rmse_mm_archive,rtol=0,atol=1e-8)
        np.testing.assert_allclose(f.pair_rmse_mm/2,f.pooled_floor_mm,atol=1e-12,rtol=0)
        self.assertTrue((s.x_test_rmse_mm>=s.directed_lower_mm-1e-10).all());self.assertTrue((s.x_test_rmse_mm<=s.directed_upper_mm+1e-10).all())
        q=json.loads((P/'evidence/archived_proof_summary.json').read_text());l=s[(s.model=='Linear')&(s.anchor_protocol=='dense_201')];self.assertEqual(len(l),8);self.assertAlmostEqual(l.x_test_rmse_mm.median(),q['dense_linear_median_target_rmse_mm'])
    def test_v4_aggregates(self):
        t=pd.read_csv(P/'evidence/v4_model_summary.csv');self.assertEqual(len(t),72)
        b=pd.read_csv(P/'evidence/v4_path_information_limits.csv');r=b[(b.group=='both')&(b.channel=='stem')].iloc[0];self.assertEqual(r.n_cycles,12);self.assertAlmostEqual(r.peak_minimax_abs_error_lower_bound,13.1236412,places=7)
    def test_calibration_scenario_counts(self):
        t=pd.read_csv(P/'evidence/dense_calibration_scenario_288_model_scores.csv');w=pd.read_csv(P/'evidence/dense_calibration_scenario_32_group_winners.csv');self.assertEqual(len(t),288);self.assertEqual(len(w),32)
        self.assertEqual(sorted(w.groupby('scenario').fuzzy_win.sum().tolist()),[0,0,1,1])
    def test_weight_guard_archived_consistency(self):
        d=pd.read_csv(P/'evidence/weight_guard_diagnostic.csv');q=json.loads((P/'evidence/weight_guard_summary.json').read_text());self.assertEqual(len(d),132);self.assertAlmostEqual(d.min_guarded_weight_sum.min(),q['weight_sum_min']);self.assertEqual(int((d.min_guarded_weight_sum<1-1e-6).sum()),4)
    def test_pressure_recurrence(self):
        op=np.array([10.,20.,30.]);a,b,c,p0=.9,2.,.1,100.;p=pressure_prediction(a,b,c,p0,op);self.assertAlmostEqual(p[1],a*p0+b+c*op[0]);self.assertAlmostEqual(p[2],a*p[1]+b+c*op[1])
if __name__=='__main__':unittest.main()
