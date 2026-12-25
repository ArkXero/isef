"""Offline tests. No provider, Docker container or credential is used."""
import argparse
import base64
import copy
from contextlib import closing, redirect_stdout
import io
import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest import mock

import advise
import experiment
from advise import FORMAT, ct

CONFIG = {**advise.load_config(), 'data_terms_confirmed': True, 'design_approved': True}
ENTRIES = experiment.main_entries(CONFIG)
KEYS = {'jev': 'k', 'openai': 'k'}


def reply(name, choice='row 2, column 3', top=0.4):
    others = (1 - top) / 15
    values = {value: top if value == choice else others for value in advise.cells(CONFIG)}
    if name == 'jev':
        return {'model': 'jev-1.16.0', 'usage': {'input_tokens': 1000, 'output_tokens': 1},
                'answers': {'cell': {'type': 'choice', 'choice': choice, 'confidence': top, 'probabilities': values}}}
    return {'usage': {'input_tokens': 1000}, 'answers': [{'type': 'choice', 'name': 'cell', 'choice': choice, 'confidence': top,
            'probabilities': [{'value': value, 'probability': p} for value, p in values.items()]}]}


def fake_advice(entries):
    pick, cells = random.Random(1), list(advise.cells(CONFIG).values())
    def one():
        row, column = pick.choice(cells)
        return {'row': row, 'column': column, 'probability': 0.4}
    return {entry['id']: {'jev': one(), 'openai': one()} for entry in entries}


