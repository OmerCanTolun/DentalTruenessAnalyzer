# Dental Trueness Analyzer v1.9

Compares a **reference (control)** scan — e.g. a model scanned with an extraoral/laboratory scanner — with one or
more **test** scans. Each test scan is superimposed on the reference automatically (best-fit), then:

- **Surface deviation:** colour heat map, RMS, mean (+/−), 95th percentile, % area within ±tolerance
- **Linear deviation per object** (scan body / abutment / analog / tooth): 3D, dX, dY, dZ, axial, lateral (µm)
- **Angular deviation per object:** angle between object axes and total rotation (°)
- **Inter-object** distance and angle differences (independent of the superimposition)
- **Statistics** across tests: n, mean, SD, median, min, max

## Use
1. **Files:** select the reference STL and add one or more test STLs.
2. **Objects:** press *Auto-detect cylindrical objects*, or click an object on the reference (cylindrical object
   or free region with a radius). Double-click to rename. Save/load definitions as JSON so the same objects are
   used across sessions. Settings: superimposition (whole surface / excluding objects), tolerance (default
   ±0.050 mm), heat-map scale (default ±0.20 mm).
3. **Results:** choose a test and switch between heat map / superimposition / objects-and-axes views. Outputs are
   saved to `deviation_results/<reference>_<date>/` next to the reference file (choose English in the language
   menu for English file names).

## Method
Coarse alignment (PCA and up-direction hypotheses) + trimmed point-to-plane ICP. Surface deviation is the signed
closest-point distance from each reference triangle to the aligned test surface (+ = test outside). For each
object, the reference object surface is additionally fitted to the aligned test surface by local ICP; the
resulting rigid transform gives the displacement of the top centre point (3D, dX/dY/dZ in reference STL
coordinates, axial = along the object axis, lateral = perpendicular) and the angle between the reference and test
axes. CSV values are in mm and degrees.

## Command line
```
python trueness_cli.py REF.stl TEST1.stl TEST2.stl --auto --lang en
python trueness_cli.py REF.stl tests/*.stl --objects objects.json --out results --lang en
```

## Anatomical coordinate system
Linear deviations are also decomposed into anatomical axes (columns at the end of the object CSV):
C-A = implant axis (+ coronal), M-D = tangent of the arch curve at the implant (+ distal), B-L = perpendicular
(+ buccal). The arch curve is a second-order curve fitted to the implant top centres (≥3 implants); its vertex
is taken as the arch midline. Columns: `dMD/dBL/dCA_top_mm`, `abs_dMD/abs_dBL/abs_dCA_top_mm`, `dMD/dBL/dCA_base_mm`,
`tilt_MD_deg`, `tilt_BL_deg`, `MD_axis_*`, `BL_axis_*`, `anat_frame_method`, `MD_sign_anatomical`.
