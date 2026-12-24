"""Operation-independent helpers for image correctness checkers."""

import numpy as np

PASS = "\033[32m✅ PASS\033[0m"
FAIL = "\033[31m❌ FAIL\033[0m"
INFO = "\033[33m⚠  INFO\033[0m"


def ramp(n_elements: int) -> np.ndarray:
    """Generate the deterministic float32 ramp used by the Rust examples."""
    return (
        np.arange(n_elements, dtype=np.float64) / max(n_elements - 1, 1)
    ).astype(np.float32)


def oracle_banner(*modules) -> None:
    """Print the name and version of each oracle library used in this run."""
    print(
        "Oracles: "
        + ", ".join(f"{module.__name__} {module.__version__}" for module in modules)
    )


def report(
    label: str,
    gpu: np.ndarray,
    ref: np.ndarray,
    tol: float | None,
    interior_only: bool = False,
) -> bool:
    """Compare arrays, print error statistics, and return whether they pass."""
    if gpu.shape != ref.shape:
        raise ValueError(
            f"Shape mismatch for {label}: GPU {gpu.shape}, reference {ref.shape}"
        )
    if gpu.size == 0:
        raise ValueError(f"Empty output for {label}")

    if interior_only:
        h, w = gpu.shape[:2]
        margin = max(1, int(min(h, w) * 0.1))
        gpu_compared = gpu[margin:h - margin, margin:w - margin]
        ref_compared = ref[margin:h - margin, margin:w - margin]
        if gpu_compared.size == 0:
            raise ValueError(
                f"Interior is empty for {label}: GPU shape {gpu.shape}"
            )
        tag = " (interior)"
    else:
        gpu_compared, ref_compared, tag = gpu, ref, ""

    diff = np.abs(
        gpu_compared.astype(np.float64) - ref_compared.astype(np.float64)
    )
    max_err = float(diff.max())
    mean_err = float(diff.mean())

    if tol is None:
        status = INFO
        verdict = (
            f"max={max_err:.2e}  mean={mean_err:.2e}{tag}  (report only)"
        )
        ok = True
    else:
        ok = max_err <= tol
        status = PASS if ok else FAIL
        verdict = (
            f"max={max_err:.2e}  mean={mean_err:.2e}{tag}  "
            f"tol={tol:.0e}"
        )

    print(f"  {status}  {label:<48}  {verdict}")
    return ok
