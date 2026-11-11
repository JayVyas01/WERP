# Test invoices

Drop your own GST invoices here (PDF, JPG, PNG or WebP). Everything in this
folder except this README is git-ignored, so real invoices never get committed.

`python scripts/make_sample_invoices.py` writes three synthetic invoices to
`samples/generated/` (a digital PDF, a scanned PDF and a photo) plus
`expected.json` with the values the extraction should produce.
