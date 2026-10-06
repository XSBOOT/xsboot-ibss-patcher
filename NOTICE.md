# Notices

This repository contains an offline patcher and an AArch64 assembly hook
authored for this project. It does not include Apple firmware, iBSS binaries,
signing material, ROM images, or extracted operating-system files. The
operator-supplied `input/ibss.raw` and generated output are excluded from Git.

The implementation applies changes at offsets in an Apple iBSS image based on
independent analysis. Apple product and platform names identify the target only;
no affiliation, sponsorship, or endorsement is claimed.

The project is licensed under GPL-3.0-or-later; see `LICENSE`.

The project's intended scope and non-legal-advice discussion of relevant EU
repair and software-copyright legislation are in [`docs/legal.md`](docs/legal.md).
