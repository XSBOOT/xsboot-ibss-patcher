# Your patched file

After a successful run, your patched raw iBSS is here:

```text
output/ibss-patched.raw
```

The expected SHA-256 is
`4deaab26918c0a6cec874e24a63651b1eeb7810d9ec2db5d41615fa765d9c098`. The patcher
prints the hash when it finishes. This file is only one part of a boot setup; it
does not install or start Linux. See [what this patch supports](../docs/patch-contract.md).
