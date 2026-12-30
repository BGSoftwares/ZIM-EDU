# Security notes

## Temporary dependency-audit exception: CVE-2026-137940 (Pillow)

**Status:** Open upstream; temporary, narrowly scoped CI exception.  
**Affected dependency:** Pillow 13.0.0, pulled in transitively by `python-pptx`.  
**Advisory:** https://github.com/advisories/GHSA-rr9w-vmjp-9cg9

The advisory describes a process crash when application code evaluates Pillow `ImageMath` integer division or modulo on a mode-`I` image containing `INT32_MIN`, with a divisor of `-1`. The advisory currently lists no patched release.

### Reachability assessment for ZIM EDU

- The AI tutor uses `python-pptx` to read text from PPTX slide shapes; it does not invoke Pillow `ImageMath`.
- The tutor extraction path handles PDF, DOCX and PPTX text. It does not open TIFF images or perform image-math operations.
- Learning-resource uploads currently allow JPEG and PNG image files, not TIFF files. These image uploads are stored and served; the tutor indexer does not decode them.
- Do not add TIFF upload, OCR/image-processing, or Pillow `ImageMath` evaluation to untrusted resource workflows while this exception remains active.

This is a reachability-based temporary exception, **not a claim that Pillow is patched**. The CI audit continues to fail on every other reported Python dependency vulnerability; only CVE-2026-137940 is excluded.

### Required follow-up

1. Recheck the Pillow advisory and PyPI release status during each dependency-maintenance cycle.
2. Upgrade to a vendor-patched Pillow release as soon as one is available and remove the `--ignore-vuln CVE-2026-137940` exception from CI.
3. Reassess this exception immediately if image decoding, TIFF uploads, OCR, or ImageMath operations are introduced.
4. Keep this exception visible in security review; do not add broader audit suppressions.

Last reviewed: 2026-12-30.
