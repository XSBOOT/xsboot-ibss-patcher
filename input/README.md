# Add the input file

Put the verified raw iBSS in this folder with this exact name:

```text
input/ibss.raw
```

Do not put the IPSW or `.im4p` file here. This folder must contain only
`ibss.raw` and this README.

Use the Linux download command in the root [`README.md`](../README.md). Do not
substitute a file from another iPhone XS IPSW; the patcher accepts only the
identity below.

The input must match both checks:

```text
Size:   2,271,600 bytes (0x22a970)
SHA256: 46cf9f14dbe7047cea1b40dc09e876cc3464857be9e0ad0d3f0f018218c93ec9
```

If the size or hash differs, stop. The patcher will reject the file. The input
is not included in this repository.
