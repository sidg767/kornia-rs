# Oracle rules for correctness checks

How to define, test, and report correctness contracts before adding an external oracle or parity check.

An oracle check compares the output of an implementation to an expected result from a trusted reference, and helps determine whether it works as intended. However, before adding such a check, it is important to establish exactly what should match and which differences are acceptable. Without a clearly defined contract, a test can end up enforcing assumptions that were never part of the original requirements.

This document provides a common set of guidelines for defining and evaluating oracle-based correctness checks.

## Types of Correctness Contracts

The comparison method should be based on what the operation actually promises. Do not weaken an exact contract merely to make a failing test pass. The types of contracts are given below.

### Byte-exact

A byte-exact contract requires every specified output byte to match the reference.

Use this when an operation promises exact pixel or buffer output. State clearly which bytes are included in the comparison: logical pixels or the full buffer, row padding or no padding, and whether encoded-file metadata matters. Also specify shape, layout, and channel order.

Compare the specified bytes directly. A useful failure report includes the first differing pixel or offset, expected and actual values, and total number of differences.

Example:

```text
For these RGB u8 inputs, dimensions, channel order, and every logical output
pixel must match the named OpenCV version and interpolation mode.
```

### Bit-exact

Bit-exact comparison is stricter than ordinary numerical equality. It requires every specified output value to have exactly the same bit representation as the reference.

This distinction matters particularly for floating-point values. For example, positive zero and negative zero are numerically equal, but their bit patterns differ. Similarly, NaN values do not compare equal using ==, and different implementations may produce NaNs with different payloads.

When using a bit-exact contract, specify:

- **The floating-point type being compared.**
- **Which output fields must match.**
- **Whether raw IEEE-754 bit patterns are compared.**
- **The architectures and instruction paths for which the guarantee applies.**

Compiler settings and hardware instructions can affect floating-point results, so state the target and build flags the guarantee covers.

In Rust, to_bits() provides an explicit way to compare floating-point bit patterns.

Example:

```text
For the supported aarch64 path and fixed inputs, every output f32 must have
the same IEEE-754 bit pattern as the recorded reference.
```

### Tolerance-based

A tolerance-based contract allows small numerical differences between the implementation and its reference.

This is useful when identical numerical results are not guaranteed, such as when different architectures, fused multiply-add instructions, or floating-point evaluation orders produce slightly different results.

The [`SIMD.md`](../crates/kornia-imgproc/SIMD.md) guide gives concrete bounds
for specific `kornia-imgproc` SIMD checks, including f32 SIMD-versus-scalar,
bit-exact integer kernels, and Q14 resize comparisons against Pillow. These
bounds are specific to those paths; CUDA, VPI, and other comparisons define
their own tolerances.

A tolerance-based contract should define the following:

- **Values being compared**: Specify which output values are included.
- **Error calculation**: Define how numerical differences are measured.
- **Threshold**: State the acceptable absolute and relative error.
- **Pass/fail criteria**: Clarify whether every element must satisfy the bound or whether an aggregate metric is used.
- **Special values**: Define how NaN, infinity, and zero are handled.
- **Exact requirements**: Identify properties such as shape, ordering, and channel layout that must still match exactly.

Common formulas for actual value `x` and reference `r` are:

```text
absolute error: abs(x - r)
relative error: abs(x - r) / abs(r)
combined bound: abs(x - r) <= atol + rtol * abs(r)
```

Relative error is undefined when `r = 0`, ensure that case is handled properly. `atol` is the absolute tolerance, `rtol` is the relative tolerance. Relative error alone is unstable near zero. Mean or RMS error alone can hide a large outlier, so include a maximum or per-element bound when outliers matter.

Special values also need explicit handling. For example, a contract might require NaN and infinity to appear in exactly the same locations in both outputs, while applying the numerical tolerance only to finite values. This prevents NaN values from accidentally passing because a comparison returned false or was skipped.

Example:

```text
Shapes must match. Every finite f32 must satisfy
abs(actual - expected) <= atol + rtol * abs(expected), with atol and rtol
documented for this operation. NaN and infinity locations must match exactly.
```

