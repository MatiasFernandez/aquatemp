# Legacy device profiles

The device profiles that accounts of the legacy API type (`aqua_temp_old`) read: a copy of the [shared ones](../../profiles/README.md), frozen when it was made. Changes to the shared profiles, or to the English names of their entities, no longer reach these accounts. [ARCHITECTURE.md](../../../../../ARCHITECTURE.md#legacy-accounts-are-frozen) says why they are kept as they are.

The format is the shared profiles', with these differences:

- Every mapping and catalog is complete: it holds everything a product resolves to, and none has `inherits`. A test enforces it.
- A catalog entity shows the `name` of its entry, not a translation.

A product added to the integration later gets the `default` files here, like an unknown one.

## When to edit them

Only for a change meant to reach legacy accounts, and the pull request must say so. A fix or a new entity for the other API types is never a reason, nor is keeping the two folders alike: they are meant to drift apart. The files are the whole result, so their diff shows what changes for these accounts; make the same edit in each file it applies to.
