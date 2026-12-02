from datetime import datetime,timedelta,timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from lab import write,load
from ops import board_sprint as sprint

class SprintTest(TestCase):
    def test_points_deadline_and_uncredited_pr(self):
        start=datetime(2026,12,2,7,15,24,tzinfo=timezone.utc)
        end=start+timedelta(days=2)
        config=dict(starts_at=start.isoformat(),ends_at=end.isoformat(),baseline_points=160,target_gain=1000,
                    submissions={"1":dict(kind="spec_audit",problem="PHYS-1",base_points=50)})
        self.assertTrue(sprint.active(config,start,160))
        self.assertFalse(sprint.active(config,start,1160))
        self.assertFalse(sprint.active(config,end,160))
        with TemporaryDirectory() as temp, patch.object(sprint,'states',return_value={'1':'OPEN'}):
            r=Path(temp);p=r/sprint.CONFIG;p.parent.mkdir(parents=True);write(p,config)
            o=r/sprint.REPORT;o.parent.mkdir(parents=True)
            b=o.with_name("scorecard.json");write(b,dict(board=dict(checked_at=start.isoformat(),points=160)))
            sprint.refresh(r,start)
            self.assertEqual((load(o)['gained'],load(o)['open_base_points']),(0,50))
            write(b,dict(board=dict(checked_at=(end+timedelta(minutes=1)).isoformat(),points=1160)))
            sprint.refresh(r,end+timedelta(minutes=2))
            self.assertEqual(load(o)['gained'],0)
            self.assertFalse(sprint.live(r,end+timedelta(minutes=2)))