### Semantic

A semantic contract focuses on whether the output satisfies the expected behavior rather than whether individual output elements match one-for-one. Use this for results where meaning matters more than representation.

Examples:

- **Detected feature locations must be within a specified distance of the reference, and the number of detections must satisfy a defined equality or acceptable range.**
- **Output points must use the documented coordinate frame and units.**
- **Output indices must be within valid bounds, and results must follow the documented ordering.**
- **Invalid inputs return the documented error.**

Statements such as "the result looks right" or "both implementations behave similarly" are not sufficient. Define the expected conditions, including relevant boundary cases, so that the test can evaluate them consistently.

Discrete properties such as shape, count, labels, and valid indices should still be checked exactly whenever they are part of the operation's requirements.


### Report-only

A report-only check calculates and displays comparison results without using them to determine whether the test passes or fails.

This is useful during early development, when investigating differences between implementations or collecting baseline measurements before agreeing on an acceptable threshold. When using this approach:

- **Clearly label the result as report-only or non-gating.**
- **Identify the oracle and inputs used.**
- **Include relevant comparison metrics.**
- **Record the environment and configuration.**
- **Make it clear that the result does not establish correctness.**

A report-only comparison should never be described as a parity pass.

If the project later decides to make the comparison a required correctness check, define and review the contract first. Only then should the test be changed from report-only to gating. A successful report-only run does not prove that an implementation is correct.

## Choose the Contract Before Adding the Check

Before introducing an oracle or external parity check, take the time to understand what the operation is expected to guarantee.

The following questions help establish a meaningful correctness contract:

1. **What behavior does the operation promise?** Does it require exact parity, allow bounded numerical differences, or guarantee a particular semantic property?
2. **What differences are acceptable?** Consider floating-point rounding, hardware architecture, algorithm settings, output representation, and execution order.
3. **What must remain identical?** Identify properties such as shape, dtype, channel order, labels, ordering, border behavior, and error handling.
4. **Which oracle should be used?** Record its name, version, configuration, and why it is a suitable reference.
5. **Which inputs should be tested?** Include ordinary cases as well as relevant boundary conditions, degenerate inputs, supported data types, and backend configurations.
6. **Can failures be understood?** The test should provide enough information to identify where the outputs differ and how significant the difference is.
7. **Is it clear whether the comparison actually ran?** Missing fixtures, unavailable hardware, or optional dependencies should never make a skipped check look like a successful comparison.

Use the strongest contract that matches the requirements. Different parts of the same output can have different contracts:

```text
Output dimensions and channel order: exact.
u8 pixels: byte-exact against the named reference.
f32 metrics: tolerance-based with operation-specific bounds.
Detected locations: semantic distance and count requirements.
Exploration metrics: report-only; not a correctness gate.
```

## Add a check

Once the contract is clear, follow these steps when implementing the check:

1. **Look for existing implementations and tests:** Start by checking the operation's crate, existing tests, and documentation. There may already be a suitable fixture, comparison helper, or reference implementation that can be reused. Reuse existing utilities when they fit, but do not copy tolerances from unrelated operations without understanding why they were chosen.

2. **Define the contract:** Document exactly what is being compared, which parts of the output are included, the contract type, and the pass/fail conditions. Include relevant edge cases and the configurations for which the comparison is expected to work.

3. **Verify the reference implementation:** Make sure the oracle is independent of the function being tested. Record how its expected results were generated, including the version, settings, and source of the reference data.

4. **Choose representative inputs:** Test more than just typical inputs. Include cases that are likely to expose implementation differences, such as boundary pixels, odd dimensions, zero values, rounding boundaries, degenerate inputs, and non-finite values where supported.

5. **Implement the comparison:** Keep structural checks, such as shape and channel order, separate from numerical comparisons. Make failure messages useful. They should identify the input, the location of the mismatch, and the expected and actual values or relevant error metrics.

6. **Run the check with the oracle enabled:** Confirm that the comparison actually executes and does not simply get skipped. For gating checks, verify that an intentional mismatch causes the test to fail. If a dependency, fixture, or hardware requirement is unavailable, make that status visible rather than reporting a successful run.

