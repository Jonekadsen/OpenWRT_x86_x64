import unittest
from daily_guard import completed


class DailyGuard(unittest.TestCase):
    def test_completion(self):
        day = '2026-12-30'
        record = dict(id=42, created_at=day+'T00:27:00Z', conclusion='success',
                      event='schedule', head_branch='main')
        self.assertFalse(completed([], '43', day))
        self.assertTrue(completed([record], '43', day))
        self.assertTrue(completed([dict(record, event='workflow_dispatch')], '41', day))
        self.assertFalse(completed([record], '42', day))
        self.assertFalse(completed([record], '43', '2026-12-31'))
        for change in [dict(conclusion=c) for c in (None, 'failure', 'cancelled', 'skipped')] + [
                dict(head_branch='other'), dict(event='push')]:
            with self.subTest(change=change):
                self.assertFalse(completed([dict(record, **change)], '43', day))

    def test_stale_list(self):
        from daily_guard import should_run
        day = '2026-12-30'
        record = dict(id=42, created_at=day+'T00:27:00Z', conclusion=None,
                      event='schedule', head_branch='main', status='in_progress')
        for result in ('success', 'failure'):
            def fetch(url):
                if url.endswith('/runs/42'):
                    return dict(record, conclusion=result)
                self.assertNotIn('status=success', url)
                return {'workflow_runs': [record]}
            self.assertEqual(should_run('x/y', '43', day, fetch), result != 'success')
