"""Optional open-source post-ASR engines. Require local model files, never default downloads."""
from pathlib import Path


class PyCorrectorBackend:
    def __init__(self, kind, model_path):
        if kind not in ('macbert', 'kenlm'):
            raise ValueError('unsupported correction backend')
        if not model_path:
            raise ValueError('provide an explicit local correction model; no automatic model download')
        self.path = Path(model_path).expanduser().resolve()
        if not (self.path.is_dir() if kind == 'macbert' else self.path.is_file()):
            raise ValueError('local correction model path does not exist or has the wrong type')
        self.kind, self.model = kind, None
        self.name = 'pycorrector-' + kind

    def correct(self, text):
        if self.model is None:
            if self.kind == 'macbert':
                from pycorrector import MacBertCorrector
                self.model = MacBertCorrector(model_name_or_path=str(self.path))
            else:
                from pycorrector import Corrector
                self.model = Corrector(language_model_path=str(self.path))
        result = self.model.correct(text)
        if not isinstance(result, dict) or result.get('source') != text or not isinstance(result.get('target'), str):
            raise ValueError('unexpected pycorrector result format or source mismatch')
        return result['target']
