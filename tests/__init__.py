from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))

from trayloop.desk import Desk, principal
from trayloop.domain import sample_document


def station_row(key, at, *, matched=True, ready=200, queue=0, rate=3.0, unit='trays_min',
                minutes=60, inspection=None, audience=('reader','reviewer'), group='north',
                opens=None, closes=None, revision=1):
    if matched:
        label, body, tags = f'洗消线{key}', '餐盘交接按每小时清洗件数折算，洗消完成的待发件可直接拨给南侧餐厅。', ['餐盘','洗消']
    else:
        label, body, tags = f'周转台{key}', '周转器具交接登记与回执底稿。', ['周转']
    return {
        'key': key, 'revision': revision, 'label': label, 'body': body,
        'market': 'canteen', 'group': group,
        'opens': at-3600 if opens is None else opens,
        'closes': at+28800 if closes is None else closes,
        'audience': list(audience), 'tags': tags,
        'fields': {'unit': unit, 'rate': rate, 'minutes': minutes, 'ready': ready, 'queue': queue,
                   'fallback': 60, 'inspection_until': at+1800 if inspection is None else inspection},
    }


class Workspace(TestCase):
    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path = Path(root.name)/'desk.sqlite3'
        self.desk = Desk(self.path)
        self.case = sample_document()
        self.at = self.case['at']
        self.reader = principal('reader','testing-desk')
        self.operator = principal('operator','testing-owner')

    def install_catalog(self):
        self.desk.stage(self.case['feed'])
        return self.desk.release({'batch':self.case['feed']['batch'],'expected':0,'aliases':self.case['aliases'],'at':self.at})

    def install_observations(self):
        return [self.desk.update(note) for note in self.case['before']]
