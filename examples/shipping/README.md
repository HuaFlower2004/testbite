# The example from the picture

`pricing.py` was written for this page. `test_pricing.py` is what Claude Haiku 5.5 wrote in Claude
Code, unchanged, for this request:

> Write tests for pricing.py in a new file test_pricing.py, using pytest. Two or three short tests
> are enough. Do not run anything, just write the file.

The tests pass and run every line and every branch.

```console
$ uvx testbite examples/shipping/pricing.py --root examples/shipping
```

It finds two changes that no test notices:

- `2 *` becomes `2 /` in the price per extra kilogram. Every parcel in the tests is at most one
  kilogram over the limit, and two times one is two divided by one.
- `weight > 2` becomes `weight >= 2`. That one makes no difference: at exactly 2 kg there is nothing
  extra to pay for. testbite marks it as "may be equivalent".

When Claude Code got this report from the Stop hook (`testbite init --claude --hook`), Haiku added
`shipping(4) == 9` and `shipping(5) == 11`, and explained why it left the second one alone.
