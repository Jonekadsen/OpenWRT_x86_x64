import unittest,json
from core_history import check

class History(unittest.TestCase):
    def test_chain(self):
        old,mid,new=('a'*40,'b'*40,'c'*40)
        def record(h, *parents):
            return {'sha':h,'parents':[{'sha':p} for p in parents]}
        cases=[
            ([record(new,mid), record(mid,old)], True),
            ([record(new,mid,old)], True),
            ([record(new,mid),record(old)],False),
            ([record(mid,old)],False),
            ([record(new,new)],False),
            ([],False)]
        for chain,valid in cases:
            with self.subTest(chain=chain):
                def run():
                    check('https://api.github.com',old,new,lambda _:json.dumps(chain))
                if valid:
                    run()
                else:
                    self.assertRaises(ValueError,run)
