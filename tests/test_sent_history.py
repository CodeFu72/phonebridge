import json, os, stat, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from model import SentHistory, Message, Preferences


def sent(key, address='+15550100101', status='accepted', text='Hello'):
    return Message(key, address, 'Morgan', text, '20261215T100000', True, status, 'full')


class SentHistoryTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / 'phonebridge' / 'sent.json'

    def tearDown(self):
        self.dir.cleanup()

    def test_accepted_text_survives_reopen_owner_only(self):
        SentHistory(self.path).record(sent('a'))
        again = SentHistory(self.path).messages()
        self.assertEqual([(m.key, m.text, m.outgoing, m.status, m.body_state) for m in again],
                         [('a', 'Hello', True, 'accepted', 'full')])
        self.assertEqual(stat.S_IMODE(os.stat(self.path).st_mode), 0o600)

    def test_pending_and_failed_are_not_kept(self):
        h = SentHistory(self.path)
        h.record(sent('p', status='pending'))
        h.record(sent('n', status='not_sent'))
        self.assertFalse(self.path.exists())
        h.record(sent('u', status='uncertain'))
        self.assertEqual([m.key for m in SentHistory(self.path).messages()], ['u'])

    def test_same_key_updates_in_place(self):
        h = SentHistory(self.path)
        h.record(sent('a', status='uncertain'))
        h.record(sent('a', status='accepted'))
        self.assertEqual([(m.key, m.status) for m in SentHistory(self.path).messages()], [('a', 'accepted')])

    def test_forget_one_person_and_everyone(self):
        h = SentHistory(self.path)
        h.record(sent('a', '+15550100101'))
        h.record(sent('b', '15550100102'))
        h.forget('15550100101')  # matches the +country spelling too
        self.assertEqual([m.key for m in SentHistory(self.path).messages()], ['b'])
        h.forget()
        self.assertFalse(self.path.exists())
        self.assertEqual(SentHistory(self.path).messages(), [])

    def test_limit_keeps_newest(self):
        h = SentHistory(self.path)
        h.LIMIT = 3
        for k in 'abcde':
            h.record(sent(k))
        self.assertEqual([m.key for m in SentHistory(self.path).messages()], ['c', 'd', 'e'])

    def test_memory_only_writes_nothing(self):
        h = SentHistory(self.path, memory_only=True)
        h.record(sent('a'))
        self.assertFalse(self.path.exists())
        self.assertEqual(len(h.messages()), 1)

    def test_invalid_file_is_refused_and_left_alone(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps([{'key': 'a'}]))
        with self.assertRaises(ValueError):
            SentHistory(self.path)
        self.assertEqual(json.loads(self.path.read_text()), [{'key': 'a'}])

    def test_keep_sent_preference_defaults_on_and_saves(self):
        p = Path(self.dir.name) / 'prefs.json'
        prefs = Preferences(p)
        self.assertTrue(prefs.items['keep_sent'])
        prefs.set(False, True, keep_sent=False)
        self.assertFalse(Preferences(p).items['keep_sent'])


if __name__ == '__main__':
    unittest.main()
