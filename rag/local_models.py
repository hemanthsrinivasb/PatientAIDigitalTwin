"""
Loading of the models that run on this machine.

The cached copy is used first, so a normal start needs no network. The first
use downloads the model from Hugging Face; no application data is sent.
"""
import logging
import os
import warnings

os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

logger = logging.getLogger(__name__)


def _quiet():
    from transformers.utils import logging as transformers_logging
    transformers_logging.set_verbosity_error()
    transformers_logging.disable_progress_bar()


def load(kind, name):
    """kind: "embedding" or "cross-encoder". Raises if it cannot be loaded."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        from sentence_transformers import CrossEncoder, SentenceTransformer
        _quiet()
        model_class = SentenceTransformer if kind == "embedding" else CrossEncoder
        try:
            return model_class(name, device="cpu", local_files_only=True)
        except Exception:
            print(f"\nDownloading the {kind} model {name} (first use only)...")
            return model_class(name, device="cpu")
