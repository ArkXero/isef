import argparse
import base64
from contextlib import closing
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock
import zipfile
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ct  # noqa: E402

MODEL = {'provider': 'claude', 'name': 'claude-test'}


def chunk(name, data):
    return struct.pack('>I', len(data)) + name + data + struct.pack('>I', zlib.crc32(name + data))


def png(width, height):
    pixels = zlib.compress((b'\0' + b'\x80' * width) * height)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 0, 0, 0, 0))
            + chunk(b'tEXt', b'note\0secret annotation') + chunk(b'IDAT', pixels) + chunk(b'IEND', b''))


def lines(*events):
    return '\n'.join(json.dumps(event) for event in events)


def result(stdout, **changes):
    return {'returncode': 0, 'timed_out': False, 'stdout': stdout, 'stderr': '', 'seconds': 1.0, **changes}


def claude_events(blocks, model='claude-test', tools=()):
    return lines(
        {'type': 'system', 'subtype': 'init', 'tools': list(tools), 'mcp_servers': []},
        {'type': 'assistant', 'message': {'model': model, 'content': blocks}},
        {'type': 'result', 'is_error': False, 'usage': {'input_tokens': 5}, 'modelUsage': {model: {}}})


def codex_events(*items):
    return lines({'type': 'thread.started'}, {'type': 'turn.started'},
                 *({'type': 'item.completed', 'item': item} for item in items),
                 {'type': 'turn.completed', 'usage': {'input_tokens': 5}})


ANSWER = {'type': 'agent_message', 'text': '[1,2,3,4]'}


class CaseTests(unittest.TestCase):
    def build(self, question, sizes, **extra):
        row = {'question': question, 'images': [f'/secret/dir/case_{i}.png' for i in range(len(sizes))],
               'answer': [11, 22, 33, 44], 'additional_info': 'answer canary', **extra}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'a.zip'
            with zipfile.ZipFile(path, 'w') as archive:
                for i, size in enumerate(sizes):
                    archive.writestr(f'Task3/case_{i}.png', png(*size))
            with zipfile.ZipFile(path) as archive:
                return ct.build_case(row, archive, ct.benchmark.image_members(archive, 3))

    def test_box_uses_first_image_not_target_size(self):
        case = self.build('Object (<|box_start|>(50,20),(100,40)<|box_end|>). Locate it in the second image.',
                          [(200, 40), (336, 56)], size=[336, 56])
        self.assertIn('([250,500,500,1000])', case['prompt'])
        self.assertIn(ct.BOX_NOTE, case['prompt'])
        self.assertNotIn('<|', case['prompt'])

    def test_plain_question_is_unchanged(self):
        self.assertEqual(self.build('Compare these.', [(10, 10)])['prompt'], 'Compare these.' + ct.FORMAT)

    def test_unknown_token_is_rejected(self):
        with self.assertRaises(ValueError):
            self.build('Find <|object_ref_start|>Skin<|object_ref_end|>.', [(10, 10)])

    def test_no_answer_path_or_metadata_reaches_the_case(self):
        case = self.build('Compare these.', [(10, 10)])
        sent = json.dumps(case) + base64.b64decode(case['images'][0]).decode('latin-1')
        for word in ('canary', 'secret', 'case_0', '[11, 22, 33, 44]'):
            self.assertNotIn(word, sent)

    def test_volume_id_groups_release_spellings(self):
        for names in (
            ('AbdomenCT1K_CT_Liver_npy_imgs_ori_casenum_00227_sliceid_553.png', '1K_CT_Liver_npy_imgs_casenum_Case_00227_top.png'),
            ('WORD_CT_Liver_npy_imgs_casenum_0042_sliceid_188.png', 'WORD_CT_Liver_npy_imgs_casenum_word_0042_side.png'),
            ('ATM22_CT_X_npy_imgs_ct_00--ATM2022--ATM_202--x_0414.png', 'ATM22_CT_X_npy_imgs_ori_ct_00--ATM2022--ATM_202--x_0001.png'),
        ):
            self.assertEqual(len({ct.volume_id(name) for name in names}), 1, names)
        self.assertNotEqual(ct.volume_id('WORD_CT_L_npy_imgs_casenum_1_sliceid_2.png'), ct.volume_id('AMOS22_CT_L_npy_imgs_casenum_1_sliceid_2.png'))

    def test_saved_manifest(self):
        manifest = json.loads(ct.CASES.read_text())
        cases = manifest['cases']
        self.assertEqual((manifest['count'], len(cases), len({case['id'] for case in cases})), (4279,) * 3)
        self.assertNotIn('t1r0', {case['id'] for case in cases})
        self.assertEqual({case['task'] for case in cases}, set(range(1, 7)))
        self.assertEqual(set().union(*cases), {'id', 'task', 'row', 'volume', 'sha256', 'block'})


