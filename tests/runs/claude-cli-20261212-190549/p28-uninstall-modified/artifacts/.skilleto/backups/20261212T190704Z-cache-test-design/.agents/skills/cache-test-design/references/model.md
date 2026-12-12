# Reference model
Keep a dict of key -> (value, deadline). Bias times to deadline-1, deadline
and deadline+1. Test overwrite across the old deadline and repeated
expiration/reinsertion. Keep shrinking enabled for minimal counterexamples.
LOCAL-EDIT-KEEP-28: our team adds clock skew cases.