class ImageTests(unittest.TestCase):
    def test_padding_keeps_every_pixel_and_leaves_large_images_alone(self):
        pick = random.Random(0)
        rows = [bytes(pick.randrange(256) for _ in range(30 * 3)) for _ in range(12)]
        small = advise.make_png(rows)
        self.assertEqual(advise.png_pixels(small), rows)
        padded = advise.pad(small, CONFIG)
        self.assertEqual(advise.png_size(padded), (336, 336))
        out = advise.png_pixels(padded)
        self.assertEqual([row[153 * 3:183 * 3] for row in out[162:174]], rows)
        self.assertEqual(out[0], bytes([128]) * 336 * 3)
        large = advise.make_png([bytes(300 * 3)] * 280)
        self.assertIs(advise.pad(large, CONFIG), large)

    def test_real_images_decode_like_a_standard_library(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest('Pillow is not installed')
        chosen = [next(entry for entry in ENTRIES if entry['task'] == task) for task in ct.CT_TASKS]
        for _, _, case in ct.load_cases(chosen):
            for image in case['images']:
                data = base64.b64decode(image)
                with Image.open(io.BytesIO(data)) as picture:
                    self.assertEqual(b''.join(advise.png_pixels(data)), picture.convert('RGB').tobytes())


class ClassifierTests(unittest.TestCase):
    def test_requests_hold_the_question_and_no_answer_or_source(self):
        chosen = [next(entry for entry in ENTRIES if entry['task'] == task) for task in ct.CT_TASKS]
        for entry, row, case in ct.load_cases(chosen):
            for name in advise.CLASSIFIERS:
                body = advise.classifier_request(name, case, CONFIG)
                text = json.dumps(body)
                self.assertIn(json.dumps(row['question'].split('(')[0])[1:-1], text)
                self.assertNotIn('Return one JSON array', text)
                for word in [*ct.image_names(row), entry['volume'], entry['id'], 'MedSG', json.dumps(row['answer'])]:
                    self.assertNotIn(word, text)
                if name == 'jev':
                    self.assertEqual(len(body['assets']), len(case['images']))
                    rest = json.dumps({**body, 'assets': {}})
                    for ref, asset in body['assets'].items():
                        self.assertEqual(rest.count(ref), 1)
                        self.assertGreaterEqual(min(advise.png_size(base64.b64decode(asset['data_base64']))), 280)
                else:
                    self.assertEqual(text.count('data:image/png;base64,'), len(case['images']))

    def test_answers(self):
        for name in advise.CLASSIFIERS:
            self.assertEqual(advise.read_answer(name, reply(name), CONFIG), {'row': 2, 'column': 3, 'probability': 0.4})
        wrong_model = {**reply('jev'), 'model': 'jev-1.14.0'}
        not_top = reply('jev')
        not_top['answers']['cell']['choice'] = 'row 1, column 1'
        for name, raw in (('jev', wrong_model), ('jev', not_top), ('jev', {}), ('jev', []), ('openai', {'answers': []}),
                          ('openai', {'answers': [{'type': 'refusal', 'name': 'cell'}]})):
            with self.assertRaises(ValueError):
                advise.read_answer(name, raw, CONFIG)

    def run_calls(self, send, cap=5.0, config=CONFIG, count=3):
        with redirect_stdout(io.StringIO()):
            advise.classify('main', ENTRIES[:count], config, cap, send, KEYS)

    def test_first_answers_are_final_failures_stay_open_and_the_cap_holds(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(advise, 'HOME', Path(folder)), \
                mock.patch.object(advise.time, 'sleep'):
            calls = []

            def send(name, body, key):
                calls.append(name)
                if len(calls) == 1:
                    raise advise.CallFailed('HTTP 503: busy')
                if len(calls) == 2:
                    return {'usage': {'input_tokens': 10}}
                return reply(name)
            self.run_calls(send)
            self.assertEqual(len(calls), 7)
            self.run_calls(lambda *_: self.fail('an answered case was sent again'))
            self.assertEqual(sum(value is None for item in advise.answers('main').values() for value in item.values()), 1)
            with closing(advise.open_calls()) as db:
                self.assertAlmostEqual(advise.spent(db), (10 + 2000) * 0.042e-6 + 3000 * 0.125e-6)
            with self.assertRaisesRegex(ValueError, 'cap'):
                self.run_calls(lambda *_: self.fail('sent past the cap'), cap=0.002, count=4)
            changed = {**CONFIG, 'grid': 3}
            with self.assertRaisesRegex(ValueError, 'different classifier settings'):
                self.run_calls(lambda *_: self.fail('sent'), config=changed)
            with self.assertRaisesRegex(ValueError, 'data_terms_confirmed'):
                self.run_calls(lambda *_: self.fail('sent'), config={**CONFIG, 'data_terms_confirmed': False})

    def test_lost_connection_keeps_its_reservation_and_stops(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(advise, 'HOME', Path(folder)):
            def send(*_):
                raise advise.CallFailed('no usable response: timeout')
            with self.assertRaisesRegex(ValueError, 'got no answer'):
                self.run_calls(send)
            with closing(advise.open_calls()) as db:
                self.assertAlmostEqual(advise.spent(db), 64000 * 0.042e-6)


class AdviceTests(unittest.TestCase):
    def test_fake_advice(self):
        advice = advise.build_advice(ENTRIES, fake_advice(ENTRIES), CONFIG)
        entry = {item['id']: item for item in ENTRIES}
        self.assertEqual(sum(item['fake']['source'] == 'jev' for item in advice.values()), 500)
        for case_id, item in advice.items():
            donor = item['fake']['donor']
            self.assertEqual(entry[case_id]['task'], entry[donor]['task'])
            self.assertNotEqual(entry[case_id]['volume'], entry[donor]['volume'])
            self.assertEqual(item['fake']['advice'], advice[donor][item['fake']['source']])
        self.assertEqual(len({(item['fake']['source'], item['fake']['donor']) for item in advice.values()}), 1000)
        self.assertEqual(advice, advise.build_advice(ENTRIES, fake_advice(ENTRIES), CONFIG))
        with self.assertRaisesRegex(ValueError, 'missing'):
            advise.build_advice(ENTRIES, {}, CONFIG)

    def test_prompt(self):
        prompt = 'Where?' + FORMAT
        self.assertEqual(advise.with_advice(prompt, None, CONFIG), prompt)
        text = advise.with_advice(prompt, {'row': 2, 'column': 3, 'probability': 0.412}, CONFIG)
        self.assertTrue(text.startswith('Where?\nAn automated classifier placed') and text.endswith(FORMAT))
        self.assertIn('row 2, column 3 of a 4 by 4 grid', text)
        self.assertIn('probability 0.41. This may be wrong.', text)

    def test_true_cell_uses_the_target_image_size(self):
        self.assertEqual(advise.true_cell({'answer': [300, 0, 336, 10], 'size': [336, 56]}, CONFIG), (1, 4))
        self.assertEqual(advise.true_cell({'answer': [0, 40, 10, 56], 'size': [336, 56]}, CONFIG), (4, 1))
        self.assertEqual(advise.true_cell({'answer': [160, 160, 180, 180]}, CONFIG), (3, 3))


class CollectionTests(unittest.TestCase):
    def test_shards_cover_every_request_once(self):
        experiment.check_shards(CONFIG, ENTRIES)
        size = {shard: len(experiment.shard_jobs(CONFIG, shard)) * 4 * len(details['providers'])
                for shard, details in CONFIG['shards'].items()}
        self.assertEqual(size, {'A': 12400, 'B': 6200, 'C': 6200})
        broken = copy.deepcopy(CONFIG)
        broken['shards']['C']['blocks'] = '11-19'
        with self.assertRaises(ValueError):
            experiment.check_shards(broken, ENTRIES)

    def test_order_is_fixed_mixed_and_complete(self):
        jobs = experiment.shard_jobs(CONFIG, 'A')
        first = experiment.ordered(jobs, 'm1', 1, 5)
        self.assertEqual(first, experiment.ordered(jobs, 'm1', 1, 5))
        self.assertNotEqual(first, experiment.ordered(jobs, 'm2', 1, 5))
        self.assertEqual(len(first), 200)
        self.assertEqual({job['condition'] for job in first[:30]}, {'jev', 'openai', 'fake', 'none'})

    def test_stop_and_resume_sends_each_job_once_with_the_right_prompt(self):
        entries = ENTRIES[:4]
        advice = advise.build_advice(ENTRIES, fake_advice(ENTRIES), CONFIG)
        jobs, sent = experiment.make_jobs(entries, CONFIG), []
        original = {entry['id']: case['prompt'] for entry, _, case in ct.load_cases(entries)}

        def send(model, case):
            sent.append((model['name'], case['prompt']))
            status = 'limit' if len(sent) == 5 else 'answered'
            return {'seconds': 1}, {'status': status, 'text': '[1,2,3,4]', 'reason': None, 'usage': {}, 'returned_model': None}
        senders = {'claude': ([{'name': 'm1'}], send), 'codex': ([{'name': 'm2'}], send)}
        with tempfile.TemporaryDirectory() as folder, closing(ct.open_ledger(Path(folder), {'p': 1})) as db, \
                redirect_stdout(io.StringIO()):
            with self.assertRaises(ct.Paused):
                experiment.collect(db, CONFIG, jobs, advice, senders)
            experiment.collect(db, CONFIG, jobs, advice, senders)
            self.assertEqual(len(sent), 2 * 16 + 1)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM attempts WHERE status = 'answered'").fetchone()[0], 32)
        unadvised = [prompt for _, prompt in sent if 'automated classifier' not in prompt]
        self.assertTrue(set(unadvised) <= set(original.values()))
        self.assertIn(len(unadvised), (8, 9))

    def test_changed_lock_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            lock = Path(folder) / 'lock.json'
            lock.write_text(json.dumps({'code': 1, 'advice': 2}))
            with mock.patch.object(experiment, 'LOCK', lock), \
                    mock.patch.object(experiment, 'lock_details', return_value={'code': 1, 'advice': 3}):
                with self.assertRaisesRegex(ValueError, 'advice'):
                    experiment.require_lock(CONFIG)


class ScoringTests(unittest.TestCase):
    def test_difference_and_holm(self):
        values = {str(i): 0.1 + (i % 3 - 1) * 0.05 for i in range(90)}
        result = experiment.difference(values, {key: int(key) // 3 for key in values}, 1, draws=500)
        self.assertAlmostEqual(result['difference'], 0.1)
        self.assertTrue(result['ci95'][0] <= 0.1 + 1e-9 and result['p'] < 0.01)
        nothing = experiment.difference({str(i): (-1) ** i for i in range(200)}, {str(i): i for i in range(200)}, 1, draws=500)
        self.assertGreater(nothing['p'], 0.5)
        adjusted = experiment.holm({'a': 0.01, 'b': 0.04, 'c': 0.03})
        self.assertAlmostEqual(adjusted['a'], 0.03)
        self.assertAlmostEqual(adjusted['b'], 0.06)
        self.assertAlmostEqual(adjusted['c'], 0.06)

    def test_report_finds_a_planted_effect_and_refuses_partial_data(self):
        entries = [entry for entry in ENTRIES if entry['block'] in (1, 2)][:60]
        entries = [entry for entry in entries if entry['task'] in (1, 2, 5)]
        rows = {entry['id']: ct.benchmark.load_rows(entry['task'])[entry['row']] for entry in entries}
        found = {}
        for entry in entries:
            row, column = advise.true_cell(rows[entry['id']], CONFIG)
            found[entry['id']] = {'jev': {'row': row, 'column': column, 'probability': 0.9},
                                  'openai': {'row': 5 - row, 'column': 5 - column, 'probability': 0.9}}
        advice = advise.build_advice(entries, found, CONFIG)
        models = ['gpt-6-luna', 'other']

        def answer(case_id, good):
            box = [round(value / 336 * 1000) for value in rows[case_id]['answer']]
            return {'status': 'answered', 'text': json.dumps(box) if good else '[0,0,1,1]'}
        jobs = experiment.make_jobs(entries, CONFIG)
        shards = {(model, job['id']): answer(job['case_id'], job['condition'] == 'jev') for model in models for job in jobs}
        base = {(model, entry['id']): answer(entry['id'], False) for model in models for entry in entries}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'advice.json'
            path.write_text(json.dumps(advice))
            patches = [mock.patch.object(experiment, 'HOME', Path(folder)), mock.patch.object(experiment, 'ADVICE', path),
                       mock.patch.object(experiment, 'require_lock', return_value={}),
                       mock.patch.object(experiment, 'main_entries', return_value=entries),
                       mock.patch.object(ct, 'load_config', return_value={'models': [{'name': name} for name in models]})]
            for item in patches:
                item.start()
                self.addCleanup(item.stop)
            with mock.patch.object(ct, 'merge_ledgers', side_effect=[dict(list(shards.items())[1:])]):
                with self.assertRaisesRegex(ValueError, '1 planned answers are missing'):
                    experiment.report(argparse.Namespace(ledger=None))
            with mock.patch.object(ct, 'merge_ledgers', side_effect=[shards, base]), redirect_stdout(io.StringIO()):
                experiment.report(argparse.Namespace(ledger=None))
            result = json.loads((Path(folder) / 'report.json').read_text())
        main = result['primary']['comparisons']
        self.assertGreater(main['jev - none']['difference'], 0.8)
        self.assertLess(main['jev - none']['p_holm'], 0.01)
        self.assertEqual(main['openai - none']['difference'], 0)
        self.assertEqual(main['openai - none']['p'], 1)
        self.assertEqual(result['advice']['jev']['right advice']['cases'], len(entries))
        self.assertEqual(result['advice']['jev']['right advice']['wrong_to_right'], 2 * len(entries))
        self.assertEqual(result['advice']['openai']['right advice']['cases'], 0)


if __name__ == '__main__':
    unittest.main()
