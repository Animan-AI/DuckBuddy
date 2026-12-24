import json
from pathlib import Path
import queue
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import wave

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from transcript import Corrector
from correction_backend import PyCorrectorBackend
from asr_metrics import audio_metrics, save_sample, edit_distance
from evaluate_corrections import evaluate
import hearing


class TranscriptTest(unittest.TestCase):
    def test_qwen_language_is_an_optional_stream_hint(self):
        rec = Mock()
        stream = rec.create_stream.return_value
        stream.result.text = '小白。'
        pcm = np.zeros(1600,dtype=np.float32)
        self.assertEqual(hearing.transcribe(rec,pcm,'auto'),'小白。')
        stream.set_option.assert_not_called()
        hearing.transcribe(rec,pcm,'zh')
        stream.set_option.assert_called_once_with('language','Chinese')

    def test_qwen_uses_its_own_bundle_and_leaves_the_vad_models_in_place(self):
        factory = Mock()
        runtime = SimpleNamespace(OfflineRecognizer=SimpleNamespace(from_qwen3_asr=factory))
        args = SimpleNamespace(asr='qwen3-asr', asr_model_dir='qwen', models='vad')
        with patch.object(hearing, 'sherpa_onnx', runtime):
            self.assertIs(hearing.load_asr(args), factory.return_value)
        self.assertEqual(Path(factory.call_args.kwargs['decoder']), Path('qwen')/'decoder.int8.onnx')
        self.assertEqual(factory.call_args.kwargs['num_threads'], 2)
        self.assertEqual(args.models, 'vad')

    def test_listen_only_suppresses_hearing_call_and_say(self):
        ears = hearing.Ears(SimpleNamespace(listen_only=True))
        with patch.object(hearing, 'to_lifed') as send:
            ears.emit({'type':'hearing'})
            ears.heard('小白，起来走两步')
            send.assert_not_called()

    def test_multilingual_short_words_can_reach_the_task_layer(self):
        self.assertFalse(hearing.noise_text('stop', filter_short_non_cjk=False))
        self.assertTrue(hearing.noise_text('stop'))
        self.assertTrue(hearing.noise_text('。。', filter_short_non_cjk=False))

    def test_user_reported_homophone_is_corrected_with_original_retained(self):
        result = Corrector('小白', ('小拜',)).process('小拜，赵赵我在哪里？')
        self.assertEqual(result['text'], '找找我在哪里')
        self.assertEqual(result['raw_text'], '小拜，赵赵我在哪里？')
        self.assertTrue(result['named'])
        self.assertEqual(result['corrections'][0]['source'], 'user_report_20261108')

    def test_known_override_does_not_rewrite_quotes_negations_or_other_zhao_mentions(self):
        corrector = Corrector('小白')
        for text in ('别赵赵我在哪里', '赵赵是我朋友', '我说的是赵赵我在哪里这句话', '往左走两步'):
            self.assertEqual(corrector.process(text)['text'], text)

    def test_library_proposal_preserves_negation_position_direction_and_quantity(self):
        backend = SimpleNamespace(name='test-library', correct=lambda text: '站起来')
        self.assertFalse(Corrector('小白', backend=backend).process('不要站起来')['correction_proposal']['accepted'])
        for original, changed in [('往左走2步', '往右走2步'), ('走2步', '走20步'), ('不要前进', '前进不要')]:
            backend.correct = lambda text, changed=changed: changed
            self.assertEqual(Corrector('小白', backend=backend).process(original)['text'], original)
        backend.correct = lambda text: '别站起来'
        self.assertEqual(Corrector('小白', backend=backend).process('别占起来')['text'], '别站起来')

    def test_backend_failure_keeps_original_instead_of_losing_speech(self):
        def broken(text): raise RuntimeError('model unavailable')
        result = Corrector('小白', backend=SimpleNamespace(name='broken', correct=broken)).process('看看我')
        self.assertEqual(result['text'], '看看我')
        self.assertIn('model unavailable', result['correction_proposal']['error'])

    def test_decimal_and_signed_quantities_are_not_changed_by_correction(self):
        for original, changed in [('向前走0.5米','向前走05米'),('转-10度','转+10度')]:
            backend=SimpleNamespace(name='test',correct=lambda text,changed=changed:changed)
            self.assertEqual(Corrector('小白',backend=backend).process(original)['text'],original)

    def test_evaluation_counts_decimal_point_loss_as_an_error(self):
        report=evaluate([{'raw_text':'向前走05米','reference':'向前走0.5米'}],Corrector('小白'))
        self.assertEqual(report['metrics']['raw_errors'],1)

    def test_conflicting_or_meaning_changing_rule_is_not_accepted(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'rules.json'
            for rules in ([{'heard':'别站起来','intended':'站起来'}],
                          [{'heard':'占起来','intended':'站起来'}, {'heard':'占起来','intended':'坐下'}]):
                path.write_text(json.dumps({'schema':1,'utterances':rules}),encoding='utf-8')
                with self.assertRaises(ValueError): Corrector('小白', path=path)

    def test_native_hr_configuration_uses_supported_fields_without_transducer_hotwords(self):
        with tempfile.TemporaryDirectory() as temp:
            lex, fst = Path(temp)/'lexicon.txt', Path(temp)/'replace.fst'
            lex.write_text('fixture'); fst.write_bytes(b'fixture')
            factory = Mock(return_value='recognizer')
            fake = SimpleNamespace(OfflineRecognizer=SimpleNamespace(from_sense_voice=factory))
            with patch.object(hearing, 'sherpa_onnx', fake):
                self.assertEqual(hearing.make_recognizer(temp,'zh',str(lex),str(fst)), 'recognizer')
            opts = factory.call_args.kwargs
            self.assertEqual(opts['language'], 'zh')
            self.assertEqual(opts['hr_lexicon'], str(lex))
            self.assertNotIn('hotwords_file', opts)

    def test_pycorrector_adapter_is_lazy_and_uses_explicit_local_model_path(self):
        with tempfile.TemporaryDirectory() as temp:
            factory = Mock(return_value=SimpleNamespace(correct=lambda s: {'source':s,'target':'找找我在哪里'}))
            with patch.dict(sys.modules, {'pycorrector': SimpleNamespace(MacBertCorrector=factory)}):
                backend = PyCorrectorBackend('macbert', temp)
                factory.assert_not_called()
                self.assertEqual(backend.correct('赵赵我在哪里'), '找找我在哪里')
                factory.assert_called_once_with(model_name_or_path=str(Path(temp).resolve()))
        with self.assertRaises(ValueError): PyCorrectorBackend('kenlm', None)

    def test_call_and_say_share_provenance_and_correction_does_not_create_a_call(self):
        ears = hearing.Ears(SimpleNamespace())
        ears.corrector = Corrector('小白', ('小拜',))
        with patch.object(hearing, 'to_lifed') as send:
            ears.heard('小拜，赵赵我在哪里', utterance_id='one')
            events = [c.args[0] for c in send.call_args_list]
        self.assertEqual([e['type'] for e in events], ['call','say'])
        self.assertEqual(events[-1]['text'], '找找我在哪里')
        self.assertEqual({e['utterance_id'] for e in events}, {'one'})
        with patch.object(hearing, 'to_lifed') as send:
            ears.heard('赵赵我在哪里')
            self.assertEqual([c.args[0]['type'] for c in send.call_args_list], ['say'])

    def test_worker_continues_after_a_decoder_exception(self):
        ears = hearing.Ears(SimpleNamespace(models='unused'))
        q = queue.Queue()
        segment = (np.ones(16000,dtype=np.float32)*.03,.02,np.zeros((0,2)),np.zeros((0,2)),time.time())
        q.put(segment); q.put(segment); q.put(None)
        with patch.object(hearing,'make_recognizer',return_value=object()), patch.object(
                hearing,'transcribe',side_effect=[RuntimeError('decode'), '赵赵我在哪里']), patch.object(hearing,'to_lifed') as send:
            ears.worker(q)
        self.assertEqual(ears.stats['decode_error'],1)
        self.assertEqual(ears.stats['heard'],1)
        self.assertEqual(send.call_args.args[0]['text'],'找找我在哪里')

    def test_capture_is_pcm16_with_explicit_unlabelled_reference(self):
        with tempfile.TemporaryDirectory() as temp:
            samples=np.array([0.,1.,-1.,.25],dtype=np.float32)
            save_sample(temp,'a'*32,samples,{'reference':None})
            with wave.open(str(Path(temp)/('a'*32+'.wav'))) as wav:
                self.assertEqual((wav.getframerate(),wav.getnchannels(),wav.getsampwidth()),(16000,1,2))
                self.assertEqual(wav.getnframes(),4)
            self.assertEqual(audio_metrics(samples)['clipped_fraction'],.5)
            self.assertIsNone(json.loads((Path(temp)/('a'*32+'.json')).read_text())['reference'])

    def test_evaluation_reports_harmful_edits_and_can_exclude_the_known_rule(self):
        rows=[{'raw_text':'赵赵我在哪里','reference':'找找我在哪里'}, {'raw_text':'去卧室','reference':'去卧室'}]
        result=evaluate(rows,Corrector('小白'))
        self.assertEqual(result['metrics']['exact_after'],2)
        self.assertEqual(result['metrics']['harmful_edits'],0)
        self.assertEqual(evaluate(rows,Corrector('小白',known_rules=False))['metrics']['exact_after'],1)
        bad=SimpleNamespace(name='test',correct=lambda s:'去厨房')
        self.assertEqual(evaluate(rows[1:],Corrector('小白',backend=bad))['metrics']['harmful_edits'],1)
        self.assertEqual(edit_distance('找找','赵赵'),2)

    def test_enhance_for_asr_blends_denoised_preserves_dry_onset_and_normalizes_without_clipping(self):
        rng = np.random.default_rng(42)
        # 1.0s segment: 0.25s silence + 0.65s quiet speech (RMS ~0.015) + 0.10s silence
        t = np.arange(16000) / 16000.0
        voice = np.zeros(16000, dtype=np.float32)
        voice[4000:14400] = 0.021 * np.sin(2 * np.pi * 240.0 * t[4000:14400])
        noise = (0.012 * rng.standard_normal(16000)).astype(np.float32)
        raw = voice + noise
        dn = voice.copy()  # neural denoiser removed stationary noise
        out, gain = hearing.enhance_for_asr(raw, dn, wet=0.78, target_rms=0.095, max_gain=6.0)
        self.assertGreater(gain, 4.0)
        self.assertLessEqual(gain, 6.0)
        # Silence region noise is suppressed relative to voiced speech, and peak stays strictly unclipped (<0.97)
        sil_rms = float(np.sqrt(np.mean(out[:3500] ** 2)))
        act_rms = float(np.sqrt(np.mean(out[4500:14000] ** 2)))
        self.assertGreater(act_rms / max(sil_rms, 1e-6), 4.5)
        self.assertLess(float(np.max(np.abs(out))), 0.97)
        # Loud transient plosive is soft-limited without hard clipping
        loud = np.ones(6400, dtype=np.float32) * 0.5
        loud[1000] = 3.0
        out_loud, _ = hearing.enhance_for_asr(loud, loud, wet=0.78, target_rms=0.095)
        self.assertLess(float(np.max(np.abs(out_loud))), 0.98)


if __name__=='__main__': unittest.main()
