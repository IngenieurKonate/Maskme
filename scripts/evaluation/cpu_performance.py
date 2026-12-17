"""Mesure des performances sur CPU communes aux deux modèles (tâche B7).

Latence par texte, débit et mémoire, mesurés sur la machine locale
à partir de n'importe quel Detector (voir docs/PRD.md, section 12.5).

La mémoire est le pic du processus Python entier. Pour comparer deux modèles, il faut donc les
mesurer dans deux processus différents, ce que fait scripts/evaluation/run.py.
"""

import platform
import sys
import time
from pathlib import Path

import numpy as np
import psutil
import torch

from src.models.detector import Detector


def processor_name() -> str:
    """Nom commercial du processeur, par exemple « Intel(R) Core(TM) i5-8265U CPU @ 1.60GHz »."""
    nom = ""
    try:
        if sys.platform == "win32":
            import winreg

            cle = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, cle) as registre:
                nom = winreg.QueryValueEx(registre, "ProcessorNameString")[0]
        elif sys.platform == "linux":
            lignes = Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines()
            nom = next((x.split(":", 1)[1] for x in lignes if x.startswith("model name")), "")
    except OSError:
        pass
    return nom.strip() or platform.processor() or platform.machine()


def peak_memory_mb() -> float:
    """Pic de mémoire physique du processus depuis son démarrage, en Mo."""
    if sys.platform == "win32":
        return psutil.Process().memory_info().peak_wset / 1e6
    import resource

    pic = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return pic / 1e6 if sys.platform == "darwin" else pic * 1024 / 1e6  # octets ou Kio


def measure_cpu_performance(detector: Detector, texts: list[str], warmup: int = 0,
                            num_threads: int | None = None) -> dict:
    """Latence moyenne et p95 (ms), débit (textes/s), mémoire max (Mo), taille du modèle (Mo).

    Les textes sont traités un par un, comme dans l'application. Les « warmup » premiers textes
    sont traités une fois avant la mesure, car les premiers appels sont toujours plus lents.
    """
    if not texts:
        raise ValueError("Il faut au moins un texte pour mesurer les performances.")
    threads_avant = torch.get_num_threads()
    try:
        if num_threads is not None:
            torch.set_num_threads(num_threads)
        for text in texts[:warmup]:
            detector.detect(text)

        latences = []
        for text in texts:
            debut = time.perf_counter()
            detector.detect(text)
            latences.append((time.perf_counter() - debut) * 1000)
        threads_utilises = torch.get_num_threads()
    finally:
        torch.set_num_threads(threads_avant)

    taille = getattr(detector, "size_mb", None)  # absent pour un détecteur sans modèle (règles)
    return {
        "latency_mean_ms": round(float(np.mean(latences)), 2),
        "latency_p95_ms": round(float(np.percentile(latences, 95)), 2),
        "throughput_texts_per_s": round(len(texts) / (sum(latences) / 1000), 2),
        "memory_max_mb": round(peak_memory_mb(), 1),
        "model_size_mb": None if taille is None else round(taille, 1),
        "num_texts": len(texts),
        "num_threads": threads_utilises,
    }
