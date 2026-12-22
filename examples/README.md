# Fictional examples

From the checkout after installation, run the full `contexify demo` or build and search this minimal proposal file:

```sh
contexify init Contexify-example
contexify build --workspace Contexify-example --input examples/northside.json --as-of 2030-05-17
contexify search --workspace Contexify-example "Dana proposal"
```

The result should cite `owner-correction` for the owner-confirmed Monday deadline and two-location scope. The earlier Friday deadline should not appear as a current claim. See `Contexify-example/exports/context.md` for the pack.
