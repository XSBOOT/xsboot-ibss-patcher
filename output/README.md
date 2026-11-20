# Your patched file

After a successful run, your patched raw iBSS is here:

```text
output/ibss-linux-quiesce-skip.raw
```

This is the default screen-enabled, quiesce-skip profile. The patcher prints the
incoming source identity and modified ranges; generated output is not gated by a
fixed hash. This file is only one part of a boot setup; it does not install or
start Linux. See [what this patch supports](../docs/patch-contract.md).