7. **Document any changes to the contract:** Changing the reference implementation, tolerance, or comparison method changes what the test considers correct. Explain why this change is necessary and include the evidence supporting it. These changes should be deliberate rather than adjustments made simply to get a passing test.

If the oracle depends on specific hardware or external reference data, document the exact command used to run the check and clearly state whether the comparison actually executed.

Follow the repository's test and verification requirements in [`CONTRIBUTING.md`](../CONTRIBUTING.md). If an oracle requires hardware or reference data, report the exact command and whether that comparison ran.

## Contract template

Fill this in before implementing a new external check:

```text
Operation / output:
Intended behavior:
Oracle (name, version, settings, source):
Oracle independence / validation:
Expected result generation method:
Inputs covered:
Comparison scope:
Contract type:
Pass/fail rule:
Special values and edge cases:
Supported backends / architectures / features:
Command to run:
How skips or unavailable references are reported:
Failure diagnostics:
Known limitations:
```

## Common failures

- **Oracle data was not loaded:** A skipped comparison is not a passing comparison. Always make execution status visible.
- **Report-only results are described as successful parity checks:** Reporting metrics is not the same as enforcing a correctness contract.
- **Tolerance was chosen to make a test pass:** Investigate the underlying numerical difference first. Only change the tolerance when the allowed error can be justified by the operation.

## Worked example: CUDA resize

**Operation / output:** CUDA resize output from `dump_cuda_resize`, stored as
float32 HWC data with three RGB channels.

**Intended behavior:** Bilinear resize follows half-pixel alignment and should
match OpenCV within a small numerical tolerance. Other interpolation modes are
compared to show their differences, not to gate the check.

**Oracle (name, version, settings, source):** `cv2.resize` from the installed
OpenCV Python package. The checker prints the OpenCV, NumPy, and Python
versions.

**Oracle independence / validation:** OpenCV provides an independent
reference. The Python checker calls `cv2.resize`, while the dump binary runs
the operation being tested.

**Expected result generation method:** `cv2.resize(src_np, (dw, dh),
interpolation=...)` with the same input image and corresponding OpenCV
interpolation mode.

**Inputs covered:** The checker uses deterministic RGB ramps generated by
`ramp()`. Bilinear cases resize 64×48 to 32×24 and 32×24 to 64×48. The script
also checks nearest, bicubic, and Lanczos at the additional sizes listed in
`check_correctness_cuda.py`.

**Comparison scope:** Every output value in all three channels is compared.
The output shape must also match exactly. The report includes maximum and mean
absolute error.

**Contract type:** Shape and channel order are exact. Bilinear resize is
tolerance-based and gating. Nearest, bicubic, and Lanczos are report-only.

**Pass/fail rule:** Bilinear resize passes when the maximum absolute error is
no more than `2e-5`. Report-only resize comparisons do not affect the resize
result. The full script can still fail its affine warp or morphology checks.

**Special values and edge cases:** The ramp contains finite values from 0 to 1
and no NaNs. A NaN in a gating comparison makes the maximum error NaN, which
fails the comparison.

**Supported backends / architectures / features:** CUDA feature, release
build, and an NVIDIA GPU.

**Command to run:**

```bash
cargo build --features cuda --release \
  --example dump_cuda_resize \
  --example dump_cuda_warp_affine \
  --example dump_cuda_morphology
python3 crates/kornia-imgproc/examples/check_correctness_cuda.py
```

**How skips or unavailable references are reported:** Missing dump binaries
are reported and cause a nonzero exit. Missing `cv2` raises an import error.
There is no GPU skip path. A binary that exists but fails is reported when
invoked.

**Failure diagnostics:** Each result prints a label, maximum error, mean error,
and tolerance. A shape mismatch raises `ValueError`. The checker does not
report the mismatch location.

**Known limitations:** Nearest resize conventions differ. Kornia-rs uses
`floor((dst + 0.5) * scale)`, while OpenCV uses `floor(dst * scale)`. Bicubic
uses Keys `a=-0.5` in Kornia-rs and `a=-0.75` in OpenCV. Lanczos uses
Lanczos-3 in Kornia-rs and Lanczos-4 in OpenCV. These comparisons are
report-only because their results are expected to differ. The full script
also checks affine warps and morphology.

