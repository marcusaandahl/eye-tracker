"""EllSeg pupil/iris detector (pretrained DenseElNet, MIT licence: LICENSE). Used by the pipeline (issue #4) and tools/camview.py."""

from .detector import EllSeg, EllSegResult

__all__ = ["EllSeg", "EllSegResult"]
