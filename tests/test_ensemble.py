import numpy as np

from specmismatch.ocr import EnsembleEngine, OcrResult


class Fake:
    def __init__(self, name, text, conf=0.9):
        self.name, self.text, self.conf = name, text, conf

    def read(self, crop, whitelist=None):
        return OcrResult(self.text, self.conf)


IMG = np.zeros((5, 5), np.uint8)


def test_agreement_keeps_confidence():
    e = EnsembleEngine(Fake("a", "230 x 450"), Fake("b", "230x450"))
    r = e.read(IMG, None, cls="dimension")
    assert r.text == "230 x 450" and r.conf == 0.9 and e.disagreements == 0


def test_disagreement_flags_but_does_not_correct():
    e = EnsembleEngine(Fake("a", "230 x 450"), Fake("b", "230 x 460"))
    r = e.read(IMG, None, cls="dimension")
    assert r.text == "230 x 450" and r.conf == 0.3 and e.disagreements == 1  # primary text kept


def test_unverified_classes_pass_through():
    e = EnsembleEngine(Fake("a", "B12"), Fake("b", "zzz"))
    assert e.read(IMG, None, cls="beam_id").conf == 0.9 and e.disagreements == 0