## Worked example: `find_contours` vs OpenCV

**Operation / output:** Integer contour point lists from Kornia-rs
`find_contours`, emitted as JSON by `dump_contours`.

**Intended behavior:** Match OpenCV's ordered contour points for the same image,
retrieval mode, and approximation mode.

**Oracle (name, version, settings, source):** `cv2.findContours` from the
installed OpenCV Python package. The checker does not print or pin OpenCV,
NumPy, or Python versions. The three PNG fixtures used by the checker are
committed under `crates/kornia-imgproc/examples/data/`. The optional
`fetch_fixtures.sh` script downloads any missing fixtures from OpenCV's mutable
`4.x` branch.

**Oracle independence / validation:** The Python checker generates the
reference with OpenCV. The dump binary provides the result being tested. Both
sides use the same RGB image and matching grayscale and threshold rules.

**Expected result generation method:** OpenCV reads the image as BGR. The
checker applies Kornia-rs's grayscale formula, `(77*R + 150*G + 29*B) >> 8`,
then thresholds strictly above 127 to values 0 and 1 before calling
`cv2.findContours`.

**Inputs covered:** `pic1.png`, `pic3.png`, and `pic4.png`. Each image is tested
with `RETR_EXTERNAL` and `RETR_LIST`, and with `CHAIN_APPROX_SIMPLE` and
`CHAIN_APPROX_NONE`, for 12 comparisons in total.

**Comparison scope:** Contour lists are sorted by each contour's
lexicographically smallest point. The point order within a contour is
preserved. Every ordered integer `(x, y)` sequence and the contour count must
match exactly.

**Contract type:** Exact integer point-sequence comparison. This is not a
floating-point bit-pattern comparison.

**Pass/fail rule:** All normalized contour sequences must match in all 12
cases. Any mismatch makes the checker exit nonzero.

**Special values and edge cases:** Pixels equal to the threshold value 127 map
to zero because the threshold test is strict. The checker compares integer
coordinates and does not have floating-point special values.

**Supported backends / architectures / features:** CPU only. The check does
not require CUDA or a GPU.

**Command to run:**

```bash
cargo build --release -p kornia-imgproc --example dump_contours
bash crates/kornia-imgproc/examples/fetch_fixtures.sh
python3 crates/kornia-imgproc/examples/check_correctness.py
```

**How skips or unavailable references are reported:** The checker has no skip
path. Missing Python dependencies, fixture images, or the compiled binary
cause an error. The `fetch_fixtures.sh` script logs unavailable downloads as
skipped and may still exit successfully; the checker fails if a required
fixture is still missing. The checker does not print dependency versions.

**Failure diagnostics:** The checker prints contour counts, total point counts,
and how many normalized sequences matched. It shows details for up to the
first four differing contours. Full point lists are shown only for contours
with at most eight points.

**Known limitations:** Contour hierarchy is not compared. The checker sorts
contours to ignore their outer list order, but it does not change a contour's
starting point or direction. The committed fixtures are fixed at each
repository revision, but URLs used to fetch missing fixtures are not
version- or hash-pinned.

## Worked example: CUDA operations vs NVIDIA VPI

**Operation / output:** CUDA resize, affine warp, and perspective warp outputs
from `dump_cuda_resize`, `dump_cuda_warp_affine`, and
`dump_cuda_warp_perspective`.

**Intended behavior:** Compare Kornia-rs CUDA results with NVIDIA VPI's CUDA
backend using the same operation, interpolation mode, dimensions, and
transform.

**Oracle (name, version, settings, source):** The installed Python VPI package.
The checker mentions VPI 3.x and JetPack but does not pin or print the VPI,
NumPy, or Python versions. It selects VPI's CUDA backend and LINEAR or NEAREST
interpolation.

**Oracle independence / validation:** VPI computes expected pixels
independently. For warps, the checker passes VPI the affine matrix or
homography emitted by the dump binary. Matrix generation itself is therefore
not independently checked.