class OutputTests(unittest.TestCase):
    def status(self, output, provider='claude', model='claude-test'):
        return ct.interpret(output, provider, model)['status']

    def test_normal_answers(self):
        self.assertEqual(self.status(result(claude_events([{'type': 'text', 'text': '[1,2,3,4]'}]))), 'answered')
        self.assertEqual(self.status(result(codex_events(ANSWER)), 'codex'), 'answered')

    def test_refusal_or_prose_is_a_final_answer(self):
        self.assertEqual(self.status(result(claude_events([{'type': 'text', 'text': 'I cannot help.'}]))), 'answered')

    def test_isolation_breaches(self):
        text = {'type': 'text', 'text': '[1,2,3,4]'}
        for output in (claude_events([{'type': 'tool_use', 'name': 'Bash'}, text]), claude_events([text], tools=['Bash']),
                       claude_events([text], model='claude-other'), claude_events([text]) + '\n{"type":"surprise"}', 'not json'):
            self.assertEqual(self.status(result(output)), 'breach', output)
        for item in ({'type': 'tool_call', 'tool': 'exec'}, {'type': 'web_search'}, {'type': 'command_execution'}):
            self.assertEqual(self.status(result(codex_events(item, ANSWER)), 'codex'), 'breach', item)

    def test_only_a_limit_without_an_answer_stays_open(self):
        failed = {'type': 'turn.failed', 'error': {'message': "You've hit your usage limit."}}
        self.assertEqual(self.status(result(lines({'type': 'turn.started'}, failed), returncode=1), 'codex'), 'limit')
        answered = lines({'type': 'item.completed', 'item': ANSWER}, failed)
        self.assertEqual(self.status(result(answered, returncode=1), 'codex'), 'error')
        other = {'type': 'turn.failed', 'error': {'message': 'connection reset'}}
        self.assertEqual(self.status(result(lines(other), returncode=1), 'codex'), 'error')
        self.assertEqual(self.status(result('', timed_out=True, returncode=-9)), 'timeout')

    def test_claude_limit(self):
        output = lines({'type': 'assistant', 'message': {'model': '<synthetic>', 'content': [{'type': 'text', 'text': "You've hit your session limit"}]}},
                       {'type': 'result', 'is_error': True, 'api_error_status': 429, 'result': 'limit', 'usage': {}, 'modelUsage': {}})
        self.assertEqual(self.status(result(output, returncode=1)), 'limit')

    def test_box_rules(self):
        self.assertEqual(ct.strict_box('[1, 2, 3, 4]'), '[1, 2, 3, 4]')
        self.assertIsNone(ct.strict_box('[1,2,3,4] is my guess'))
        self.assertEqual(ct.lenient_box('[1,2,3,4] is my guess'), '[1,2,3,4]')
        for text in ('[1,2,3,4] or [5,6,7,8]', '[3,4,1,2]', 'none', '[1,2,3,1001]', None):
            self.assertIsNone(ct.lenient_box(text), text)


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.image = base64.b64encode(png(300, 300) + b'0' * 1000).decode()
        self.request = {'provider': 'codex', 'model': 'm', 'system': 'SYSTEM', 'prompt': 'PROMPT', 'images': [self.image]}

    def problems(self, extra_text=None, forbidden=(), **changes):
        content = [{'type': 'input_text', 'text': '<image name=[Image #1] path="/work/image-0.png">'},
                   {'type': 'input_image', 'image_url': 'data:image/png;base64,' + self.image},
                   {'type': 'input_text', 'text': '</image>'}, {'type': 'input_text', 'text': 'PROMPT'}]
        if extra_text:
            content.append({'type': 'input_text', 'text': extra_text})
        body = {'model': 'm', 'instructions': 'SYSTEM', 'input': [{'type': 'message', 'role': 'user', 'content': content}], **changes}
        return ct.audit([{'method': 'POST', 'path': '/v1/responses', 'body': body}], self.request, list(forbidden))

    def test_clean_request(self):
        self.assertEqual(self.problems(), [])

    def test_leaks_are_found(self):
        self.assertTrue(self.problems(tools=[{'name': 'exec'}]))
        self.assertTrue(self.problems(input=[{'type': 'additional_tools', 'tools': []}]))
        self.assertTrue(self.problems(extra_text='AGENTS.md says hello'))
        self.assertTrue(self.problems(client_metadata={'cwd': '/Users/someone'}, forbidden=['/Users/']))
        self.assertTrue(self.problems(surprise=1))
        self.assertTrue(ct.audit([], self.request, []))


class LedgerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.entries = [{'id': f'c{i}', 'block': i // 2 + 1} for i in range(4)]
        self.sent = []
        self.enterContext(mock.patch.object(ct, 'load_cases', lambda entries: ((entry, None, entry['id']) for entry in entries)))
        self.enterContext(mock.patch('builtins.print'))
        self.addCleanup(ct.STOP.clear)

    def collect(self, statuses=None, plan='p', models=('a', 'b')):
        def send(model, case):
            self.sent.append((model['name'], case))
            status = (statuses or {}).get((model['name'], case), 'answered')
            if status == 'crash':
                raise RuntimeError('container failed')
            return {'seconds': 1}, {'status': status, 'text': 'x', 'reason': None, 'usage': None, 'returned_model': None}

        with closing(ct.open_ledger(self.folder, plan)) as db:
            ct.close_interrupted(db)
            ct.collect(db, {}, 'low', self.entries, {'claude': ([{'name': name} for name in models], send)})

    def statuses(self):
        with closing(ct.open_ledger(self.folder, 'p')) as db:
            return [tuple(row) for row in db.execute('SELECT model, case_id, status FROM attempts ORDER BY id')]

    def test_models_finish_a_block_together_and_resume_sends_nothing_twice(self):
        self.collect()
        self.assertEqual(self.sent, [('a', 'c0'), ('a', 'c1'), ('b', 'c0'), ('b', 'c1'), ('a', 'c2'), ('a', 'c3'), ('b', 'c2'), ('b', 'c3')])
        self.collect()
        self.assertEqual(len(self.sent), 8)

    def test_limit_pauses_and_is_retried(self):
        with self.assertRaises(ct.Paused):
            self.collect({('a', 'c1'): 'limit'})
        self.collect()
        self.assertEqual(self.sent.count(('a', 'c1')), 2)
        self.assertEqual([row[2] for row in self.statuses() if row[:2] == ('a', 'c1')], ['limit', 'answered'])

    def test_other_failures_pause_and_are_final(self):
        for status in ('breach', 'timeout', 'error', 'crash'):
            with self.subTest(status), self.assertRaises(ct.Paused):
                self.collect({('a', 'c1'): status}, models=('a',))
            self.collect(models=('a',))
            self.assertEqual(self.sent.count(('a', 'c1')), 1)
            self.sent.clear()
            (self.folder / 'run.sqlite').unlink()

    def test_crash_before_saving_is_final(self):
        with closing(ct.open_ledger(self.folder, 'p')) as db, db:
            db.execute("INSERT INTO attempts (model, case_id, block, status, started_at) VALUES ('a', 'c0', 1, 'started', 'now')")
        self.collect()
        self.assertNotIn(('a', 'c0'), self.sent)
        self.assertIn(('a', 'c0', 'interrupted'), self.statuses())

    def test_stop_request_sends_nothing_more(self):
        ct.STOP.set()
        with self.assertRaises(ct.Paused):
            self.collect()
        self.assertEqual(self.sent, [])

    def test_changed_plan_is_refused(self):
        self.collect()
        with self.assertRaises(ValueError):
            self.collect(plan='changed')


class ReportTests(unittest.TestCase):
    def test_scores_failures_as_zero_and_labels_partial_runs(self):
        cases = [{'id': f't1r{i}', 'task': 1, 'row': i, 'volume': f'v{i // 2}', 'block': 1} for i in range(4)]
        config = {**ct.load_config(), 'models': [{'provider': 'claude', 'name': 'm'}], 'decisions': {
            'effort': 'low', 'primary_score': 'strict', 'bootstrap_unit': 'volume', 'blocks': '1', 'dataset_terms_confirmed': True}}
        rows = [{'answer': [0, 0, 336, 336]}] * 4
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            (home / 'cases.json').write_text(json.dumps({'cases': cases}))
            run = home / 'runs/evaluation'
            other = home / 'received'
            for target, outcomes in ((home / 'runs/evaluation-A', [('t1r0', 'answered', '[0,0,1000,1000]'), ('t1r3', 'limit', None)]),
                                     (other, [('t1r1', 'answered', 'Box: [0,0,1000,1000]'), ('t1r2', 'breach', '[0,0,1000,1000]')])):
                with closing(ct.open_ledger(target, {'lock': 1})) as db, db:
                    db.executemany("INSERT INTO attempts (model, case_id, block, status, text, started_at) "
                                   "VALUES ('m', ?, 1, ?, ?, 'now')", outcomes)
            with mock.patch.multiple(ct, HOME=home, CASES=home / 'cases.json', load_config=lambda: config,
                                     require_lock=lambda _: {'lock': 1}), \
                    mock.patch.object(ct.benchmark, 'load_rows', lambda task: rows), mock.patch('builtins.print'):
                ct.report(argparse.Namespace(ledger=[str(other / 'run.sqlite')]))
                with self.assertRaisesRegex(ValueError, 'more than one ledger'):
                    ct.report(argparse.Namespace(ledger=[str(other / 'run.sqlite')] * 2))
            with self.assertRaisesRegex(ValueError, 'different frozen protocol'):
                ct.merge_ledgers([other / 'run.sqlite'], {'lock': 2})
            report = json.loads((run / 'report.json').read_text())
        result = report['models']['m']
        self.assertFalse(report['complete'])
        self.assertEqual(result['statuses'], {'answered': 2, 'breach': 1})
        self.assertAlmostEqual(result['strict']['mean_iou'], 1 / 3)
        self.assertAlmostEqual(result['lenient']['mean_iou'], 2 / 3)
        self.assertEqual(result['strict']['tasks']['1']['n'], 3)


class LockTests(unittest.TestCase):
    def test_changed_setup_is_named(self):
        with tempfile.TemporaryDirectory() as folder:
            lock = Path(folder) / 'lock.json'
            details = {'fingerprint': 'a', 'cases': 'b', 'config': {}, 'assets': {}}
            lock.write_text(json.dumps(details))
            with mock.patch.object(ct, 'LOCK', lock), mock.patch.object(ct, 'lock_details', return_value=details):
                self.assertEqual(ct.require_lock({}), details)
            with mock.patch.object(ct, 'LOCK', lock), mock.patch.object(ct, 'lock_details', return_value={**details, 'cases': 'x'}):
                with self.assertRaisesRegex(ValueError, 'cases'):
                    ct.require_lock({})

    def test_gates_must_match_setup_and_effort(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(ct, 'HOME', Path(folder)), \
                mock.patch.object(ct, 'fingerprint', return_value='one') as current:
            with self.assertRaises(ValueError):
                ct.require_gates(['capture'])
            ct.save_gate('capture', True, effort='low')
            ct.require_gates(['capture'], 'low')
            with self.assertRaises(ValueError):
                ct.require_gates(['capture'], 'high')
            current.return_value = 'two'
            with self.assertRaises(ValueError):
                ct.require_gates(['capture'])

    def test_unset_decisions_block_freezing(self):
        config = ct.load_config()
        ct.check_decisions(config, 86)
        for change in ({'decisions': {**config['decisions'], 'effort': None}}, {'shards': {'A': '1-43', 'B': '43-86'}},
                       {'shards': {'A': '1-43'}}):
            with self.assertRaises(ValueError):
                ct.check_decisions({**config, **change}, 86)

    def test_blocks(self):
        self.assertEqual(ct.blocks_from('1-3,5', 86), {1, 2, 3, 5})
        for text in ('0-2', '86-87'):
            with self.assertRaises(ValueError):
                ct.blocks_from(text, 86)

    def test_credentials_must_be_private(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'token'
            path.write_text('x')
            path.chmod(0o644)
            with self.assertRaises(ValueError):
                ct.require_private(path)
            path.chmod(0o600)
            self.assertEqual(ct.require_private(path), path)


if __name__ == '__main__':
    unittest.main()
