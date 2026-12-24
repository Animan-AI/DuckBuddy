from pathlib import Path
import sys,unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from transcript import Corrector


class IsolatedCallsTest(unittest.TestCase):
    def test_chinese_homophones_are_only_for_name_calls(self):
        recognizer = Corrector('豆豆',('逗逗',),isolated_aliases=('痘痘','痘豆'))
        for text in ('痘痘。','痘豆！','豆豆','逗逗'):
            result=recognizer.process(text)
            self.assertTrue(result['named'])
            self.assertEqual(result['text'],'')
            self.assertEqual(result['raw_text'],text)
        for text in ('我脸上长了痘痘','豆包，过来','小黑','小白'):
            result=recognizer.process(text)
            self.assertFalse(result['named'])
            self.assertEqual(result['text'],text)
        self.assertEqual(recognizer.process('豆豆，帮我看看痘痘')['text'],'帮我看看痘痘')