**Expected result generation method:** The checker calls `vpi.rescale`,
`vpi.warpaffine`, or `vpi.perspwarp`, then downloads the result to NumPy.

**Inputs covered:** Deterministic float32 HWC RGB ramps in the range 0 to 1.
Resize checks 64×48 to 32×24 and 32×24 to 64×48 with bilinear interpolation,
and 64×48 to 32×24 with nearest interpolation. Affine warp checks 64×64 images
at 0° and 30° with bilinear interpolation and at 0° and 90° with nearest
interpolation. Perspective warp checks 64×64 images at 0° and 30° with
bilinear interpolation and at 0° with nearest interpolation. These perspective
cases use affine-embedded homographies, not general perspective transforms.

**Comparison scope:** Every RGB output value is included. The checker reports
maximum and mean absolute error over the full image. If the RGBf32 VPI format
is unavailable, the reference instead uses RGB8: the input is quantized to
8-bit before the VPI operation, and its output is converted back to float32
before comparison. Those comparisons are not float32-reference comparisons.

**Contract type:** Tolerance-based for gating cases. Nearest resize and the
30° bilinear warp cases are report-only.

**Pass/fail rule:** Bilinear resize and 0° bilinear warp cases pass when the
maximum absolute error is no more than `2e-4`. Nearest affine and perspective
warp cases pass when the maximum absolute error is no more than `1e-4`.
Report-only cases do not affect the exit status.

**Special values and edge cases:** Inputs are finite ramps. There are no
explicit NaN, infinity, or boundary-value tests. If creating an RGBf32 VPI
image fails, the checker silently falls back to RGB8. That fallback quantizes
the input and output and is not reported.

**Supported backends / architectures / features:** Kornia-rs CUDA and VPI
CUDA on a Jetson or an x86 system with the required NVIDIA components.

**Command to run:**

```bash
cargo build --features cuda --release \
  --example dump_cuda_resize \
  --example dump_cuda_warp_affine \
  --example dump_cuda_warp_perspective
python3 crates/kornia-imgproc/examples/check_correctness_vpi.py
```

**How skips or unavailable references are reported:** If importing VPI fails,
the checker prints an unavailable message and exits with status 0 without
running comparisons. This is not a pass. Missing dump binaries are reported
only after VPI imports successfully. A VPI call or reference reshape error
prints a warning and skips that case without failing the overall check. As a
result, the script can print `ALL VPI CHECKS PASSED` even if every reference
call was skipped. Treat skipped cases as unverified.

**Failure diagnostics:** Numeric comparisons print a label, maximum error,
mean error, and tolerance. VPI call and reshape errors print warnings. Dump
process failures propagate as errors. Mismatch locations are not printed.

**Known limitations:** The checker documents border differences between VPI
and the Kornia-rs kernels. The 30° bilinear warp cases are report-only because
of these differences. Nearest resize is report-only because the coordinate
conventions differ. Bilinear resize still gates the full image even though
the checker notes a possible border difference. The script does not explicitly
set the VPI border mode.

## Existing checks

The `kornia-imgproc` examples include these three external-oracle checkers:

- `check_correctness.py` requires exact ordered contour point-sequence equality
  against OpenCV.
- `check_correctness_cuda.py` checks CUDA resize, affine warp, and morphology
  against OpenCV using `correctness_helpers.py`.
- `check_correctness_vpi.py` compares CUDA resize, affine warp, and perspective
  warp against NVIDIA VPI.


## Repository examples

The following documents provide practical examples of how correctness contracts and oracle-based comparisons are handled in the repository:

- [`SIMD.md`](../crates/kornia-imgproc/SIMD.md) starts with a scalar
  correctness reference and gives concrete SIMD comparison and tolerance
  examples.
- [`benchmark-sift.md`](benchmark-sift.md) documents a bitwise contract,
  oracle inputs, optional reference setup, and mismatch debugging.

These examples are intended to show how the guidelines can be applied to individual operations. The exact contract will depend on what each operation promises and how its output is expected to behave.